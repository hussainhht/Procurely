"""Lightweight, bounded, session-scoped conversation memory."""

import re
import threading
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field

from .config import Failure

ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
STORABLE_STATUSES = frozenset({"success", "empty", "clarify"})


def validate_conversation_id(conversation_id: str) -> str:
    if not isinstance(conversation_id, str) or not ID_PATTERN.fullmatch(
        conversation_id
    ):
        raise Failure(
            "invalid_request",
            "Invalid conversation_id. Use 1-64 letters, digits, underscores, or hyphens.",
        )
    return conversation_id


@dataclass(frozen=True)
class Turn:
    question: str
    status: str
    query: dict | None = None
    clarification: str | None = None
    model: str = ""

    def as_context(self) -> dict:
        item = {
            "question": self.question[:300],
            "status": self.status,
            "query": self.query,
        }
        if self.clarification:
            item["clarification"] = self.clarification[:240]
        return item


@dataclass
class Conversation:
    conversation_id: str
    updated_at: float
    turns: list[Turn] = field(default_factory=list)
    pending_clarification: dict | None = None

    def last_query(self) -> dict | None:
        for turn in reversed(self.turns):
            if turn.query is not None:
                return turn.query
        return None

    def prompt_context(self) -> dict | None:
        if not self.turns and not self.pending_clarification:
            return None
        context: dict = {
            "recent_turns": [turn.as_context() for turn in self.turns],
        }
        last_query = self.last_query()
        if last_query is not None:
            context["last_query"] = last_query
        if self.pending_clarification is not None:
            context["pending_clarification"] = dict(self.pending_clarification)
        return context


class ConversationStore:
    """In-memory, thread-safe, TTL-bounded session store."""

    def __init__(
        self,
        max_sessions: int = 200,
        max_turns: int = 6,
        ttl_seconds: float = 1800.0,
        clock=time.monotonic,
    ):
        if max_sessions < 1 or max_turns < 1 or ttl_seconds <= 0:
            raise ValueError("Invalid conversation store bounds.")
        self.max_sessions = max_sessions
        self.max_turns = max_turns
        self.ttl_seconds = ttl_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._sessions: OrderedDict[str, Conversation] = OrderedDict()

    def _purge_expired(self, now: float) -> None:
        expired = [
            cid
            for cid, conv in self._sessions.items()
            if now - conv.updated_at >= self.ttl_seconds
        ]
        for cid in expired:
            del self._sessions[cid]

    def _evict_if_full(self) -> None:
        while len(self._sessions) > self.max_sessions:
            self._sessions.popitem(last=False)

    def create(self) -> str:
        with self._lock:
            now = self._clock()
            self._purge_expired(now)
            cid = uuid.uuid4().hex
            self._sessions[cid] = Conversation(conversation_id=cid, updated_at=now)
            self._evict_if_full()
            return cid

    def prepare(self, conversation_id: str | None) -> tuple[str, dict | None]:
        with self._lock:
            now = self._clock()
            self._purge_expired(now)
            if conversation_id is None:
                cid = uuid.uuid4().hex
                self._sessions[cid] = Conversation(conversation_id=cid, updated_at=now)
                self._evict_if_full()
                return cid, None
            cid = validate_conversation_id(conversation_id)
            conv = self._sessions.get(cid)
            if conv is None:
                self._sessions[cid] = Conversation(conversation_id=cid, updated_at=now)
                self._evict_if_full()
                return cid, None
            conv.updated_at = now
            self._sessions.move_to_end(cid)
            return cid, conv.prompt_context()

    def record(self, conversation_id: str, turn: Turn) -> None:
        cid = validate_conversation_id(conversation_id)
        if turn.status not in STORABLE_STATUSES:
            return
        with self._lock:
            now = self._clock()
            self._purge_expired(now)
            conv = self._sessions.get(cid)
            if conv is None:
                conv = Conversation(conversation_id=cid, updated_at=now)
                self._sessions[cid] = conv
            conv.turns.append(turn)
            if len(conv.turns) > self.max_turns:
                conv.turns = conv.turns[-self.max_turns :]
            if (
                turn.status == "clarify"
                and conv.pending_clarification
                and re.fullmatch(
                    r"(calendar|calender|fiscal|fy)( year)?[.!?]?",
                    turn.question,
                    re.IGNORECASE,
                )
            ):
                conv.pending_clarification["clarification"] = (
                    turn.clarification or ""
                )[:240]
            elif turn.status == "clarify":
                conv.pending_clarification = {
                    "original_question": turn.question[:300],
                    "clarification": (turn.clarification or "")[:240],
                }
            else:
                conv.pending_clarification = None
            conv.updated_at = now
            self._sessions.move_to_end(cid)
            self._evict_if_full()

    def clear(self, conversation_id: str) -> bool:
        cid = validate_conversation_id(conversation_id)
        with self._lock:
            now = self._clock()
            self._purge_expired(now)
            return self._sessions.pop(cid, None) is not None

    def snapshot(self, conversation_id: str) -> dict | None:
        cid = validate_conversation_id(conversation_id)
        with self._lock:
            now = self._clock()
            self._purge_expired(now)
            conv = self._sessions.get(cid)
            if conv is None:
                return None
            return {
                "conversation_id": cid,
                "turns": len(conv.turns),
                "has_pending_clarification": conv.pending_clarification is not None,
                "context": conv.prompt_context(),
            }

    def __len__(self) -> int:
        with self._lock:
            self._purge_expired(self._clock())
            return len(self._sessions)

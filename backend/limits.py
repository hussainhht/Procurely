"""Persistent, process-safe admission for local live inference. Never stores prompts."""

import json
import os
import time
from contextlib import contextmanager

from .config import MODELS, ROOT, Failure

CAPS = dict(zip(MODELS, (48, 6, 6), strict=True))
OUTPUT = dict(zip(MODELS, (768, 2048, 2048), strict=True))
PATH = ROOT / ".local/live_budget_phase5.json"
LIMITS = {
    "models": CAPS,
    "attempts": 60,
    "tokens": 80000,
    "interval": 13,
    "per_minute": 5,
}


def denied():
    return Failure("budget_exhausted", "Live inference limit reached.", 429)


class Ledger:
    def __init__(self, path=PATH, clock=time.time, sleep=time.sleep):
        self.path, self.clock, self.sleep = path, clock, sleep

    @contextmanager
    def locked(self):
        self.path.parent.mkdir(exist_ok=True, parents=True)
        with self.path.with_suffix(".lock").open("a+b") as lock:
            try:
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise Failure(
                    "rate_limit", "Another request is in progress.", 429
                ) from None
            state = (
                json.loads(self.path.read_text())
                if self.path.exists()
                else {"limits": LIMITS, "questions": [], "calls": []}
            )
            if state["limits"] != LIMITS or any(
                c["status"] == "pending" for c in state["calls"]
            ):
                raise denied()
            yield state

    def save(self, state):
        temp = self.path.with_suffix(".tmp")
        with temp.open("w") as out:
            json.dump(state, out, indent=2)
            out.flush()
            os.fsync(out.fileno())
        temp.replace(self.path)

    def question(self):
        with self.locked() as state:
            now = self.clock()
            if sum(now - t < 60 for t in state["questions"]) >= 5:
                raise Failure("rate_limit", "Too many questions.", 429)
            state["questions"].append(now)
            self.save(state)

    @contextmanager
    def attempt(self, model, prompt, contents, schema, context, correction):
        # Reserve one token per UTF-8 byte plus framing and output, including the schema.
        reserve = (
            sum(len(s.encode()) for s in (prompt, contents, json.dumps(schema)))
            + OUTPUT[model]
            + 1024
        )
        with self.locked() as state:
            calls = state["calls"]
            used = sum(c["usage"].get("total") or c["reserve"] for c in calls)
            if (
                len(calls) >= 60
                or sum(c["model"] == model for c in calls) >= CAPS.get(model, 0)
                or used + reserve > 80000
            ):
                raise denied()
            since = self.clock()
            if calls:
                # Start after the previous response plus a full interval, even on restart.
                deadline = calls[-1]["end"] + 13.05
                if len(calls) >= 5:
                    deadline = max(deadline, calls[-5]["start"] + 60.05)
                while (delay := deadline - self.clock()) > 0:
                    self.sleep(delay)
            now = self.clock()
            entry = {
                "attempt": len(calls) + 1,
                "model": model,
                "start": now,
                "wait_ms": round((now - since) * 1000, 2),
                "context": context,
                "correction": correction,
                "stage": schema["title"],
                "reserve": reserve,
                "status": "pending",
                "usage": {},
            }
            calls.append(entry)
            self.save(state)
            start = time.perf_counter()
            try:
                yield entry
                entry["status"] = "success"
            except BaseException as exc:
                entry["status"] = "failed"
                code = getattr(exc, "code", None)
                entry["http"] = code if isinstance(code, int) else None
                raise
            finally:
                entry["end"] = self.clock()
                entry["latency_ms"] = round((time.perf_counter() - start) * 1000, 2)
                self.save(state)

"""No SDK import, secret access or client construction on disabled paths."""

import json
import logging
import re
import threading
import time
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from pathlib import Path
from typing import Protocol

from dotenv import dotenv_values

from .config import MODELS, ROOT, Failure, Settings
from .limits import OUTPUT, Ledger

diagnostic = ContextVar("diagnostic", default=None)


class Provider(Protocol):
    mock: bool

    def generate(
        self, model: str, prompt: str, payload: dict, schema: type
    ) -> tuple[str, dict]: ...


def require_live(settings):
    if not settings.live:
        raise Failure("live_disabled", "Live inference is disabled by the owner.", 403)


def read_key(path: Path | None = None):
    path = path or (ROOT / ".env.apikey")
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8-sig").strip()
    if not text:
        return None
    if "=" not in text and len(text.split()) == 1:
        return text
    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    if len(lines) == 1 and "=" in lines[0]:
        lhs, rhs = lines[0].split("=", 1)
        if " " in lhs.strip():
            candidate = rhs.strip().strip("\"'").strip()
            return candidate if candidate and len(candidate.split()) == 1 else None
    values = dotenv_values(path, encoding="utf-8-sig", interpolate=False)
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "API_KEY"):
        if values.get(name):
            return values[name].strip()
    return None


class LiveBudget:
    """Global hard cap, model allowlist, serialization, and pacing for live API calls."""

    def __init__(
        self,
        max_attempts: int = 12,
        min_interval_s: float = 10.0,
        allowed_models: tuple[str, ...] = (MODELS[0],),
        state_path: Path | None = None,
        clock=time.monotonic,
        wall_clock=time.time,
        sleeper=time.sleep,
    ):
        if max_attempts < 0 or min_interval_s < 0:
            raise ValueError("Invalid live budget configuration.")
        self.max_attempts = max_attempts
        self.min_interval_s = min_interval_s
        self.allowed_models = tuple(allowed_models)
        self.state_path = state_path
        self._clock = clock
        self._wall_clock = wall_clock
        self._sleeper = sleeper
        self._lock = threading.Lock()
        self._attempts = 0
        self._last_attempt_at: float | None = None
        self._last_attempt_epoch: float | None = None
        self._load_state()

    def _load_state(self) -> None:
        if self.state_path is None or not self.state_path.is_file():
            return
        data = json.loads(self.state_path.read_text(encoding="utf-8"))
        self._attempts = max(self._attempts, int(data.get("attempts", 0)))
        epoch = data.get("last_attempt_epoch")
        if isinstance(epoch, (int, float)):
            self._last_attempt_epoch = float(epoch)

    def _save_state(self) -> None:
        if self.state_path is None:
            return
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "attempts": self._attempts,
            "max_attempts": self.max_attempts,
            "allowed_models": list(self.allowed_models),
            "last_attempt_epoch": self._last_attempt_epoch,
        }
        self.state_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @property
    def attempts(self) -> int:
        with self._lock:
            self._load_state()
            return self._attempts

    @property
    def remaining(self) -> int:
        return max(0, self.max_attempts - self.attempts)

    def preflight(self, model: str) -> None:
        with self._lock:
            if model not in self.allowed_models:
                raise Failure(
                    "model_not_authorized",
                    "Selected model is not authorized for this live budget.",
                    403,
                )
            self._load_state()
            if self._attempts >= self.max_attempts:
                raise Failure(
                    "budget_exhausted",
                    "Live API attempt budget exhausted.",
                    429,
                )

    @contextmanager
    def acquire(self, model: str):
        with self._lock:
            if model not in self.allowed_models:
                raise Failure(
                    "model_not_authorized",
                    "Selected model is not authorized for this live budget.",
                    403,
                )
            self._load_state()
            if self._attempts >= self.max_attempts:
                raise Failure(
                    "budget_exhausted",
                    "Live API attempt budget exhausted.",
                    429,
                )
            if self.min_interval_s > 0:
                wait = 0.0
                if self._last_attempt_at is not None:
                    elapsed = self._clock() - self._last_attempt_at
                    wait = max(wait, self.min_interval_s - elapsed)
                elif self._last_attempt_epoch is not None:
                    elapsed = self._wall_clock() - self._last_attempt_epoch
                    wait = max(wait, self.min_interval_s - elapsed)
                if wait > 0:
                    self._sleeper(wait)
            # Count and persist the attempt BEFORE invoking the external API so
            # both successful and failed attempts consume budget irreversibly.
            self._attempts += 1
            self._last_attempt_epoch = self._wall_clock()
            self._save_state()
            try:
                yield self._attempts
            finally:
                self._last_attempt_at = self._clock()
                self._last_attempt_epoch = self._wall_clock()
                self._save_state()


class Google:
    mock = False

    def __init__(self, settings: Settings, budget: LiveBudget | None = None):
        self.settings = settings
        self.budget = budget
        self.ledger = Ledger()

    def generate(self, model, prompt, payload, schema):
        require_live(self.settings)
        self.settings.select(model)
        if self.budget is not None:
            self.budget.preflight(model)
        key = read_key()
        if not key:
            raise Failure("llm_unavailable", "Provider credential unavailable.", 503)
        gate = self.budget.acquire(model) if self.budget is not None else nullcontext()
        try:
            with gate:
                from google import genai
                from google.genai import types

                options = types.HttpOptions(
                    base_url="https://generativelanguage.googleapis.com",
                    timeout=30000,
                    retry_options=types.HttpRetryOptions(attempts=1),
                )
                config_kwargs = {
                    "system_instruction": prompt,
                    "response_mime_type": "application/json",
                    "response_json_schema": schema.model_json_schema(),
                    "max_output_tokens": OUTPUT[model],
                    "automatic_function_calling": types.AutomaticFunctionCallingConfig(
                        disable=True
                    ),
                }
                if model == MODELS[0]:
                    config_kwargs["thinking_config"] = types.ThinkingConfig(
                        thinking_level=types.ThinkingLevel.MINIMAL
                    )
                payload = dict(payload)
                if payload.get("context"):
                    context = dict(payload["context"])
                    context["recent_turns"] = [
                        {"question": t["question"], "status": t["status"]}
                        for t in context.get("recent_turns", [])[-2:]
                    ]
                    payload["context"] = context
                contents = json.dumps(payload, separators=(",", ":"))
                config = types.GenerateContentConfig(**config_kwargs)
                with (
                    genai.Client(
                        api_key=key, vertexai=False, http_options=options
                    ) as client,
                    self.ledger.attempt(
                        model,
                        prompt,
                        contents,
                        config_kwargs["response_json_schema"],
                        bool(payload.get("context")),
                        int("correction" in payload),
                    ) as record,
                ):
                    trace = diagnostic.get()
                    if trace is not None:
                        trace["attempts"] += 1
                        record["request_id"] = trace["request_id"]
                    response = client.models.generate_content(
                        model=model,
                        contents=contents,
                        config=config,
                    )
                    usage = response.usage_metadata
                    tokens = {}
                    if usage:
                        tokens["input"] = usage.prompt_token_count
                        tokens["output"] = usage.candidates_token_count
                        if getattr(usage, "thoughts_token_count", None) is not None:
                            tokens["thoughts"] = usage.thoughts_token_count
                        if getattr(usage, "total_token_count", None) is not None:
                            tokens["total"] = usage.total_token_count
                    record["usage"] = tokens
                    version = getattr(response, "model_version", None)
                    if isinstance(version, str) and re.fullmatch(
                        r"gemini-[a-zA-Z0-9._-]{1,80}", version
                    ):
                        record["response_model"] = version
                        if trace is not None:
                            trace["response_model"] = version
                    candidates = getattr(response, "candidates", None)
                    reason = (
                        getattr(candidates[0].finish_reason, "value", None)
                        if candidates
                        else None
                    )
                    if isinstance(reason, str) and re.fullmatch("[A-Z_]{1,40}", reason):
                        record["finish"] = reason
                    if reason == "MAX_TOKENS" or not response.text:
                        raise Failure(
                            "output_truncated"
                            if reason == "MAX_TOKENS"
                            else "empty_output",
                            "The model did not return a complete analysis.",
                        )
                    return response.text, tokens
        except Failure:
            raise
        # The provider boundary must never propagate SDK or transport details.
        except Exception as exc:  # noqa: BLE001
            logging.getLogger("procurely").warning(
                "provider_error type=%s code=%s",
                type(exc).__name__,
                getattr(exc, "code", None),
            )
            if getattr(exc, "code", None) == 429:
                raise Failure(
                    "rate_limit", "Model quota or rate limit reached.", 429
                ) from None
            raise Failure("llm_unavailable", "Model request failed.", 503) from None


class Mock:
    mock = True

    def __init__(self, *responses):
        self.responses = iter(responses)
        self.calls = []
        self.payloads = []

    def generate(self, model, prompt, payload, schema):
        self.calls.append((model, schema.__name__))
        self.payloads.append(payload)
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return json.dumps(response), {}

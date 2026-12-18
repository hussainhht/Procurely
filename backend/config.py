import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
MODELS = ("gemini-3.5-flash-lite", "gemini-helium", "gemini-4-hydrogen")


class Failure(Exception):
    def __init__(self, code, message, status=422):
        self.code, self.message, self.status = code, message, status
        super().__init__(code)


@dataclass(frozen=True)
class Settings:
    default: str = MODELS[0]
    available: tuple[str, ...] = MODELS
    live: bool = False

    @classmethod
    def read(cls):
        values = dotenv_values(ROOT / ".env.backend", interpolate=False)

        def get(key, default):
            return os.environ.get(key, values.get(key, default))

        if get("LLM_PROVIDER", "google") != "google":
            raise ValueError("Unsupported provider")
        available = tuple(get("LLM_MODELS", ",".join(MODELS)).split(","))
        model = get("LLM_MODEL", MODELS[0])
        if model not in available or not set(available) <= set(MODELS):
            raise ValueError("Invalid model configuration")
        return cls(model, available, get("ENABLE_LIVE_LLM", "false") == "true")

    def select(self, model):
        selected = self.default if model is None else model
        if selected not in MODELS or selected not in self.available:
            raise Failure("invalid_model", "Choose an available model.")
        return selected

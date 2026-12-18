import logging
from contextlib import asynccontextmanager
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import Field, field_validator
from pymongo.errors import PyMongoError

from .agent import run
from .config import MODELS, Failure, Settings
from .database import database_error, reader, ready
from .memory import ID_PATTERN, ConversationStore, Turn
from .provider import Google, diagnostic, require_live
from .query import Query, Strict


class Chat(Strict):
    question: str = Field(min_length=1, max_length=1000)
    model: str | None = None
    conversation_id: str | None = Field(default=None, min_length=1, max_length=64)

    @field_validator("question")
    @classmethod
    def nonempty(cls, v):
        if not v.strip():
            raise ValueError("Empty question")
        return v.strip()

    @field_validator("conversation_id")
    @classmethod
    def valid_conversation_id(cls, v):
        if v is not None and not ID_PATTERN.fullmatch(v):
            raise ValueError("Invalid conversation_id")
        return v


class Reply(Strict):
    conversation_id: str
    status: str
    model: str
    mock: bool
    answer: str
    query: Query | None
    data: list[dict]
    notes: list[str]
    metadata: dict


def create_app(settings=None, provider=None, db=None, store=None):
    settings = settings or Settings.read()
    provider = provider or Google(settings)
    conversations = store if store is not None else ConversationStore()

    @asynccontextmanager
    async def lifespan(app):
        client = None
        try:
            if db is None:
                try:
                    client = reader()
                except Failure:
                    pass
            app.state.db = (
                db
                if db is not None
                else client["procurely"]
                if client is not None
                else None
            )
            app.state.store = conversations
            yield
        finally:
            if client is not None:
                client.close()

    app = FastAPI(lifespan=lifespan)

    @app.middleware("http")
    async def correlate(request, call_next):
        trace = {"request_id": uuid4().hex, "stage": "request", "attempts": 0}
        request.state.trace = trace
        request.state.started = perf_counter()
        token = diagnostic.set(trace)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = trace["request_id"]
            return response
        finally:
            diagnostic.reset(token)

    @app.exception_handler(Failure)
    async def failed(request: Request, exc: Failure):
        trace = request.state.trace
        trace.update(
            error=exc.code,
            elapsed_ms=round((perf_counter() - request.state.started) * 1000, 2),
        )
        logging.getLogger("procurely").warning("request_failed %s", trace)
        return JSONResponse(
            {
                "diagnostic": trace,
                "status": exc.code,
                "message": exc.message,
                "mock": provider.mock,
            },
            status_code=exc.status,
        )

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return await failed(
            request,
            Failure(
                "invalid_request",
                "Expected a question, optional model ID, and optional conversation_id.",
            ),
        )

    def database():
        if app.state.db is None:
            raise Failure("db_unavailable", "Reader configuration unavailable.", 503)
        return app.state.db

    @app.get("/api/health")
    def health():
        try:
            ready(database())
        except PyMongoError as exc:
            raise database_error(exc) from None
        return {"status": "ready", "live": settings.live, "mock": provider.mock}

    @app.get("/api/models")
    def models():
        return {
            "status": "ok",
            "provider": "google",
            "default": settings.default,
            "models": [{"id": m, "available": m in settings.available} for m in MODELS],
            "live": settings.live,
            "mock": provider.mock,
        }

    @app.post("/api/conversations")
    def new_conversation():
        cid = conversations.create()
        return {"status": "ok", "conversation_id": cid, "mock": provider.mock}

    @app.delete("/api/conversations/{conversation_id}")
    def clear_conversation(conversation_id: str):
        existed = conversations.clear(conversation_id)
        return {
            "status": "cleared",
            "conversation_id": conversation_id,
            "existed": existed,
            "mock": provider.mock,
        }

    @app.post("/api/chat", response_model=Reply)
    def chat(body: Chat):
        model = settings.select(body.model)
        diagnostic.get().update(model=model, stage="admission")
        if not provider.mock:
            require_live(settings)
        cid, context = conversations.prepare(body.conversation_id)
        result = run(body.question, model, provider, database(), context=context)
        result["metadata"].update(diagnostic.get())
        conversations.record(
            cid,
            Turn(
                question=body.question,
                status=result["status"],
                query=result["query"],
                clarification=(
                    result["answer"] if result["status"] == "clarify" else None
                ),
                model=model,
            ),
        )
        return {"conversation_id": cid, **result}

    return app


app = create_app()

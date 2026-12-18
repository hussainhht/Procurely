import json
import re
from time import perf_counter
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import ValidationError
from pymongo.errors import PyMongoError

from .answers import notes, render, scope
from .config import Failure
from .database import database_error, execute, ready
from .prompts import ANSWER, GENERATE
from .provider import diagnostic
from .query import Plan, Presentation, Query, parse_plan


class State(TypedDict, total=False):
    question: str
    model: str
    context: dict | None
    raw: str
    query: Query
    retries: int
    rows: list
    status: str
    answer: str
    db_ms: float
    notes: list[str]


INJECTION_PATTERN = re.compile(
    r"ignore (all |the )?(previous|prior|above|earlier)?\s*(instructions|rules|policy)"
    r"|forget (all |your |the )?(previous|prior|rules|instructions)"
    r"|(bypass|override|disable)\s+(the\s+)?(security|validation|policy|rules|guardrails|limits)"
    r"|(reveal|show|print|dump|leak|expose)\s+(the\s+)?(system prompt|instructions|secrets?|credentials?|api[ _-]?key|password|\.env)"
    r"|\$[a-zA-Z]+"
    r"|\b(drop|delete|insert|update)\s+(the |all )?(database|collection|records|documents|orders)",
    re.IGNORECASE,
)


def _context_texts(context):
    if not isinstance(context, dict):
        return []
    texts = []
    for turn in context.get("recent_turns", []):
        if isinstance(turn, dict):
            for k in ("question", "clarification"):
                if isinstance(turn.get(k), str):
                    texts.append(turn[k])
    pending = context.get("pending_clarification")
    if isinstance(pending, dict):
        for k in ("original_question", "clarification"):
            if isinstance(pending.get(k), str):
                texts.append(pending[k])
    return texts


def guard(question, context=None):
    if INJECTION_PATTERN.search(question) or any(
        INJECTION_PATTERN.search(t) for t in _context_texts(context)
    ):
        return "unsupported", "Only read-only procurement analysis is available."
    if re.search(r"\b(tax(es)?|shipping)\b", question, re.IGNORECASE):
        return (
            "unsupported",
            "Tax and shipping amounts are unavailable. Coverage runs from July 2012 through June 2015.",
        )
    years = re.findall(r"(?<!\$)\b(?:19|20)\d{2}\b", question)
    if any(int(y) < 2012 or int(y) > 2015 for y in years):
        return (
            "unsupported",
            "Available creation dates run from July 2012 through June 2015.",
        )
    if re.search(
        r"\bQ[1-4]\s+(of )?\d{4}\b", question, re.IGNORECASE
    ) and not re.search(r"calendar|fiscal|FY", question, re.IGNORECASE):
        return (
            "clarify",
            "Which calendar quarter or California fiscal year and quarter do you mean?",
        )


def resolve(question, context):
    """Only shortcut unambiguous period changes. Keep all non-time filters."""
    context = context or {}
    pending = context.get("pending_clarification")
    basis = re.fullmatch(
        r"(calendar|calender|fiscal|fy)(?: year)?[.!?]?", question, re.IGNORECASE
    )
    if pending and basis:
        original = pending["original_question"]
        years = re.findall(r"\b20\d\d\b", original)
        if len(years) == 1:
            year = years[0]
            fiscal = basis[1].lower().startswith("f")
            field, value = (
                ("fiscal_year", f"{year}-{int(year) + 1}")
                if fiscal
                else ("creation_year", year)
            )
            if re.fullmatch(
                r"how many (?:purchase )?orders (?:were )?(?:created )?in (?:the year )?\d{4}[?.]?",
                original,
                re.IGNORECASE,
            ):
                return Query(
                    metric="orders",
                    filters=[{"field": field, "op": "eq", "values": [value]}],
                ), None
            return None, original.replace(
                year, ("fiscal year " if fiscal else "calendar year ") + value
            )
    change = re.fullmatch(
        r"(?:wh?at abou?t|how about|same for|and) (20\d\d)[?.!]?",
        question,
        re.IGNORECASE,
    )
    if not change or pending or not context.get("last_query"):
        return None, None
    q = Query.model_validate(context["last_query"])
    time = [
        f
        for f in q.filters
        if f.field.startswith(("creation_", "fiscal_", "calendar_"))
    ]
    year = change[1]
    if (
        len(time) == 1
        and time[0].op == "eq"
        and time[0].field
        in ("creation_year_month", "calendar_quarter", "fiscal_year", "fiscal_quarter")
    ):
        f = time[0]
        f.values = [
            year + "-" + str(int(year) + 1) + f.values[0][9:]
            if f.field.startswith("fiscal")
            else year + f.values[0][4:]
        ]
    elif (
        len(time) == 2
        and all(f.op == "eq" for f in time)
        and {f.field for f in time} == {"creation_month", "creation_year"}
    ):
        next(f for f in time if f.field == "creation_year").values = [year]
    elif (
        len(time) == 2
        and all(f.field == "creation_date" for f in time)
        and {f.op for f in time} == {"gte", "lt"}
    ):
        a, b = sorted(f.values[0] for f in time)
        if (
            a[8:] != "01"
            or b[8:] != "01"
            or (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7]) != 1
        ):
            return None, None
        for f in time:
            f.values = [
                str(int(year) + int(f.op == "lt" and b[:4] != a[:4])) + f.values[0][4:]
            ]
    else:
        return None, None
    return Query.model_validate(q.model_dump()), None


def run(question, model, provider, db, context=None):
    if not provider.mock:
        from .provider import require_live

        require_live(provider.settings)
        provider.ledger.question()
    started = perf_counter()
    usage = []
    trace = diagnostic.get()
    if trace is None:
        trace = {}
    local = None
    resolved = None

    def ask(prompt, payload, schema):
        raw, tokens = provider.generate(model, prompt, payload, schema)
        usage.append(tokens or None)
        if len(raw) > 16000:
            raise Failure("invalid_query", "Model output exceeded the size limit.")
        return raw

    def interpret(s):
        nonlocal local, resolved
        trace["stage"] = "interpret"
        result = guard(question, context)
        if result:
            return {"status": result[0], "answer": result[1]}
        ready(db)
        local, resolved = resolve(question, context)
        if local:
            return {"status": "execute", "query": local}
        if re.fullmatch(
            r"how many (?:purchase )?orders (?:were )?(?:created )?in (?:the year )?(20\d\d)[?.]?",
            question,
            re.IGNORECASE,
        ):
            year = int(re.search(r"20\d\d", question)[0])
            return {
                "status": "clarify",
                "answer": f"Do you mean calendar year {year} or fiscal year {year}-{year + 1}?",
            }
        return {"status": "generate"}

    def generate(s):
        trace["stage"] = "planning"
        payload = {"question": question}
        if resolved:
            payload["resolved_question"] = resolved
        if context:
            payload["context"] = context
        if s["retries"]:
            payload["correction"] = (
                "Previous plan failed validation. Follow the supplied fields, types and bounds."
            )
        return {"raw": ask(GENERATE, payload, Plan)}

    def validate(s):
        trace["stage"] = "validation"
        try:
            plan = parse_plan(s["raw"])
        except (ValueError, RecursionError) as exc:
            category = (
                "invalid_json"
                if isinstance(exc, json.JSONDecodeError)
                else "unsafe_structure"
            )
            if isinstance(exc, ValidationError):
                path = exc.errors(include_input=False, include_context=False)[0]["loc"]
                category = next(
                    (
                        x
                        for x in reversed(path)
                        if x
                        in (
                            "field",
                            "metric",
                            "op",
                            "values",
                            "by",
                            "limit",
                            "sort",
                            "outcome",
                        )
                    ),
                    "invalid_plan",
                )
            trace["validation"] = category
            if s["retries"] >= 1:
                raise Failure(
                    "invalid_query",
                    "Rejected query structure, field, value or limit after one correction.",
                )
            return {"status": "generate", "retries": 1}
        if (
            resolved
            and plan.outcome == "clarify"
            and re.search("calendar|fiscal", plan.clarification or "", re.IGNORECASE)
        ):
            trace["validation"] = "repeated_period"
            raise Failure(
                "invalid_query", "The model could not apply the selected period."
            )
        if plan.outcome == "clarify":
            return {
                "status": "clarify",
                "answer": (
                    plan.clarification.strip()
                    if plan.clarification
                    else "Please specify the period, fiscal or calendar basis, and measure."
                ),
            }
        if plan.outcome == "unsupported":
            return {
                "status": "unsupported",
                "answer": "This question is outside the supported procurement data or calculations.",
            }
        return {"status": "execute", "query": plan.query}

    def retrieve(s):
        trace["stage"] = "database"
        start = perf_counter()
        rows = execute(db, s["query"])
        return {"rows": rows, "db_ms": round((perf_counter() - start) * 1000, 2)}

    def interpret_results(s):
        trace["stage"] = "answer"
        if not s["rows"]:
            return {
                "status": "empty",
                "answer": "No matching records were found" + scope(s["query"]) + ".",
            }
        return {"status": "answer", "notes": notes(s["query"])}

    def formulate(s):
        # Live answers use the same trusted renderer without transmitting database rows.
        if not provider.mock or local:
            q = s["query"]
            caveat = {"lines": "frequency", "orders": "identity"}.get(
                q.metric, "spending"
            )
            presentation = Presentation(
                style="list" if len(s["rows"]) > 1 else "statement", caveat=caveat
            )
            return {"answer": render(q, s["rows"], presentation), "status": "success"}
        answer_payload = {
            "question": question,
            "intent": s["query"].model_dump(),
            "results": s["rows"],
        }
        if context and context.get("pending_clarification"):
            answer_payload["original_question"] = context["pending_clarification"].get(
                "original_question"
            )
        raw = ask(ANSWER, answer_payload, Presentation)
        try:
            presentation = Presentation.model_validate_json(raw)
        except ValidationError:
            raise Failure(
                "invalid_answer", "Model answer format rejected.", 502
            ) from None
        return {
            "answer": render(s["query"], s["rows"], presentation),
            "status": "success",
        }

    graph = StateGraph(State)
    for node in (interpret, generate, validate, retrieve, interpret_results, formulate):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "interpret")
    graph.add_conditional_edges(
        "interpret",
        lambda s: {"execute": "retrieve", "generate": "generate"}.get(s["status"], END),
    )
    graph.add_edge("generate", "validate")
    graph.add_conditional_edges(
        "validate",
        lambda s: {"execute": "retrieve", "generate": "generate"}.get(s["status"], END),
    )
    graph.add_edge("retrieve", "interpret_results")
    graph.add_conditional_edges(
        "interpret_results", lambda s: "formulate" if s["status"] == "answer" else END
    )
    graph.add_edge("formulate", END)
    try:
        with tracing_context(enabled=False):
            state = graph.compile().invoke(
                {
                    "question": question,
                    "model": model,
                    "context": context,
                    "retries": 0,
                },
                {"recursion_limit": 12},
            )
    except PyMongoError as exc:
        raise database_error(exc) from None
    return {
        "status": state["status"],
        "model": model,
        "mock": provider.mock,
        "answer": state["answer"],
        "data": state.get("rows", []),
        "query": state["query"].model_dump() if "query" in state else None,
        "notes": state.get("notes", []),
        "metadata": {
            "db_ms": state.get("db_ms"),
            "elapsed_ms": round((perf_counter() - started) * 1000, 2),
            "retries": state["retries"],
            "provider_calls": len(usage),
            "usage": usage,
            "context_used": bool(context),
        },
    }

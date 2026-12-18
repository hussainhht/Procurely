import re
from time import perf_counter
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import ValidationError
from pymongo.errors import PyMongoError

from .config import Failure
from .database import database_error, execute, ready
from .prompts import ANSWER, GENERATE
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


LABELS = {
    "orders": "distinct purchase orders",
    "rows": "line items",
    "lines": "line items",
    "mean_lines": "mean lines per order",
    "net": "net recorded USD",
    "average": "mean order USD",
    "median": "median order USD",
    "contract": "contract USD",
    "growth_pct": "growth %",
    "contract_pct": "contract share %",
}


def render(q, rows, presentation):
    if presentation.focus and presentation.focus not in rows[0]:
        raise Failure(
            "invalid_answer", "Answer references an unavailable measure.", 502
        )

    def describe(row):
        parts = []
        for k, v in sorted(row.items(), key=lambda pair: pair[0] != presentation.focus):
            if k == q.by:
                continue
            if k == "departments":
                parts.extend(f"{d['_id']} recorded USD {d['value']}" for d in v)
                continue
            label = LABELS.get(k, k)
            if k == "net" and q.metric == "adjustments":
                label = "negative adjustments USD"
            if k == "net" and any(
                f.field == "total_price"
                and f.op == "gt"
                and f.values[0] in ("0", "0.0", "0.00")
                for f in q.filters
            ):
                label = "gross positive USD"
            if k in ("orders", "lines", "rows"):
                parts.append(f"{v:,} {label}")
            elif k.endswith("_pct") and v is not None:
                parts.append(f"{label[:-2]} {v}%")
            else:
                parts.append(f"{label} {v if v is not None else 'unavailable'}")
        group = row.get(q.by)
        if isinstance(group, list):
            group = " / ".join(map(str, group))
        return (f"{group} — " if group is not None else "") + ", ".join(parts)

    separator = {"statement": ". ", "list": "\n", "comparison": " | "}[
        presentation.style
    ]
    text = separator.join(describe(r) for r in rows)
    caveats = {
        "identity": "Damaged order numbers can combine unrelated purchases.",
        "spending": "Recorded amounts may include restated contract ceilings.",
        "coverage": "The extract covers July 2012 through June 2015.",
        "frequency": "Line counts measure frequency, not units purchased.",
    }
    if presentation.caveat:
        text += ". " + caveats[presentation.caveat]
    return text


def run(question, model, provider, db, context=None):
    if not provider.mock:
        from .provider import require_live

        require_live(provider.settings)
        provider.ledger.question()
    started = perf_counter()
    usage = []

    def ask(prompt, payload, schema):
        raw, tokens = provider.generate(model, prompt, payload, schema)
        usage.append(tokens or None)
        if len(raw) > 16000:
            raise Failure("invalid_query", "Model output exceeded the size limit.")
        return raw

    def interpret(s):
        result = guard(question, context)
        if result:
            return {"status": result[0], "answer": result[1]}
        ready(db)
        return {"status": "generate"}

    def generate(s):
        payload = {"question": question}
        if context:
            payload["context"] = context
        if s["retries"]:
            payload["correction"] = (
                "Previous plan failed validation. Follow the supplied fields, types and bounds."
            )
        return {"raw": ask(GENERATE, payload, Plan)}

    def validate(s):
        try:
            plan = parse_plan(s["raw"])
        except (ValueError, RecursionError):
            if s["retries"] >= 1:
                raise Failure(
                    "invalid_query",
                    "Rejected query structure, field, value or limit after one correction.",
                )
            return {"status": "generate", "retries": 1}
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
        start = perf_counter()
        rows = execute(db, s["query"])
        return {"rows": rows, "db_ms": round((perf_counter() - start) * 1000, 2)}

    def interpret_results(s):
        if not s["rows"]:
            return {"status": "empty", "answer": "No matching records were found."}
        notes = [
            "Creation dates cover July 2012 through June 2015. Fiscal years start in July.",
            "Orders use department and PO number. Corrupt IDs can collide. Recorded totals include signed lines unless filtered and may include restated ceilings. They are not disbursements.",
        ]
        if s["query"].by in ("supplier", "supplier.code", "supplier.name_normalized"):
            notes.append("Placeholder and missing suppliers excluded.")
        return {"status": "answer", "notes": notes}

    def formulate(s):
        # Live answers use the same trusted renderer without transmitting database rows.
        if not provider.mock:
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
        "interpret", lambda s: "generate" if s["status"] == "generate" else END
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

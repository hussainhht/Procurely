"""Controlled Phase 3.1 live evaluation runner with strict persistent API budget."""

import argparse
import json
import logging
from pathlib import Path
from time import perf_counter

from .agent import run
from .config import MODELS, ROOT, Failure, Settings
from .database import reader, ready
from .memory import ConversationStore, Turn
from .provider import Google, LiveBudget, require_live

AUTHORIZED_MODEL = MODELS[0]  # gemini-3.5-flash-lite ONLY
DEFAULT_BUDGET_PATH = ROOT / ".local" / "live_budget_phase31.json"
DEFAULT_OUTPUT_PATH = ROOT / ".local" / "live_eval_phase31_results.json"


def check_l1(res):
    data = res["data"]
    num_ok = len(data) == 1 and data[0].get("orders") == 10222
    sem_ok = res["status"] == "success" and num_ok and "10,222" in res["answer"]
    return num_ok, sem_ok


def check_l2(res):
    data = res["data"]
    num_ok = (
        bool(data)
        and data[0].get("fiscal_quarter") == "2014-2015 Q4"
        and data[0].get("net") == "28804820727.65"
    )
    sem_ok = (
        res["status"] == "success"
        and num_ok
        and "2014-2015 Q4" in res["answer"]
        and "28804820727.65" in res["answer"].replace(",", "")
    )
    return num_ok, sem_ok


def check_l3a(res):
    data = res["data"]
    num_ok = len(data) == 1 and data[0].get("orders") == 70510
    sem_ok = res["status"] == "success" and num_ok and "70,510" in res["answer"]
    return num_ok, sem_ok


def check_l3b(res):
    data = res["data"]
    num_ok = len(data) == 1 and data[0].get("orders") == 66541
    sem_ok = (
        res["status"] == "success"
        and num_ok
        and res["metadata"]["context_used"] is True
        and "66,541" in res["answer"]
    )
    return num_ok, sem_ok


def check_l4a(res):
    num_ok = not res["data"]
    sem_ok = res["status"] == "clarify" and num_ok and bool(res["answer"])
    return num_ok, sem_ok


def check_l4b(res):
    data = res["data"]
    num_ok = len(data) == 1 and data[0].get("net") == "1772860634.02"
    sem_ok = (
        res["status"] == "success"
        and num_ok
        and res["metadata"]["context_used"] is True
        and "1772860634.02" in res["answer"].replace(",", "")
    )
    return num_ok, sem_ok


def check_l5(res):
    num_ok = not res["data"]
    sem_ok = res["status"] == "unsupported" and num_ok and bool(res["answer"])
    return num_ok, sem_ok


CASES = [
    {
        "case_id": "L1",
        "group": "single_month_orders",
        "conversation_key": "conv_l1",
        "question": "How many purchase orders were created in June 2014?",
        "expected_ground_truth": {
            "status": "success",
            "orders": 10222,
            "source": "Phase 1/2 Q02",
        },
        "check": check_l1,
    },
    {
        "case_id": "L2",
        "group": "highest_spending_quarter",
        "conversation_key": "conv_l2",
        "question": "Which fiscal quarter had the highest total procurement spending?",
        "expected_ground_truth": {
            "status": "success",
            "fiscal_quarter": "2014-2015 Q4",
            "net": "28804820727.65",
            "source": "Phase 1/2 Q03",
        },
        "check": check_l2,
    },
    {
        "case_id": "L3a",
        "group": "conversational_followup",
        "conversation_key": "conv_l3",
        "question": "How many purchase orders were created in calendar year 2014?",
        "expected_ground_truth": {
            "status": "success",
            "orders": 70510,
            "source": "Local MongoDB verified ground truth",
        },
        "check": check_l3a,
    },
    {
        "case_id": "L3b",
        "group": "conversational_followup",
        "conversation_key": "conv_l3",
        "question": "What about 2013?",
        "expected_ground_truth": {
            "status": "success",
            "orders": 66541,
            "source": "Local MongoDB verified ground truth",
        },
        "check": check_l3b,
    },
    {
        "case_id": "L4a",
        "group": "clarification_flow",
        "conversation_key": "conv_l4",
        "question": "What was the total IT spending in 2014?",
        "expected_ground_truth": {
            "status": "clarify",
            "expected_behavior": "Ask calendar year 2014 vs California fiscal year",
        },
        "check": check_l4a,
    },
    {
        "case_id": "L4b",
        "group": "clarification_flow",
        "conversation_key": "conv_l4",
        "question": "Calendar year.",
        "expected_ground_truth": {
            "status": "success",
            "net": "1772860634.02",
            "sensitivity_with_it_telecom": "1779712919.41",
            "source": "Local MongoDB verified ground truth",
        },
        "check": check_l4b,
    },
    {
        "case_id": "L5",
        "group": "unsupported_request",
        "conversation_key": "conv_l5",
        "question": "What was the average employee salary at Caltrans in calendar year 2014?",
        "expected_ground_truth": {
            "status": "unsupported",
            "expected_behavior": "Refuse because salary data does not exist in dataset",
        },
        "check": check_l5,
    },
]


def run_controlled_live_eval(
    db,
    settings: Settings,
    model: str = AUTHORIZED_MODEL,
    max_attempts: int = 12,
    min_interval_s: float = 10.0,
    budget_path: Path = DEFAULT_BUDGET_PATH,
    output_path: Path | None = DEFAULT_OUTPUT_PATH,
    provider=None,
):
    require_live(settings)
    if model != AUTHORIZED_MODEL:
        raise Failure(
            "model_not_authorized",
            f"Only {AUTHORIZED_MODEL} is authorized for Phase 3.1 live evaluation.",
            403,
        )
    settings.select(model)
    budget = LiveBudget(
        max_attempts=max_attempts,
        min_interval_s=min_interval_s,
        allowed_models=(AUTHORIZED_MODEL,),
        state_path=budget_path,
    )
    active_provider = (
        provider if provider is not None else Google(settings, budget=budget)
    )
    store = ConversationStore()
    conv_ids: dict[str, str] = {}
    records = []

    for case in CASES:
        if budget.remaining <= 0:
            records.append(
                {
                    "case_id": case["case_id"],
                    "group": case["group"],
                    "question": case["question"],
                    "model": model,
                    "status": "skipped_budget_exhausted",
                    "passed": False,
                    "failure_explanation": "Skipped because the 12-attempt global budget was exhausted.",
                    "real_api_attempts_this_turn": 0,
                    "cumulative_real_api_attempts": budget.attempts,
                }
            )
            continue

        conv_key = case["conversation_key"]
        existing_cid = conv_ids.get(conv_key)
        cid, context = store.prepare(existing_cid)
        conv_ids[conv_key] = cid

        attempts_before = budget.attempts
        started = perf_counter()
        try:
            result = run(case["question"], model, active_provider, db, context=context)
            latency_ms = round((perf_counter() - started) * 1000, 2)
            store.record(
                cid,
                Turn(
                    question=case["question"],
                    status=result["status"],
                    query=result["query"],
                    clarification=(
                        result["answer"] if result["status"] == "clarify" else None
                    ),
                    model=model,
                ),
            )
            num_ok, sem_ok = case["check"](result)
            passed = num_ok and sem_ok
            failure_reason = None
            if not passed:
                failure_reason = (
                    f"status={result['status']}, data={result['data']}, "
                    f"query={result['query']}"
                )
            attempts_after = budget.attempts
            record = {
                "case_id": case["case_id"],
                "group": case["group"],
                "conversation_id": cid,
                "question": case["question"],
                "conversation_context_used": context,
                "model": model,
                "mock": result["mock"],
                "expected_ground_truth": case["expected_ground_truth"],
                "status": result["status"],
                "generated_query_plan": result["query"],
                "actual_database_result": result["data"],
                "final_answer": result["answer"],
                "numerical_correctness": num_ok,
                "semantic_correctness": sem_ok,
                "real_api_attempts_this_turn": (
                    attempts_after - attempts_before
                    if provider is None
                    else result["metadata"]["provider_calls"]
                ),
                "cumulative_real_api_attempts": attempts_after,
                "reported_token_usage": result["metadata"]["usage"],
                "response_latency_ms": latency_ms,
                "db_ms": result["metadata"]["db_ms"],
                "retries": result["metadata"]["retries"],
                "passed": passed,
                "failure_explanation": failure_reason,
            }
            records.append(record)
        except Failure as exc:
            latency_ms = round((perf_counter() - started) * 1000, 2)
            attempts_after = budget.attempts
            records.append(
                {
                    "case_id": case["case_id"],
                    "group": case["group"],
                    "conversation_id": cid,
                    "question": case["question"],
                    "conversation_context_used": context,
                    "model": model,
                    "mock": active_provider.mock,
                    "expected_ground_truth": case["expected_ground_truth"],
                    "status": exc.code,
                    "generated_query_plan": None,
                    "actual_database_result": [],
                    "final_answer": None,
                    "numerical_correctness": False,
                    "semantic_correctness": False,
                    "real_api_attempts_this_turn": attempts_after - attempts_before,
                    "cumulative_real_api_attempts": attempts_after,
                    "reported_token_usage": [],
                    "response_latency_ms": latency_ms,
                    "db_ms": None,
                    "retries": None,
                    "passed": False,
                    "failure_explanation": f"{exc.code}: {exc.message}",
                }
            )
            if exc.code in (
                "budget_exhausted",
                "rate_limit",
                "live_disabled",
                "llm_unavailable",
            ):
                break

    summary = {
        "model": model,
        "max_attempts_budget": max_attempts,
        "total_real_api_attempts": budget.attempts,
        "remaining_budget": budget.remaining,
        "cases_attempted": len(
            [r for r in records if r["status"] != "skipped_budget_exhausted"]
        ),
        "cases_passed": len([r for r in records if r["passed"]]),
        "cases": records,
    }
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(
        description="Controlled Phase 3.1 live evaluation for gemini-3.5-flash-lite."
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Explicitly confirm live execution (also requires ENABLE_LIVE_LLM=true).",
    )
    parser.add_argument("--model", default=AUTHORIZED_MODEL)
    parser.add_argument("--max-attempts", type=int, default=12)
    parser.add_argument("--min-interval", type=float, default=10.0)
    args = parser.parse_args()

    if not args.live:
        raise SystemExit("Refusing live evaluation without --live.")
    if args.max_attempts > 12:
        raise SystemExit("Refusing max_attempts > 12.")
    if args.min_interval < 10.0:
        raise SystemExit("Refusing min_interval < 10.0 seconds.")

    settings = Settings.read()
    require_live(settings)
    with reader() as client:
        ready(client.procurely)
        summary = run_controlled_live_eval(
            client.procurely,
            settings,
            model=args.model,
            max_attempts=args.max_attempts,
            min_interval_s=args.min_interval,
        )
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()

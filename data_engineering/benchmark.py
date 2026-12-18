"""Run read-only database benchmarks with independent reference answers."""

import json
from time import perf_counter

from bson.codec_options import CodecOptions, TypeRegistry
from bson.decimal128 import DecimalDecoder

from .db import LINES, NAME, ROOT, connect
from .queries import QUERIES, answer
from .reference import expected_results

TIMEOUT = 10000
LIMIT = 100
REPORT = ROOT / "docs/data-engineering/benchmarks.json"


def plan(lines, pipeline, natural=False):
    cmd = {
        "aggregate": lines.name,
        "pipeline": pipeline,
        "cursor": {},
        "allowDiskUse": True,
        "maxTimeMS": TIMEOUT,
    }
    if natural:
        cmd["hint"] = {"$natural": 1}
    doc = lines.database.command("explain", cmd, verbosity="executionStats")
    cursor = doc.get("stages", [{}])[0].get("$cursor", doc)
    stats = cursor["executionStats"]
    winning = cursor["queryPlanner"]["winningPlan"]
    node = winning.get("queryPlan", winning)
    while "inputStage" in node:
        node = node["inputStage"]
    return {
        "scan": node["stage"],
        "index": node.get("indexName"),
        "documents": stats["totalDocsExamined"],
        "keys": stats["totalKeysExamined"],
        "cursor_ms": stats["executionTimeMillis"],
    }


def run(lines, report=None):
    oracle = expected_results()
    lines = lines.with_options(
        codec_options=CodecOptions(type_registry=TypeRegistry([DecimalDecoder()]))
    )
    results = {}
    for i, query in QUERIES.items():
        pipeline = [*query, {"$limit": LIMIT}]
        # These two filters fetch most of the collection via the default index.
        natural = i in (9, 15)
        options = {"hint": {"$natural": 1}} if natural else {}
        start = perf_counter()
        rows = list(
            lines.aggregate(pipeline, maxTimeMS=TIMEOUT, allowDiskUse=True, **options)
        )
        actual = answer(i, rows)
        elapsed = round((perf_counter() - start) * 1000, 2)
        details = plan(lines, pipeline, natural)
        entry = {
            "expected": oracle[i],
            "actual": actual,
            "pass": actual == oracle[i],
            "ms": elapsed,
            "plan": details,
        }
        if natural:
            entry["unhinted"] = plan(lines, pipeline)
        elif details["index"]:
            entry["natural"] = plan(lines, pipeline, True)
        results[f"Q{i:02}"] = entry
        print(i, entry["pass"], elapsed, details, flush=True)
    if report:
        report.write_text(
            json.dumps(results, default=str, indent=2) + "\n", encoding="utf8"
        )
    if not all(row["pass"] for row in results.values()):
        raise RuntimeError("Benchmark mismatch")
    return results


if __name__ == "__main__":
    with connect() as client:
        run(client[NAME][LINES], REPORT)

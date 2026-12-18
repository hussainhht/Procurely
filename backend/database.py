import json
import os
from decimal import Decimal
from statistics import median

from bson import Decimal128
from dotenv import dotenv_values
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from .config import ROOT, Failure
from .query import Query, compile_query

COLLECTION = "purchase_order_lines"
SHA = "ca4f5b726b4871fcba6f595d4829933ee11533d41e1e588202c56e71fa76bc7e"


def reader():
    values = dotenv_values(ROOT / ".env.reader", interpolate=False)
    password = os.getenv("PROCURELY_READER_PASSWORD") or values.get(
        "PROCURELY_READER_PASSWORD"
    )
    if not password:
        raise Failure("db_unavailable", "Reader configuration missing.", 503)
    return MongoClient(
        "127.0.0.1",
        int(os.getenv("PROCURELY_PORT") or values.get("PROCURELY_PORT", 27028)),
        username="reader",
        password=password,
        authSource="procurely",
        serverSelectionTimeoutMS=3000,
        socketTimeoutMS=11000,
        retryReads=False,
    )


def ready(db):
    roles = db.command("connectionStatus")["authInfo"]["authenticatedUserRoles"]
    if roles != [{"role": "read", "db": "procurely"}]:
        raise Failure("db_unavailable", "Expected the read-only identity.", 503)
    if not db.imports.find_one(
        {
            "_id": COLLECTION,
            "state": "verified",
            "records": 346018,
            "source.sha256": SHA,
            "source.schema_version": 1,
        },
        {"_id": 1},
        max_time_ms=3000,
    ):
        raise Failure("release_unverified", "Procurement release is not verified.", 503)


def database_error(exc: PyMongoError):
    if exc.timeout:
        return Failure(
            "db_timeout", "Database deadline exceeded. Narrow the question.", 504
        )
    return Failure("db_unavailable", "Database read failed.", 503)


def decimal_value(value):
    if isinstance(value, Decimal128):
        return value.to_decimal()
    if isinstance(value, dict):
        return {k: decimal_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [decimal_value(v) for v in value]
    return value


def calculate(q, rows):
    if not rows:
        return []
    if q.metric == "adjustments":
        r = rows[0]
        return (
            [{"net": r["total"][0]["net"], "departments": r["departments"]}]
            if r["total"]
            else []
        )
    if q.metric == "multiline":
        r = rows[0]
        n = r["orders"]
        if n > 10000:
            raise Failure("result_limit", "Narrow the department or period.")
        return [
            {
                "orders": n,
                "mean_lines": round(Decimal(r["lines"]) / n, 2),
                "average": round(sum(r["values"]) / n, 2),
                "median": median(r["values"]),
            }
        ]
    prior = None
    prior_year = None
    for r in rows:
        key = r.pop("_id")
        if key is not None:
            r[q.by] = key
        if r.pop("priced", 1) == 0:
            r["net"] = None
        if q.metric == "growth":
            r["growth_pct"] = (
                round((r["net"] - prior) * 100 / prior, 2)
                if prior and r["net"] is not None and int(key[:4]) == prior_year + 1
                else None
            )
            prior = r["net"]
            prior_year = int(key[:4])
        if q.metric == "contract_share":
            contracts, priced = r.pop("contracts"), r.pop("contract_priced")
            if contracts and not priced:
                r["contract"] = None
            elif not contracts:
                r["contract"] = Decimal("0.00")
            r["contract_pct"] = (
                round(Decimal(r["contract"]) * 100 / r["net"], 3)
                if r["net"] and r["contract"] is not None
                else None
            )
    return rows


def execute(db, spec: Query):
    pipeline = compile_query(spec)
    ready(db)
    with db[COLLECTION].aggregate(
        pipeline, maxTimeMS=10000, allowDiskUse=False, batchSize=100
    ) as cursor:
        rows = calculate(spec, [decimal_value(r) for r in cursor])
    encoded = json.dumps(rows, default=str)
    if len(encoded) > 24000:
        raise Failure("result_limit", "Result too large. Narrow the question.")
    return json.loads(encoded)

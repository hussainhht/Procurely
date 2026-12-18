"""The model can describe analytics, never a MongoDB expression tree."""

import json
import re
from datetime import datetime
from typing import Literal

from bson import Decimal128
from pydantic import BaseModel, ConfigDict, Field, model_validator

from data_engineering.queries import NET, ROWS, group, match, rank, summary


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


TEXT = [
    "po_key",
    "purchase_order_number",
    "department_name",
    "acquisition_type",
    "acquisition_method",
    "fiscal_year",
    "fiscal_quarter",
    "calendar_quarter",
    "creation_year_month",
    "supplier.code",
    "supplier.name_normalized",
    "supplier.qualifications",
    "item.name_normalized",
    "unspsc.segment_code",
    "unspsc.normalized_code",
]
BOOL = [
    "calcard",
    "is_contract_spend",
    "is_negative_adjustment",
    "is_zero_dollar",
    "supplier.is_placeholder",
]
NUM = ["creation_year", "creation_month", "fiscal_quarter_num"]
FIELDS = TEXT + BOOL + NUM + ["creation_date", "total_price"]
GROUPS = {k: "$" + k for k in TEXT + NUM + BOOL if k != "supplier.qualifications"}
GROUPS.update(
    supplier=["$supplier.code", "$supplier.name"],
    segment=["$unspsc.segment_code", "$unspsc.segment_title"],
)
FIELD_LITERAL = Literal[
    "po_key",
    "purchase_order_number",
    "department_name",
    "acquisition_type",
    "acquisition_method",
    "fiscal_year",
    "fiscal_quarter",
    "calendar_quarter",
    "creation_year_month",
    "supplier.code",
    "supplier.name_normalized",
    "supplier.qualifications",
    "item.name_normalized",
    "unspsc.segment_code",
    "unspsc.normalized_code",
    "calcard",
    "is_contract_spend",
    "is_negative_adjustment",
    "is_zero_dollar",
    "supplier.is_placeholder",
    "creation_year",
    "creation_month",
    "fiscal_quarter_num",
    "creation_date",
    "total_price",
]
GROUP_LITERAL = Literal[
    "all",
    "po_key",
    "purchase_order_number",
    "department_name",
    "acquisition_type",
    "acquisition_method",
    "fiscal_year",
    "fiscal_quarter",
    "calendar_quarter",
    "creation_year_month",
    "supplier.code",
    "supplier.name_normalized",
    "item.name_normalized",
    "unspsc.segment_code",
    "unspsc.normalized_code",
    "creation_year",
    "creation_month",
    "fiscal_quarter_num",
    "calcard",
    "is_contract_spend",
    "is_negative_adjustment",
    "is_zero_dollar",
    "supplier.is_placeholder",
    "supplier",
    "segment",
]


def convert(field, v):
    if not v.strip() or len(v) > 160 or "$" in v or "\0" in v:
        raise ValueError("literal")
    if field == "creation_year_month" and not re.fullmatch(
        r"[0-9]{4}-(?:0[1-9]|1[0-2])", v
    ):
        raise ValueError("month")
    if field in ("fiscal_year", "fiscal_quarter"):
        suffix = r" Q[1-4]" if field == "fiscal_quarter" else ""
        if (
            not re.fullmatch(r"[0-9]{4}-[0-9]{4}" + suffix, v)
            or int(v[5:9]) != int(v[:4]) + 1
        ):
            raise ValueError("fiscal period")
    if field == "calendar_quarter" and not re.fullmatch(r"[0-9]{4}-Q[1-4]", v):
        raise ValueError("calendar period")
    if field in BOOL:
        if v not in ("true", "false"):
            raise ValueError("boolean")
        return v == "true"
    if field in NUM:
        if not re.fullmatch("[0-9]{1,4}", v):
            raise ValueError("integer")
        if (
            field == "creation_month"
            and not 1 <= int(v) <= 12
            or field == "fiscal_quarter_num"
            and not 1 <= int(v) <= 4
        ):
            raise ValueError("period number")
        return int(v)
    if field == "creation_date":
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", v):
            raise ValueError("date")
        return datetime.strptime(v, "%Y-%m-%d")
    if field == "total_price":
        if not re.fullmatch(r"-?[0-9]{1,16}(\.[0-9]{1,2})?", v):
            raise ValueError("money")
        return Decimal128(v)
    return v


class Filter(Strict):
    field: FIELD_LITERAL
    op: Literal["eq", "ne", "gt", "gte", "lt", "lte", "in"]
    values: list[str] = Field(min_length=1, max_length=10)

    def clause(self):
        if self.field not in FIELDS or (self.op != "in" and len(self.values) != 1):
            raise ValueError("field or arity")
        if self.field in TEXT + BOOL and self.op not in ("eq", "ne", "in"):
            raise ValueError("type")
        values = [convert(self.field, v) for v in self.values]
        # The verified release derives creation_year_month from UTC creation_date.
        # Bound the indexed date field instead of scanning for a month string.
        if (
            self.field == "creation_year_month"
            and self.op == "eq"
            and re.fullmatch(r"\d{4}-\d{2}", values[0])
        ):
            start = datetime.strptime(values[0], "%Y-%m")
            end = datetime(start.year + int(start.month == 12), start.month % 12 + 1, 1)
            return {"creation_date": {"$gte": start, "$lt": end}}
        return {self.field: {"$" + self.op: values if self.op == "in" else values[0]}}


class Query(Strict):
    metric: Literal[
        "orders",
        "lines",
        "net",
        "summary",
        "contract_share",
        "growth",
        "multiline",
        "adjustments",
    ]
    by: GROUP_LITERAL = "all"
    filters: list[Filter] = Field(default_factory=list, max_length=8)
    limit: int = Field(default=10, ge=1, le=100)
    sort: Literal["highest", "lowest", "key"] = "highest"

    @model_validator(mode="after")
    def check(self):
        if self.by != "all" and self.by not in GROUPS:
            raise ValueError("group")
        if self.metric in ("growth", "contract_share") and self.by != "fiscal_year":
            raise ValueError("year")
        if self.metric in ("multiline", "adjustments") and self.by != "all":
            raise ValueError("scope")
        if self.metric == "multiline" and not any(
            f.field == "department_name" and f.op == "eq" for f in self.filters
        ):
            raise ValueError("department required")
        for f in self.filters:
            f.clause()
        return self


class Plan(Strict):
    outcome: Literal["query", "clarify", "unsupported"]
    query: Query | None = None
    clarification: str | None = Field(default=None, max_length=240)

    @model_validator(mode="after")
    def check(self):
        if (self.outcome == "query") != (self.query is not None):
            raise ValueError("missing or extraneous query")
        if self.clarification is not None:
            if self.outcome != "clarify":
                raise ValueError("extraneous clarification")
            if (
                not self.clarification.strip()
                or "$" in self.clarification
                or "\0" in self.clarification
            ):
                raise ValueError("invalid clarification")
        return self


def parse_plan(raw):
    """Reject expression keys at every depth, even inside unknown containers."""

    def inspect(value, depth=0):
        if depth > 5:
            raise ValueError("excessive nesting")
        if isinstance(value, dict):
            for key, child in value.items():
                if key.startswith("$") or "." in key:
                    raise ValueError("expression key")
                inspect(child, depth + 1)
        elif isinstance(value, list):
            if len(value) > 10:
                raise ValueError("array length")
            for item in value:
                inspect(item, depth + 1)

    tree = json.loads(raw)
    inspect(tree)
    # Only normalize integer literals on integer fields, never booleans or expressions.
    query = tree.get("query") if isinstance(tree, dict) else None
    filters = query.get("filters") if isinstance(query, dict) else None
    if isinstance(filters, list):
        for item in filters:
            if (
                isinstance(item, dict)
                and item.get("field") in NUM
                and isinstance(item.get("values"), list)
            ):
                item["values"] = [
                    str(v) if type(v) is int else v for v in item["values"]
                ]
    return Plan.model_validate(tree)


class Presentation(Strict):
    style: Literal["statement", "list", "comparison"]
    focus: (
        Literal[
            "orders",
            "lines",
            "rows",
            "net",
            "contract_pct",
            "growth_pct",
            "median",
            "average",
        ]
        | None
    ) = None
    caveat: Literal["identity", "spending", "coverage", "frequency"] | None = None


def compile_query(spec):
    # Revalidate at the database boundary even for callers passing mutated models.
    q = Query.model_validate(spec.model_dump())
    key = GROUPS.get(q.by)
    clauses = [f.clause() for f in q.filters]
    if q.by in ("supplier", "supplier.code", "supplier.name_normalized"):
        clauses.append({"supplier.is_placeholder": False})
    if q.by == "segment":
        clauses.append({"unspsc.segment_code": {"$ne": None}})
    if isinstance(key, str):
        clauses.append({q.by: {"$ne": None}})
    if q.metric == "adjustments":
        clauses.append({"is_negative_adjustment": True})
    pipeline = [{"$match": {"$and": clauses}}] if clauses else []
    metric = q.metric
    priced = {"$sum": {"$cond": [{"$ne": ["$total_price", None]}, 1, 0]}}
    if metric == "orders":
        pipeline.extend(
            [group({"key": key, "po": "$po_key"}), group("$_id.key", orders=ROWS)]
        )
    elif metric == "lines":
        pipeline.append(group(key, lines=ROWS))
    elif metric == "summary":
        stages = summary(key)
        stages[0]["$group"]["priced"] = priced
        stages[1]["$group"]["priced"] = {"$sum": "$priced"}
        pipeline.extend(stages[:-1])
    elif metric == "multiline":
        pipeline.extend(
            [
                group("$po_key", lines=ROWS, net=NET, priced=priced),
                match(lines={"$gt": 1}, priced={"$gt": 0}),
                {"$limit": 10001},
                group(
                    None,
                    orders=ROWS,
                    lines={"$sum": "$lines"},
                    values={"$push": "$net"},
                ),
            ]
        )
    elif metric == "adjustments":
        pipeline.append(
            {
                "$facet": {
                    "total": [group(None, net=NET)],
                    "departments": rank("$department_name", q.limit, direction=1),
                }
            }
        )
    else:
        extra = {}
        if metric == "contract_share":
            extra["contract_priced"] = {
                "$sum": {
                    "$cond": [
                        {
                            "$and": [
                                "$is_contract_spend",
                                {"$ne": ["$total_price", None]},
                            ]
                        },
                        1,
                        0,
                    ]
                }
            }
            extra["contracts"] = {"$sum": {"$cond": ["$is_contract_spend", 1, 0]}}
            extra["contract"] = {
                "$sum": {"$cond": ["$is_contract_spend", "$total_price", 0]}
            }
        pipeline.append(group(key, net=NET, priced=priced, **extra))
    if metric not in ("multiline", "adjustments"):
        field = metric if metric in ("orders", "lines") else "net"
        order = (
            {"_id": 1}
            if q.sort == "key" or metric in ("growth", "contract_share")
            else {field: 1 if q.sort == "lowest" else -1, "_id": 1}
        )
        pipeline.append({"$sort": order})
    return [*pipeline, {"$limit": q.limit}]

"""Describe verified rows without sending database values to a model."""

from calendar import month_name
from datetime import datetime
from decimal import Decimal

from .config import Failure


def money(value):
    if value is None:
        return "unavailable"
    n = Decimal(value)
    return ("-" if n < 0 else "") + f"${abs(n):,.{max(2, -n.as_tuple().exponent)}f}"


def label(field, value):
    if isinstance(value, list):
        return " / ".join(str(x) for x in value if x is not None)
    if field == "creation_year_month":
        return datetime.strptime(value, "%Y-%m").strftime("%B %Y")
    if field == "creation_month" and 1 <= int(value) <= 12:
        return month_name[int(value)]
    if field == "creation_year":
        return f"calendar year {value}"
    if field.startswith("fiscal_"):
        return ("Fiscal Q" if field.endswith("_num") else "FY ") + str(value)
    if field == "department_name" and value.endswith(", Department of"):
        return "The Department of " + value.removesuffix(", Department of")
    return str(value)


def scope(q):
    parts = []
    ops = {
        "eq": "is",
        "ne": "is not",
        "gt": "above",
        "gte": "at least",
        "lt": "below",
        "lte": "at most",
        "in": "in",
    }
    exact = {f.field: f.values[0] for f in q.filters if f.op == "eq"}
    combined = "creation_month" in exact and "creation_year" in exact
    if combined:
        parts.append(
            f"in {month_name[int(exact['creation_month'])]} {exact['creation_year']}"
        )
    bounds = {f.op: f.values[0] for f in q.filters if f.field == "creation_date"}
    start, end = bounds.get("gte", ""), bounds.get("lt", "")
    month_range = (
        start.endswith("-01")
        and end.endswith("-01")
        and (int(end[:4]) - int(start[:4])) * 12 + int(end[5:7]) - int(start[5:7]) == 1
    )
    if month_range:
        parts.append("in " + label("creation_year_month", start[:7]))
    for f in q.filters:
        if combined and f.field in ("creation_month", "creation_year") and f.op == "eq":
            continue
        if month_range and f.field == "creation_date" and f.op in ("gte", "lt"):
            continue
        field = f.field
        values = " or ".join(label(field, x) for x in f.values)
        if field == "creation_date":
            op = {
                "gte": "on or after",
                "lt": "before",
                "lte": "on or before",
                "gt": "after",
                "eq": "on",
            }.get(f.op, ops[f.op])
            parts.append(f"{op} {values}")
        elif f.op == "eq" and field.startswith(("creation_", "fiscal_", "calendar_")):
            parts.append("in " + values)
        elif field in (
            "department_name",
            "acquisition_type",
            "acquisition_method",
        ) and f.op in ("eq", "in"):
            parts.append("for " + values.removeprefix("The "))
        else:
            parts.append(
                f"where {field.replace('_', ' ').replace('.', ' ')} {ops[f.op]} {values}"
            )
    return "".join(" " + p for p in parts)


def notes(q):
    result = []
    if q.metric in ("orders", "summary", "multiline"):
        result.append(
            "Orders are counted by department and order number. Damaged numbers can merge separate orders."
        )
    if q.metric not in ("orders", "lines"):
        result.append(
            "Recorded amounts can include credits and restated contract ceilings. They do not confirm payments."
        )
    if q.metric == "lines":
        result.append("Frequency counts line items, regardless of quantity.")
    if q.by.startswith("supplier"):
        result.append("Missing and placeholder suppliers are excluded.")
    if (
        any(
            f.field == "creation_year" and set(f.values) & {"2012", "2015"}
            for f in q.filters
        )
        or q.by == "creation_year"
    ):
        result.append(
            "Only July-December 2012 and January-June 2015 are covered in those years."
        )
    return result


def count(n, noun):
    return f"{n:,} {noun}" + ("" if n == 1 else "s")


def measures(row):
    parts = []
    if "orders" in row:
        parts.append(count(row["orders"], "distinct purchase order"))
    for k in ("rows", "lines"):
        if k in row:
            parts.append(count(row[k], "line item"))
    if "net" in row:
        parts.append(
            money(row["net"]) + " in net procurement"
            if row["net"] is not None
            else "an unavailable amount"
        )
    for k, name in [
        ("growth_pct", "year-over-year change"),
        ("contract_pct", "contract share"),
    ]:
        if k in row:
            parts.append(
                name + " of " + str(row[k]) + "%"
                if row[k] is not None
                else name + " unavailable"
            )
    return ", ".join(parts)


def render(q, rows, presentation):
    row = rows[0]
    if presentation.focus and presentation.focus not in row:
        raise Failure(
            "invalid_answer", "Answer references an unavailable measure.", 502
        )
    period = scope(q)
    if q.metric == "adjustments":
        return f"Negative adjustments totaled {money(row['net'])}{period}."
    if q.metric == "multiline":
        return f"California recorded {count(row['orders'], 'multi-line order')}{period}, averaging {row['mean_lines']} lines per order. The mean recorded amount was {money(row['average'])} and the median was {money(row['median'])}."
    if q.by == "all":
        if q.metric == "net" and row["net"] is None:
            return f"The recorded amount is unavailable{period}."
        return f"California recorded {measures(row)}{period}."
    if (
        q.metric == "summary"
        and len(rows) == 2
        and q.by
        in (
            "acquisition_type",
            "acquisition_method",
            "department_name",
            "supplier",
            "supplier.name_normalized",
        )
    ):

        def comparison(r):
            amount = money(r["net"])
            orders = count(r["orders"], "distinct order")
            return (
                f"{label(q.by, r[q.by])} recorded {amount} across {orders}"
                if r["net"] is not None
                else f"{label(q.by, r[q.by])} had {orders} with no recorded amount"
            )

        shared = scope(
            q.model_copy(update={"filters": [f for f in q.filters if f.field != q.by]})
        )
        return f"{comparison(row)}{shared}. {comparison(rows[1])}."
    name = label(q.by, row[q.by])
    if q.sort == "key" or q.metric in ("growth", "contract_share"):
        if len(rows) > 1 and q.by in (
            "creation_year",
            "creation_year_month",
            "calendar_quarter",
            "fiscal_year",
            "fiscal_quarter",
        ):
            last = rows[-1]
            return f"{name} recorded {measures(row)}{period}. In {label(q.by, last[q.by])}, the corresponding figures were {measures(last)}."
        return f"{name} recorded {measures(row)}{period}."
    direction = "highest" if q.sort == "highest" else "lowest"
    if q.metric == "lines" and q.by == "item.name_normalized":
        return (
            f"{name} appeared most often{period}, on {count(row['lines'], 'line item')}."
            if q.sort == "highest"
            else f"{name} appeared least often{period}, on {count(row['lines'], 'line item')}."
        )
    if q.metric == "net" and row["net"] is None:
        return f"The recorded amount for {name} is unavailable{period}."
    measure = {"orders": "distinct order count", "lines": "line count"}.get(
        q.metric, "net procurement amount"
    )
    value = money(row["net"]) if q.metric == "net" else measures(row)
    return f"{name} had the {direction} recorded {measure}{period}, at {value}."

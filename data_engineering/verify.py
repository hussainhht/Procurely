"""Compare independent source calculations and fixed release controls to MongoDB."""

from collections import Counter
from decimal import Decimal

from bson import Decimal128

from .db import LINES, NAME, connect
from .extract import metadata, records

BASELINE = {
    "rows": 346018,
    "orders": 204002,
    "departments": 111,
    "net": Decimal("151243580498.20"),
    "gross": Decimal("151415356529.76"),
    "negative": Decimal("-171776031.56"),
    "negative_rows": 1438,
    "missing": 30,
    "missing_creation": 0,
    "contracts": 92345,
    "contract_value": Decimal("4002886364.26"),
    "cards": 5372,
    "card_value": Decimal("28587463.63"),
    "zero": 7519,
    "duplicates": 2084,
    "blank": 30,
    "years": {"2012-2013": 108845, "2013-2014": 120636, "2014-2015": 116537},
}


def source_totals():
    totals = Counter()
    years = Counter()
    orders = set()
    depts = set()
    for n, row in records():
        depts.add(row["Department Name"])
        orders.add((row["Department Name"], row["Purchase Order Number"]))
        years[row["Fiscal Year"]] += 1
        price = row["Total Price"]
        value = Decimal(price.removeprefix("$") or "0")
        totals["rows"] += 1
        totals["missing_creation"] += not row["Creation Date"]
        totals["missing"] += not price
        totals["blank"] += not row["Item Name"]
        totals["net"] += value
        totals["gross"] += max(value, 0)
        totals["negative"] += min(value, 0)
        totals["negative_rows"] += value < 0
        totals["zero"] += bool(price) and value == 0
        if row["LPA Number"]:
            totals["contracts"] += 1
            totals["contract_value"] += value
        if row["CalCard"] == "YES":
            totals["cards"] += 1
            totals["card_value"] += value
    return dict(totals, years=dict(years), orders=len(orders), departments=len(depts))


def condition(test, value=1):
    return {"$sum": {"$cond": [test, value, 0]}}


def database_totals(lines):
    t = "$total_price"
    counts = {
        "rows": {"$sum": 1},
        "net": {"$sum": t},
        "gross": condition({"$gt": [t, 0]}, t),
        "negative": condition({"$and": [{"$ne": [t, None]}, {"$lt": [t, 0]}]}, t),
        "negative_rows": condition("$is_negative_adjustment"),
        "missing": condition({"$eq": [t, None]}),
        "missing_creation": condition({"$eq": ["$creation_date", None]}),
        "contracts": condition("$is_contract_spend"),
        "contract_value": condition("$is_contract_spend", t),
        "cards": condition("$calcard"),
        "card_value": condition("$calcard", t),
        "zero": condition("$is_zero_dollar"),
        "duplicates": condition("$data_quality.is_exact_duplicate_occurrence"),
        "blank": condition("$data_quality.has_missing_item_price"),
    }
    result = next(
        lines.aggregate([{"$group": {"_id": None, **counts}}], maxTimeMS=60000)
    )
    result.pop("_id")
    result["years"] = {
        r["_id"]: r["count"]
        for r in lines.aggregate(
            [{"$group": {"_id": "$fiscal_year", "count": {"$sum": 1}}}]
        )
    }
    result["departments"] = len(lines.distinct("department_name"))
    result["orders"] = next(
        lines.aggregate(
            [{"$group": {"_id": "$po_key"}}, {"$count": "n"}], allowDiskUse=True
        )
    )["n"]
    return {
        k: v.to_decimal() if isinstance(v, Decimal128) else v for k, v in result.items()
    }


def compare(expected, actual):
    errors = {
        k: (expected.get(k), actual.get(k))
        for k in expected.keys() | actual.keys()
        if expected.get(k) != actual.get(k)
    }
    if errors:
        raise RuntimeError(f"Reconciliation failed (expected, actual): {errors}")


def verify(lines):
    manifest = lines.database.imports.find_one({"_id": LINES})
    if not manifest or manifest.get("source") != metadata():
        raise RuntimeError("Wrong release")
    expected = source_totals()
    compare({k: v for k, v in BASELINE.items() if k != "duplicates"}, expected)
    actual = database_totals(lines)
    compare(BASELINE, actual)
    print("Reconciled", actual)
    return actual


if __name__ == "__main__":
    with connect() as client:
        verify(client[NAME][LINES])

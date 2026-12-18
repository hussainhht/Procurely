"""Trusted, fixed benchmark pipelines. IDs refer to 08-benchmark-queries.md."""

from datetime import datetime
from decimal import Decimal
from statistics import median

NET = {"$sum": "$total_price"}
ROWS = {"$sum": 1}


def match(**filters):
    return {"$match": filters}


def group(key, **fields):
    return {"$group": {"_id": key, **fields}}


def orders():
    return [group("$po_key"), {"$count": "orders"}]


def rank(key, n=5, metric=NET, direction=-1):
    return [
        group(key, value=metric),
        {"$sort": {"value": direction, "_id": 1}},
        {"$limit": n},
    ]


def summary(key):
    return [
        group({"key": key, "po": "$po_key"}, net=NET, rows=ROWS),
        group("$_id.key", net={"$sum": "$net"}, orders=ROWS, rows={"$sum": "$rows"}),
        {"$sort": {"_id": 1}},
    ]


IT = {"$in": ["IT Goods", "IT Services"]}
CALTRANS = "Transportation, Department of"
FY = "2013-2014"
PERIODS = ["2013-2014 Q1", "2013-2014 Q3", "2014-2015 Q1"]
QUERIES = {
    1: [
        match(
            creation_date={"$gte": datetime(2013, 7, 1), "$lt": datetime(2013, 10, 1)}
        ),
        *orders(),
    ],
    2: [
        match(
            creation_date={"$gte": datetime(2014, 6, 1), "$lt": datetime(2014, 7, 1)}
        ),
        *orders(),
    ],
    3: rank("$fiscal_quarter", 3),
    4: [
        match(**{"item.name_normalized": {"$ne": None}}),
        *rank("$item.name_normalized", metric=ROWS),
    ],
    5: summary("$fiscal_year"),
    6: [match(calcard=True), *summary(None)],
    7: [match(fiscal_year="2014-2015"), *rank("$department_name")],
    8: [match(fiscal_year=FY, acquisition_type=IT), *summary("$acquisition_type")],
    9: [match(acquisition_type="NON-IT Goods"), *rank("$acquisition_method")],
    10: [
        group(
            "$fiscal_year",
            net=NET,
            contract={"$sum": {"$cond": ["$is_contract_spend", "$total_price", 0]}},
        ),
        {"$sort": {"_id": 1}},
    ],
    11: [
        match(
            department_name=CALTRANS,
            fiscal_year=FY,
            acquisition_method="SB/DVBE Option",
        ),
        *summary(None),
    ],
    12: [
        match(**{"supplier.qualifications": "CA-SB", "supplier.is_placeholder": False}),
        *rank(["$supplier.code", "$supplier.name"]),
    ],
    13: [
        match(acquisition_type=IT),
        group("$fiscal_year", net=NET),
        {"$sort": {"_id": 1}},
    ],
    14: [
        match(department_name="Corrections and Rehabilitation, Department of"),
        group("$po_key", lines=ROWS, net=NET),
        match(lines={"$gt": 1}),
        group(
            None,
            orders=ROWS,
            lines={"$sum": "$lines"},
            net={"$sum": "$net"},
            values={"$push": "$net"},
        ),
    ],
    15: [
        match(
            department_name={"$ne": "Health Care Services, Department of"},
            **{"unspsc.segment_code": {"$ne": None}},
        ),
        *rank(["$unspsc.segment_code", "$unspsc.segment_title"]),
    ],
    16: rank("$po_key"),
    17: [
        match(fiscal_quarter={"$in": PERIODS}),
        group("$fiscal_quarter", value=NET),
        {"$sort": {"_id": 1}},
    ],
    18: [
        match(department_name=CALTRANS),
        {
            "$facet": {
                k: [match(**f), *orders()]
                for k, f in [
                    ("2013", {"creation_year": 2013}),
                    ("2012-2013", {"fiscal_year": "2012-2013"}),
                    (FY, {"fiscal_year": FY}),
                ]
            }
        },
    ],
    19: [
        match(is_negative_adjustment=True),
        {
            "$facet": {
                "total": [group(None, net=NET)],
                "top": rank("$department_name", 3, direction=1),
            }
        },
    ],
    20: [
        {
            "$match": {
                "$or": [
                    {"fiscal_year": "2015-2016"},
                    {"creation_date": {"$gte": datetime(2015, 7, 1)}},
                ]
            }
        },
        {"$count": "outside"},
    ],
}


def answer(i, rows):
    if i == 20:
        return rows[0]["outside"] if rows else 0
    first = rows[0]
    if i in (1, 2):
        return first["orders"]
    if i in (5, 8):
        return [(r["_id"], r["net"], r["orders"]) for r in rows]
    if i in (6, 11):
        return {
            key: first[key]
            for key in (["orders", "net", "rows"] if i == 6 else ["orders", "net"])
        }
    if i == 10:
        return [
            (
                r["_id"],
                r["contract"],
                r["net"],
                round(r["contract"] * 100 / r["net"], 3),
            )
            for r in rows
        ]
    if i == 13:
        return [
            (
                r["_id"],
                r["net"],
                round(100 * (r["net"] - rows[j - 1]["net"]) / rows[j - 1]["net"], 2)
                if j
                else None,
            )
            for j, r in enumerate(rows)
        ]
    if i == 14:
        n = first["orders"]
        return {
            "orders": n,
            "lines": round(Decimal(first["lines"]) / n, 2),
            "average": round(first["net"] / n, 2),
            "median": median(first["values"]),
        }
    if i == 18:
        return {k: v[0]["orders"] for k, v in first.items()}
    if i == 19:
        return {
            "net": first["total"][0]["net"],
            "departments": [(r["_id"], r["value"]) for r in first["top"]],
        }
    return [
        (tuple(r["_id"]) if isinstance(r["_id"], list) else r["_id"], r["value"])
        for r in rows
    ]

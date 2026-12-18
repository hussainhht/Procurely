"""Cover date counts and selective predicates. Keep broad rollups as scans."""

from pymongo import IndexModel

INDEXES = [
    IndexModel([("creation_date", 1), ("po_key", 1)]),
    IndexModel([("department_name", 1), ("fiscal_year", 1), ("acquisition_method", 1)]),
    IndexModel(
        [("acquisition_type", 1), ("fiscal_year", 1), ("total_price", 1), ("po_key", 1)]
    ),
    IndexModel([("calcard", 1)], partialFilterExpression={"calcard": True}),
    IndexModel(
        [("is_negative_adjustment", 1)],
        partialFilterExpression={"is_negative_adjustment": True},
    ),
]


def create(lines):
    return lines.create_indexes(INDEXES)

"""Read the pinned DGS release without changing any input files."""

import csv
import hashlib
from collections import Counter

from .db import ROOT

SOURCE = ROOT / "archive" / "PURCHASE ORDER DATA EXTRACT 2012-2015_0.csv"
SHA = "ca4f5b726b4871fcba6f595d4829933ee11533d41e1e588202c56e71fa76bc7e"
COLUMNS = [
    "Creation Date",
    "Purchase Date",
    "Fiscal Year",
    "LPA Number",
    "Purchase Order Number",
    "Requisition Number",
    "Acquisition Type",
    "Sub-Acquisition Type",
    "Acquisition Method",
    "Sub-Acquisition Method",
    "Department Name",
    "Supplier Code",
    "Supplier Name",
    "Supplier Qualifications",
    "Supplier Zip Code",
    "CalCard",
    "Item Name",
    "Item Description",
    "Quantity",
    "Unit Price",
    "Total Price",
    "Classification Codes",
    "Normalized UNSPSC",
    "Commodity Title",
    "Class",
    "Class Title",
    "Family",
    "Family Title",
    "Segment",
    "Segment Title",
    "Location",
]


def metadata(path=SOURCE):
    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if digest != SHA:
        raise ValueError("Unrecognized dataset SHA-256: " + digest)
    return {
        "filename": path.name,
        "sha256": digest,
        "bytes": path.stat().st_size,
        "columns": COLUMNS,
        "encoding": "UTF-8",
        "schema_version": 1,
    }


def records(path=SOURCE):
    with path.open(encoding="utf8", newline="") as f:
        reader = csv.reader(f, strict=True)
        if next(reader, None) != COLUMNS:
            raise ValueError("Unexpected CSV header")
        for n, fields in enumerate(reader, 1):
            if len(fields) != len(COLUMNS):
                raise ValueError(f"Wrong column count at record {n}")
            yield n, dict(zip(COLUMNS, fields))


def signature(row):
    # Python string-list repr escapes embedded delimiters and newlines.
    return hashlib.sha256(repr(list(row.values())).encode()).digest()


def annotated(path=SOURCE):
    sizes = Counter(signature(row) for _, row in records(path))
    repeated = {key for key, size in sizes.items() if size > 1}
    for n, row in records(path):
        key = signature(row)
        size = sizes[key]
        yield n, row, size, size > 1 and key not in repeated
        repeated.discard(key)

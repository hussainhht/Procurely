"""Validation and BSON conversion for one logical source row."""

import re
from datetime import datetime
from decimal import Decimal
from functools import lru_cache

from bson import Decimal128


def money(value):
    if not value:
        return None
    if not re.fullmatch(r"\$-?[0-9]+\.[0-9]{2}", value):
        raise ValueError("Invalid currency")
    return Decimal(value[1:])


def quantity(value):
    if not value:
        return None
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value) or Decimal(value) <= 0:
        raise ValueError("Invalid quantity")
    return Decimal(value)


@lru_cache(4096)
def date(value):
    if not value or not re.fullmatch(r"\d\d/\d\d/\d{4}", value):
        return None
    try:
        return datetime.strptime(value, "%m/%d/%Y")
    except ValueError:
        return None


def periods(created):
    y, m = created.year, created.month
    start = y - int(m < 7)
    fy = f"{start}-{start + 1}"
    fq = (m - 7) % 12 // 3 + 1
    return {
        "creation_date": created,
        "creation_year": y,
        "creation_month": m,
        "creation_year_month": f"{y}-{m:02}",
        "fiscal_year": fy,
        "fiscal_quarter_num": fq,
        "fiscal_quarter": f"{fy} Q{fq}",
        "calendar_quarter": f"{y}-Q{(m - 1) // 3 + 1}",
    }


def normalize(value):
    return " ".join(value.split()).upper() if value else None


def point(value):
    match = re.search(r"\((-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)\)$", value or "")
    if match:
        lat, lon = map(float, match.groups())
        if abs(lat) <= 90 and abs(lon) <= 180 and (lat or lon):
            return {"type": "Point", "coordinates": [lon, lat]}
    return None


def supplier(r):
    code, name = r["Supplier Code"], r["Supplier Name"]
    if bool(code) != bool(name) or (code and not code.isdecimal()):
        raise ValueError("Invalid supplier identity")
    tokens = sorted(set((r["Supplier Qualifications"] or "").split()))
    raw = r["Supplier Zip Code"]
    zip5 = None
    if raw and re.match(r"^\d{5}", raw):
        zip5 = raw[:5]
    elif raw and re.fullmatch(r"\d{4}", raw):
        zip5 = "0" + raw
    return {
        "code": code,
        "name": name,
        "name_normalized": normalize(name),
        "qualifications": tokens,
        "is_certified": bool(tokens),
        "is_placeholder": code in (None, "0", "1018638"),
        "zip_code_raw": raw,
        "zip_code_5": zip5,
        "location": point(r["Location"]),
    }


def classification(r):
    codes = [
        s.strip() for s in (r["Classification Codes"] or "").splitlines() if s.strip()
    ]
    family = r["Family"]
    return {
        "classification_codes": codes,
        "normalized_code": r["Normalized UNSPSC"],
        "commodity_title": r["Commodity Title"],
        "class_code": r["Class"],
        "class_title": r["Class Title"],
        "family_code": "30180000" if family == "3018000" else family,
        "family_title": r["Family Title"],
        "segment_code": r["Segment"],
        "segment_title": r["Segment Title"],
    }


def bson_decimal(value):
    return Decimal128(value) if value is not None else None


def transform(n, raw, size=1, duplicate=False):
    r = {k: v.strip() or None for k, v in raw.items()}
    for field in (
        "Department Name",
        "Purchase Order Number",
        "Creation Date",
        "Fiscal Year",
        "Acquisition Type",
        "Acquisition Method",
        "CalCard",
    ):
        if not r[field]:
            raise ValueError("Missing " + field)
    dept, po = r["Department Name"], r["Purchase Order Number"]
    if "||" in dept or "||" in po:
        raise ValueError("Ambiguous PO separator")
    created = date(r["Creation Date"])
    if not created:
        raise ValueError("Invalid creation date")
    times = periods(created)
    if times["fiscal_year"] != r["Fiscal Year"]:
        raise ValueError("Fiscal mismatch")
    if r["CalCard"] not in ("YES", "NO"):
        raise ValueError("Invalid CalCard")
    purchase = r["Purchase Date"]
    pd = date(purchase)
    status = "valid"
    if not pd:
        status = "invalid_format" if purchase else "missing"
    elif not 1980 <= pd.year <= 2020:
        pd = None
        status = "out_of_range_typo"
    q, u, t = quantity(r["Quantity"]), money(r["Unit Price"]), money(r["Total Price"])
    item = r["Item Name"]
    missing = None in (q, u, t, item)
    diff = None if None in (q, u, t) else abs(q * u - t)
    vendor = supplier(r)
    category = classification(r)
    code = category["normalized_code"]
    codes = category["classification_codes"]
    malformed = any(not re.fullmatch(r"\d{8}", v) for v in [code, *codes] if v)
    hierarchy = any(
        r[level] and (not code or r[level][:length] != code[:length])
        for level, length in [("Class", 6), ("Family", 4), ("Segment", 2)]
    )
    scientific = bool(re.fullmatch(r"\d+(\.\d+)?[eE]\+\d+", po))
    flags = {
        "has_missing_item_price": missing,
        "missing_description": r["Item Description"] is None,
        "is_po_number_corrupted": scientific
        or po in ("17000000000000", "201500000000"),
        "scientific_po": scientific,
        "is_exact_duplicate_occurrence": duplicate,
        "exact_duplicate_group_size": size,
        "arithmetic_diff": bson_decimal(round(diff, 2) if diff is not None else None),
        "arithmetic_discrepancy": diff is not None and diff > Decimal(".01"),
        "invalid_purchase_date": status not in ("valid", "missing"),
        "missing_purchase_date": not purchase,
        "missing_supplier": vendor["code"] is None,
        "malformed_qualification": "DVBE12324" in vendor["qualifications"],
        "ungeocoded": bool(r["Location"] and not vendor["location"]),
        "family_corrected": r["Family"] == "3018000",
        "malformed_classification": malformed,
        "classification_mismatch": hierarchy
        or code != (codes[0][:8] if codes else None),
        "unmapped_commodity": bool(code and not category["commodity_title"]),
        "possible_truncation": len(raw["Classification Codes"]) == 255,
    }
    return dict(
        source_row_number=n,
        po_key=dept + "||" + po,
        purchase_order_number=po,
        department_name=dept,
        requisition_number=r["Requisition Number"],
        lpa_number=r["LPA Number"],
        is_contract_spend=bool(r["LPA Number"]),
        **times,
        purchase_date=pd,
        purchase_date_raw=purchase,
        purchase_date_status=status,
        acquisition_type=r["Acquisition Type"],
        sub_acquisition_type=r["Sub-Acquisition Type"],
        acquisition_method=r["Acquisition Method"],
        sub_acquisition_method=r["Sub-Acquisition Method"],
        calcard=r["CalCard"] == "YES",
        supplier=vendor,
        item={
            "name": item,
            "name_normalized": normalize(item),
            "description": r["Item Description"],
        },
        quantity=bson_decimal(q),
        unit_price=bson_decimal(u),
        total_price=bson_decimal(t),
        is_negative_adjustment=t is not None and t < 0,
        is_zero_dollar=t == 0,
        unspsc=category,
        data_quality=flags,
    )

"""Shared utilities for Procurely Phase 1 Exploratory Data Analysis."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
CSV_PATH = REPO_ROOT / "archive" / "PURCHASE ORDER DATA EXTRACT 2012-2015_0.csv"
PDF_DICT_PATH = REPO_ROOT / "archive" / "DGS PURCHASING DATA DICTIONARY.pdf"
DOCX_METHODS_PATH = (
    REPO_ROOT
    / "archive"
    / "Purchase_Order_Data_Extract__2012-2015_Acquistion_Methods.docx"
)

PDF_DOCUMENTED_COLUMNS = [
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
]


def load_raw_df(csv_path: Path = CSV_PATH) -> pd.DataFrame:
    """Load the entire raw procurement CSV preserving all values as strings (no silent coercion)."""
    return pd.read_csv(
        csv_path,
        dtype=str,
        keep_default_na=False,
        encoding="utf-8",
        low_memory=False,
    )


def parse_currency(series: pd.Series) -> pd.Series:
    """Parse currency strings like '$1,234.56' or '-$12.00' or '($12.00)' into float64."""
    s = series.str.strip()
    empty_mask = s == ""
    # Detect accounting negative parentheses if any, e.g. ($12.00)
    paren_neg = s.str.startswith("(") & s.str.endswith(")")
    cleaned = s.str.replace(r"[$,()]", "", regex=True).str.strip()
    nums = pd.to_numeric(cleaned, errors="coerce")
    nums = np.where(paren_neg & nums.notna(), -nums, nums)
    result = pd.Series(nums, index=series.index, dtype="float64")
    result[empty_mask] = np.nan
    return result


def parse_numeric(series: pd.Series) -> pd.Series:
    """Parse numeric strings into float64, treating empty strings as NaN."""
    s = series.str.strip()
    empty_mask = s == ""
    cleaned = s.str.replace(",", "", regex=False)
    result = pd.to_numeric(cleaned, errors="coerce")
    result[empty_mask] = np.nan
    return result


def parse_dates_mmddyyyy(series: pd.Series) -> pd.Series:
    """Parse MM/DD/YYYY dates strictly; invalid or empty values become NaT."""
    s = series.str.strip()
    return pd.to_datetime(s, format="%m/%d/%Y", errors="coerce")


def load_typed_df(csv_path: Path = CSV_PATH) -> pd.DataFrame:
    """Load the CSV and append parsed helper columns without mutating raw columns."""
    df = load_raw_df(csv_path)
    df["_creation_date"] = parse_dates_mmddyyyy(df["Creation Date"])
    df["_purchase_date"] = parse_dates_mmddyyyy(df["Purchase Date"])
    df["_quantity"] = parse_numeric(df["Quantity"])
    df["_unit_price"] = parse_currency(df["Unit Price"])
    df["_total_price"] = parse_currency(df["Total Price"])
    return df


def to_serializable(obj: Any) -> Any:
    """Convert numpy/pandas scalars to JSON-serializable Python primitives."""
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        if np.isnan(obj) or np.isinf(obj):
            return None
        return float(obj)
    if isinstance(obj, (pd.Timestamp,)):
        return obj.isoformat() if pd.notna(obj) else None
    if isinstance(obj, dict):
        return {str(k): to_serializable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_serializable(v) for v in obj]
    return obj


def save_json(data: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(to_serializable(data), f, indent=2, ensure_ascii=False)

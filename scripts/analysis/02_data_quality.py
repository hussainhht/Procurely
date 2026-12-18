"""Script 02: Comprehensive Data Quality Analysis on Full Dataset."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from common import load_typed_df, save_json

DOCX_ACQ_METHODS = [
    "California Multiple Awards Schedule",
    "Community-based Rehabilitation Program",
    "Emergency Purchase",
    "Fair and Reasonable",
    "Formal Competitive",
    "Informal Competitive",
    "Limited Competitive Bidding",
    "Master Purchase/Price Agreement",
    "Master Rental Agreement",
    "Master Service Agreement",
    "Non-Competitive Bid",
    "Small Business/Disabled Veterans Business Enterprise",
    "Services are specifically exempt by policy",
    "Service are specifically exempt by statute",
    "Software License Program",
    "Special Category Request",
    "State Price Schedule",
    "State Programs",
    "Statement of Qualifications",
    "Statewide Contract",
    "Western States Contracting Alliance",
]


def derive_ca_fiscal_year(dt_series: pd.Series) -> pd.Series:
    """California FY starts July 1: month >= 7 -> YYYY-(YYYY+1), else (YYYY-1)-YYYY."""
    year = dt_series.dt.year
    month = dt_series.dt.month
    start_yr = np.where(month >= 7, year, year - 1)
    res = pd.Series("", index=dt_series.index, dtype="object")
    valid = dt_series.notna()
    sy = start_yr[valid].astype(int)
    res[valid] = (
        pd.Series(sy, index=dt_series.index[valid]).astype(str)
        + "-"
        + pd.Series(sy + 1, index=dt_series.index[valid]).astype(str)
    )
    return res


def analyze_quality() -> dict:
    df = load_typed_df()
    n_rows = len(df)
    raw_cols = [c for c in df.columns if not c.startswith("_")]

    # 1. Missingness by Fiscal Year & co-missingness of core item/price fields
    item_price_cols = [
        "Item Name",
        "Item Description",
        "Quantity",
        "Unit Price",
        "Total Price",
    ]
    missing_flags = pd.DataFrame(
        {c: (df[c].str.strip() == "") for c in item_price_cols}, index=df.index
    )
    co_missing_patterns = (
        missing_flags.value_counts().reset_index(name="count").to_dict(orient="records")
    )

    missing_by_fy = {}
    for fy, grp in df.groupby("Fiscal Year", sort=True):
        missing_by_fy[fy] = {
            "row_count": len(grp),
            "missing_pct": {
                c: round(float((grp[c].str.strip() == "").mean() * 100), 2)
                for c in [
                    "Purchase Date",
                    "LPA Number",
                    "Requisition Number",
                    "Sub-Acquisition Type",
                    "Sub-Acquisition Method",
                    "Supplier Code",
                    "Supplier Name",
                    "Supplier Qualifications",
                    "Supplier Zip Code",
                    "Item Name",
                    "Quantity",
                    "Unit Price",
                    "Total Price",
                    "Normalized UNSPSC",
                    "Commodity Title",
                    "Location",
                ]
            },
        }

    # 2. Exact & Near Duplicates
    exact_dup_mask = df.duplicated(subset=raw_cols, keep=False)
    exact_dup_excess = int(df.duplicated(subset=raw_cols, keep="first").sum())
    exact_dup_rows_total = int(exact_dup_mask.sum())
    exact_dup_groups = (
        int(df[exact_dup_mask].groupby(raw_cols, sort=False).ngroups)
        if exact_dup_rows_total > 0
        else 0
    )

    exact_dup_excess_mask = df.duplicated(subset=raw_cols, keep="first")
    exact_dup_excess_spend = float(
        df.loc[exact_dup_excess_mask, "_total_price"].sum(skipna=True)
    )

    # Top exact duplicate groups
    top_exact_dups = []
    if exact_dup_rows_total > 0:
        dup_counts = (
            df[exact_dup_mask]
            .groupby(raw_cols, sort=False)
            .size()
            .sort_values(ascending=False)
            .head(10)
        )
        for vals, cnt in dup_counts.items():
            rec = dict(zip(raw_cols, vals))
            top_exact_dups.append(
                {
                    "repeat_count": int(cnt),
                    "creation_date": rec["Creation Date"],
                    "department": rec["Department Name"],
                    "po_number": rec["Purchase Order Number"],
                    "supplier_name": rec["Supplier Name"],
                    "item_name": rec["Item Name"][:80],
                    "quantity": rec["Quantity"],
                    "unit_price": rec["Unit Price"],
                    "total_price": rec["Total Price"],
                }
            )

    # Near duplicates: same Dept, PO, Creation Date, Supplier Code, Item Name, Quantity, Unit Price, Total Price
    near_cols = [
        "Department Name",
        "Purchase Order Number",
        "Creation Date",
        "Supplier Code",
        "Item Name",
        "Quantity",
        "Unit Price",
        "Total Price",
    ]
    near_dup_excess = int(df.duplicated(subset=near_cols, keep="first").sum())

    # 3. Date Quality
    cd_non_empty = df["Creation Date"].str.strip() != ""
    cd_invalid = cd_non_empty & df["_creation_date"].isna()
    pd_non_empty = df["Purchase Date"].str.strip() != ""
    pd_invalid = pd_non_empty & df["_purchase_date"].isna()

    derived_fy = derive_ca_fiscal_year(df["_creation_date"])
    fy_mismatch_mask = df["_creation_date"].notna() & (
        derived_fy != df["Fiscal Year"].str.strip()
    )

    # Purchase Date anomalies
    pd_valid = df["_purchase_date"].dropna()
    pd_year_counts = pd_valid.dt.year.value_counts().sort_index()
    pd_before_2000 = df[df["_purchase_date"].dt.year < 2000]
    pd_before_2012 = df[df["_purchase_date"] < pd.Timestamp("2012-07-01")]
    pd_after_2015_fy = df[df["_purchase_date"] > pd.Timestamp("2015-06-30")]
    pd_after_2016 = df[df["_purchase_date"].dt.year > 2016]

    both_dates = df["_creation_date"].notna() & df["_purchase_date"].notna()
    date_diff_days = (
        df.loc[both_dates, "_creation_date"] - df.loc[both_dates, "_purchase_date"]
    ).dt.days
    pd_after_cd = int((date_diff_days < 0).sum())
    pd_same_cd = int((date_diff_days == 0).sum())
    pd_before_cd = int((date_diff_days > 0).sum())

    date_quality = {
        "creation_date": {
            "missing": int((~cd_non_empty).sum()),
            "invalid_parse": int(cd_invalid.sum()),
            "invalid_samples": df.loc[cd_invalid, "Creation Date"]
            .value_counts()
            .head(10)
            .to_dict(),
            "min": str(df["_creation_date"].min().date())
            if df["_creation_date"].notna().any()
            else None,
            "max": str(df["_creation_date"].max().date())
            if df["_creation_date"].notna().any()
            else None,
            "by_calendar_year": {
                str(int(k)): int(v)
                for k, v in df["_creation_date"]
                .dt.year.value_counts()
                .sort_index()
                .items()
            },
        },
        "fiscal_year_consistency": {
            "distinct_fiscal_years": df["Fiscal Year"]
            .value_counts()
            .sort_index()
            .to_dict(),
            "mismatch_with_creation_date_count": int(fy_mismatch_mask.sum()),
            "mismatch_samples": df.loc[
                fy_mismatch_mask, ["Creation Date", "Fiscal Year", "Purchase Date"]
            ]
            .head(10)
            .to_dict(orient="records"),
        },
        "purchase_date": {
            "missing": int((~pd_non_empty).sum()),
            "missing_pct": round(float((~pd_non_empty).mean() * 100), 4),
            "invalid_parse": int(pd_invalid.sum()),
            "invalid_samples": df.loc[pd_invalid, "Purchase Date"]
            .value_counts()
            .head(15)
            .to_dict(),
            "min": str(pd_valid.min().date()) if len(pd_valid) else None,
            "max": str(pd_valid.max().date()) if len(pd_valid) else None,
            "year_distribution_outside_2012_2015": {
                str(int(y)): int(c)
                for y, c in pd_year_counts.items()
                if y < 2012 or y > 2015
            },
            "rows_before_2000": len(pd_before_2000),
            "rows_before_2012_07_01": len(pd_before_2012),
            "rows_after_2015_06_30": len(pd_after_2015_fy),
            "rows_after_2016": len(pd_after_2016),
            "extreme_early_samples": df.loc[
                df["_purchase_date"].nsmallest(10).index,
                [
                    "Creation Date",
                    "Purchase Date",
                    "Fiscal Year",
                    "Department Name",
                    "Purchase Order Number",
                    "Total Price",
                ],
            ].to_dict(orient="records"),
            "extreme_late_samples": df.loc[
                df["_purchase_date"].nlargest(10).index,
                [
                    "Creation Date",
                    "Purchase Date",
                    "Fiscal Year",
                    "Department Name",
                    "Purchase Order Number",
                    "Total Price",
                ],
            ].to_dict(orient="records"),
            "lag_creation_minus_purchase_days": {
                "both_present_count": int(both_dates.sum()),
                "purchase_before_creation_backdated": pd_before_cd,
                "same_day": pd_same_cd,
                "purchase_after_creation_forward_dated": pd_after_cd,
                "median_days": float(date_diff_days.median()),
                "p95_days": float(date_diff_days.quantile(0.95)),
                "p99_days": float(date_diff_days.quantile(0.99)),
                "min_days": int(date_diff_days.min()),
                "max_days": int(date_diff_days.max()),
            },
        },
    }

    # 4. Financial, Currency, Negative & Arithmetic Checks
    up_non_empty = df["Unit Price"].str.strip() != ""
    tp_non_empty = df["Total Price"].str.strip() != ""
    q_non_empty = df["Quantity"].str.strip() != ""

    q_parse_fail = int((q_non_empty & df["_quantity"].isna()).sum())
    up_parse_fail = int((up_non_empty & df["_unit_price"].isna()).sum())
    tp_parse_fail = int((tp_non_empty & df["_total_price"].isna()).sum())

    # Currency formatting patterns
    up_no_dollar = int(
        (up_non_empty & ~df["Unit Price"].str.contains(r"\$", regex=True)).sum()
    )
    tp_no_dollar = int(
        (tp_non_empty & ~df["Total Price"].str.contains(r"\$", regex=True)).sum()
    )
    up_has_comma = int(
        (up_non_empty & df["Unit Price"].str.contains(",", regex=False)).sum()
    )
    tp_has_comma = int(
        (tp_non_empty & df["Total Price"].str.contains(",", regex=False)).sum()
    )
    up_paren = int(
        (up_non_empty & df["Unit Price"].str.contains(r"\(", regex=True)).sum()
    )
    tp_paren = int(
        (tp_non_empty & df["Total Price"].str.contains(r"\(", regex=True)).sum()
    )
    up_minus_before_dollar = int(
        (up_non_empty & df["Unit Price"].str.startswith("-$")).sum()
    )
    up_dollar_before_minus = int(
        (up_non_empty & df["Unit Price"].str.startswith("$-")).sum()
    )
    tp_minus_before_dollar = int(
        (tp_non_empty & df["Total Price"].str.startswith("-$")).sum()
    )
    tp_dollar_before_minus = int(
        (tp_non_empty & df["Total Price"].str.startswith("$-")).sum()
    )

    # Signs of Quantity, Unit Price, Total Price
    q = df["_quantity"]
    up = df["_unit_price"]
    tp = df["_total_price"]

    def sign_label(s: pd.Series) -> pd.Series:
        out = pd.Series("missing", index=s.index)
        out[s < 0] = "neg"
        out[s == 0] = "zero"
        out[s > 0] = "pos"
        return out

    sign_combos = (
        pd.DataFrame(
            {
                "qty": sign_label(q),
                "unit_price": sign_label(up),
                "total_price": sign_label(tp),
            }
        )
        .value_counts()
        .reset_index(name="count")
        .to_dict(orient="records")
    )

    # Investigate negative Total Price records
    neg_tp_df = df[tp < 0]
    neg_tp_sum = float(neg_tp_df["_total_price"].sum())
    pos_tp_sum = float(df.loc[tp > 0, "_total_price"].sum())
    net_tp_sum = float(tp.sum(skipna=True))

    # Check how many negative TP rows belong to a (Dept, PO) that ALSO has positive TP rows
    dept_po_has_pos = set(
        zip(df.loc[tp > 0, "Department Name"], df.loc[tp > 0, "Purchase Order Number"])
    )
    neg_in_po_with_pos = sum(
        1
        for d, p in zip(
            neg_tp_df["Department Name"], neg_tp_df["Purchase Order Number"]
        )
        if (d, p) in dept_po_has_pos
    )
    # Check exact cancellation pairs within (Dept, PO): does -tp match a +tp in same (Dept, PO)?
    pos_amounts_by_po = (
        df.loc[tp > 0]
        .groupby(["Department Name", "Purchase Order Number"])["_total_price"]
        .apply(lambda s: set(np.round(s.values, 2)))
        .to_dict()
    )
    neg_exact_cancel = sum(
        1
        for d, p, val in zip(
            neg_tp_df["Department Name"],
            neg_tp_df["Purchase Order Number"],
            neg_tp_df["_total_price"],
        )
        if round(-val, 2) in pos_amounts_by_po.get((d, p), set())
    )

    # Arithmetic check: Quantity * Unit Price vs Total Price
    all_three = q.notna() & up.notna() & tp.notna()
    calc_tp = q[all_three] * up[all_three]
    diff_abs = (calc_tp - tp[all_three]).abs()
    exact_match = int((diff_abs == 0).sum())
    within_1cent = int((diff_abs <= 0.01).sum())
    within_10cents = int((diff_abs <= 0.10).sum())
    within_1dollar = int((diff_abs <= 1.00).sum())
    gt_1cent = int((diff_abs > 0.01).sum())
    gt_1dollar = int((diff_abs > 1.00).sum())

    # Inspect largest arithmetic discrepancies
    disc_df = df.loc[all_three].copy()
    disc_df["_calc_tp"] = calc_tp
    disc_df["_abs_diff"] = diff_abs
    disc_df["_signed_diff"] = calc_tp - tp[all_three]
    # Check how many discrepancies have Total Price == Unit Price (when Qty != 1)
    disc_gt1 = disc_df[disc_df["_abs_diff"] > 1.0]
    tp_eq_up_in_disc = int(
        ((disc_gt1["_total_price"] - disc_gt1["_unit_price"]).abs() <= 0.01).sum()
    )
    # Sign mismatch in arithmetic
    sign_flip_in_disc = int(
        ((disc_gt1["_calc_tp"] + disc_gt1["_total_price"]).abs() <= 0.01).sum()
    )

    top_arith_disc = disc_df.nlargest(15, "_abs_diff")[
        [
            "Creation Date",
            "Department Name",
            "Purchase Order Number",
            "Supplier Name",
            "Item Name",
            "Quantity",
            "Unit Price",
            "Total Price",
            "_calc_tp",
            "_abs_diff",
        ]
    ].to_dict(orient="records")

    # Non-integer quantities
    non_int_qty = int((q.notna() & (q % 1 != 0)).sum())

    # Outliers: top 15 largest Total Price, bottom 15 most negative Total Price, top 10 Quantity, top 10 Unit Price
    cols_outlier = [
        "Creation Date",
        "Fiscal Year",
        "Department Name",
        "Purchase Order Number",
        "Acquisition Type",
        "Acquisition Method",
        "LPA Number",
        "Supplier Name",
        "Item Name",
        "Quantity",
        "Unit Price",
        "Total Price",
    ]
    top_tp_rows = df.loc[tp.nlargest(15).index, cols_outlier].to_dict(orient="records")
    bottom_tp_rows = df.loc[tp.nsmallest(15).index, cols_outlier].to_dict(
        orient="records"
    )
    top_qty_rows = df.loc[q.nlargest(10).index, cols_outlier].to_dict(orient="records")
    top_up_rows = df.loc[up.nlargest(10).index, cols_outlier].to_dict(orient="records")

    # IQR outlier counts on Total Price (all non-null)
    q1 = float(tp.quantile(0.25))
    q3 = float(tp.quantile(0.75))
    iqr = q3 - q1
    upper_fence = q3 + 1.5 * iqr
    lower_fence = q1 - 1.5 * iqr
    tp_iqr_upper = int((tp > upper_fence).sum())
    tp_iqr_lower = int((tp < lower_fence).sum())
    tp_gt_1m = int((tp >= 1_000_000).sum())
    tp_gt_10m = int((tp >= 10_000_000).sum())
    tp_gt_100m = int((tp >= 100_000_000).sum())
    tp_gt_1b = int((tp >= 1_000_000_000).sum())

    # 5. Categorical & Reference Checks
    acq_types = df["Acquisition Type"].value_counts().to_dict()
    sub_acq_types = df["Sub-Acquisition Type"].value_counts().head(20).to_dict()
    acq_methods_csv = df["Acquisition Method"].value_counts().to_dict()
    acq_methods_in_csv_not_docx = sorted(
        [m for m in acq_methods_csv if m != "" and m not in DOCX_ACQ_METHODS]
    )
    acq_methods_in_docx_not_csv = sorted(
        [m for m in DOCX_ACQ_METHODS if m not in acq_methods_csv]
    )
    calcard_vals = df["CalCard"].value_counts().to_dict()

    # Supplier Code <-> Supplier Name mapping
    sup_valid = df[
        (df["Supplier Code"].str.strip() != "")
        & (df["Supplier Name"].str.strip() != "")
    ]
    names_per_code = sup_valid.groupby("Supplier Code")["Supplier Name"].nunique()
    codes_per_name = sup_valid.groupby("Supplier Name")["Supplier Code"].nunique()
    codes_per_name_upper = (
        sup_valid.assign(_sn_norm=sup_valid["Supplier Name"].str.strip().str.upper())
        .groupby("_sn_norm")["Supplier Code"]
        .nunique()
    )

    multi_name_code_samples = []
    for sc in (
        names_per_code[names_per_code > 1].sort_values(ascending=False).head(10).index
    ):
        names = (
            sup_valid.loc[sup_valid["Supplier Code"] == sc, "Supplier Name"]
            .unique()
            .tolist()
        )
        multi_name_code_samples.append({"supplier_code": sc, "names": names})

    # Supplier Qualifications tokenization
    qual_token_counts = Counter()
    qual_combo_counts = df["Supplier Qualifications"].value_counts().head(15).to_dict()
    for val in df["Supplier Qualifications"]:
        s = val.strip()
        if s:
            for tok in s.split():
                qual_token_counts[tok] += 1

    # Zip Code validation
    zips = df["Supplier Zip Code"].str.strip()
    z_non_empty = zips[zips != ""]
    z_5digit = int(z_non_empty.str.match(r"^\d{5}$").sum())
    z_zip4 = int(z_non_empty.str.match(r"^\d{5}-\d{4}$").sum())
    z_other = z_non_empty[~z_non_empty.str.match(r"^\d{5}(-\d{4})?$")]

    # Location parsing
    loc = df["Location"].str.strip()
    loc_non_empty = loc[loc != ""]
    loc_with_coords = int(
        loc_non_empty.str.contains(r"\(-?\d+\.\d+,\s*-?\d+\.\d+\)", regex=True).sum()
    )
    loc_without_coords = int(len(loc_non_empty) - loc_with_coords)
    loc_without_coords_samples = (
        loc_non_empty[
            ~loc_non_empty.str.contains(r"\(-?\d+\.\d+,\s*-?\d+\.\d+\)", regex=True)
        ]
        .value_counts()
        .head(10)
        .to_dict()
    )

    # UNSPSC hierarchy consistency
    cc = df["Classification Codes"].str.strip()
    nu = df["Normalized UNSPSC"].str.strip()
    cc_multi = int(cc.str.contains(r"[\r\n,; ]", regex=True).sum())
    cc_newline = int(cc.str.contains(r"[\r\n]", regex=True).sum())
    nu_non_empty = nu[nu != ""]
    nu_len_dist = nu_non_empty.str.len().value_counts().sort_index().to_dict()
    nu_non_digit = int((~nu_non_empty.str.match(r"^\d+$")).sum())
    nu_not_8digit_samples = (
        nu_non_empty[nu_non_empty.str.len() != 8].value_counts().head(10).to_dict()
    )

    # Check prefix consistency: Segment (2), Family (4), Class (6) vs Normalized UNSPSC (8)
    has_nu_and_comm = int(
        ((nu != "") & (df["Commodity Title"].str.strip() != "")).sum()
    )
    has_nu_no_comm = int(((nu != "") & (df["Commodity Title"].str.strip() == "")).sum())
    no_nu_has_comm = int(((nu == "") & (df["Commodity Title"].str.strip() != "")).sum())

    # Check if Segment/Family/Class match prefix of Normalized UNSPSC when both populated
    unspsc_checks = {}
    for col, prefix_len, expected_len in [
        ("Segment", 2, 8),
        ("Family", 4, 8),
        ("Class", 6, 8),
    ]:
        cval = df[col].str.strip()
        both = (nu.str.len() == 8) & (cval != "")
        # Note: check whether Segment is 2 digits or 8 digits (e.g., '43000000' vs '43')
        c_lens = cval[cval != ""].str.len().value_counts().to_dict()
        # Check prefix match
        prefix_match = (cval[both].str[:prefix_len] == nu[both].str[:prefix_len]).sum()
        unspsc_checks[col] = {
            "non_empty": int((cval != "").sum()),
            "string_lengths": c_lens,
            "both_with_8digit_nu": int(both.sum()),
            "prefix_matches": int(prefix_match),
            "prefix_mismatches": int(both.sum() - prefix_match),
            "sample_values": cval[cval != ""].value_counts().head(5).to_dict(),
        }

    # Check leading/trailing whitespace across columns
    ws_issues = {}
    for c in raw_cols:
        s = df[c]
        has_ws = int(((s != "") & (s != s.str.strip())).sum())
        if has_ws > 0:
            ws_issues[c] = has_ws

    return {
        "row_count": n_rows,
        "item_price_co_missing_patterns": co_missing_patterns,
        "missing_by_fiscal_year": missing_by_fy,
        "duplicates": {
            "exact_dup_rows_involved": exact_dup_rows_total,
            "exact_dup_excess_rows": exact_dup_excess,
            "exact_dup_groups": exact_dup_groups,
            "exact_dup_excess_pct": round(exact_dup_excess / n_rows * 100, 4),
            "exact_dup_excess_spend": round(exact_dup_excess_spend, 2),
            "near_dup_excess_rows": near_dup_excess,
            "top_exact_duplicate_groups": top_exact_dups,
        },
        "dates": date_quality,
        "financial_and_quantity": {
            "parse_failures": {
                "quantity": q_parse_fail,
                "unit_price": up_parse_fail,
                "total_price": tp_parse_fail,
            },
            "currency_format_checks": {
                "unit_price_no_dollar_sign": up_no_dollar,
                "total_price_no_dollar_sign": tp_no_dollar,
                "unit_price_has_comma": up_has_comma,
                "total_price_has_comma": tp_has_comma,
                "unit_price_has_parens": up_paren,
                "total_price_has_parens": tp_paren,
                "unit_price_minus_before_dollar": up_minus_before_dollar,
                "unit_price_dollar_before_minus": up_dollar_before_minus,
                "total_price_minus_before_dollar": tp_minus_before_dollar,
                "total_price_dollar_before_minus": tp_dollar_before_minus,
            },
            "non_integer_quantity_rows": non_int_qty,
            "sign_combinations": sign_combos,
            "spend_totals": {
                "net_total_price": round(net_tp_sum, 2),
                "positive_total_price_sum": round(pos_tp_sum, 2),
                "negative_total_price_sum": round(neg_tp_sum, 2),
                "negative_total_price_row_count": len(neg_tp_df),
                "zero_total_price_row_count": int((tp == 0).sum()),
                "missing_total_price_row_count": int(tp.isna().sum()),
            },
            "negative_total_price_investigation": {
                "total_negative_rows": len(neg_tp_df),
                "in_dept_po_with_positive_rows": int(neg_in_po_with_pos),
                "pct_in_po_with_positive": round(
                    neg_in_po_with_pos / len(neg_tp_df) * 100, 2
                )
                if len(neg_tp_df)
                else 0.0,
                "exact_amount_cancellation_in_same_po": int(neg_exact_cancel),
                "pct_exact_cancellation": round(
                    neg_exact_cancel / len(neg_tp_df) * 100, 2
                )
                if len(neg_tp_df)
                else 0.0,
            },
            "arithmetic_consistency": {
                "rows_with_all_three_numeric": int(all_three.sum()),
                "exact_match": exact_match,
                "within_0_01": within_1cent,
                "within_0_10": within_10cents,
                "within_1_00": within_1dollar,
                "diff_gt_0_01": gt_1cent,
                "diff_gt_1_00": gt_1dollar,
                "pct_within_0_01": round(within_1cent / all_three.sum() * 100, 4),
                "among_gt1_tp_equals_up": tp_eq_up_in_disc,
                "among_gt1_sign_flip": sign_flip_in_disc,
                "top_15_discrepancies": top_arith_disc,
            },
            "outliers": {
                "total_price_q1": round(q1, 2),
                "total_price_q3": round(q3, 2),
                "total_price_iqr": round(iqr, 2),
                "iqr_upper_fence": round(upper_fence, 2),
                "iqr_lower_fence": round(lower_fence, 2),
                "rows_above_iqr_upper": tp_iqr_upper,
                "rows_below_iqr_lower": tp_iqr_lower,
                "rows_ge_1m": tp_gt_1m,
                "rows_ge_10m": tp_gt_10m,
                "rows_ge_100m": tp_gt_100m,
                "rows_ge_1b": tp_gt_1b,
                "top_15_total_price": top_tp_rows,
                "bottom_15_total_price": bottom_tp_rows,
                "top_10_quantity": top_qty_rows,
                "top_10_unit_price": top_up_rows,
            },
        },
        "categorical_and_reference": {
            "acquisition_types": acq_types,
            "sub_acquisition_types_top20": sub_acq_types,
            "acquisition_methods_csv": acq_methods_csv,
            "acq_methods_in_csv_not_docx": acq_methods_in_csv_not_docx,
            "acq_methods_in_docx_not_csv": acq_methods_in_docx_not_csv,
            "calcard_values": calcard_vals,
            "supplier_consistency": {
                "distinct_supplier_codes": int(names_per_code.shape[0]),
                "codes_with_multiple_names": int((names_per_code > 1).sum()),
                "max_names_per_code": int(names_per_code.max()),
                "distinct_supplier_names_raw": int(codes_per_name.shape[0]),
                "names_raw_with_multiple_codes": int((codes_per_name > 1).sum()),
                "distinct_supplier_names_upper": int(codes_per_name_upper.shape[0]),
                "names_upper_with_multiple_codes": int(
                    (codes_per_name_upper > 1).sum()
                ),
                "multi_name_code_samples": multi_name_code_samples,
            },
            "supplier_qualifications": {
                "token_counts": dict(qual_token_counts.most_common()),
                "top_15_combinations": qual_combo_counts,
            },
            "zip_codes": {
                "non_empty": len(z_non_empty),
                "valid_5digit": z_5digit,
                "valid_zip_plus_4": z_zip4,
                "non_standard_count": len(z_other),
                "non_standard_top20": z_other.value_counts().head(20).to_dict(),
            },
            "location_field": {
                "non_empty": len(loc_non_empty),
                "with_coordinates": loc_with_coords,
                "without_coordinates": loc_without_coords,
                "without_coordinates_top10": loc_without_coords_samples,
            },
            "unspsc": {
                "classification_codes_multi_rows": cc_multi,
                "classification_codes_with_newline": cc_newline,
                "normalized_unspsc_lengths": nu_len_dist,
                "normalized_unspsc_non_digit": nu_non_digit,
                "normalized_unspsc_not_8digit_samples": nu_not_8digit_samples,
                "has_nu_and_commodity_title": has_nu_and_comm,
                "has_nu_missing_commodity_title": has_nu_no_comm,
                "missing_nu_has_commodity_title": no_nu_has_comm,
                "hierarchy_checks": unspsc_checks,
            },
            "leading_trailing_whitespace_counts": ws_issues,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Comprehensive data quality analysis.")
    parser.add_argument("--output-json", type=Path, default=None)
    args = parser.parse_args()

    res = analyze_quality()
    print("=== DATA QUALITY SUMMARY ===")
    d = res["duplicates"]
    print(
        f"Exact duplicates: {d['exact_dup_excess_rows']:,} excess rows ({d['exact_dup_excess_pct']}%) across {d['exact_dup_groups']:,} groups | Excess spend: ${d['exact_dup_excess_spend']:,.2f}"
    )
    print(f"Near duplicates (core key): {d['near_dup_excess_rows']:,} excess rows")
    dt = res["dates"]
    print(
        f"Creation Date: missing={dt['creation_date']['missing']}, invalid={dt['creation_date']['invalid_parse']}, range={dt['creation_date']['min']}..{dt['creation_date']['max']}"
    )
    print(
        f"FY mismatch vs Creation Date: {dt['fiscal_year_consistency']['mismatch_with_creation_date_count']}"
    )
    print(
        f"Purchase Date: missing={dt['purchase_date']['missing']:,} ({dt['purchase_date']['missing_pct']}%), invalid={dt['purchase_date']['invalid_parse']}, range={dt['purchase_date']['min']}..{dt['purchase_date']['max']}"
    )
    print(
        f"Purchase Date before 2000: {dt['purchase_date']['rows_before_2000']:,} | after 2016: {dt['purchase_date']['rows_after_2016']:,}"
    )
    f = res["financial_and_quantity"]
    print(
        f"Spend: net=${f['spend_totals']['net_total_price']:,.2f} | pos=${f['spend_totals']['positive_total_price_sum']:,.2f} | neg=${f['spend_totals']['negative_total_price_sum']:,.2f} ({f['spend_totals']['negative_total_price_row_count']:,} rows)"
    )
    ac = f["arithmetic_consistency"]
    print(
        f"Arithmetic (Qty*UP vs TP): {ac['within_0_01']:,}/{ac['rows_with_all_three_numeric']:,} ({ac['pct_within_0_01']}%) within $0.01 | diff>$0.01: {ac['diff_gt_0_01']:,} | diff>$1.00: {ac['diff_gt_1_00']:,}"
    )
    c = res["categorical_and_reference"]
    print(f"Acq Methods in CSV not DOCX: {c['acq_methods_in_csv_not_docx']}")
    print(f"Acq Methods in DOCX not CSV: {c['acq_methods_in_docx_not_csv']}")
    print(
        f"Supplier codes with >1 name: {c['supplier_consistency']['codes_with_multiple_names']:,} | Names with >1 code: {c['supplier_consistency']['names_raw_with_multiple_codes']:,}"
    )
    print(
        f"UNSPSC: has_nu_missing_commodity={c['unspsc']['has_nu_missing_commodity_title']:,} | multi-code Classification Codes={c['unspsc']['classification_codes_multi_rows']:,}"
    )

    if args.output_json:
        save_json(res, args.output_json)
        print(f"\nSaved full JSON report to {args.output_json}")


if __name__ == "__main__":
    main()

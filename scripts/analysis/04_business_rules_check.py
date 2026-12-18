"""Script 04: Deep Business Rules & Ambiguity Investigation."""

from __future__ import annotations

import argparse
from pathlib import Path

from common import load_typed_df, save_json


def analyze_business_rules() -> dict:
    df = load_typed_df()
    df["_dept_po"] = df["Department Name"] + "||" + df["Purchase Order Number"]

    # 1. Inspect (Dept, PO) groups with multiple Supplier Codes or Creation Dates
    grp = df.groupby(["Department Name", "Purchase Order Number"], sort=False)
    multi_sup_keys = grp["Supplier Code"].nunique()
    multi_sup_keys = multi_sup_keys[multi_sup_keys > 1].sort_values(ascending=False)
    multi_sup_samples = []
    for (dept, po), n_sup in multi_sup_keys.head(20).items():
        sub = df[(df["Department Name"] == dept) & (df["Purchase Order Number"] == po)]
        multi_sup_samples.append(
            {
                "department": dept,
                "po_number": po,
                "rows": len(sub),
                "distinct_suppliers": int(n_sup),
                "distinct_creation_dates": int(sub["Creation Date"].nunique()),
                "distinct_acq_methods": int(sub["Acquisition Method"].nunique()),
                "calcard_values": sub["CalCard"].value_counts().to_dict(),
                "sample_suppliers": sub["Supplier Name"]
                .value_counts()
                .head(5)
                .to_dict(),
                "net_spend": round(float(sub["_total_price"].sum(skipna=True)), 2),
            }
        )

    multi_cd_keys = grp["Creation Date"].nunique()
    multi_cd_keys = multi_cd_keys[multi_cd_keys > 1].sort_values(ascending=False)
    multi_cd_samples = []
    for (dept, po), n_cd in multi_cd_keys.head(15).items():
        sub = df[(df["Department Name"] == dept) & (df["Purchase Order Number"] == po)]
        multi_cd_samples.append(
            {
                "department": dept,
                "po_number": po,
                "rows": len(sub),
                "distinct_creation_dates": int(n_cd),
                "creation_dates": sorted(sub["Creation Date"].unique().tolist()),
                "distinct_suppliers": int(sub["Supplier Code"].nunique()),
                "net_spend": round(float(sub["_total_price"].sum(skipna=True)), 2),
            }
        )

    # 2. Rows with missing Item Name / Quantity / Unit Price / Total Price
    missing_all_item_price = df[
        (df["Item Name"].str.strip() == "")
        & (df["Quantity"].str.strip() == "")
        & (df["Unit Price"].str.strip() == "")
        & (df["Total Price"].str.strip() == "")
    ]
    missing_item_price_summary = {
        "count": len(missing_all_item_price),
        "pct_of_dataset": round(len(missing_all_item_price) / len(df) * 100, 4),
        "by_fiscal_year": missing_all_item_price["Fiscal Year"]
        .value_counts()
        .sort_index()
        .to_dict(),
        "top_10_departments": missing_all_item_price["Department Name"]
        .value_counts()
        .head(10)
        .to_dict(),
        "by_acquisition_method": missing_all_item_price["Acquisition Method"]
        .value_counts()
        .head(10)
        .to_dict(),
        "distinct_dept_po": int(missing_all_item_price["_dept_po"].nunique()),
        "how_many_in_po_that_also_has_priced_rows": int(
            missing_all_item_price["_dept_po"]
            .isin(set(df.loc[df["_total_price"].notna(), "_dept_po"]))
            .sum()
        ),
    }

    # 3. Rows with missing Total Price in general (all 30 rows? or more?)
    missing_tp = df[df["_total_price"].isna()]
    missing_tp_summary = {
        "total_missing_tp_rows": len(missing_tp),
        "by_fiscal_year": missing_tp["Fiscal Year"]
        .value_counts()
        .sort_index()
        .to_dict(),
        "has_item_name_when_tp_missing": int(
            (missing_tp["Item Name"].str.strip() != "").sum()
        ),
        "has_qty_when_tp_missing": int(missing_tp["_quantity"].notna().sum()),
        "has_unit_price_when_tp_missing": int(missing_tp["_unit_price"].notna().sum()),
        "top_10_departments": missing_tp["Department Name"]
        .value_counts()
        .head(10)
        .to_dict(),
        "samples": missing_tp[
            [
                "Creation Date",
                "Department Name",
                "Purchase Order Number",
                "Supplier Name",
                "Item Name",
                "Quantity",
                "Unit Price",
                "Total Price",
            ]
        ]
        .head(10)
        .to_dict(orient="records"),
    }

    # 4. Classification Codes vs Normalized UNSPSC relationship
    cc = df["Classification Codes"].str.strip()
    nu = df["Normalized UNSPSC"].str.strip()
    both_cc_nu = (cc != "") & (nu != "")
    first8_match = (cc[both_cc_nu].str[:8] == nu[both_cc_nu]).sum()
    cc_has_multi = cc.str.contains(r"\n", regex=True)
    cc_multi_samples = []
    for _, row in df[cc_has_multi].head(5).iterrows():
        codes = [
            x.strip() for x in row["Classification Codes"].splitlines() if x.strip()
        ]
        cc_multi_samples.append(
            {
                "po": row["Purchase Order Number"],
                "item_name": row["Item Name"][:60],
                "num_codes_in_row": len(codes),
                "codes_sample": codes[:5],
                "normalized_unspsc": row["Normalized UNSPSC"],
                "commodity_title": row["Commodity Title"],
            }
        )

    # Check if Normalized UNSPSC is uniform across rows of a multi-row PO or varies per line item
    multi_row_pos = grp.filter(lambda g: len(g) > 1)
    nu_per_multi_po = multi_row_pos.groupby(
        ["Department Name", "Purchase Order Number"]
    )["Normalized UNSPSC"].nunique()
    unspsc_granularity = {
        "both_cc_and_nu_rows": int(both_cc_nu.sum()),
        "nu_equals_first8_of_cc": int(first8_match),
        "nu_differs_from_first8_of_cc": int(both_cc_nu.sum() - first8_match),
        "cc_with_multiple_lines_count": int(cc_has_multi.sum()),
        "cc_multi_samples": cc_multi_samples,
        "multi_row_pos_total": len(nu_per_multi_po),
        "multi_row_pos_with_gt1_normalized_unspsc": int((nu_per_multi_po > 1).sum()),
        "pct_multi_row_pos_with_gt1_unspsc": round(
            float((nu_per_multi_po > 1).mean() * 100), 2
        ),
    }

    # 5. LPA Number (Contract Spend) vs Acquisition Method cross-tab
    df["_has_lpa"] = df["LPA Number"].str.strip() != ""
    lpa_vs_method = (
        df.groupby("Acquisition Method")
        .agg(
            total_rows=("_has_lpa", "size"),
            lpa_rows=("_has_lpa", "sum"),
            lpa_pct=("_has_lpa", lambda s: round(float(s.mean() * 100), 2)),
            lpa_spend=(
                "_total_price",
                lambda s: round(
                    float(s[df.loc[s.index, "_has_lpa"]].sum(skipna=True)), 2
                ),
            ),
            non_lpa_spend=(
                "_total_price",
                lambda s: round(
                    float(s[~df.loc[s.index, "_has_lpa"]].sum(skipna=True)), 2
                ),
            ),
        )
        .sort_values("total_rows", ascending=False)
        .reset_index()
        .to_dict(orient="records")
    )

    # 6. Date Selection Impact: Creation Date vs Purchase Date by Calendar Year & Quarter
    cd = df["_creation_date"]
    pdt = df["_purchase_date"]
    cd_q = (
        cd.dt.year.astype("Int64").astype(str)
        + "-Q"
        + cd.dt.quarter.astype("Int64").astype(str)
    )
    pd_q = (
        pdt.dt.year.astype("Int64").astype(str)
        + "-Q"
        + pdt.dt.quarter.astype("Int64").astype(str)
    )

    cd_by_q = (
        df.assign(_q=cd_q)
        .groupby("_q")
        .agg(
            rows=("_dept_po", "size"),
            pos=("_dept_po", "nunique"),
            spend=("_total_price", "sum"),
        )
        .to_dict(orient="index")
    )
    pd_valid_df = df[pdt.notna()].assign(_q=pd_q[pdt.notna()])
    pd_by_q = (
        pd_valid_df[pd_valid_df["_purchase_date"].between("2012-07-01", "2015-06-30")]
        .groupby("_q")
        .agg(
            rows=("_dept_po", "size"),
            pos=("_dept_po", "nunique"),
            spend=("_total_price", "sum"),
        )
        .to_dict(orient="index")
    )

    # Compare FY quarters: Creation Date vs Purchase Date
    cd_vs_pd_same_q = int((cd_q[pdt.notna()] == pd_q[pdt.notna()]).sum())
    cd_vs_pd_diff_q = int((cd_q[pdt.notna()] != pd_q[pdt.notna()]).sum())

    # 7. Exact Duplicate Spend Impact & Context
    raw_cols = [c for c in df.columns if not c.startswith("_")]
    dup_excess = df.duplicated(subset=raw_cols, keep="first")
    dup_by_fy = (
        df[dup_excess]
        .groupby("Fiscal Year")
        .agg(
            excess_rows=("_dept_po", "size"),
            excess_spend=("_total_price", "sum"),
        )
        .to_dict(orient="index")
    )
    dup_with_missing_item = int(
        (dup_excess & (df["Item Name"].str.strip() == "")).sum()
    )
    dup_with_nonempty_item = int(
        (dup_excess & (df["Item Name"].str.strip() != "")).sum()
    )

    # 8. Negative Total Price by Department & Item clues (credit, cancel, amendment, disencumber, etc.)
    neg_df = df[df["_total_price"] < 0]
    neg_text = (neg_df["Item Name"] + " " + neg_df["Item Description"]).str.lower()
    neg_keyword_counts = {}
    for kw in [
        "credit",
        "cancel",
        "amend",
        "reduce",
        "reduction",
        "return",
        "refund",
        "disencumb",
        "decreas",
        "adjust",
        "discount",
        "trade",
        "void",
        "deduct",
        "rebate",
    ]:
        neg_keyword_counts[kw] = int(neg_text.str.contains(kw, regex=False).sum())
    neg_any_kw = int(
        neg_text.str.contains(
            r"credit|cancel|amend|reduc|return|refund|disencumb|decreas|adjust|discount|trade|void|deduct|rebate",
            regex=True,
        ).sum()
    )
    # Check PO-level net spend when PO has negative rows
    neg_pos = set(neg_df["_dept_po"])
    po_net_for_neg_pos = (
        df[df["_dept_po"].isin(neg_pos)].groupby("_dept_po")["_total_price"].sum()
    )
    neg_po_outcomes = {
        "distinct_pos_with_any_negative_line": len(po_net_for_neg_pos),
        "po_net_gt_0": int((po_net_for_neg_pos > 0.01).sum()),
        "po_net_approx_0": int((po_net_for_neg_pos.abs() <= 0.01).sum()),
        "po_net_lt_0": int((po_net_for_neg_pos < -0.01).sum()),
        "top_10_departments_by_neg_rows": neg_df["Department Name"]
        .value_counts()
        .head(10)
        .to_dict(),
        "keyword_matches_in_item_text": neg_keyword_counts,
        "any_adjustment_keyword_rows": neg_any_kw,
        "pct_any_adjustment_keyword": round(neg_any_kw / len(neg_df) * 100, 2)
        if len(neg_df)
        else 0.0,
    }

    # 9. Requisition Number relationship to PO Number
    has_req = df[df["Requisition Number"].str.strip() != ""]
    req_eq_po = int(
        (has_req["Requisition Number"] == has_req["Purchase Order Number"]).sum()
    )

    # 10. Verify Acquisition Type vs Sub-Acquisition Type & Acquisition Method vs Sub-Acquisition Method pairs
    acq_type_pairs = (
        df[df["Sub-Acquisition Type"].str.strip() != ""]
        .groupby(["Acquisition Type", "Sub-Acquisition Type"])
        .size()
        .reset_index(name="count")
        .sort_values("count", ascending=False)
        .head(20)
        .to_dict(orient="records")
    )
    acq_method_pairs = (
        df[df["Sub-Acquisition Method"].str.strip() != ""]
        .groupby(["Acquisition Method", "Sub-Acquisition Method"])
        .size()
        .reset_index(name="count")
        .sort_values("count", ascending=False)
        .head(20)
        .to_dict(orient="records")
    )

    return {
        "multi_supplier_dept_po": {
            "count": len(multi_sup_keys),
            "top_20_samples": multi_sup_samples,
        },
        "multi_creation_date_dept_po": {
            "count": len(multi_cd_keys),
            "top_15_samples": multi_cd_samples,
        },
        "missing_item_price_rows": missing_item_price_summary,
        "missing_total_price_rows": missing_tp_summary,
        "unspsc_granularity": unspsc_granularity,
        "lpa_vs_acquisition_method": lpa_vs_method,
        "date_selection_impact": {
            "rows_with_both_dates_same_quarter": cd_vs_pd_same_q,
            "rows_with_both_dates_different_quarter": cd_vs_pd_diff_q,
            "by_calendar_quarter_creation_date": cd_by_q,
            "by_calendar_quarter_purchase_date_in_fy12_15": pd_by_q,
        },
        "duplicate_context": {
            "excess_rows_total": int(dup_excess.sum()),
            "excess_with_empty_item_name": dup_with_missing_item,
            "excess_with_nonempty_item_name": dup_with_nonempty_item,
            "by_fiscal_year": dup_by_fy,
        },
        "negative_po_investigation": neg_po_outcomes,
        "requisition_number_stats": {
            "populated_rows": len(has_req),
            "req_equals_po_rows": req_eq_po,
            "req_differs_from_po_rows": int(len(has_req) - req_eq_po),
        },
        "sub_acquisition_type_pairs_top20": acq_type_pairs,
        "sub_acquisition_method_pairs_top20": acq_method_pairs,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Business rules & ambiguity checks.")
    parser.add_argument("--output-json", type=Path, default=None)
    args = parser.parse_args()

    res = analyze_business_rules()
    print("=== BUSINESS RULES & AMBIGUITY CHECKS ===")
    print(f"Multi-supplier (Dept, PO): {res['multi_supplier_dept_po']['count']}")
    for s in res["multi_supplier_dept_po"]["top_20_samples"][:5]:
        print(
            f"  {s['department']} | PO={s['po_number']} | rows={s['rows']} | sups={s['distinct_suppliers']} | dates={s['distinct_creation_dates']}"
        )
    print(
        f"\nMissing all item/price rows: {res['missing_item_price_rows']['count']:,} ({res['missing_item_price_rows']['pct_of_dataset']}%)"
    )
    print(
        f"Missing Total Price rows: {res['missing_total_price_rows']['total_missing_tp_rows']:,}"
    )
    ug = res["unspsc_granularity"]
    print(
        f"\nUNSPSC: nu==first8(cc): {ug['nu_equals_first8_of_cc']:,}/{ug['both_cc_and_nu_rows']:,} | multi-line cc: {ug['cc_with_multiple_lines_count']:,} | multi-row POs with >1 UNSPSC: {ug['multi_row_pos_with_gt1_normalized_unspsc']:,}/{ug['multi_row_pos_total']:,} ({ug['pct_multi_row_pos_with_gt1_unspsc']}%)"
    )
    np_inv = res["negative_po_investigation"]
    print(
        f"\nNegative POs: {np_inv['distinct_pos_with_any_negative_line']:,} POs | net>0: {np_inv['po_net_gt_0']:,} | net~0: {np_inv['po_net_approx_0']:,} | net<0: {np_inv['po_net_lt_0']:,} | kw match: {np_inv['pct_any_adjustment_keyword']}%"
    )
    dc = res["duplicate_context"]
    print(
        f"\nExact duplicate excess: {dc['excess_rows_total']:,} (empty item: {dc['excess_with_empty_item_name']:,}, non-empty item: {dc['excess_with_nonempty_item_name']:,})"
    )

    if args.output_json:
        save_json(res, args.output_json)
        print(f"\nSaved full JSON report to {args.output_json}")


if __name__ == "__main__":
    main()

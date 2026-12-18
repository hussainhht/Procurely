"""Script 03: Comprehensive Statistical Analysis on Full Dataset."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from common import load_typed_df, save_json


def numeric_summary(series: pd.Series) -> dict:
    s = series.dropna()
    if len(s) == 0:
        return {"count": 0}
    return {
        "count": len(s),
        "sum": round(float(s.sum()), 2),
        "mean": round(float(s.mean()), 2),
        "std": round(float(s.std()), 2),
        "skewness": round(float(s.skew()), 4),
        "min": round(float(s.min()), 2),
        "p01": round(float(s.quantile(0.01)), 2),
        "p05": round(float(s.quantile(0.05)), 2),
        "p10": round(float(s.quantile(0.10)), 2),
        "p25": round(float(s.quantile(0.25)), 2),
        "median": round(float(s.median()), 2),
        "p75": round(float(s.quantile(0.75)), 2),
        "p90": round(float(s.quantile(0.90)), 2),
        "p95": round(float(s.quantile(0.95)), 2),
        "p99": round(float(s.quantile(0.99)), 2),
        "p999": round(float(s.quantile(0.999)), 2),
        "max": round(float(s.max()), 2),
    }


def group_agg_stats(
    df: pd.DataFrame,
    group_col: str,
    top_n: int | None = None,
    sort_by: str = "net_spend",
) -> list[dict]:
    tmp = df.assign(
        _dept_po=df["Department Name"] + "||" + df["Purchase Order Number"],
        _pos_tp=df["_total_price"].where(df["_total_price"] > 0, 0.0),
    )
    g = tmp.groupby(group_col, sort=False).agg(
        rows=("Purchase Order Number", "size"),
        distinct_dept_po=("_dept_po", "nunique"),
        distinct_po_only=("Purchase Order Number", "nunique"),
        net_spend=("_total_price", "sum"),
        pos_spend=("_pos_tp", "sum"),
        median_line_spend=("_total_price", "median"),
        mean_line_spend=("_total_price", "mean"),
    )
    g = g.sort_values(sort_by, ascending=False)
    if top_n is not None:
        g = g.head(top_n)
    total_net = float(df["_total_price"].sum(skipna=True))
    total_rows = len(df)
    out = []
    for key, row in g.iterrows():
        out.append(
            {
                "key": str(key) if str(key) != "" else "(Missing)",
                "rows": int(row["rows"]),
                "rows_pct": round(float(row["rows"]) / total_rows * 100, 3),
                "distinct_dept_po": int(row["distinct_dept_po"]),
                "distinct_po_only": int(row["distinct_po_only"]),
                "net_spend": round(float(row["net_spend"]), 2),
                "net_spend_pct": round(float(row["net_spend"]) / total_net * 100, 3)
                if total_net
                else 0.0,
                "pos_spend": round(float(row["pos_spend"]), 2),
                "median_line_spend": round(float(row["median_line_spend"]), 2)
                if pd.notna(row["median_line_spend"])
                else None,
                "mean_line_spend": round(float(row["mean_line_spend"]), 2)
                if pd.notna(row["mean_line_spend"])
                else None,
            }
        )
    return out


def analyze_statistics() -> dict:
    df = load_typed_df()
    n_rows = len(df)
    df["_dept_po"] = df["Department Name"] + "||" + df["Purchase Order Number"]
    df["_pos_tp"] = df["_total_price"].where(df["_total_price"] > 0, 0.0)
    df["_neg_tp"] = df["_total_price"].where(df["_total_price"] < 0, 0.0)
    df["_has_lpa"] = np.where(
        df["LPA Number"].str.strip() != "", "Contract (LPA)", "Non-Contract"
    )

    # Calendar & Fiscal Period labels derived from Creation Date
    cd = df["_creation_date"]
    cal_y = cd.dt.year.astype("Int64").astype(str)
    cal_q_num = cd.dt.quarter.astype("Int64")
    df["_cal_year"] = cal_y
    df["_cal_quarter"] = cal_y + "-Q" + cal_q_num.astype(str)
    # CA Fiscal Quarter: Jul-Sep=Q1, Oct-Dec=Q2, Jan-Mar=Q3, Apr-Jun=Q4
    fq_num = ((cd.dt.month - 7) % 12) // 3 + 1
    df["_fiscal_quarter"] = (
        df["Fiscal Year"] + " Q" + fq_num.astype("Int64").astype(str)
    )
    df["_year_month"] = cd.dt.strftime("%Y-%m")
    df["_day_of_week"] = cd.dt.day_name()

    # Global headline KPIs
    po_level = df.groupby("_dept_po", sort=False)["_total_price"].sum(min_count=1)
    headline = {
        "total_rows": n_rows,
        "rows_with_numeric_total_price": int(df["_total_price"].notna().sum()),
        "distinct_dept_po": int(df["_dept_po"].nunique()),
        "distinct_po_number_only": int(df["Purchase Order Number"].nunique()),
        "distinct_departments": int(
            df.loc[df["Department Name"].str.strip() != "", "Department Name"].nunique()
        ),
        "distinct_supplier_codes": int(
            df.loc[df["Supplier Code"].str.strip() != "", "Supplier Code"].nunique()
        ),
        "distinct_supplier_names_raw": int(
            df.loc[df["Supplier Name"].str.strip() != "", "Supplier Name"].nunique()
        ),
        "distinct_item_names_raw": int(
            df.loc[df["Item Name"].str.strip() != "", "Item Name"].nunique()
        ),
        "distinct_item_names_upper": int(
            df.loc[df["Item Name"].str.strip() != "", "Item Name"]
            .str.strip()
            .str.upper()
            .nunique()
        ),
        "distinct_normalized_unspsc": int(
            df.loc[
                df["Normalized UNSPSC"].str.strip() != "", "Normalized UNSPSC"
            ].nunique()
        ),
        "distinct_commodity_titles": int(
            df.loc[df["Commodity Title"].str.strip() != "", "Commodity Title"].nunique()
        ),
        "distinct_lpa_numbers": int(
            df.loc[df["LPA Number"].str.strip() != "", "LPA Number"].nunique()
        ),
        "net_spend": round(float(df["_total_price"].sum(skipna=True)), 2),
        "positive_spend": round(float(df["_pos_tp"].sum()), 2),
        "negative_spend": round(float(df["_neg_tp"].sum()), 2),
        "avg_spend_per_dept_po": round(
            float(df["_total_price"].sum(skipna=True) / df["_dept_po"].nunique()), 2
        ),
        "median_spend_per_dept_po": round(float(po_level.median()), 2),
        "p90_spend_per_dept_po": round(float(po_level.quantile(0.90)), 2),
        "p99_spend_per_dept_po": round(float(po_level.quantile(0.99)), 2),
        "max_spend_per_dept_po": round(float(po_level.max()), 2),
        "min_spend_per_dept_po": round(float(po_level.min()), 2),
    }

    # Distributions
    distributions = {
        "total_price_all": numeric_summary(df["_total_price"]),
        "total_price_positive": numeric_summary(
            df.loc[df["_total_price"] > 0, "_total_price"]
        ),
        "total_price_negative": numeric_summary(
            df.loc[df["_total_price"] < 0, "_total_price"]
        ),
        "unit_price_all": numeric_summary(df["_unit_price"]),
        "unit_price_positive": numeric_summary(
            df.loc[df["_unit_price"] > 0, "_unit_price"]
        ),
        "quantity_all": numeric_summary(df["_quantity"]),
        "quantity_positive": numeric_summary(df.loc[df["_quantity"] > 0, "_quantity"]),
        "po_level_total_spend": numeric_summary(po_level),
    }

    # Temporal trends
    temporal = {
        "by_fiscal_year": sorted(
            group_agg_stats(df, "Fiscal Year", sort_by="net_spend"),
            key=lambda x: x["key"],
        ),
        "by_calendar_year": sorted(
            group_agg_stats(df, "_cal_year", sort_by="net_spend"),
            key=lambda x: x["key"],
        ),
        "by_fiscal_quarter": sorted(
            group_agg_stats(df, "_fiscal_quarter", sort_by="net_spend"),
            key=lambda x: x["key"],
        ),
        "by_calendar_quarter": sorted(
            group_agg_stats(df, "_cal_quarter", sort_by="net_spend"),
            key=lambda x: x["key"],
        ),
        "by_year_month": sorted(
            group_agg_stats(df, "_year_month", sort_by="net_spend"),
            key=lambda x: x["key"],
        ),
        "by_day_of_week": group_agg_stats(df, "_day_of_week", sort_by="rows"),
    }

    # Acquisition & Contract & CalCard
    acquisition = {
        "by_acquisition_type": group_agg_stats(
            df, "Acquisition Type", sort_by="net_spend"
        ),
        "by_sub_acquisition_type_top15": group_agg_stats(
            df, "Sub-Acquisition Type", top_n=15, sort_by="net_spend"
        ),
        "by_acquisition_method": group_agg_stats(
            df, "Acquisition Method", sort_by="net_spend"
        ),
        "by_sub_acquisition_method_top15": group_agg_stats(
            df, "Sub-Acquisition Method", top_n=15, sort_by="net_spend"
        ),
        "by_contract_spend_lpa": group_agg_stats(df, "_has_lpa", sort_by="net_spend"),
        "by_calcard": group_agg_stats(df, "CalCard", sort_by="net_spend"),
    }

    # Departments & Concentration
    dept_by_spend = group_agg_stats(df, "Department Name", sort_by="net_spend")
    dept_by_po = group_agg_stats(
        df, "Department Name", top_n=15, sort_by="distinct_dept_po"
    )
    dept_by_rows = group_agg_stats(df, "Department Name", top_n=15, sort_by="rows")
    total_net = headline["net_spend"]
    dept_concentration = {
        "total_departments": len(dept_by_spend),
        "top_5_spend_pct": round(
            sum(x["net_spend"] for x in dept_by_spend[:5]) / total_net * 100, 2
        ),
        "top_10_spend_pct": round(
            sum(x["net_spend"] for x in dept_by_spend[:10]) / total_net * 100, 2
        ),
        "top_20_spend_pct": round(
            sum(x["net_spend"] for x in dept_by_spend[:20]) / total_net * 100, 2
        ),
    }

    # Suppliers (by Supplier Code + most common Supplier Name for that code)
    sup_df = df.copy()
    code_to_name = (
        sup_df[sup_df["Supplier Code"].str.strip() != ""]
        .groupby("Supplier Code")["Supplier Name"]
        .agg(lambda s: s.value_counts().index[0])
        .to_dict()
    )
    sup_df["_sup_key"] = np.where(
        sup_df["Supplier Code"].str.strip() != "",
        sup_df["Supplier Code"]
        + " | "
        + sup_df["Supplier Code"].map(code_to_name).fillna(""),
        "(Missing Supplier Code)",
    )
    sup_by_spend_all = group_agg_stats(sup_df, "_sup_key", sort_by="net_spend")
    sup_by_po_top15 = group_agg_stats(
        sup_df, "_sup_key", top_n=15, sort_by="distinct_dept_po"
    )
    sup_by_rows_top15 = group_agg_stats(sup_df, "_sup_key", top_n=15, sort_by="rows")
    sup_non_missing = [
        x for x in sup_by_spend_all if not x["key"].startswith("(Missing")
    ]
    sup_concentration = {
        "top_10_spend_pct": round(
            sum(x["net_spend"] for x in sup_non_missing[:10]) / total_net * 100, 2
        ),
        "top_20_spend_pct": round(
            sum(x["net_spend"] for x in sup_non_missing[:20]) / total_net * 100, 2
        ),
        "top_50_spend_pct": round(
            sum(x["net_spend"] for x in sup_non_missing[:50]) / total_net * 100, 2
        ),
        "top_100_spend_pct": round(
            sum(x["net_spend"] for x in sup_non_missing[:100]) / total_net * 100, 2
        ),
    }

    # Supplier Qualifications spend & counts
    qual_any = np.where(
        df["Supplier Qualifications"].str.strip() != "",
        "Certified (Any)",
        "Not Specified",
    )
    df["_qual_any"] = qual_any
    qual_summary = {
        "certified_vs_unspecified": group_agg_stats(
            df, "_qual_any", sort_by="net_spend"
        ),
        "by_token": {},
    }
    for tok in ["CA-SB", "CA-MB", "CA-SBE", "CA-DVBE", "CA-NP"]:
        mask = df["Supplier Qualifications"].str.contains(
            rf"(?:^|\s){tok}(?:\s|$)", regex=True
        )
        sub = df[mask]
        qual_summary["by_token"][tok] = {
            "rows": len(sub),
            "rows_pct": round(len(sub) / n_rows * 100, 3),
            "distinct_dept_po": int(sub["_dept_po"].nunique()),
            "distinct_supplier_codes": int(sub["Supplier Code"].nunique()),
            "net_spend": round(float(sub["_total_price"].sum(skipna=True)), 2),
            "net_spend_pct": round(
                float(sub["_total_price"].sum(skipna=True)) / total_net * 100, 3
            ),
        }

    # Items analysis (raw Item Name, normalized Item Name, Commodity Title)
    non_empty_items = df[df["Item Name"].str.strip() != ""].copy()
    non_empty_items["_item_norm"] = (
        non_empty_items["Item Name"]
        .str.strip()
        .str.upper()
        .str.replace(r"\s+", " ", regex=True)
    )
    items_raw_by_rows = group_agg_stats(
        non_empty_items, "Item Name", top_n=20, sort_by="rows"
    )
    items_norm_by_rows = group_agg_stats(
        non_empty_items, "_item_norm", top_n=20, sort_by="rows"
    )
    items_norm_by_po = group_agg_stats(
        non_empty_items, "_item_norm", top_n=20, sort_by="distinct_dept_po"
    )
    items_norm_by_spend = group_agg_stats(
        non_empty_items, "_item_norm", top_n=20, sort_by="net_spend"
    )
    items_norm_by_qty = (
        non_empty_items.groupby("_item_norm", sort=False)
        .agg(
            rows=("Purchase Order Number", "size"),
            distinct_dept_po=("_dept_po", "nunique"),
            total_qty=("_quantity", "sum"),
            net_spend=("_total_price", "sum"),
        )
        .sort_values("total_qty", ascending=False)
        .head(20)
        .reset_index()
        .to_dict(orient="records")
    )

    # UNSPSC hierarchy rankings
    df["_seg_label"] = np.where(
        df["Segment"].str.strip() != "",
        df["Segment"].str.strip() + " | " + df["Segment Title"].str.strip(),
        "(Missing Segment)",
    )
    df["_fam_label"] = np.where(
        df["Family"].str.strip() != "",
        df["Family"].str.strip() + " | " + df["Family Title"].str.strip(),
        "(Missing Family)",
    )
    df["_comm_label"] = np.where(
        df["Commodity Title"].str.strip() != "",
        df["Normalized UNSPSC"].str.strip() + " | " + df["Commodity Title"].str.strip(),
        "(Missing Commodity Title)",
    )
    unspsc_stats = {
        "top_15_segments_by_spend": group_agg_stats(
            df, "_seg_label", top_n=15, sort_by="net_spend"
        ),
        "top_15_segments_by_rows": group_agg_stats(
            df, "_seg_label", top_n=15, sort_by="rows"
        ),
        "top_15_families_by_spend": group_agg_stats(
            df, "_fam_label", top_n=15, sort_by="net_spend"
        ),
        "top_15_commodities_by_rows": group_agg_stats(
            df, "_comm_label", top_n=15, sort_by="rows"
        ),
        "top_15_commodities_by_spend": group_agg_stats(
            df, "_comm_label", top_n=15, sort_by="net_spend"
        ),
    }

    # Geographic (California vs Out-of-State ZIP)
    z5 = df["Supplier Zip Code"].str.strip().str.extract(r"^(\d{5})")[0]
    z5_num = pd.to_numeric(z5, errors="coerce")
    geo_cat = np.where(
        df["Supplier Zip Code"].str.strip() == "",
        "Missing ZIP",
        np.where(
            z5_num.isna(),
            "Non-US / Non-Standard ZIP",
            np.where(
                (z5_num >= 90001) & (z5_num <= 96162),
                "California (90001-96162)",
                "Other US State",
            ),
        ),
    )
    df["_geo_cat"] = geo_cat
    df["_zip5"] = z5.fillna("(Missing/Invalid)")
    geography = {
        "by_region": group_agg_stats(df, "_geo_cat", sort_by="net_spend"),
        "top_15_zip5_by_spend": group_agg_stats(
            df, "_zip5", top_n=15, sort_by="net_spend"
        ),
        "top_15_zip5_by_rows": group_agg_stats(df, "_zip5", top_n=15, sort_by="rows"),
    }

    return {
        "headline": headline,
        "distributions": distributions,
        "temporal": temporal,
        "acquisition": acquisition,
        "departments": {
            "concentration": dept_concentration,
            "top_20_by_spend": dept_by_spend[:20],
            "top_15_by_po": dept_by_po,
            "top_15_by_rows": dept_by_rows,
        },
        "suppliers": {
            "concentration": sup_concentration,
            "top_20_by_spend": sup_by_spend_all[:20],
            "top_15_by_po": sup_by_po_top15,
            "top_15_by_rows": sup_by_rows_top15,
            "qualifications": qual_summary,
        },
        "items": {
            "top_20_raw_by_rows": items_raw_by_rows,
            "top_20_norm_by_rows": items_norm_by_rows,
            "top_20_norm_by_po": items_norm_by_po,
            "top_20_norm_by_spend": items_norm_by_spend,
            "top_20_norm_by_qty": items_norm_by_qty,
        },
        "unspsc": unspsc_stats,
        "geography": geography,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Statistical analysis on full dataset."
    )
    parser.add_argument("--output-json", type=Path, default=None)
    args = parser.parse_args()

    res = analyze_statistics()
    h = res["headline"]
    print("=== STATISTICAL SUMMARY ===")
    print(
        f"Rows: {h['total_rows']:,} | Distinct (Dept, PO): {h['distinct_dept_po']:,} | Distinct PO only: {h['distinct_po_number_only']:,}"
    )
    print(
        f"Net Spend: ${h['net_spend']:,.2f} | Pos: ${h['positive_spend']:,.2f} | Neg: ${h['negative_spend']:,.2f}"
    )
    print("\n--- Fiscal Year Breakdown ---")
    for r in res["temporal"]["by_fiscal_year"]:
        print(
            f"  {r['key']:10s} | rows={r['rows']:>7,} | POs={r['distinct_dept_po']:>7,} | net=${r['net_spend']:>18,.2f} ({r['net_spend_pct']:.2f}%)"
        )
    print("\n--- Fiscal Quarter Breakdown (Top 5 by Net Spend) ---")
    for r in sorted(
        res["temporal"]["by_fiscal_quarter"], key=lambda x: x["net_spend"], reverse=True
    )[:5]:
        print(
            f"  {r['key']:14s} | rows={r['rows']:>6,} | POs={r['distinct_dept_po']:>6,} | net=${r['net_spend']:>18,.2f}"
        )
    print("\n--- Top 5 Departments by Net Spend ---")
    for r in res["departments"]["top_20_by_spend"][:5]:
        print(
            f"  {r['key'][:45]:45s} | net=${r['net_spend']:>18,.2f} ({r['net_spend_pct']:.2f}%) | POs={r['distinct_dept_po']:>6,}"
        )

    if args.output_json:
        save_json(res, args.output_json)
        print(f"\nSaved full JSON report to {args.output_json}")


if __name__ == "__main__":
    main()

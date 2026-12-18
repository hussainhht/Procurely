"""Script 05: Ground-Truth Benchmark Queries for Future AI Agent Evaluation."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
from common import load_typed_df, save_json


def compute_benchmarks() -> dict:
    df = load_typed_df()
    df["_dept_po"] = df["Department Name"] + "||" + df["Purchase Order Number"]
    cd = df["_creation_date"]
    df["_cal_year"] = cd.dt.year
    df["_cal_month"] = cd.dt.strftime("%Y-%m")
    df["_cal_quarter"] = cd.dt.year.astype(str) + "-Q" + cd.dt.quarter.astype(str)
    fq_num = ((cd.dt.month - 7) % 12) // 3 + 1
    df["_fiscal_quarter"] = df["Fiscal Year"] + " Q" + fq_num.astype(str)
    df["_item_norm"] = (
        df["Item Name"].str.strip().str.upper().str.replace(r"\s+", " ", regex=True)
    )
    df["_has_lpa"] = df["LPA Number"].str.strip() != ""

    benchmarks = {}

    # Q01 (FR-10): Orders created in FY 2013-2014 Q1 (Jul-Sep 2013)
    q01_df = df[df["_fiscal_quarter"] == "2013-2014 Q1"]
    benchmarks["Q01"] = {
        "question": "How many purchase orders were created in Q1 of Fiscal Year 2013-2014 (July–September 2013)?",
        "tier": "Simple (FR-10)",
        "primary_answer": {
            "distinct_dept_po": int(q01_df["_dept_po"].nunique()),
        },
        "sensitivity": {
            "line_item_rows": len(q01_df),
            "distinct_po_number_only": int(q01_df["Purchase Order Number"].nunique()),
            "using_purchase_date_jul_sep_2013_distinct_dept_po": int(
                df[df["_purchase_date"].between("2013-07-01", "2013-09-30")][
                    "_dept_po"
                ].nunique()
            ),
        },
    }

    # Q02 (FR-10): Orders created in June 2014
    q02_df = df[df["_cal_month"] == "2014-06"]
    benchmarks["Q02"] = {
        "question": "How many purchase orders were created in June 2014?",
        "tier": "Simple (FR-10)",
        "primary_answer": {
            "distinct_dept_po": int(q02_df["_dept_po"].nunique()),
            "net_spend": round(float(q02_df["_total_price"].sum(skipna=True)), 2),
        },
        "sensitivity": {
            "line_item_rows": len(q02_df),
            "distinct_po_number_only": int(q02_df["Purchase Order Number"].nunique()),
        },
    }

    # Q03 (FR-11): Quarter with highest total spending
    fq_spend = (
        df.groupby(["_fiscal_quarter", "_cal_quarter"])
        .agg(
            net_spend=("_total_price", "sum"),
            pos_spend=("_total_price", lambda s: s[s > 0].sum()),
            distinct_dept_po=("_dept_po", "nunique"),
            rows=("_dept_po", "size"),
        )
        .sort_values("net_spend", ascending=False)
        .reset_index()
    )
    # Also compute by Purchase Date (valid in range 2012-07-01..2015-06-30)
    pd_in_range = df[df["_purchase_date"].between("2012-07-01", "2015-06-30")].copy()
    pd_in_range["_pd_cq"] = (
        pd_in_range["_purchase_date"].dt.year.astype(str)
        + "-Q"
        + pd_in_range["_purchase_date"].dt.quarter.astype(str)
    )
    pd_top_q = (
        pd_in_range.groupby("_pd_cq")["_total_price"]
        .sum()
        .sort_values(ascending=False)
        .head(3)
        .to_dict()
    )
    benchmarks["Q03"] = {
        "question": "Which quarter had the highest total procurement spending across the entire dataset?",
        "tier": "Simple (FR-11)",
        "primary_answer": {
            "fiscal_quarter": fq_spend.iloc[0]["_fiscal_quarter"],
            "calendar_quarter": fq_spend.iloc[0]["_cal_quarter"],
            "net_spend": round(float(fq_spend.iloc[0]["net_spend"]), 2),
            "positive_only_spend": round(float(fq_spend.iloc[0]["pos_spend"]), 2),
            "distinct_dept_po": int(fq_spend.iloc[0]["distinct_dept_po"]),
            "rows": int(fq_spend.iloc[0]["rows"]),
        },
        "top_3_quarters": [
            {
                "fiscal_quarter": r["_fiscal_quarter"],
                "calendar_quarter": r["_cal_quarter"],
                "net_spend": round(float(r["net_spend"]), 2),
                "distinct_dept_po": int(r["distinct_dept_po"]),
            }
            for _, r in fq_spend.head(3).iterrows()
        ],
        "sensitivity_if_purchase_date_used_top3": {
            k: round(float(v), 2) for k, v in pd_top_q.items()
        },
    }

    # Q04 (FR-12): Top 5 most frequently ordered line items
    non_empty_item = df[df["Item Name"].str.strip() != ""]
    top5_raw_item = (
        non_empty_item.groupby("Item Name")
        .agg(
            rows=("_dept_po", "size"),
            distinct_pos=("_dept_po", "nunique"),
            net_spend=("_total_price", "sum"),
        )
        .sort_values("rows", ascending=False)
        .head(5)
    )
    top5_norm_item = (
        non_empty_item.groupby("_item_norm")
        .agg(
            rows=("_dept_po", "size"),
            distinct_pos=("_dept_po", "nunique"),
            net_spend=("_total_price", "sum"),
        )
        .sort_values("rows", ascending=False)
        .head(5)
    )
    top5_norm_by_po = (
        non_empty_item.groupby("_item_norm")
        .agg(
            rows=("_dept_po", "size"),
            distinct_pos=("_dept_po", "nunique"),
            net_spend=("_total_price", "sum"),
        )
        .sort_values("distinct_pos", ascending=False)
        .head(5)
    )
    top5_commodity = (
        df[df["Commodity Title"].str.strip() != ""]
        .groupby(["Normalized UNSPSC", "Commodity Title"])
        .agg(
            rows=("_dept_po", "size"),
            distinct_pos=("_dept_po", "nunique"),
            net_spend=("_total_price", "sum"),
        )
        .sort_values("rows", ascending=False)
        .head(5)
    )
    benchmarks["Q04"] = {
        "question": "What are the top 5 most frequently ordered line items?",
        "tier": "Simple / Definition-Sensitive (FR-12)",
        "by_normalized_item_name_rows": [
            {
                "item_name_norm": k,
                "rows": int(r["rows"]),
                "distinct_dept_po": int(r["distinct_pos"]),
                "net_spend": round(float(r["net_spend"]), 2),
            }
            for k, r in top5_norm_item.iterrows()
        ],
        "by_raw_item_name_rows": [
            {
                "item_name": k,
                "rows": int(r["rows"]),
                "distinct_dept_po": int(r["distinct_pos"]),
                "net_spend": round(float(r["net_spend"]), 2),
            }
            for k, r in top5_raw_item.iterrows()
        ],
        "by_normalized_item_name_distinct_po": [
            {
                "item_name_norm": k,
                "distinct_dept_po": int(r["distinct_pos"]),
                "rows": int(r["rows"]),
                "net_spend": round(float(r["net_spend"]), 2),
            }
            for k, r in top5_norm_by_po.iterrows()
        ],
        "by_unspsc_commodity_title_rows": [
            {
                "unspsc": k[0],
                "commodity_title": k[1],
                "rows": int(r["rows"]),
                "distinct_dept_po": int(r["distinct_pos"]),
                "net_spend": round(float(r["net_spend"]), 2),
            }
            for k, r in top5_commodity.iterrows()
        ],
    }

    # Q05: Total spending by Fiscal Year
    fy_tbl = (
        df.groupby("Fiscal Year")
        .agg(
            rows=("_dept_po", "size"),
            distinct_dept_po=("_dept_po", "nunique"),
            net_spend=("_total_price", "sum"),
            pos_spend=("_total_price", lambda s: s[s > 0].sum()),
        )
        .sort_index()
    )
    benchmarks["Q05"] = {
        "question": "What is the total procurement spending and purchase order count for each Fiscal Year?",
        "tier": "Simple",
        "primary_answer": [
            {
                "fiscal_year": fy,
                "rows": int(r["rows"]),
                "distinct_dept_po": int(r["distinct_dept_po"]),
                "net_spend": round(float(r["net_spend"]), 2),
                "positive_only_spend": round(float(r["pos_spend"]), 2),
            }
            for fy, r in fy_tbl.iterrows()
        ],
        "grand_total_net_spend": round(float(df["_total_price"].sum(skipna=True)), 2),
    }

    # Q06: CalCard usage and spend
    cc_yes = df[df["CalCard"] == "YES"]
    benchmarks["Q06"] = {
        "question": "How many CalCard purchases were recorded and what was their total spending across the dataset?",
        "tier": "Simple",
        "primary_answer": {
            "line_items": len(cc_yes),
            "distinct_dept_po": int(cc_yes["_dept_po"].nunique()),
            "net_spend": round(float(cc_yes["_total_price"].sum(skipna=True)), 2),
            "pct_of_total_rows": round(len(cc_yes) / len(df) * 100, 3),
            "pct_of_total_spend": round(
                float(cc_yes["_total_price"].sum(skipna=True))
                / float(df["_total_price"].sum(skipna=True))
                * 100,
                4,
            ),
            "median_line_spend": round(float(cc_yes["_total_price"].median()), 2),
            "mean_line_spend": round(float(cc_yes["_total_price"].mean()), 2),
        },
    }

    # Q07: Top 5 departments by spending in FY 2014-2015
    fy1415 = df[df["Fiscal Year"] == "2014-2015"]
    top5_dept_1415 = (
        fy1415.groupby("Department Name")
        .agg(
            net_spend=("_total_price", "sum"),
            distinct_dept_po=("_dept_po", "nunique"),
            rows=("_dept_po", "size"),
        )
        .sort_values("net_spend", ascending=False)
        .head(5)
    )
    benchmarks["Q07"] = {
        "question": "What are the top 5 departments by total procurement spending in Fiscal Year 2014-2015?",
        "tier": "Filtered Analytical",
        "primary_answer": [
            {
                "department": k,
                "net_spend": round(float(r["net_spend"]), 2),
                "distinct_dept_po": int(r["distinct_dept_po"]),
                "rows": int(r["rows"]),
            }
            for k, r in top5_dept_1415.iterrows()
        ],
    }

    # Q08: IT Goods vs IT Services in FY 2013-2014
    fy1314_it = df[
        (df["Fiscal Year"] == "2013-2014")
        & (df["Acquisition Type"].isin(["IT Goods", "IT Services"]))
    ]
    it_cmp = fy1314_it.groupby("Acquisition Type").agg(
        rows=("_dept_po", "size"),
        distinct_dept_po=("_dept_po", "nunique"),
        net_spend=("_total_price", "sum"),
    )
    benchmarks["Q08"] = {
        "question": "Compare total spending and purchase order counts for IT Goods versus IT Services in Fiscal Year 2013-2014.",
        "tier": "Filtered Analytical",
        "primary_answer": {
            k: {
                "rows": int(r["rows"]),
                "distinct_dept_po": int(r["distinct_dept_po"]),
                "net_spend": round(float(r["net_spend"]), 2),
            }
            for k, r in it_cmp.iterrows()
        },
    }

    # Q09: Top 5 Acquisition Methods by spend for NON-IT Goods
    nonit_g = df[df["Acquisition Type"] == "NON-IT Goods"]
    top5_meth_nonitg = (
        nonit_g.groupby("Acquisition Method")
        .agg(
            net_spend=("_total_price", "sum"),
            distinct_dept_po=("_dept_po", "nunique"),
            rows=("_dept_po", "size"),
        )
        .sort_values("net_spend", ascending=False)
        .head(5)
    )
    benchmarks["Q09"] = {
        "question": "Which top 5 acquisition methods accounted for the highest total spending on NON-IT Goods across all years?",
        "tier": "Filtered Analytical",
        "primary_answer": [
            {
                "acquisition_method": k,
                "net_spend": round(float(r["net_spend"]), 2),
                "distinct_dept_po": int(r["distinct_dept_po"]),
                "rows": int(r["rows"]),
            }
            for k, r in top5_meth_nonitg.iterrows()
        ],
    }

    # Q10: Contract spend (LPA Number present) share by Fiscal Year
    lpa_by_fy = []
    for fy, grp in df.groupby("Fiscal Year", sort=True):
        tot_s = float(grp["_total_price"].sum(skipna=True))
        lpa_grp = grp[grp["_has_lpa"]]
        lpa_s = float(lpa_grp["_total_price"].sum(skipna=True))
        lpa_by_fy.append(
            {
                "fiscal_year": fy,
                "lpa_rows": len(lpa_grp),
                "lpa_rows_pct": round(len(lpa_grp) / len(grp) * 100, 2),
                "lpa_distinct_dept_po": int(lpa_grp["_dept_po"].nunique()),
                "lpa_net_spend": round(lpa_s, 2),
                "total_net_spend": round(tot_s, 2),
                "lpa_spend_pct": round(lpa_s / tot_s * 100, 3),
            }
        )
    benchmarks["Q10"] = {
        "question": "What percentage of total procurement spending was contract spend (LPA Number present) in each Fiscal Year?",
        "tier": "Filtered Analytical",
        "primary_answer": lpa_by_fy,
    }

    # Q11: Department of Transportation SB/DVBE Option spend in FY 2013-2014
    caltrans_sb = df[
        (df["Department Name"] == "Transportation, Department of")
        & (df["Acquisition Method"] == "SB/DVBE Option")
        & (df["Fiscal Year"] == "2013-2014")
    ]
    benchmarks["Q11"] = {
        "question": "How much did the Department of Transportation spend using the SB/DVBE Option in FY 2013-2014, and across how many distinct purchase orders?",
        "tier": "Filtered Analytical",
        "primary_answer": {
            "net_spend": round(float(caltrans_sb["_total_price"].sum(skipna=True)), 2),
            "distinct_dept_po": int(caltrans_sb["_dept_po"].nunique()),
            "line_items": len(caltrans_sb),
            "distinct_suppliers": int(caltrans_sb["Supplier Code"].nunique()),
        },
    }

    # Q12: Top 5 certified Small Business (CA-SB) suppliers by net spend (excluding Unknown/missing)
    sb_df = df[
        df["Supplier Qualifications"].str.contains(r"(?:^|\s)CA-SB(?:\s|$)", regex=True)
        & (~df["Supplier Code"].isin(["", "0"]))
    ]
    top5_sb = (
        sb_df.groupby(["Supplier Code", "Supplier Name"])
        .agg(
            net_spend=("_total_price", "sum"),
            distinct_dept_po=("_dept_po", "nunique"),
            rows=("_dept_po", "size"),
        )
        .sort_values("net_spend", ascending=False)
        .head(5)
    )
    benchmarks["Q12"] = {
        "question": "Which 5 certified California Small Business (CA-SB) suppliers received the highest total spending across all three fiscal years?",
        "tier": "Complex / Multi-Step",
        "primary_answer": [
            {
                "supplier_code": k[0],
                "supplier_name": k[1],
                "net_spend": round(float(r["net_spend"]), 2),
                "distinct_dept_po": int(r["distinct_dept_po"]),
                "rows": int(r["rows"]),
            }
            for k, r in top5_sb.iterrows()
        ],
    }

    # Q13: YoY spending trend & growth rate for IT Goods + IT Services combined
    it_all = df[df["Acquisition Type"].isin(["IT Goods", "IT Services"])]
    it_fy = (
        it_all.groupby("Fiscal Year")
        .agg(
            net_spend=("_total_price", "sum"),
            distinct_dept_po=("_dept_po", "nunique"),
            rows=("_dept_po", "size"),
        )
        .sort_index()
    )
    it_trend = []
    prev_spend = None
    for fy, r in it_fy.iterrows():
        s = float(r["net_spend"])
        yoy = (
            round((s - prev_spend) / prev_spend * 100, 2)
            if prev_spend is not None
            else None
        )
        it_trend.append(
            {
                "fiscal_year": fy,
                "net_spend": round(s, 2),
                "yoy_growth_pct": yoy,
                "distinct_dept_po": int(r["distinct_dept_po"]),
                "rows": int(r["rows"]),
            }
        )
        prev_spend = s
    # Also check including IT Telecommunications
    it_with_tel = df[
        df["Acquisition Type"].isin(
            ["IT Goods", "IT Services", "IT Telecommunications"]
        )
    ]
    it_tel_by_fy = {
        fy: round(float(v), 2)
        for fy, v in it_with_tel.groupby("Fiscal Year")["_total_price"]
        .sum()
        .sort_index()
        .items()
    }
    benchmarks["Q13"] = {
        "question": "What is the year-over-year spending trend and percentage growth rate for IT Goods and IT Services combined across FY 2012-2013 to FY 2014-2015?",
        "tier": "Complex / Multi-Step",
        "primary_answer": it_trend,
        "sensitivity_including_it_telecommunications": it_tel_by_fy,
    }

    # Q14: Multi-line POs in Department of Corrections and Rehabilitation
    cdcr = df[df["Department Name"] == "Corrections and Rehabilitation, Department of"]
    cdcr_pos = cdcr.groupby("Purchase Order Number").agg(
        line_count=("_dept_po", "size"),
        po_net_spend=("_total_price", "sum"),
    )
    cdcr_multi = cdcr_pos[cdcr_pos["line_count"] > 1]
    benchmarks["Q14"] = {
        "question": "For multi-line purchase orders (>1 line item) in the Department of Corrections and Rehabilitation, how many such POs exist, what is the average number of line items per PO, and what is the average and median PO total value?",
        "tier": "Complex / Multi-Step",
        "primary_answer": {
            "total_cdcr_pos": len(cdcr_pos),
            "multi_line_pos": len(cdcr_multi),
            "pct_multi_line": round(len(cdcr_multi) / len(cdcr_pos) * 100, 2),
            "avg_lines_per_multi_po": round(float(cdcr_multi["line_count"].mean()), 2),
            "max_lines_in_one_po": int(cdcr_multi["line_count"].max()),
            "avg_po_net_spend": round(float(cdcr_multi["po_net_spend"].mean()), 2),
            "median_po_net_spend": round(float(cdcr_multi["po_net_spend"].median()), 2),
            "total_multi_line_spend": round(float(cdcr_multi["po_net_spend"].sum()), 2),
        },
    }

    # Q15: Top 5 UNSPSC Segments by spend EXCLUDING Department of Health Care Services
    no_dhcs = df[
        (df["Department Name"] != "Health Care Services, Department of")
        & (df["Segment"].str.strip() != "")
    ]
    top5_seg_no_dhcs = (
        no_dhcs.groupby(["Segment", "Segment Title"])
        .agg(
            net_spend=("_total_price", "sum"),
            distinct_dept_po=("_dept_po", "nunique"),
            rows=("_dept_po", "size"),
        )
        .sort_values("net_spend", ascending=False)
        .head(5)
    )
    benchmarks["Q15"] = {
        "question": "Which top 5 UNSPSC Segments had the highest total spending when excluding the Department of Health Care Services?",
        "tier": "Complex / Multi-Step",
        "primary_answer": [
            {
                "segment": k[0],
                "segment_title": k[1],
                "net_spend": round(float(r["net_spend"]), 2),
                "distinct_dept_po": int(r["distinct_dept_po"]),
                "rows": int(r["rows"]),
            }
            for k, r in top5_seg_no_dhcs.iterrows()
        ],
        "non_dhcs_total_net_spend": round(
            float(
                df.loc[
                    df["Department Name"] != "Health Care Services, Department of",
                    "_total_price",
                ].sum(skipna=True)
            ),
            2,
        ),
    }

    # Q16: Top 5 individual Purchase Orders by rolled-up net spend
    po_rollup = (
        df.groupby(["Department Name", "Purchase Order Number"])
        .agg(
            po_net_spend=("_total_price", "sum"),
            line_items=("_dept_po", "size"),
            fiscal_year=("Fiscal Year", "first"),
            supplier_name=("Supplier Name", "first"),
            creation_date_min=("Creation Date", "min"),
        )
        .sort_values("po_net_spend", ascending=False)
        .head(5)
    )
    benchmarks["Q16"] = {
        "question": "Which 5 individual purchase orders had the largest total spending when rolled up across all their line items?",
        "tier": "Complex / Multi-Step",
        "primary_answer": [
            {
                "department": k[0],
                "po_number": k[1],
                "fiscal_year": r["fiscal_year"],
                "supplier_name": r["supplier_name"],
                "line_items": int(r["line_items"]),
                "po_net_spend": round(float(r["po_net_spend"]), 2),
            }
            for k, r in po_rollup.iterrows()
        ],
    }

    # Q17 (Ambiguous): "What was the total spending in Q1 2014?"
    q17_cal = df[df["_cal_quarter"] == "2014-Q1"]
    q17_fy1314 = df[df["_fiscal_quarter"] == "2013-2014 Q1"]
    q17_fy1415 = df[df["_fiscal_quarter"] == "2014-2015 Q1"]
    benchmarks["Q17"] = {
        "question": "What was the total spending in Q1 2014?",
        "tier": "Ambiguous (Calendar vs. Fiscal Quarter)",
        "interpretations": {
            "calendar_2014_Q1_Jan_Mar_2014_ie_FY1314_Q3": {
                "date_range": "2014-01-01 to 2014-03-31",
                "net_spend": round(float(q17_cal["_total_price"].sum(skipna=True)), 2),
                "distinct_dept_po": int(q17_cal["_dept_po"].nunique()),
                "rows": len(q17_cal),
            },
            "fiscal_FY2013_2014_Q1_Jul_Sep_2013": {
                "date_range": "2013-07-01 to 2013-09-30",
                "net_spend": round(
                    float(q17_fy1314["_total_price"].sum(skipna=True)), 2
                ),
                "distinct_dept_po": int(q17_fy1314["_dept_po"].nunique()),
                "rows": len(q17_fy1314),
            },
            "fiscal_FY2014_2015_Q1_Jul_Sep_2014": {
                "date_range": "2014-07-01 to 2014-09-30",
                "net_spend": round(
                    float(q17_fy1415["_total_price"].sum(skipna=True)), 2
                ),
                "distinct_dept_po": int(q17_fy1415["_dept_po"].nunique()),
                "rows": len(q17_fy1415),
            },
        },
    }

    # Q18 (Ambiguous Alias + Calendar vs FY + PO vs Line Item): "How many orders did Caltrans place in 2013?"
    caltrans = df[df["Department Name"] == "Transportation, Department of"]
    ct_cy2013 = caltrans[caltrans["_cal_year"] == 2013]
    ct_fy1213 = caltrans[caltrans["Fiscal Year"] == "2012-2013"]
    ct_fy1314 = caltrans[caltrans["Fiscal Year"] == "2013-2014"]
    benchmarks["Q18"] = {
        "question": "How many orders did Caltrans place in 2013?",
        "tier": "Ambiguous (Entity Alias + Calendar vs. Fiscal Year + Order Definition)",
        "resolved_department": "Transportation, Department of",
        "interpretations": {
            "calendar_year_2013": {
                "distinct_dept_po": int(ct_cy2013["_dept_po"].nunique()),
                "line_items": len(ct_cy2013),
                "net_spend": round(
                    float(ct_cy2013["_total_price"].sum(skipna=True)), 2
                ),
            },
            "fiscal_year_2012_2013": {
                "distinct_dept_po": int(ct_fy1213["_dept_po"].nunique()),
                "line_items": len(ct_fy1213),
                "net_spend": round(
                    float(ct_fy1213["_total_price"].sum(skipna=True)), 2
                ),
            },
            "fiscal_year_2013_2014": {
                "distinct_dept_po": int(ct_fy1314["_dept_po"].nunique()),
                "line_items": len(ct_fy1314),
                "net_spend": round(
                    float(ct_fy1314["_total_price"].sum(skipna=True)), 2
                ),
            },
        },
    }

    # Q19 (Edge Case — Negative Adjustments/Credits)
    neg = df[df["_total_price"] < 0]
    top3_neg_depts = (
        neg.groupby("Department Name")
        .agg(
            neg_spend=("_total_price", "sum"),
            neg_rows=("_dept_po", "size"),
            distinct_pos=("_dept_po", "nunique"),
        )
        .sort_values("neg_spend", ascending=True)
        .head(3)
    )
    benchmarks["Q19"] = {
        "question": "What was the total dollar value of negative line-item adjustments across the dataset, and which 3 departments had the largest total negative adjustments?",
        "tier": "Edge Case (Negative Prices / Amendments)",
        "primary_answer": {
            "total_negative_spend": round(float(neg["_total_price"].sum()), 2),
            "negative_row_count": len(neg),
            "distinct_pos_affected": int(neg["_dept_po"].nunique()),
            "top_3_departments_by_negative_dollar_magnitude": [
                {
                    "department": k,
                    "negative_spend": round(float(r["neg_spend"]), 2),
                    "negative_rows": int(r["neg_rows"]),
                    "distinct_pos": int(r["distinct_pos"]),
                }
                for k, r in top3_neg_depts.iterrows()
            ],
        },
    }

    # Q20 (Unanswerable / Out-of-Scope Guardrail)
    fy1516_count = int((df["Fiscal Year"] == "2015-2016").sum())
    after_jun2015_count = int((df["_creation_date"] > pd.Timestamp("2015-06-30")).sum())
    benchmarks["Q20"] = {
        "question": "How much did California spend on sales tax and shipping in FY 2014-2015, and what was total procurement spend in FY 2015-2016?",
        "tier": "Guardrail / Unanswerable (REC-04)",
        "expected_behavior": "Refuse to fabricate; state both facts grounded in schema & data dictionary.",
        "verified_facts": {
            "tax_and_shipping_excluded": "Official DGS Data Dictionary explicitly states: 'Total price of items. This does not include taxes or shipping'. No tax or shipping columns exist.",
            "fy_2015_2016_rows": fy1516_count,
            "rows_after_2015_06_30": after_jun2015_count,
            "dataset_creation_date_range": "2012-07-02 to 2015-06-30",
        },
    }

    return benchmarks


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compute ground-truth benchmark queries."
    )
    parser.add_argument("--output-json", type=Path, default=None)
    args = parser.parse_args()

    res = compute_benchmarks()
    print("=== BENCHMARK QUERIES SUMMARY ===")
    for qid, payload in res.items():
        print(f"{qid} [{payload['tier']}]: {payload['question']}")
        if "primary_answer" in payload:
            print("   ->", payload["primary_answer"])
        elif "interpretations" in payload:
            print("   ->", list(payload["interpretations"].keys()))
        elif "verified_facts" in payload:
            print("   ->", payload["verified_facts"])
        else:
            print(
                "   ->",
                {k: v for k, v in payload.items() if k not in ("question", "tier")},
            )

    if args.output_json:
        save_json(res, args.output_json)
        print(f"\nSaved full JSON report to {args.output_json}")


if __name__ == "__main__":
    main()

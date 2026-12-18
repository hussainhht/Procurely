"""Script 04b: Forensic Checks for Edge Cases & Root-Cause Verification."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
from common import load_typed_df, save_json


def run_forensic_checks() -> dict:
    df = load_typed_df()
    df["_dept_po"] = df["Department Name"] + "||" + df["Purchase Order Number"]

    # 1. Arithmetic discrepancy root-cause (2-decimal rounding of Unit Price)
    m = df["_quantity"].notna() & df["_unit_price"].notna() & df["_total_price"].notna()
    sub = df[m].copy()
    sub["_calc"] = sub["_quantity"] * sub["_unit_price"]
    sub["_diff"] = (sub["_calc"] - sub["_total_price"]).abs()
    gt1c = sub[sub["_diff"] > 0.01].copy()
    gt1c["_implied_up"] = gt1c["_total_price"] / gt1c["_quantity"]
    gt1c["_up_err"] = (gt1c["_implied_up"] - gt1c["_unit_price"]).abs()
    arith_root = {
        "total_diff_gt_0_01": len(gt1c),
        "explained_by_2dec_rounding_le_0_0051": int((gt1c["_up_err"] <= 0.0051).sum()),
        "unit_price_zero_with_positive_tp": int((gt1c["_unit_price"] == 0).sum()),
        "unexplained_nonzero_up_gt_0_01": int(
            ((gt1c["_up_err"] > 0.0101) & (gt1c["_unit_price"] != 0)).sum()
        ),
    }

    # 2. Excel scientific notation PO numbers
    sci = df[
        df["Purchase Order Number"].str.contains(
            r"^\d+(?:\.\d+)?[eE]\+\d+$", regex=True
        )
    ]
    sci_summary = {
        "rows": len(sci),
        "distinct_po_strings": int(sci["Purchase Order Number"].nunique()),
        "by_department": sci["Department Name"].value_counts().to_dict(),
    }

    # 3. Family length 7 (trailing zero typo)
    f7 = df[df["Family"].str.len() == 7]
    family_len7 = {
        "rows": len(f7),
        "distinct_values": f7[["Family", "Family Title"]]
        .drop_duplicates()
        .to_dict(orient="records"),
    }

    # 4. Missing Supplier Code & placeholder/redacted suppliers
    ms = df[df["Supplier Code"].str.strip() == ""]
    unk = df[df["Supplier Code"] == "0"]
    conf = df[df["Supplier Code"] == "1018638"]
    supplier_placeholders = {
        "missing_supplier_code": {
            "rows": len(ms),
            "net_spend": round(float(ms["_total_price"].sum(skipna=True)), 2),
            "fiscal_years": ms["Fiscal Year"].value_counts().to_dict(),
        },
        "code_0_unknown": {
            "rows": len(unk),
            "distinct_dept_po": int(unk["_dept_po"].nunique()),
            "net_spend": round(float(unk["_total_price"].sum(skipna=True)), 2),
        },
        "code_1018638_confidential": {
            "rows": len(conf),
            "distinct_dept_po": int(conf["_dept_po"].nunique()),
            "net_spend": round(float(conf["_total_price"].sum(skipna=True)), 2),
        },
    }

    # 5. All 4 POs with net spend < -$0.01
    po_sums = df.groupby("_dept_po")["_total_price"].sum()
    neg_pos = po_sums[po_sums < -0.01]
    neg_po_details = []
    for k, v in neg_pos.items():
        s = df[df["_dept_po"] == k]
        pos_sum = float(s.loc[s["_total_price"] > 0, "_total_price"].sum())
        neg_sum = float(s.loc[s["_total_price"] < 0, "_total_price"].sum())
        neg_po_details.append(
            {
                "department": s["Department Name"].iloc[0],
                "po_number": s["Purchase Order Number"].iloc[0],
                "rows": len(s),
                "pos_sum": round(pos_sum, 2),
                "neg_sum": round(neg_sum, 2),
                "net_sum": round(float(v), 2),
                "abs_neg_over_pos_ratio": round(abs(neg_sum) / pos_sum, 4)
                if pos_sum
                else None,
            }
        )

    # 6. Normalized UNSPSC != first 8 chars of Classification Codes
    cc = df["Classification Codes"].str.strip()
    nu = df["Normalized UNSPSC"].str.strip()
    diff_nu = df[(cc != "") & (nu != "") & (cc.str[:8] != nu)]
    nu_diff_rows = diff_nu[
        [
            "Department Name",
            "Purchase Order Number",
            "Classification Codes",
            "Normalized UNSPSC",
            "Commodity Title",
        ]
    ].to_dict(orient="records")

    # 7. Location coordinate bounds
    loc = df["Location"].str.strip()
    coords = loc.str.extract(r"\((-?\d+\.\d+),\s*(-?\d+\.\d+)\)")
    lat = pd.to_numeric(coords[0], errors="coerce")
    lon = pd.to_numeric(coords[1], errors="coerce")
    valid_c = lat.notna() & lon.notna()
    loc_bounds = {
        "rows_with_coords": int(valid_c.sum()),
        "lat_min": float(lat.min()),
        "lat_max": float(lat.max()),
        "lon_min": float(lon.min()),
        "lon_max": float(lon.max()),
        "zero_zero_coords": int(((lat == 0) & (lon == 0)).sum()),
    }

    # 8. Zero-dollar rows & 1 positive Qty/UP -> $0.00 TP row
    zero_tp = df[df["_total_price"] == 0]
    weird_zero = df[
        (df["_quantity"] > 0) & (df["_unit_price"] > 0) & (df["_total_price"] == 0)
    ]
    zero_summary = {
        "total_zero_tp_rows": len(zero_tp),
        "top_5_items": zero_tp["Item Name"].value_counts().head(5).to_dict(),
        "top_5_departments": zero_tp["Department Name"]
        .value_counts()
        .head(5)
        .to_dict(),
        "pos_qty_pos_up_zero_tp_rows": weird_zero[
            [
                "Creation Date",
                "Department Name",
                "Purchase Order Number",
                "Item Name",
                "Quantity",
                "Unit Price",
                "Total Price",
            ]
        ].to_dict(orient="records"),
    }

    # 9. DHCS share of peak quarters
    cd = df["_creation_date"]
    fq = df["Fiscal Year"] + " Q" + (((cd.dt.month - 7) % 12) // 3 + 1).astype(str)
    peak_q_dhcs = {}
    for q_lbl in ["2014-2015 Q4", "2012-2013 Q3"]:
        qsub = df[fq == q_lbl]
        qdhcs = qsub[qsub["Department Name"] == "Health Care Services, Department of"]
        tot = float(qsub["_total_price"].sum(skipna=True))
        dtot = float(qdhcs["_total_price"].sum(skipna=True))
        peak_q_dhcs[q_lbl] = {
            "quarter_net_spend": round(tot, 2),
            "dhcs_net_spend": round(dtot, 2),
            "dhcs_share_pct": round(dtot / tot * 100, 2) if tot else 0.0,
        }

    return {
        "arithmetic_root_cause": arith_root,
        "scientific_notation_pos": sci_summary,
        "family_len7_typo": family_len7,
        "supplier_placeholders": supplier_placeholders,
        "negative_net_pos": neg_po_details,
        "nu_ne_first8_cc": nu_diff_rows,
        "location_coordinate_bounds": loc_bounds,
        "zero_dollar_lines": zero_summary,
        "peak_quarters_dhcs_share": peak_q_dhcs,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Forensic edge-case checks.")
    parser.add_argument("--output-json", type=Path, default=None)
    args = parser.parse_args()

    res = run_forensic_checks()
    print("=== FORENSIC CHECKS SUMMARY ===")
    print("Arithmetic root cause:", res["arithmetic_root_cause"])
    print("Scientific notation POs:", res["scientific_notation_pos"])
    print("Family len-7 typo:", res["family_len7_typo"])
    print("Supplier placeholders:", res["supplier_placeholders"])
    print("Negative-net POs:", res["negative_net_pos"])
    print("Peak quarters DHCS share:", res["peak_quarters_dhcs_share"])

    if args.output_json:
        save_json(res, args.output_json)
        print(f"\nSaved full JSON report to {args.output_json}")


if __name__ == "__main__":
    main()

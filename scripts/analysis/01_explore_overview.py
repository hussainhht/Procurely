"""Script 01: Complete Dataset Overview, Structure, Identifiers & Granularity."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from common import (
    CSV_PATH,
    PDF_DOCUMENTED_COLUMNS,
    load_raw_df,
    save_json,
)


def analyze_overview() -> dict:
    file_size = CSV_PATH.stat().st_size
    with open(CSV_PATH, "rb") as f:
        head_bytes = f.read(1024)
        has_bom = head_bytes.startswith(b"\xef\xbb\xbf")
        crlf_count = head_bytes.count(b"\r\n")
        lf_count = head_bytes.count(b"\n")

    # Count physical lines vs logical CSV rows
    with open(CSV_PATH, "rb") as f:
        physical_lines = sum(1 for _ in f)

    df = load_raw_df()
    n_rows, n_cols = df.shape
    cols = list(df.columns)

    in_csv_not_pdf = [c for c in cols if c not in PDF_DOCUMENTED_COLUMNS]
    in_pdf_not_csv = [c for c in PDF_DOCUMENTED_COLUMNS if c not in cols]

    # Per-column profiling
    col_profiles = []
    for col in cols:
        s = df[col]
        empty_exact = int((s == "").sum())
        whitespace_only = int(((s != "") & (s.str.strip() == "")).sum())
        non_empty_mask = s.str.strip() != ""
        non_empty = int(non_empty_mask.sum())
        non_empty_series = s[non_empty_mask]
        nunique = int(non_empty_series.nunique())
        lengths = non_empty_series.str.len()
        has_newlines = int(non_empty_series.str.contains(r"[\r\n]", regex=True).sum())
        samples = list(non_empty_series.value_counts().head(5).items())
        col_profiles.append(
            {
                "column": col,
                "documented_in_pdf": col in PDF_DOCUMENTED_COLUMNS,
                "non_empty_count": non_empty,
                "empty_count": empty_exact,
                "whitespace_only_count": whitespace_only,
                "missing_pct": round((empty_exact + whitespace_only) / n_rows * 100, 4),
                "unique_non_empty": nunique,
                "min_len": int(lengths.min()) if non_empty else 0,
                "max_len": int(lengths.max()) if non_empty else 0,
                "rows_with_newlines": has_newlines,
                "top_5_values": [
                    {"value": str(v), "count": int(c)} for v, c in samples
                ],
            }
        )

    # Candidate identifier & granularity analysis
    id_candidates = [
        ("Purchase Order Number", ["Purchase Order Number"]),
        ("Requisition Number", ["Requisition Number"]),
        ("Department + PO Number", ["Department Name", "Purchase Order Number"]),
        (
            "Department + PO Number + Creation Date",
            ["Department Name", "Purchase Order Number", "Creation Date"],
        ),
        (
            "Department + PO Number + Supplier Code",
            ["Department Name", "Purchase Order Number", "Supplier Code"],
        ),
        (
            "Department + PO Number + Creation Date + Supplier Code",
            [
                "Department Name",
                "Purchase Order Number",
                "Creation Date",
                "Supplier Code",
            ],
        ),
        (
            "Department + PO Number + Requisition Number",
            ["Department Name", "Purchase Order Number", "Requisition Number"],
        ),
        (
            "Department + PO Number + Fiscal Year",
            ["Department Name", "Purchase Order Number", "Fiscal Year"],
        ),
        ("All 31 Columns (exact row uniqueness)", cols),
    ]

    key_stats = []
    for label, key_cols in id_candidates:
        if len(key_cols) == 1:
            c = key_cols[0]
            non_empty = df[df[c].str.strip() != ""]
            n_unique = int(non_empty[c].nunique())
            n_non_empty = len(non_empty)
            dup_rows = n_non_empty - n_unique
        else:
            # Count distinct tuples across all rows
            n_non_empty = n_rows
            n_unique = int(df.groupby(key_cols, sort=False).ngroups)
            dup_rows = n_rows - n_unique
        key_stats.append(
            {
                "key": label,
                "columns": key_cols,
                "rows_evaluated": n_non_empty,
                "distinct_values": n_unique,
                "excess_rows": dup_rows,
                "uniqueness_ratio_pct": round(n_unique / n_non_empty * 100, 4)
                if n_non_empty
                else 0.0,
            }
        )

    # Multi-row PO structure analysis
    po_dept_sizes = df.groupby(
        ["Department Name", "Purchase Order Number"], sort=False
    ).size()
    po_only_sizes = df.groupby("Purchase Order Number", sort=False).size()

    # Check same PO Number across multiple departments
    depts_per_po = df.groupby("Purchase Order Number", sort=False)[
        "Department Name"
    ].nunique()
    po_multi_dept_count = int((depts_per_po > 1).sum())
    po_multi_dept_examples = []
    for po in depts_per_po[depts_per_po > 1].head(10).index:
        sub = df[df["Purchase Order Number"] == po]
        po_multi_dept_examples.append(
            {
                "po_number": po,
                "departments": sorted(sub["Department Name"].unique().tolist()),
                "row_count": int(len(sub)),
            }
        )

    # Check within (Department Name, Purchase Order Number) whether header fields vary
    dept_po_groups = df.groupby(
        ["Department Name", "Purchase Order Number"], sort=False
    )
    header_cols = [
        "Creation Date",
        "Purchase Date",
        "Fiscal Year",
        "LPA Number",
        "Requisition Number",
        "Acquisition Type",
        "Sub-Acquisition Type",
        "Acquisition Method",
        "Sub-Acquisition Method",
        "Supplier Code",
        "Supplier Name",
        "CalCard",
        "Normalized UNSPSC",
    ]
    header_variation = {}
    multi_row_dept_po = int((po_dept_sizes > 1).sum())
    for hcol in header_cols:
        nunq = dept_po_groups[hcol].nunique()
        header_variation[hcol] = {
            "dept_po_groups_with_gt1_value": int((nunq > 1).sum()),
            "max_distinct_values_in_one_dept_po": int(nunq.max()),
        }

    # Distribution of rows per (Department Name, Purchase Order Number)
    size_dist = po_dept_sizes.value_counts().sort_index()
    rows_per_po_summary = {
        "total_dept_po_groups": int(len(po_dept_sizes)),
        "single_row_dept_po": int((po_dept_sizes == 1).sum()),
        "multi_row_dept_po": multi_row_dept_po,
        "pct_multi_row_dept_po": round(
            multi_row_dept_po / len(po_dept_sizes) * 100, 4
        ),
        "mean_rows_per_dept_po": round(float(po_dept_sizes.mean()), 4),
        "median_rows_per_dept_po": float(po_dept_sizes.median()),
        "p90_rows_per_dept_po": float(po_dept_sizes.quantile(0.90)),
        "p99_rows_per_dept_po": float(po_dept_sizes.quantile(0.99)),
        "max_rows_per_dept_po": int(po_dept_sizes.max()),
        "top_10_largest_dept_po": [
            {
                "department": k[0],
                "po_number": k[1],
                "row_count": int(v),
            }
            for k, v in po_dept_sizes.nlargest(10).items()
        ],
        "bucket_counts": {
            "1_row": int((po_dept_sizes == 1).sum()),
            "2_to_5_rows": int(((po_dept_sizes >= 2) & (po_dept_sizes <= 5)).sum()),
            "6_to_10_rows": int(((po_dept_sizes >= 6) & (po_dept_sizes <= 10)).sum()),
            "11_to_50_rows": int(((po_dept_sizes >= 11) & (po_dept_sizes <= 50)).sum()),
            "51_to_100_rows": int(((po_dept_sizes >= 51) & (po_dept_sizes <= 100)).sum()),
            "gt_100_rows": int((po_dept_sizes > 100).sum()),
        },
        "po_only_distinct_count": int(len(po_only_sizes)),
        "po_only_max_rows": int(po_only_sizes.max()),
    }

    return {
        "file_metadata": {
            "csv_path": str(CSV_PATH.name),
            "file_size_bytes": file_size,
            "file_size_mb": round(file_size / (1024 * 1024), 2),
            "has_utf8_bom": has_bom,
            "line_ending_sample_crlf": crlf_count,
            "line_ending_sample_lf": lf_count,
            "physical_line_count": physical_lines,
            "logical_data_rows": n_rows,
            "column_count": n_cols,
            "in_csv_not_in_pdf_dictionary": in_csv_not_pdf,
            "in_pdf_dictionary_not_in_csv": in_pdf_not_csv,
        },
        "column_profiles": col_profiles,
        "identifier_candidates": key_stats,
        "cross_department_po_collision": {
            "po_numbers_shared_across_departments": po_multi_dept_count,
            "examples": po_multi_dept_examples,
        },
        "dept_po_granularity": rows_per_po_summary,
        "dept_po_header_variation": header_variation,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Dataset overview analysis.")
    parser.add_argument("--output-json", type=Path, default=None)
    args = parser.parse_args()

    res = analyze_overview()
    fm = res["file_metadata"]
    print("=== DATASET OVERVIEW ===")
    print(
        f"File: {fm['csv_path']} | Size: {fm['file_size_mb']} MB ({fm['file_size_bytes']:,} bytes)"
    )
    print(
        f"Logical rows: {fm['logical_data_rows']:,} | Physical lines: {fm['physical_line_count']:,} | Columns: {fm['column_count']}"
    )
    print(f"In CSV but NOT in PDF dictionary: {fm['in_csv_not_in_pdf_dictionary']}")
    print(f"In PDF dictionary but NOT in CSV: {fm['in_pdf_dictionary_not_in_csv']}")
    print("\n--- Identifier Candidates ---")
    for k in res["identifier_candidates"]:
        print(
            f"  {k['key']:55s}: {k['distinct_values']:>9,} distinct / {k['rows_evaluated']:>9,} rows ({k['uniqueness_ratio_pct']:.2f}%)"
        )
    print("\n--- Cross-Department PO Collisions ---")
    print(
        f"  PO Numbers shared across >1 department: {res['cross_department_po_collision']['po_numbers_shared_across_departments']:,}"
    )
    print("\n--- Dept + PO Granularity ---")
    g = res["dept_po_granularity"]
    print(
        f"  Total (Dept, PO) groups: {g['total_dept_po_groups']:,} | Single-row: {g['single_row_dept_po']:,} | Multi-row: {g['multi_row_dept_po']:,} ({g['pct_multi_row_dept_po']}%)"
    )
    print(
        f"  Rows/PO: mean={g['mean_rows_per_dept_po']}, median={g['median_rows_per_dept_po']}, p90={g['p90_rows_per_dept_po']}, p99={g['p99_rows_per_dept_po']}, max={g['max_rows_per_dept_po']}"
    )
    print("\n--- Header Variation within (Dept, PO) ---")
    for col, hv in res["dept_po_header_variation"].items():
        print(
            f"  {col:25s}: {hv['dept_po_groups_with_gt1_value']:>7,} groups have >1 value (max={hv['max_distinct_values_in_one_dept_po']})"
        )

    if args.output_json:
        save_json(res, args.output_json)
        print(f"\nSaved full JSON report to {args.output_json}")


if __name__ == "__main__":
    main()

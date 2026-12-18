# 01 — Dataset Overview

> **Reproducibility:** All counts and structural metrics in this document were computed on the complete raw CSV (`archive/PURCHASE ORDER DATA EXTRACT 2012-2015_0.csv`) using [`scripts/analysis/01_explore_overview.py`](../../scripts/analysis/01_explore_overview.py). The raw dataset was read strictly as strings (`dtype=str`, `keep_default_na=False`) without modifying or deleting any source file.

---

## 1. Source Files & Inventory

| File | Location | Size | Role |
|---|---|---:|---|
| Primary Dataset CSV | `archive/PURCHASE ORDER DATA EXTRACT 2012-2015_0.csv` | 163,414,906 bytes (155.84 MB) | Complete State of California DGS purchase order extract |
| Official Data Dictionary | `archive/DGS PURCHASING DATA DICTIONARY.pdf` | 65,373 bytes (1 page) | Official field definitions for 29 of 31 CSV columns |
| Acquisition Methods Reference | `archive/Purchase_Order_Data_Extract__2012-2015_Acquistion_Methods.docx` | 32,074 bytes (21 methods table) | Statutory and policy descriptions of California procurement methods |

---

## 2. File Structure & Dimensions (Verified Facts)

- **Encoding:** UTF-8 without BOM (`has_utf8_bom = false`).
- **Logical Data Rows:** **346,018** records (excluding the 1 header row).
- **Physical File Lines:** **919,734** lines (~2.66× the logical row count).
  - *Why:* Multi-line quoted CSV fields contain embedded newline characters (`\n`), specifically:
    - `Location`: **275,908** rows contain an embedded newline (100% of non-empty `Location` values, e.g., `"95841\n(38.662263, -121.346136)"`).
    - `Classification Codes`: **58,848** rows contain newline-delimited UNSPSC codes.
    - `Item Description`: **41,146** rows contain embedded newlines.
    - `Item Name`: **26** rows contain embedded newlines.
  - *Engineering implication:* Standard RFC 4180 CSV parsers (`csv.reader`, `pandas.read_csv`) must be used; line-oriented tools (`wc -l`, naive `split('\n')`) will break records.
- **Columns:** **31** columns in the CSV vs. **29** columns documented in `DGS PURCHASING DATA DICTIONARY.pdf`.
  - **Undocumented in PDF (2 columns):** `Segment Title` (col 30) and `Location` (col 31).
  - **In PDF but absent from CSV (0 columns):** None.
- **Temporal Coverage (`Creation Date`):** `2012-07-02` through `2015-06-30` (1,015 distinct creation dates), spanning **3 complete State of California Fiscal Years**:
  - `2012-2013`: **108,845** rows (31.46%)
  - `2013-2014`: **120,636** rows (34.86%)
  - `2014-2015`: **116,537** rows (33.68%)

---

## 3. Column Inventory & Raw Profiling

All 31 columns are stored as text in the CSV. Missingness below counts exact empty strings (`""`); **0** whitespace-only strings were found in any column.

| # | Column Name | In PDF | Non-Empty | Missing | Missing % | Distinct | Raw Format / Notes |
|---:|---|:---:|---:|---:|---:|---:|---|
| 1 | `Creation Date` | Yes | 346,018 | 0 | 0.00% | 1,015 | `MM/DD/YYYY` (len 10) |
| 2 | `Purchase Date` | Yes | 328,582 | 17,436 | 5.04% | 2,268 | `MM/DD/YYYY` (26 invalid, wide typos) |
| 3 | `Fiscal Year` | Yes | 346,018 | 0 | 0.00% | 3 | `YYYY-YYYY` (`2012-2013`, `2013-2014`, `2014-2015`) |
| 4 | `LPA Number` | Yes | 92,345 | 253,673 | 73.31% | 1,420 | Contract identifier; populated iff LPA method |
| 5 | `Purchase Order Number` | Yes | 346,018 | 0 | 0.00% | 200,533 | Alphanumeric string (len 1–32); NOT globally unique |
| 6 | `Requisition Number` | Yes | 14,369 | 331,649 | 95.85% | 5,997 | Sparse; equals `Purchase Order Number` in 94.29% of populated rows |
| 7 | `Acquisition Type` | Yes | 346,018 | 0 | 0.00% | 5 | Includes `IT Telecommunications` (omitted from PDF) |
| 8 | `Sub-Acquisition Type` | Yes | 68,337 | 277,681 | 80.25% | 25 | Populated mainly for `NON-IT Services` |
| 9 | `Acquisition Method` | Yes | 346,018 | 0 | 0.00% | 20 | Uses abbreviations (`CMAS`, `NCB`, `WSCA/Coop`, etc.) |
| 10 | `Sub-Acquisition Method` | Yes | 30,896 | 315,122 | 91.07% | 16 | Populated only for `State Programs` and `NCB` |
| 11 | `Department Name` | Yes | 346,018 | 0 | 0.00% | 111 | Normalized, inverted format (`<Name>, Department of`) |
| 12 | `Supplier Code` | Yes | 345,982 | 36 | 0.01% | 25,239 | Numeric-like code; strictly 1-to-1 with `Supplier Name` |
| 13 | `Supplier Name` | Yes | 345,982 | 36 | 0.01% | 24,732 | Free-text registration name; 438 names span >1 code |
| 14 | `Supplier Qualifications` | Yes | 141,745 | 204,273 | 59.04% | 278 | Space-delimited multi-value tokens (16 distinct tokens) |
| 15 | `Supplier Zip Code` | Yes | 275,908 | 70,110 | 20.26% | 3,993 | 5-digit, ZIP+4, stripped leading zeros, Canadian/non-US |
| 16 | `CalCard` | Yes | 346,018 | 0 | 0.00% | 2 | `NO` (340,646) / `YES` (5,372) |
| 17 | `Item Name` | Yes | 345,988 | 30 | 0.01% | 180,031 | Free-text short item label (len 1–101; 26 multiline) |
| 18 | `Item Description` | Yes | 345,973 | 45 | 0.01% | 219,512 | Free-text description (len 1–3,380; 41,146 multiline) |
| 19 | `Quantity` | Yes | 345,988 | 30 | 0.01% | 6,131 | Decimal string (2,397 non-integer rows, e.g., `4.5`) |
| 20 | `Unit Price` | Yes | 345,988 | 30 | 0.01% | 128,167 | Currency string (`$X.XX` or `$-X.XX`, no commas) |
| 21 | `Total Price` | Yes | 345,988 | 30 | 0.01% | 150,305 | Currency string (`$X.XX` or `$-X.XX`, no commas) |
| 22 | `Classification Codes` | Yes | 345,001 | 1,017 | 0.29% | 46,049 | One or more UNSPSC codes separated by `\n` (max len 255) |
| 23 | `Normalized UNSPSC` | Yes | 345,001 | 1,017 | 0.29% | 13,553 | Usually first 8 digits of `Classification Codes` |
| 24 | `Commodity Title` | Yes | 342,723 | 3,295 | 0.95% | 13,220 | UNSPSC v.14 commodity title (2,278 unmapped codes) |
| 25 | `Class` | Yes | 342,723 | 3,295 | 0.95% | 2,363 | 8-digit class code (`XXXXXX00`) |
| 26 | `Class Title` | Yes | 342,723 | 3,295 | 0.95% | 2,360 | UNSPSC v.14 class title |
| 27 | `Family` | Yes | 342,723 | 3,295 | 0.95% | 409 | 8-digit family code (`XXXX0000`; 28 rows 7-digit typo) |
| 28 | `Family Title` | Yes | 342,723 | 3,295 | 0.95% | 411 | UNSPSC v.14 family title |
| 29 | `Segment` | Yes | 342,723 | 3,295 | 0.95% | 56 | 8-digit segment code (`XX000000`) |
| 30 | `Segment Title` | **No** | 342,723 | 3,295 | 0.95% | 56 | UNSPSC v.14 segment title (omitted from PDF) |
| 31 | `Location` | **No** | 275,908 | 70,110 | 20.26% | 3,993 | `"<ZIP>\n(<lat>, <lon>)"` (omitted from PDF) |

---

## 4. What Each Row Represents (Granularity Analysis)

**Verified Fact:** Each row in the CSV represents a **Purchase Order Line Item** (not a Purchase Order header), with header-level attributes (Department, PO Number, Creation Date, Supplier, Acquisition Method, LPA Number) denormalized onto every line item.

Empirical proof across all 346,018 rows:
1. **Multi-line Purchase Orders:** Grouping by `(Department Name, Purchase Order Number)` yields **204,002** distinct purchase orders across **346,018** rows (mean **1.6962** rows/PO, median **1.0**, P90 **2.0**, P99 **13.0**, max **601** rows on Department of Water Resources PO `4500211314`).
   - Single-row POs: **171,303** (83.97% of POs)
   - Multi-row POs: **32,699** (16.03% of POs, accounting for **174,715** rows = 50.49% of all rows!)
     - 2–5 rows: 25,256 POs
     - 6–10 rows: 4,634 POs
     - 11–50 rows: 2,687 POs
     - 51–100 rows: 81 POs
     - >100 rows: 41 POs (dominated by Department of Water Resources fleet/supply POs)
2. **Line-item-specific fields vary within a PO:** Among the 32,699 multi-row `(Department Name, Purchase Order Number)` groups, **14,657** (44.82%) contain more than one distinct `Normalized UNSPSC` code (up to 123 distinct codes on a single PO), along with distinct `Item Name`, `Item Description`, `Quantity`, `Unit Price`, and `Total Price` values.
3. **Header-level stability within `(Department Name, Purchase Order Number)`:**
   - `Fiscal Year`: **0** of 204,002 groups have >1 value (100.00% consistent).
   - `Creation Date`: only **76** groups (0.037%) have >1 value (mostly PO amendments entered on a later date or Excel-corrupted PO numbers).
   - `Supplier Code` / `Supplier Name`: only **78** groups (0.038%) have >1 value — driven almost entirely by Excel scientific-notation / truncated numeric PO collisions (see Section 5 and [`03-data-quality.md`](./03-data-quality.md)).
   - `CalCard`: only **4** groups have >1 value.

---

## 5. Candidate Identifiers & Entity Relationships

### 5.1 Uniqueness Evaluation Across All 346,018 Rows

| Candidate Key | Rows Evaluated | Distinct Values | Excess Rows | Uniqueness Ratio |
|---|---:|---:|---:|---:|
| `Purchase Order Number` | 346,018 | 200,533 | 145,485 | 57.95% |
| `Requisition Number` (non-empty only) | 14,369 | 5,997 | 8,372 | 41.74% |
| `(Department Name, Purchase Order Number)` | 346,018 | **204,002** | 142,016 | 58.96% |
| `(Department Name, Purchase Order Number, Fiscal Year)` | 346,018 | **204,002** | 142,016 | 58.96% |
| `(Department Name, Purchase Order Number, Creation Date)` | 346,018 | 204,089 | 141,929 | 58.98% |
| `(Department Name, Purchase Order Number, Supplier Code)` | 346,018 | 204,157 | 141,861 | 59.00% |
| `(Department Name, Purchase Order Number, Creation Date, Supplier Code)` | 346,018 | 204,225 | 141,793 | 59.02% |
| All 31 columns (exact row) | 346,018 | 343,934 | 2,084 | 99.40% |

### 5.2 Key Structural Relationships (Verified Facts)

1. **No Natural Row Primary Key Exists:** Even across all 31 columns, **2,084** excess exact duplicate rows exist (`346,018 - 343,934 = 2,084`). Therefore, MongoDB must assign a synthetic identifier (`_id` / `source_row_number`).
2. **Cross-Department PO Number Collisions:** **2,966** `Purchase Order Number` strings are shared by 2 or more departments (e.g., SAP-generated `4500198175` used by both *Corrections and Rehabilitation* and *Water Resources*; short ID `986` used by 3 departments). This quantitatively confirms the PDF Data Dictionary warning: *"numbers are not unique, different departments can have same purchase order number"*.
3. **Composite PO Key:** `(Department Name, Purchase Order Number)` yields **204,002** distinct orders and is 100% consistent with `Fiscal Year` (adding `Fiscal Year` adds 0 distinct groups). A tiny residual of **78** `(Department Name, Purchase Order Number)` pairs span multiple suppliers — primarily due to Excel numeric truncation/scientific notation (`17000000000000`, `8.26e+014`, `1.7e+014`, `201500000000`, etc.) colliding distinct orders within 4 departments.
4. **Supplier Functional Dependency:** `Supplier Code -> Supplier Name` is **100% functional** (0 codes map to >1 name across 25,239 distinct codes). The reverse is NOT functional: **438** raw `Supplier Name` strings (and **648** case-insensitive names) map to multiple `Supplier Code` values.
5. **UNSPSC Hierarchy Dependency:** Whenever `Commodity Title` is populated (**342,723** rows), `Class`, `Class Title`, `Family`, `Family Title`, `Segment`, and `Segment Title` are **100% co-populated** with **0** prefix mismatches against the 8-digit `Normalized UNSPSC`.
6. **Contract Spend (LPA) Partition:** Every single one of the 20 `Acquisition Method` values is **either 100% LPA-populated** (7 methods, 92,345 rows) **or 0% LPA-populated** (13 methods, 253,673 rows).
7. **Location ↔ Supplier Zip Code 1-to-1 Presence:** `Location` and `Supplier Zip Code` have identical non-empty counts (**275,908** rows) and identical distinct counts (**3,993**); `Location` is a geocoded enrichment of `Supplier Zip Code` (with coordinates present for 272,706 of those 275,908 rows).

---

## 6. Summary of Facts vs. Recommendations vs. Uncertainties

- **Verified Facts:** 346,018 line-item rows across 31 columns, 204,002 `(Department Name, Purchase Order Number)` groups, 111 departments, 25,239 supplier codes, 3 full fiscal years (FY 2012-2013 to FY 2014-2015), 2 columns undocumented in the official PDF.
- **Recommendations:** Use a line-item-grain MongoDB collection with a composite PO key `(department_name, purchase_order_number)` for order-level counts, and preserve `source_row_number` for full traceability back to the raw CSV.
- **Uncertainties:** Whether the 2,084 exact duplicate rows represent legitimate repeated identical line items on a PO (e.g., 25 identical line entries for different delivery sites on CAL FIRE PO `CF140541`) versus ETL export duplication cannot be confirmed from the CSV alone without source eSCPRS line-item sequence numbers (see [`03-data-quality.md`](./03-data-quality.md) and [`05-business-rules.md`](./05-business-rules.md)).

# Procurely — Phase 1 Exploratory Data Analysis Summary

> **Scope:** Complete exploratory data analysis, data quality audit, statistical profiling, business rule definition, MongoDB schema design, preprocessing plan, and ground-truth evaluation baseline for the State of California Department of General Services (DGS) Procurement Dataset (FY 2012-2013 through FY 2014-2015).
> **Status:** Phase 1 Complete — **Ready for Review** before Phase 2 (Data Ingestion, Backend, Agent & Frontend Implementation).

---

## 1. Executive Snapshot (Verified Facts)

- **Dataset Scale:** **346,018** logical line-item rows (919,734 physical lines due to embedded newlines in quoted fields) × **31** columns (`155.84 MB` UTF-8 CSV).
- **Granularity:** Each row is a **Purchase Order Line Item**, rolling up to **204,002** distinct Purchase Orders keyed by `(Department Name, Purchase Order Number)` across **111** California departments and **25,239** supplier codes.
- **Temporal Scope:** Exactly **3 full California Fiscal Years** (`2012-2013`, `2013-2014`, `2014-2015`) spanning `Creation Date` `2012-07-02` to `2015-06-30` (**0** missing creation dates, **0** fiscal-year mismatches).
- **Total Procurement Spend:** **$151,243,580,498.20** net (`$151.42B` positive lines minus `$171.78M` across `1,438` negative amendment/credit lines).
- **Extreme Concentration:**
  - `NON-IT Services` drives **92.98%** of spend (`$140.63B`) on `19.76%` of rows, while `NON-IT Goods` drives **62.16%** of rows (`215,083`) on `3.02%` of spend.
  - `Health Care Services, Department of` alone represents **65.96%** of total spend (`$99.76B`) across just `0.83%` of rows (`1,636` POs).
  - Peak spending quarter: **`FY 2014-2015 Q4` (`Calendar 2015-Q2`, Apr–Jun 2015)** at **`$28,804,820,727.65`**.
  - Strong fiscal year-end seasonality: Fiscal Q4 (Apr–Jun) generates ~32–34% of annual PO volume every year.

---

## 2. Most Critical Findings Shaping Phase 2 Architecture

1. **Composite PO Key Is Mandatory (`BR-01`):** **2,966** `Purchase Order Number` strings are reused across different departments. Counting `Purchase Order Number` alone undercounts orders by 3,469 (`200,533` vs. `204,002`); counting rows overcounts by +69.6% (`346,018`). Pre-computing `po_key = "<department_name>||<purchase_order_number>"` eliminates this error class for the AI agent.
2. **Always Use `Creation Date`, Never `Purchase Date` by Default (`BR-02`):** `Purchase Date` has `17,436` missing values (5.04%), `26` unparseable dates (`07/01/2511`, `12/10/6070`), `256` extreme year typos (`1911`–`2238`), and shifts `20.6%` of rows across quarters — flipping the `FR-11` highest-spending quarter from `$28.80B` (`2015-Q2`) to `$10.86B` (`2013-Q3`).
3. **`Total Price` Is Authoritative; Negative Lines Are Valid (`BR-04`):** Forensic verification proved **4,254 of 4,256** `Quantity × Unit Price ≠ Total Price` differences are 2-decimal rounding of `Unit Price` on high-volume fractional-cent items (plus 2 `$0.00` unit-price rows, **0** unexplained errors). Likewise, **100%** of the `1,438` negative rows belong to valid POs with positive lines (discounts, funding reductions, cancellations); all **4** POs with slightly negative net totals are cancellations where California sales tax (7.3%–8.5%) leaked into the reversal line.
4. **Documentation vs. CSV Discrepancies Resolved:**
   - **2 columns** (`Segment Title`, `Location`) are missing from the official PDF Data Dictionary.
   - **1 `Acquisition Type`** (`IT Telecommunications`, 147 rows) is missing from the PDF.
   - **8 `Acquisition Method` values** differ between the CSV (which stores abbreviations like `CMAS`, `NCB`, `WSCA/Coop`, `SB/DVBE Option`, `Special Category Request (SCR)`) and the DOCX full names.
   - **11 extra `Supplier Qualifications` tokens** appear beyond the 5 listed in the PDF (16 tokens total, including federal codes and 1 malformed token `DVBE12324`).
   - **100% deterministic LPA rule:** Every `Acquisition Method` is either 100% LPA (7 methods, 92,345 rows, `$4.00B`) or 0% LPA (13 methods, 253,673 rows, `$147.24B`).
5. **High-Impact Data Hygiene & Agent Guardrails:**
   - **657 rows** have Excel scientific-notation PO numbers (`8.26e+014`, `1.7e+014`) causing unrelated suppliers to collide.
   - Placeholder/redacted suppliers (`0 | Unknown` = `$2.99B`, rank #11; `1018638 | CONFIDENTIAL - Information Withheld` = `$169.48M`) must be flagged (`supplier.is_placeholder`) so the agent does not present `"Unknown"` as a real vendor.
   - **Exact duplicates** (`2,084` excess rows, `$59.68M`) appear largely to be multi-site identical PO lines missing a sequence/ship-to column; **retain and flag** rather than silently dropping.
   - **`Item Name` fragmentation** (`180,031` raw variants) means `FR-12` ("most frequently ordered line items") yields `MEDICAL SUPPLIES` (`3,839` rows) on normalized `Item Name` vs. `Gasoline or Petrol` (`12,776` rows) on standardized UNSPSC `Commodity Title`.

---

## 3. Deliverables Index

### Documentation (`docs/data-analysis/`)
- [`01-dataset-overview.md`](./01-dataset-overview.md) — File structure, dimensions, raw profiling, line-item granularity proof, and composite key evaluation.
- [`02-data-dictionary.md`](./02-data-dictionary.md) — Full 31-column dictionary reconciled against official DGS PDF & Acquisition Methods DOCX, plus all 16 qualification tokens.
- [`03-data-quality.md`](./03-data-quality.md) — Comprehensive audit distinguishing confirmed errors, valid business records, and ambiguous cases with forensic root-cause proofs.
- [`04-statistical-analysis.md`](./04-statistical-analysis.md) — Distributions, fiscal/calendar/monthly trends, department/supplier Pareto concentration, items, UNSPSC, LPA, CalCard, and geography.
- [`05-business-rules.md`](./05-business-rules.md) — Formal rules `BR-01` through `BR-08` covering PO identity, dates, fiscal vs. calendar quarters, net spend, item frequency, contract spend, and entity aliases.
- [`06-mongodb-schema.md`](./06-mongodb-schema.md) — Recommended single-collection (`purchase_order_lines`) BSON schema, derived helper fields, 11–12 targeted indexes, and read-only safety controls.
- [`07-preprocessing-plan.md`](./07-preprocessing-plan.md) — Non-destructive ETL cleaning rules for all 20 identified issues and automated post-import reconciliation assertions.
- [`08-benchmark-queries.md`](./08-benchmark-queries.md) — 20 independently computed Python ground-truth benchmark queries (`Q01`–`Q20`) across Simple, Filtered, Complex/Multi-Step, and Ambiguous/Guardrail tiers.

### Reusable Analysis Scripts (`scripts/analysis/`)
- [`scripts/analysis/common.py`](../../scripts/analysis/common.py) — Shared non-mutating CSV loader and strict currency/date parsers.
- [`scripts/analysis/01_explore_overview.py`](../../scripts/analysis/01_explore_overview.py) — File metadata, 31-column profiling, identifier uniqueness, and PO granularity.
- [`scripts/analysis/02_data_quality.py`](../../scripts/analysis/02_data_quality.py) — Missingness, duplicates, date typos, currency/negative checks, arithmetic audit, outliers, and reference checks.
- [`scripts/analysis/03_statistical_analysis.py`](../../scripts/analysis/03_statistical_analysis.py) — Distributions, temporal rollups, departments, suppliers, items, UNSPSC, and geographic analytics.
- [`scripts/analysis/04_business_rules_check.py`](../../scripts/analysis/04_business_rules_check.py) — Cross-tabs and ambiguity checks (LPA vs. methods, negative PO net outcomes, date selection sensitivity, multi-supplier collisions).
- [`scripts/analysis/04b_forensic_checks.py`](../../scripts/analysis/04b_forensic_checks.py) — Root-cause verification (2-decimal rounding proof, Excel scientific-notation POs, tax-included negative cancellations, 7-digit Family typo).
- [`scripts/analysis/05_benchmark_queries.py`](../../scripts/analysis/05_benchmark_queries.py) — Reproducible calculation of all 20 ground-truth benchmark queries.
- [`scripts/analysis/run_all.py`](../../scripts/analysis/run_all.py) — Single-command runner for the full Phase 1 analysis suite.

---

## 4. Open Decisions for User Review Before Phase 2

1. **Numeric BSON Type for Currency (`total_price`, `unit_price`):** Proceed with **`Double` (`float64`)** (simpler Python/FastAPI/JSON ergonomics, `<$0.0001` float drift across 346k rows) or use **`Decimal128`** (strict fixed-point decimal with custom JSON encoder)?
2. **Exact Duplicates (`2,084` excess rows, `$59.68M`):** Confirm keeping all **346,018** rows with `data_quality.is_exact_duplicate_occurrence` flags (recommended) rather than deduplicating on import.
3. **Medi-Cal Multi-Amendment Totals:** Confirm summing `total_price` as reported (default) while instructing the AI agent to disclose DHCS/Medi-Cal dominance when answering macro spending questions.
4. **Tech Stack Confirmation for Phase 2:** Once Phase 1 is approved, please confirm your preferred Python backend framework (e.g., FastAPI), LLM provider/model, agentic framework (e.g., LangGraph), and frontend stack (e.g., React + Vite + TypeScript) so we can proceed to Phase 2 design and implementation.

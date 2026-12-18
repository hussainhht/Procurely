# 05 — Business Rules & Semantic Definitions

> **Purpose:** Establish unambiguous, data-grounded rules that govern how Procurely's future MongoDB queries and AI agent interpret "orders", "spending", "time periods", "frequently ordered items", and "contract spend". Every rule below cites verified evidence from [`scripts/analysis/04_business_rules_check.py`](../../scripts/analysis/04_business_rules_check.py) and official DGS documentation.

---

## 1. Purchase Orders vs. Line Items

### Verified Fact
- **1 CSV Row = 1 Purchase Order Line Item** (`346,018` rows).
- **1 Purchase Order = 1 or more line items** (`204,002` distinct `(Department Name, Purchase Order Number)` pairs; 16.03% of POs have multiple lines, accounting for 50.49% of all rows).

### Recommended Business Rule — Order Identifier (`BR-01`)
- **Canonical Purchase Order Identifier:** Composite key **`(department_name, purchase_order_number)`** (pre-computed as a single indexed string field `po_key = "<department_name>||<purchase_order_number>"` in MongoDB).
- **Why NOT `Purchase Order Number` alone:** **2,966** PO numbers are shared by 2 or more departments (per PDF Data Dictionary and empirical verification), causing naive `distinct("purchase_order_number")` to **undercount total orders by 3,469** (`200,533` vs. `204,002`).
- **Why NOT raw document count (`countDocuments()`):** Counting rows overcounts orders by **+69.6%** (`346,018` vs. `204,002`), and severely distorts departments with long multi-line POs (e.g., *Department of Water Resources* has 28,331 rows across only 3,918 POs — 7.23 lines/PO!).
- **Known Residual Limitation (Uncertainty):** **78** `(Department Name, Purchase Order Number)` groups span multiple suppliers due to Excel scientific-notation/truncation collisions in 4 departments (e.g., `17000000000000` with 28 suppliers, `8.26e+014` with 17 suppliers). Adding `supplier_code` and `creation_date` raises distinct groups by only **223** (`204,225` vs. `204,002`, a **0.109%** difference), while risking splitting legitimate amended POs whose `Creation Date` changed (76 POs). Therefore, **`(department_name, purchase_order_number)`** is the cleanest default order identifier, and any Excel-corrupted PO rows should be flagged (`is_po_number_corrupted: true`).

---

## 2. Date Selection & Fiscal vs. Calendar Periods

### Recommended Business Rule — Primary Date (`BR-02`)
- **Always use `Creation Date` (`creation_date`)** as the default date field for period filtering, grouping, and trends.
- **Official + Empirical Justification:**
  1. Official DGS PDF explicitly states: *"Purchase Date ... can be back dated; therefore the creation date is primarily used."*
  2. `Creation Date` has **0 missing**, **0 invalid**, and **100% exact alignment** with `Fiscal Year` (`2012-07-02` to `2015-06-30`).
  3. `Purchase Date` has **17,436 missing** (5.04%), **26 unparseable**, **256 extreme year typos (`1911`–`2238`)**, and shifts **67,693 rows (20.6%)** into a different quarter — completely changing the answer to FR-11 (highest-spending quarter becomes `2013-Q3` at $10.86B instead of `2015-Q2` / `FY 2014-2015 Q4` at $28.80B!).
- **Exception:** Query `Purchase Date` **only** if a user explicitly asks for *"purchase date"* or *"backdated orders"*, and always filter out invalid/null values and warn the user about the 5.04% missingness and entry typos.

### Recommended Business Rule — Fiscal vs. Calendar Year & Quarters (`BR-03`)
- **State of California Fiscal Year:** Starts **July 1** and ends **June 30** (verified 0 mismatches across 346,018 rows):
  - **Fiscal Q1:** July 1 – September 30 (= Calendar **Q3**)
  - **Fiscal Q2:** October 1 – December 31 (= Calendar **Q4**)
  - **Fiscal Q3:** January 1 – March 31 (= Calendar **Q1**)
  - **Fiscal Q4:** April 1 – June 30 (= Calendar **Q2**)
- **Handling Ambiguity in User Prompts:**
  - If user specifies `"FY 2013-2014 Q1"` or `"Fiscal Year 2013-2014"` → use exact California Fiscal Year/Quarter (`fiscal_year`, `fiscal_quarter`).
  - If user specifies `"June 2014"` or `"January to March 2014"` → unambiguous calendar range on `creation_date`.
  - If user asks an ambiguous phrase like **`"Q1 2014"`** or **`"in 2013"`** without specifying fiscal vs. calendar:
    - For `"in 2013"` / `"in 2014"`: default to **Calendar Year** (explicitly stating the date range `Jan 1 – Dec 31`) and note if a partial boundary year (`2012` = Jul–Dec only; `2015` = Jan–Jun only) is requested!
    - For `"Q1 2014"`: **ask for clarification** OR explicitly state the assumed definition (Calendar `2014-Q1` = Jan–Mar 2014 = FY 2013-2014 Q3) while noting the California Fiscal Year alternative (`FY 2013-2014 Q1` = Jul–Sep 2013; `FY 2014-2015 Q1` = Jul–Sep 2014).
  - For **FR-11 ("Which quarter had the highest spending?")**: Because Calendar Quarters and California Fiscal Quarters partition the exact same 3-month blocks (just with different labels!), **`FY 2014-2015 Q4` = `Calendar 2015-Q2` (Apr–Jun 2015)** is unambiguously #1 under BOTH labeling systems! The agent should state **both labels and the month range** (`FY 2014-2015 Q4 / Calendar Q2 2015, Apr–Jun 2015`).

---

## 3. Spending Calculation Rules (`BR-04`)

1. **Authoritative Amount Field:** Always aggregate **`Total Price` (`total_price`)**, NEVER `Quantity × Unit Price`.
   - *Evidence:* 4,254 of 4,256 arithmetic differences are caused by 2-decimal rounding of `Unit Price` on high-volume fractional-cent items (plus 2 `$0.00` unit-price envelope orders). Using `Quantity × Unit Price` introduces hundreds of thousands of dollars in rounding error.
2. **Net Spend (Default) vs. Positive-Only Spend:**
   - **Default:** **`SUM(total_price)` (Net Spend)** — includes the 1,438 negative adjustment/credit/termination rows (`-$171,776,031.56`, -0.113% of gross spend), because 100% of negative lines belong to valid POs with positive rows and represent real funding reductions, discounts, and cancellations.
   - **Transparency:** When reporting totals for scopes heavily affected by cancellations/amendments (or when specifically asked about credits/gross spend), disclose net vs. negative adjustments.
   - **Null handling:** MongoDB `$sum` naturally ignores `null` (`30` blank rows in Correctional Health Care Services contribute `$0`).
3. **Taxes & Shipping Excluded:** Per the official PDF Data Dictionary, `Total Price` **does not include taxes or shipping**. The agent must NEVER fabricate tax/shipping figures (and should note the 4 cancelled POs where sales tax leaked into negative reversal lines if questioned).
4. **Exact Duplicates Retained by Default:** Because exact duplicates (2,084 excess rows, `$59.68M` = 0.039% of spend) cannot be proven to be ETL errors rather than multi-site identical PO lines, **all 346,018 rows are retained** in default aggregations, with an optional flag (`is_exact_duplicate_occurrence`) for sensitivity checks.

---

## 4. "Most Frequently Ordered Line Items" Definitions (`BR-05` — FR-12)

Because `Item Name` is unstandardized free text (`180,031` raw variants; e.g., `"Medical Supplies"`, `"medical supplies"`, `"MEDICAL SUPPLIES"`, `"Toner"`, `"toner"`, `"toners"`, `"ew"`, `"Expert Witness"`), **"most frequently ordered line items"** has **four distinct valid interpretations** that yield dramatically different results:

| Interpretation | Grouping Field | Frequency Metric | #1 Result | #2 Result |
|---|---|---|---|---|
| **A. Normalized Item Name (Row Count)** *(Recommended default for "line items")* | `item_name_normalized` (trimmed, uppercase, collapsed spaces) | Count of line-item rows | `MEDICAL SUPPLIES` (3,839) | `CONTRACT` (3,103) |
| **B. Normalized Item Name (Order Count)** | `item_name_normalized` | Distinct `po_key` count | `MEDICAL SUPPLIES` (3,689 POs) | `CONTRACT` (3,100 POs) |
| **C. Standardized UNSPSC Commodity** *(Best for category-level analysis)* | `commodity_title` (`normalized_unspsc`) | Count of line-item rows | `Gasoline or Petrol` (12,776) | `Printer or facsimile toner` (7,274) |
| **D. Total Units Ordered** *(Only when user asks "highest quantity/units")* | `item_name_normalized` | `SUM(quantity)` | `3-2019 #10 DOUBLE WINDOW ENVELOPE` (70M units) | `PHARMACEUTICAL DRUGS` (41.34M units) |

- **Recommended Rule:** Default to **Normalized Item Name by line-item row count** (excluding the 30 null rows) when asked for *"most frequently ordered line items"*, while **stating the metric used** and offering **UNSPSC `Commodity Title`** (or distinct PO count) when the user asks about product categories rather than literal item names! Never default to `SUM(quantity)` for "most frequently ordered" because units are non-comparable (individual envelopes vs. service contracts).

---

## 5. Contract Spend, Suppliers & Entity Aliases (`BR-06` – `BR-08`)

- **Contract Spend (`BR-06`):** Defined per PDF Data Dictionary as **any row with a non-empty `LPA Number`** (`is_contract_spend: true`, 92,345 rows, $4.00B). Empirically, this is **100% equivalent** to `Acquisition Method IN ["Statewide Contract", "WSCA/Coop", "CMAS", "Master Service Agreement", "Software License Program", "Master Purchase/Price Agreement", "State Price Schedule"]`.
- **Supplier Grouping & Placeholder Guardrail (`BR-07`):**
  - Group suppliers by **`supplier_code`** (which maps 1-to-1 to `supplier_name`) when counting distinct suppliers or ranking supplier spend.
  - Flag placeholder/redacted suppliers (`supplier_code == "0"` → `"Unknown"`, $2.99B; `supplier_code == "1018638"` → `"CONFIDENTIAL - Information Withheld"`, $169.48M; `supplier_code == null` → 36 rows, $3.32M) with `is_placeholder_supplier: true`. When answering "Top N Suppliers", either exclude placeholders with an explicit disclosure or clearly annotate them so `"Unknown"` is not presented as a real company!
- **Department & Method Naming Conventions (`BR-08`):**
  - Departments use inverted formal names (`"Transportation, Department of"`, `"Corrections and Rehabilitation, Department of"`, `"Health Care Services, Department of"`). The AI agent's system prompt / schema context must map common aliases (`Caltrans` → `Transportation, Department of`, `CDCR` → `Corrections and Rehabilitation, Department of`, `CAL FIRE` → `Forestry and Fire Protection, Department of`, `DHCS` → `Health Care Services, Department of`, `DMV` → `Motor Vehicles, Department of`, `CHP` → `Highway Patrol, California`, `EDD` → `Employment Development Department`).
  - Acquisition Methods must map full names from the official DOCX to the stored CSV abbreviations (`CMAS`, `NCB`, `LCB`, `CRP`, `WSCA/Coop`, `SB/DVBE Option`, `Special Category Request (SCR)`).

---

## 6. Unresolved Business Uncertainties (Documented for Review)

1. **Medi-Cal Multi-Amendment Totals:** Whether DHCS amendment rows (e.g., PO `04-36069` lines `A05a`–`A12` totaling $11.12B) represent strictly incremental obligations or include restated cumulative contract ceilings cannot be confirmed from the CSV. Default: sum `total_price` as reported, and include a note when DHCS dominates macro totals.
2. **Exact Duplicates (2,084 excess rows):** Retained by default as potentially valid multi-site lines; flagged for optional deduplicated sensitivity queries.
3. **Cross-Boundary PO Amendments:** 76 POs have lines across >1 `Creation Date` (all within the same `Fiscal Year`, though a handful cross month/quarter boundaries). Under monthly/quarterly order counts, a PO created in April and amended in June counts in both months' distinct `po_key` sets (a negligible effect: <0.04% of POs), whereas fiscal-year totals are 100% invariant.

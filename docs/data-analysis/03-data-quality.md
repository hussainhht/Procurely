# 03 — Data Quality Analysis

> **Reproducibility:** Every anomaly count and example in this report was calculated across all **346,018** rows using [`scripts/analysis/02_data_quality.py`](../../scripts/analysis/02_data_quality.py), [`scripts/analysis/04_business_rules_check.py`](../../scripts/analysis/04_business_rules_check.py), and [`scripts/analysis/04b_forensic_checks.py`](../../scripts/analysis/04b_forensic_checks.py).

---

## 1. Data Quality Executive Matrix (Confirmed Errors vs. Valid Records)

A core objective of Phase 1 is distinguishing **confirmed data errors** from **unusual but legitimate procurement records** and **ambiguous cases**.

| Issue Category | Affected Rows | % of Dataset | Classification | Impact on Analytics / Agent |
|---|---:|---:|---|---|
| Invalid `Purchase Date` strings (`07/01/2511`, `12/10/6070`) | 26 | 0.008% | **Confirmed Error** | Fails strict date parsing; store `null` + raw string |
| Implausible `Purchase Date` years (`<2000` or `>2016`) | 256 | 0.074% | **Confirmed Error** (typos like `1912`, `2112`, `2238`) | Corrupts time-series if `Purchase Date` is queried |
| Missing `Purchase Date` | 17,436 | 5.039% | **Missing Optional Field** | Reinforces using `Creation Date` (0 missing) |
| Excel scientific-notation PO numbers (`8.26e+014`, `1.7e+014`) | 657 | 0.190% | **Confirmed Error** | Causes unrelated POs/suppliers to collide under same PO# |
| Blank line-item rows (missing Item, Qty, Unit Price, Total Price) | 30 | 0.009% | **Confirmed Incomplete Record** | All 30 in Correctional Health Care Services; $0 spend contribution |
| Missing `Supplier Code` & `Supplier Name` | 36 | 0.010% | **Confirmed Incomplete Record** | All in FY 2014-2015 ($3,318,992.91 total spend) |
| Placeholder/Redacted Suppliers (`0`/`Unknown`, `1018638`/`CONFIDENTIAL`) | 7,899 | 2.283% | **Valid Administrative Placeholder** | $3.16B combined spend; distorts "Top Suppliers" if unflagged |
| Exact duplicate rows (all 31 columns identical) | 2,084 excess | 0.602% | **Ambiguous** (likely mix of multi-site identical lines & export dups) | Represents $59,681,938.19; **do not blindly drop** |
| Negative `Unit Price` & `Total Price` (`$-X.XX`) | 1,438 | 0.416% | **Valid Business Record** (amendments, discounts, cancellations) | -$171.78M; 100% occur on POs that also have positive rows |
| Negative net PO totals (`po_net_spend < -$0.01`) | 4 POs (15 rows) | 0.002% of POs | **Confirmed Reporting Error** (tax included in reversal) | Cancellations reversed at 1.073×–1.085× positive total (CA sales tax) |
| Zero-dollar rows (`Total Price = $0.00`) | 7,519 | 2.173% | **Valid Business Record** (no-cost / time-only amendments) | Must be retained for PO counts; skews averages if misread |
| `Quantity × Unit Price ≠ Total Price` (`>$0.01` diff) | 4,256 | 1.230% | **Rounding Artifact** (4,254) + **2 Zero-UP Cases** | 0 unexplained non-zero UP errors; `Total Price` is authoritative |
| Extreme high-value rows (`≥ $1B`, max `$7.34B`) | 25 rows (`≥$1B`) | 0.007% | **Valid (with Caveat)** — Medi-Cal / DHCS mega-contracts | Verify whether amendments are incremental vs. cumulative ceilings |
| Unmapped `Normalized UNSPSC` (missing `Commodity Title`) | 2,278 | 0.658% | **Confirmed Lookup Gap** | 257 distinct codes (18 malformed 6–7 digit codes) |
| `Family` 7-digit typo (`3018000` instead of `30180000`) | 28 | 0.008% | **Confirmed Error** | All map to `Plumbing fixtures`; trivially fixable |
| `Classification Codes` truncated at 255 chars / bad slice | 2 mismatches | 0.001% | **Confirmed Source ETL Bug** | 1 concatenated 7-digit code (`3018173`), 1 unrelated code |
| `Supplier Zip Code` non-standard (4-digit East Coast / Canadian) | 2,338 | 0.676% | **Confirmed Formatting Error** (US 4-digit) + **Valid Foreign** | Leading-zero stripping (`1760` → `01760`) broke geocoding in `Location` |
| `Sub-Acquisition Type` typo (`Expert Witneses`) | 3,800 | 1.098% | **Confirmed Source Typo** | Preserve raw or normalize carefully for query matching |
| `Supplier Qualifications` malformed token (`DVBE12324`) | 577 | 0.167% | **Confirmed Source Error** | Certification ID leaked into qualification code list |

---

## 2. Missingness Analysis

### 2.1 Co-Missingness of Item & Financial Fields
Across all 346,018 rows, item and financial fields exhibit near-perfect completeness:
- **345,973 rows (99.987%)** have all 5 fields (`Item Name`, `Item Description`, `Quantity`, `Unit Price`, `Total Price`) populated.
- **30 rows (0.009%)** are missing ALL 5 fields simultaneously — every single one belongs to **`Correctional Health Care Services`** (13 in FY 2013-2014, 17 in FY 2014-2015), and all 30 are standalone single-row POs (0 overlap with priced POs). These appear to be canceled or header-only PO exports.
- **15 rows (0.004%)** are missing only `Item Description` while having valid `Item Name`, `Quantity`, `Unit Price`, and `Total Price`.

### 2.2 Missingness Drift Across Fiscal Years
Most columns have stable missingness across all 3 fiscal years, **except `Supplier Zip Code` / `Location` and `Commodity Title`**, which degrade notably in later years:

| Column | FY 2012-2013 Missing % | FY 2013-2014 Missing % | FY 2014-2015 Missing % | Overall Missing % |
|---|---:|---:|---:|---:|
| `Purchase Date` | 5.82% | 5.43% | 3.91% | 5.04% |
| `Supplier Zip Code` & `Location` | **9.84%** | **23.09%** | **27.06%** | 20.26% |
| `Commodity Title` (+ Class/Family/Segment) | **0.33%** | **1.15%** | **1.32%** | 0.95% |
| `Supplier Code` & `Supplier Name` | 0.00% | 0.00% | **0.03%** (36 rows) | 0.01% |
| `Sub-Acquisition Method` | 94.21% | 89.35% | 89.92% | 91.07% |
| `LPA Number` | 73.23% | 72.88% | 73.83% | 73.31% |
| `Requisition Number` | 95.21% | 95.39% | 96.92% | 95.85% |

*Observation:* Supplier geographic completeness deteriorated nearly 3× from FY 2012-2013 (9.84% missing) to FY 2014-2015 (27.06% missing), meaning any geographic trend analysis over time is confounded by missingness.

---

## 3. Duplicate Records Analysis

- **Exact Duplicates (all 31 columns identical):** **3,386** rows are involved in **1,302** duplicate groups, producing **2,084 excess rows (0.6023%)** totaling **$59,681,938.19** (`0.039%` of total net spend):
  - FY 2012-2013: 457 excess rows ($35,673,392.09)
  - FY 2013-2014: 735 excess rows ($8,350,361.74)
  - FY 2014-2015: 892 excess rows ($15,658,184.36)
- **Near Duplicates** (same `Department Name`, `Purchase Order Number`, `Creation Date`, `Supplier Code`, `Item Name`, `Quantity`, `Unit Price`, `Total Price`): **3,814 excess rows**.

### Confirmed Error vs. Potentially Valid? (Critical Nuance)
Inspection of the largest exact duplicate groups strongly indicates **many exact duplicates are legitimate multi-line entries lacking a line-item sequence number or delivery location column**:
- CAL FIRE PO `CF140541` (`04/21/2015`, AT&T) repeats network hardware items 17–25 times (`UPS Network Management Card 2` × 25, `Trustwave X100 Appliance` × 24, `Cisco 3945 W/SPE 150` × 22, `APC Smart UPS X2000VA` × 20) — classic multi-site telecom deployment where each facility's identical equipment kit was entered as a separate PO line with Quantity=1!
- Department of Water Resources PO `4500221608` (`04/08/2015`) repeats `PANTS,ARC/FLASH` (Qty 3, $72.00) 22 times — likely different sizes or employee allocations stripped from the public extract.
- **Conclusion (Uncertainty):** Because the public CSV omits line-item numbers, ship-to locations, and cost-center codes, **exact duplicates cannot be proven to be ETL errors** and **must NOT be silently deleted** during ingestion. Instead, flag `is_exact_duplicate_group` for transparency.

---

## 4. Date Quality & Backdating Analysis

### 4.1 `Creation Date` & `Fiscal Year` — 100% Reliable
- **0 missing**, **0 unparseable**, strict `MM/DD/YYYY` format (length 10).
- Range: `2012-07-02` to `2015-06-30` (exact 3 California Fiscal Years).
- **0 mismatches** between `Fiscal Year` and the California FY rule (July 1 – June 30) derived from `Creation Date`.

### 4.2 `Purchase Date` — Severely Compromised by User-Entry Errors & Backdating
- **17,436 missing** (5.04%).
- **26 unparseable strings** (years beyond pandas/timestamp or absurd typos): `07/01/2511` (8 rows), `08/28/2912` (4), `11/01/2813` (2), `05/13/4428` (1), `12/10/6070` (1), `03/31/3072` (1), etc.
- **256 valid-format extreme typos**:
  - **107 rows before year 2000**, including century typos `1911` (1), `1912` (18), `1913` (23), `1914` (21), `1915` (19) — e.g., `Creation Date = 08/08/2012` vs. `Purchase Date = 08/08/1912` (obvious `2012`→`1912` keystroke error!).
  - **149 rows after year 2016**, including `2112` (21 rows, e.g., `11/07/2012` typed as `11/07/2112`), `2103` (13), `2023` (19), and `02/15/2238` (1).
- **Backdating & Forward-Dating Lag** (among 328,556 rows with both dates valid):
  - Backdated (`Purchase Date < Creation Date`): **172,527** rows (52.51%), including **13,815** rows dated before `2012-07-01` (multi-year contracts whose amendments were created in 2012–2015).
  - Same day (`Purchase Date == Creation Date`): **136,121** rows (41.43%).
  - Forward-dated (`Purchase Date > Creation Date`): **19,908** rows (6.06%), including **3,126** rows after `2015-06-30`.
  - Median lag: **1 day**; P95: **330 days**; P99: **1,141 days** (~3.1 years); min: **-82,004 days**; max: **+37,002 days**.
  - **Quarter shift:** **67,693** rows (20.60% of rows with both dates) fall into a **different calendar quarter** under `Purchase Date` vs. `Creation Date`!

---

## 5. Financial, Negative Price & Arithmetic Consistency Analysis

### 5.1 Currency Formatting & Parse Reliability
- **0 parse failures** across all 345,988 populated `Quantity`, `Unit Price`, and `Total Price` rows.
- Every currency string starts with `$` (or `$-` for negatives — all **1,438** negative rows use `$-X.XX`, never `-$X.XX` or parentheses), with **0** thousands commas.
- **2,397 rows** have non-integer `Quantity` (e.g., `4.5` labor hours, `0.01` time-only amendment, fractional fuel/bulk quantities). **0 rows** have negative or zero `Quantity` (`Quantity > 0` for all 345,988 populated rows!).

### 5.2 Sign Combinations (`Quantity`, `Unit Price`, `Total Price`)

| Quantity | Unit Price | Total Price | Row Count | Interpretation |
|---|---|---|---:|---|
| Positive | Positive | Positive | 336,997 | Standard purchase line item |
| Positive | Zero (`$0.00`) | Zero (`$0.00`) | 7,518 | No-cost / time-only amendments & placeholders (`Service Contract`, `Amendment 1`) |
| Positive | Negative | Negative | 1,438 | Line-item credits, discounts, trade-ins, contract funding reductions |
| Positive | Zero (`$0.00`) | Positive | 34 | Fractional sub-cent unit price rounded to `$0.00` (32 rows) or missing UP entry (2 envelope rows at `$0.0128`) |
| Missing | Missing | Missing | 30 | Header-only incomplete PO rows (Correctional Health Care Services) |
| Positive | Positive | Zero (`$0.00`) | 1 | `Qty=0.01 × UP=$0.01 = $0.0001` rounded to `$0.00` (`time-only 1-year`, DWR PO `4600009790`) |

### 5.3 Deep Forensic Investigation of Negative Prices (`1,438` rows, `-$171,776,031.56`)
**Confirmed Business Validity:** Negative rows are **legitimate financial adjustments**, NOT corrupt negative entries:
1. **100.0% (`1,438 / 1,438`)** belong to a `(Department Name, Purchase Order Number)` that **also contains positive line items** (affecting **997** distinct POs).
2. **40.68%** (`585 / 1,438`) explicitly contain adjustment keywords in `Item Name`/`Item Description` (`discount`: 193, `amend`: 154, `decreas`: 93, `credit`: 66, `trade`: 54, `reduction`/`reduce`: 90, `cancel`: 23, `deduct`: 20).
3. Top negative entries are unmistakable contract reductions/terminations: e.g., `-$30,861,228.00` (DPH–DHCS Refugee Medical Assistance adjustment), `-$20,707,100.00` (DHCS `09-86163 A05`), `-$13,786,564.00` (Dept of Finance `FI$Cal 024-11`, Accenture, `"Maintenance and Operations - Termination"`).
4. **PO-Level Net Outcome across the 997 affected POs:**
   - Net spend > $0.01: **956 POs** (partial reductions, trade-ins, volume discounts)
   - Net spend ≈ $0.00 (`|net| ≤ $0.01`): **37 POs** (exact full cancellations; 113 negative rows exactly cancel a positive line in the same PO)
   - Net spend < -$0.01: **Only 4 POs** — and forensic inspection revealed the exact root cause for **all 4**:

| Dept & PO | Positive Sum | Negative Line | Net PO Spend | `|Neg| / Pos` Ratio | Confirmed Root Cause |
|---|---:|---:|---:|---:|---|
| CAL FIRE `CF130702` | $3,065.70 | -$3,298.17 | -$232.47 | **1.0758** | `"return printer and accessories"` reversed **with ~7.58% CA sales tax** |
| CAL FIRE `CF310432` | $1,564.24 | -$1,678.36 | -$114.12 | **1.0730** | `"CANCEL PO"` reversed **with ~7.30% CA sales tax** |
| CAL FIRE `MM140016` | $1,980.00 | -$2,138.40 | -$158.40 | **1.0800** | `"Cancel order per units request"` reversed **with exact 8.00% sales tax** |
| Justice `14IT-1163` | $14,678.70 | -$15,926.38 | -$1,247.68 | **1.0850** | `"Amendment 1"` reversed **with exact 8.50% sales tax** |

### 5.4 Arithmetic Consistency (`Quantity × Unit Price` vs. `Total Price`)
- Across all **345,988** numeric rows:
  - Exact match (`diff == 0`): **326,955** (94.50%)
  - Within `$0.01`: **341,732** (**98.77%**)
  - Exceeds `$0.01`: **4,256** (1.23%); exceeds `$1.00`: **2,733** (0.79%)
- **Root-Cause Proof (`04b_forensic_checks.py`):**
  - **4,254 of 4,256 (99.95%)** discrepancies are **completely explained by 2-decimal rounding of `Unit Price`** (`|Total Price / Quantity - Unit Price| ≤ $0.0051`). Example: EDD PO `c495266` buys **20,000,000** envelopes at true unit cost `$0.0149` (`Total Price = $298,000.00`), exported with `Unit Price = $0.01`, creating an apparent `$98,000` gap!
  - The remaining **2 rows** (`C390354` and `C388747`, both EDD purchases of 15,000,000 envelopes for `$192,000.00`, implied unit price `$0.0128`) have `Unit Price = $0.00` (truncated/unentered unit price).
  - **0 rows** across the entire 346,018-row dataset have an unexplained non-zero `Unit Price` arithmetic error!
- **Rule:** **`Total Price` is strictly authoritative** and must never be overwritten by `Quantity × Unit Price`.

### 5.5 Numerical Outliers & Extreme Values
- `Total Price` is extraordinarily right-skewed (`skewness = 171.55`, `median = $3,600.00`, `IQR = $14,514.20`, `Q3 + 1.5×IQR = $36,585.51`). Standard IQR fences flag **50,309** rows (14.54%) as upper outliers — confirming IQR is inappropriate for identifying errors in government procurement data!
- **High-value scale:** `5,646` rows `≥ $1M`, `1,089` rows `≥ $10M`, `218` rows `≥ $100M`, and **25 rows `≥ $1B`**.
- **Top record:** `$7,337,038,064.00` ($7.34B) — `Health Care Services, Department of` → `Delta Dental of California` (PO `11-88134`, `07/24/2012`, Medi-Cal Denti-Cal statewide dental contract).
- **Critical Caveat (Uncertainty) on Medi-Cal Multi-Amendment POs:** On PO `04-36069` (*L.A. Care Health Plan*, `Creation Date = 03/11/2013`, 15 rows summing to **$11.12B**) and PO `03-76182` (*Health Net Community Solutions*, `06/10/2014`, 23 rows summing to **$9.46B**), multiple amendments (`A05a`, `A07`, `A09`, `A09a`, `A10`, `A11`, `A15`, `A18`) appear as separate billion-dollar rows on the same `Creation Date`. While California Medi-Cal Managed Care contracts legitimately span tens of billions of dollars across multi-year terms, it is **uncertain from the CSV alone** whether every amendment row reports strictly incremental new funding or whether some historical amendments re-state multi-year contract ceilings. All calculations in Phase 1 sum `Total Price` faithfully per standard dataset semantics while documenting this caveat explicitly.

---

## 6. Identifier, Reference & Text Quality Issues

1. **Excel Scientific-Notation PO Corruption (Confirmed Error — 657 rows, 444 distinct PO strings):**
   - Affected departments: `Transportation, Department of` (587 rows, e.g., `2.2130000061e+011`), `Arts Council, California` (35 rows, all `8.26e+014` spanning 17 unrelated suppliers!), `Fair Employment and Housing, Department of` (34 rows, `1.7e+014` spanning 10 suppliers, plus 252 rows under rounded `17000000000000` spanning 28 suppliers!), and `General Services, Department of` (1 row).
   - Impact: Slightly undercounts distinct POs (~155–223 orders out of 204,002, or ~0.1%) when grouping strictly by `(Department Name, Purchase Order Number)`.
2. **Placeholder & Redacted Suppliers:**
   - `Supplier Code = "0"`, `Supplier Name = "Unknown"`: **4,473 rows**, **3,039 POs**, **$2,993,348,097.19** (would rank **#11 supplier by spend** and **#5 by PO count** if not distinguished!).
   - `Supplier Code = "1018638"`, `Supplier Name = "CONFIDENTIAL - Information Withheld"`: **3,426 rows**, **2,897 POs**, **$169,480,614.42** (mostly expert witness / legal / confidential medical contracts).
3. **Supplier Name Fragmentation:** While `Supplier Code -> Supplier Name` is 1-to-1, **438** identical raw names (and **648** case-insensitive names) have multiple `Supplier Code` values (e.g., regional branches or re-registrations).
4. **UNSPSC Gaps & Source ETL Bugs:**
   - **2,278 rows** (257 distinct codes, top: `44103127` with 289 rows) have a `Normalized UNSPSC` but missing `Commodity Title` through `Segment Title` (codes absent from DGS's UNSPSC v.14 lookup table, plus 18 malformed 6- or 7-digit codes).
   - **28 rows** have 7-digit `Family = "3018000"` (`Plumbing fixtures`, missing trailing zero from `30180000`).
   - **2 rows** where `Normalized UNSPSC ≠ first 8 chars of Classification Codes`:
     - PO `4500195854`: 6-digit first code `301817\n31161801...` had `\n` stripped and sliced into malformed 7-digit `'3018173'`.
     - PO `5600003563`: `Classification Codes` truncated at 255 chars (`...511`) starting with `51121701`, while `Normalized UNSPSC` is `24101601` (`Elevators`).
5. **Geographic & Whitespace Artifacts:**
   - **2,338** non-standard `Supplier Zip Code` values: overwhelmingly 4-digit US East Coast ZIPs with stripped leading zeros (`1760` = `01760` MA, `7647` = `07647` NJ, `6416` = `06416` CT) plus Canadian postal codes (`V8V1P8`, `V3W 4M8`). Because leading zeros were stripped, **3,202** populated `Location` rows failed geocoding and contain no coordinates (also introducing trailing newlines/whitespace).
   - All **272,706** geocoded `Location` rows have valid North American coordinates (`lat` 21.29 to 55.40, `lon` -157.92 to -70.37; **0** `(0, 0)` invalid points).
   - Leading/trailing whitespace exists in `Item Name` (61 rows), `Item Description` (158 rows), and `Location` (3,202 rows — trailing `\n` when coordinates are absent).

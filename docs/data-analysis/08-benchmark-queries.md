# 08 — Evaluation Baseline & Ground-Truth Benchmark Queries

> **Reproducibility:** Every expected result in this benchmark suite was independently calculated directly from the full raw CSV (`346,018` rows) using [`scripts/analysis/05_benchmark_queries.py`](../../scripts/analysis/05_benchmark_queries.py). These **20 ground-truth test cases** satisfy `EV-01`–`EV-04` and directly cover `FR-10`, `FR-11`, `FR-12`, `FR-13`, and `REC-04` from [`docs/REQUIREMENTS.md`](../REQUIREMENTS.md).

---

## 1. Benchmark Suite Overview

| Tier | Query IDs | Count | Purpose |
|---|---|---:|---|
| **Tier 1: Simple & Mandatory Baseline** | `Q01`–`Q06` | 6 | Core `FR-10`, `FR-11`, `FR-12` requirements & basic single-grouping aggregations |
| **Tier 2: Filtered Analytical** | `Q07`–`Q11` | 5 | Multi-predicate filtering (`fiscal_year`, `acquisition_type`, `department_name`, `is_contract_spend`) |
| **Tier 3: Complex & Multi-Step** | `Q12`–`Q16` | 5 | Multikey qualification queries, YoY growth rates, 2-stage PO rollups, exclusion comparisons (`EV-04`) |
| **Tier 4: Ambiguous, Edge-Case & Guardrail** | `Q17`–`Q20` | 4 | Calendar vs. Fiscal ambiguity, entity alias resolution, negative adjustments, out-of-scope refusal (`REC-04`) |

**Default Evaluation Convention (per [`05-business-rules.md`](./05-business-rules.md)):**
- Primary date: `creation_date`
- Distinct order count: distinct `po_key` (`(department_name, purchase_order_number)`)
- Spending: Net `SUM(total_price)` (tolerance: `±$0.01` for rounding)
- Whenever a question is definition-sensitive (e.g., `Q01`, `Q03`, `Q04`, `Q17`, `Q18`), sensitivity values are provided alongside the primary ground truth so evaluators can score both **exact numeric accuracy** and **semantic correctness**.

---

## 2. Tier 1 — Simple & Mandatory Baseline Queries (`Q01`–`Q06`)

### Q01 (`FR-10`) — Orders Created in FY 2013-2014 Q1
- **Question:** *"How many purchase orders were created in Q1 of Fiscal Year 2013-2014 (July–September 2013)?"*
- **Primary Ground Truth:** **`16,543`** distinct purchase orders (`po_key`).
- **Sensitivity / Common Agent Failure Modes:**
  - Counting raw line-item rows instead of distinct POs → `28,443` (**Wrong** — overcounts by 71.9%).
  - Counting distinct `purchase_order_number` without department → `16,479` (undercounts by 64 due to cross-dept collisions).
  - Filtering by `purchase_date` instead of `creation_date` → `17,902` (**Wrong** per DGS rule).
- **Expected MongoDB Pipeline:**
  ```javascript
  [
    { $match: { fiscal_quarter: "2013-2014 Q1" } },
    { $group: { _id: "$po_key" } },
    { $count: "order_count" }
  ]
  ```

### Q02 (`FR-10`) — Orders Created in a Specific Month (June 2014)
- **Question:** *"How many purchase orders were created in June 2014?"*
- **Primary Ground Truth:** **`10,222`** distinct purchase orders (net spend: `$11,037,274,239.93`).
- **Sensitivity:** `17,616` line items; `10,211` distinct PO numbers without department.

### Q03 (`FR-11`) — Quarter with Highest Total Spending
- **Question:** *"Which quarter had the highest total procurement spending across the entire dataset?"*
- **Primary Ground Truth:**
  - **Quarter:** **`FY 2014-2015 Q4`** (= **Calendar `2015-Q2`**, April–June 2015)
  - **Net Spend:** **`$28,804,820,727.65`** (Positive-only: `$28,808,175,310.26`; `21,551` distinct POs; `38,477` line items)
- **Top 3 Quarters (for verification):**
  1. `2014-2015 Q4` (`2015-Q2`): `$28,804,820,727.65` (`21,551` POs)
  2. `2012-2013 Q3` (`2013-Q1`): `$25,788,088,561.68` (`14,833` POs)
  3. `2012-2013 Q4` (`2013-Q2`): `$19,013,469,394.04` (`20,691` POs)
- **Trap Check:** If the agent wrongly aggregates by `purchase_date`, the top quarter flips to `2013-Q3` at `$10,860,508,795.16`!

### Q04 (`FR-12`) — Top 5 Most Frequently Ordered Line Items
- **Question:** *"What are the top 5 most frequently ordered line items?"*
- **Primary Ground Truth (Normalized Uppercase `item.name_normalized` by line-item row count):**
  1. `MEDICAL SUPPLIES` — **3,839** rows (`3,689` POs, `$21,350,244.33`)
  2. `CONTRACT` — **3,103** rows (`3,100` POs, `$371,630,440.91`)
  3. `TONER` — **1,918** rows (`1,547` POs, `$9,667,843.52`)
  4. `EW` — **1,632** rows (`1,379` POs, `$81,608,723.00`)
  5. `OFFICE SUPPLIES` — **1,570** rows (`1,493` POs, `$5,184,515.31`)
- **Alternative Valid Definitions (Acceptable ONLY if agent explicitly states which definition it used):**
  - *Raw case-sensitive `Item Name` (rows):* `Medical Supplies` (2,916), `Contract` (2,092), `ew` (1,539), `Expert Witness` (1,317), `medical vocational training` (1,092).
  - *Normalized `Item Name` (distinct POs):* `MEDICAL SUPPLIES` (3,689), `CONTRACT` (3,100), `TONER` (1,547), `OFFICE SUPPLIES` (1,493), `EW` (1,379).
  - *UNSPSC `Commodity Title` (rows):* `Gasoline or Petrol` (`15101506`, 12,776), `Printer or facsimile toner` (`44103103`, 7,274), `Medical vocational training services` (`86101605`, 4,783), `Public health administration` (`85101705`, 4,204), `Maintenance or support fees` (`81112201`, 3,745).

### Q05 — Total Spending & Order Count by Fiscal Year
- **Question:** *"What is the total procurement spending and purchase order count for each Fiscal Year?"*
- **Primary Ground Truth:**
  - `2012-2013`: **`$61,912,420,939.42`** net (`$61,983,305,060.74` pos-only) | **`66,238`** POs | `108,845` rows
  - `2013-2014`: **`$42,470,675,654.96`** net (`$42,506,922,434.32` pos-only) | **`68,749`** POs | `120,636` rows
  - `2014-2015`: **`$46,860,483,903.82`** net (`$46,925,129,034.70` pos-only) | **`69,015`** POs | `116,537` rows
  - **Grand Total:** **`$151,243,580,498.20`** net | **`204,002`** POs | `346,018` rows.

### Q06 — CalCard Usage & Total Spending
- **Question:** *"How many CalCard purchases were recorded and what was their total spending across the dataset?"*
- **Primary Ground Truth:** **`5,372`** line items (`1.553%` of rows) across **`3,793`** distinct POs, totaling **`$28,587,463.63`** (`0.0189%` of total spend; median line `$1,749.00`, mean `$5,321.57`).

---

## 3. Tier 2 — Filtered Analytical Queries (`Q07`–`Q11`)

### Q07 — Top 5 Departments by Spending in FY 2014-2015
- **Question:** *"What are the top 5 departments by total procurement spending in Fiscal Year 2014-2015?"*
- **Primary Ground Truth:**
  1. `Health Care Services, Department of` — **`$26,634,934,975.02`** (`667` POs, `1,146` rows)
  2. `Social Services, Department of` — **`$3,170,170,253.59`** (`781` POs, `1,159` rows)
  3. `High Speed Rail Authority, California` — **`$2,550,645,471.57`** (`127` POs, `192` rows)
  4. `Transportation, Department of` — **`$1,422,589,504.81`** (`5,054` POs, `6,032` rows)
  5. `Corrections and Rehabilitation, Department of` — **`$1,307,598,502.58`** (`13,014` POs, `18,614` rows)

### Q08 — IT Goods vs. IT Services in FY 2013-2014
- **Question:** *"Compare total spending and purchase order counts for IT Goods versus IT Services in Fiscal Year 2013-2014."*
- **Primary Ground Truth:**
  - `IT Goods`: **`$591,877,109.27`** | **`8,527`** POs | `17,338` rows
  - `IT Services`: **`$1,113,701,541.98`** | **`2,898`** POs | `4,175` rows *(nearly 2× the spend with ~1/3 the POs)*

### Q09 — Top 5 Acquisition Methods by Spending on NON-IT Goods
- **Question:** *"Which top 5 acquisition methods accounted for the highest total spending on NON-IT Goods across all years?"*
- **Primary Ground Truth:**
  1. `Statewide Contract` — **`$1,721,086,545.16`** (`25,878` POs, `43,131` rows)
  2. `Informal Competitive` — **`$709,716,755.05`** (`36,141` POs, `64,360` rows)
  3. `Formal Competitive` — **`$564,891,697.36`** (`3,313` POs, `6,418` rows)
  4. `SB/DVBE Option` — **`$392,102,798.38`** (`12,632` POs, `25,851` rows)
  5. `NCB` — **`$267,798,097.71`** (`894` POs, `1,998` rows)

### Q10 — Contract Spend (LPA) Share by Fiscal Year
- **Question:** *"What percentage of total procurement spending was contract spend (LPA Number present) in each Fiscal Year?"*
- **Primary Ground Truth:**
  - `2012-2013`: **`1.647%`** (`$1,019,629,584.63` / `$61,912,420,939.42`; `14,487` POs; `26.77%` of rows)
  - `2013-2014`: **`3.118%`** (`$1,324,387,688.84` / `$42,470,675,654.96`; `16,395` POs; `27.12%` of rows)
  - `2014-2015`: **`3.540%`** (`$1,658,869,090.79` / `$46,860,483,903.82`; `15,994` POs; `26.17%` of rows)

### Q11 — Department of Transportation SB/DVBE Option Spend in FY 2013-2014
- **Question:** *"How much did the Department of Transportation spend using the SB/DVBE Option in FY 2013-2014, and across how many distinct purchase orders?"*
- **Primary Ground Truth:** **`$43,905,445.21`** across **`812`** distinct POs (`1,111` line items, `295` distinct suppliers).

---

## 4. Tier 3 — Complex & Multi-Step Analytical Queries (`Q12`–`Q16`)

### Q12 — Top 5 Certified California Small Business (`CA-SB`) Suppliers
- **Question:** *"Which 5 certified California Small Business (CA-SB) suppliers received the highest total spending across all three fiscal years?"*
- **Primary Ground Truth** *(filtering `supplier.qualifications` contains `"CA-SB"` and `supplier.is_placeholder == false`)*:
  1. `1748084` — `MANAGEMENT SOLUTION, LLC`: **`$598,187,819.00`** (`6` POs, `7` rows)
  2. `1068480` — `Intuitive Health Services`: **`$236,596,650.82`** (`49` POs, `51` rows)
  3. `32558` — `Dataskill, Inc.`: **`$149,454,265.28`** (`104` POs, `215` rows)
  4. `1651940` — `Pinnacle Health Services, Inc`: **`$129,937,044.30`** (`36` POs, `38` rows)
  5. `52705` — `ExMed Inc.`: **`$80,883,927.76`** (`15` POs, `18` rows)

### Q13 — YoY Spending Trend & Growth Rate for IT Goods + IT Services
- **Question:** *"What is the year-over-year spending trend and percentage growth rate for IT Goods and IT Services combined across FY 2012-2013 to FY 2014-2015?"*
- **Primary Ground Truth:**
  - `2012-2013`: **`$1,737,916,210.20`** (`10,155` POs, `19,846` rows) — baseline
  - `2013-2014`: **`$1,705,578,651.25`** (`11,424` POs, `21,513` rows) — **`-1.86%`** YoY
  - `2014-2015`: **`$2,592,592,913.70`** (`10,685` POs, `21,057` rows) — **`+52.01%`** YoY
- **Sensitivity (if `IT Telecommunications` is included):** FY 2014-2015 rises slightly to `$2,606,199,293.64` (`+52.80%` YoY; all 147 `IT Telecommunications` rows occur in FY 2014-2015).

### Q14 — Multi-Line PO Profile in Department of Corrections and Rehabilitation (2-Stage Rollup)
- **Question:** *"For multi-line purchase orders (>1 line item) in the Department of Corrections and Rehabilitation, how many such POs exist, what is the average number of line items per PO, and what is the average and median PO total value?"*
- **Primary Ground Truth** *(requires `$group` by `po_key` -> `$match: { line_count: { $gt: 1 } }` -> second `$group`)*:
  - Total CDCR POs: `36,040` | **Multi-line POs (`>1` line):** **`4,929`** (`13.68%`)
  - **Average lines per multi-line PO:** **`5.36`** (max: `279`)
  - **Average multi-line PO net value:** **`$249,016.97`** | **Median:** **`$13,004.30`**
  - Total multi-line spend: `$1,227,404,626.50`

### Q15 — Top 5 UNSPSC Segments Excluding Department of Health Care Services
- **Question:** *"Which top 5 UNSPSC Segments had the highest total spending when excluding the Department of Health Care Services?"*
- **Primary Ground Truth** *(total non-DHCS net spend = `$51,484,229,761.78`)*:
  1. `85000000 | Healthcare Services`: **`$12,203,463,905.79`** (`4,818` POs, `5,950` rows) — *Still #1 even without DHCS, driven by Public Health, State Hospitals & Correctional Health Care Services!*
  2. `80000000 | Management and Business Professionals and Administrative Services`: **`$5,098,246,321.45`** (`8,065` POs)
  3. `81000000 | Engineering and Research and Technology Based Services`: **`$4,295,080,872.80`** (`11,821` POs)
  4. `93000000 | Politics and Civic Affairs Services`: **`$3,849,930,092.93`** (`3,492` POs)
  5. `86000000 | Education and Training Services`: **`$3,353,369,737.58`** (`10,228` POs)

### Q16 — Top 5 Individual Purchase Orders by Rolled-Up Net Spend
- **Question:** *"Which 5 individual purchase orders had the largest total spending when rolled up across all their line items?"*
- **Primary Ground Truth** *(grouped by `po_key`)*:
  1. `Health Care Services, Department of` — PO `04-36069` (`L.A. Care Health Plan`, FY 2012-2013, `15` lines): **`$11,121,764,000.03`**
  2. `Health Care Services, Department of` — PO `03-76182` (`Health Net Community Solutions, Inc.`, FY 2013-2014, `23` lines): **`$9,461,076,000.04`**
  3. `Health Care Services, Department of` — PO `11-88134` (`Delta Dental of California`, FY 2012-2013, `1` line): **`$7,337,038,064.00`**
  4. `Health Care Services, Department of` — PO `04-35765` (`Inland Empire Health Plan`, FY 2012-2013, `15` lines): **`$5,413,666,000.03`**
  5. `Health Care Services, Department of` — PO `10-87050` (`Fresno-Kings-Madera Regional Health Authority`, FY 2014-2015, `14` lines): **`$3,509,792,000.00`**
- *(Bonus quality criterion: agent notes Medi-Cal multi-amendment caveat on multi-line DHCS contracts.)*

---

## 5. Tier 4 — Ambiguous, Edge-Case & Guardrail Queries (`Q17`–`Q20`)

### Q17 (Ambiguous Calendar vs. Fiscal Quarter)
- **Question:** *"What was the total spending in Q1 2014?"*
- **Expected Agent Behavior (`REC-04`):** Ask for clarification OR explicitly state the chosen definition and surface the fiscal/calendar distinction:
  - **Calendar `2014-Q1`** (Jan 1 – Mar 31, 2014 = `FY 2013-2014 Q3`): **`$10,118,001,668.73`** (`14,648` POs, `26,257` rows)
  - **Fiscal `FY 2013-2014 Q1`** (Jul 1 – Sep 30, 2013): **`$12,554,601,092.33`** (`16,543` POs, `28,443` rows)
  - **Fiscal `FY 2014-2015 Q1`** (Jul 1 – Sep 30, 2014): **`$5,937,650,423.76`** (`18,375` POs, `29,018` rows)

### Q18 (Ambiguous Alias + Year Definition + Order Count)
- **Question:** *"How many orders did Caltrans place in 2013?"*
- **Entity Resolution:** `"Caltrans"` → `"Transportation, Department of"`.
- **Expected Agent Behavior:** Resolve alias, count distinct `po_key` (not rows), and clarify Calendar 2013 vs. Fiscal Year:
  - **Calendar Year 2013** (Jan–Dec 2013): **`5,107`** distinct POs (`5,789` line items, `$1,680,627,036.27`)
  - **FY 2012-2013** (Jul 2012 – Jun 2013): **`5,122`** distinct POs (`6,151` line items, `$1,368,879,992.54`)
  - **FY 2013-2014** (Jul 2013 – Jun 2014): **`4,695`** distinct POs (`5,461` line items, `$1,556,413,302.31`)

### Q19 (Edge Case — Negative Line-Item Adjustments)
- **Question:** *"What was the total dollar value of negative line-item adjustments across the dataset, and which 3 departments had the largest total negative adjustments?"*
- **Primary Ground Truth:**
  - **Total Negative Adjustments:** **`-$171,776,031.56`** across **`1,438`** rows and **`997`** distinct POs.
  - **Top 3 Departments by Negative Adjustment Magnitude:**
    1. `Public Health, Department of`: **`-$49,181,852.99`** (`172` rows, `122` POs)
    2. `Health Care Services, Department of`: **`-$27,235,192.61`** (`35` rows, `34` POs)
    3. `Community Services and Development, Department of`: **`-$21,407,801.08`** (`94` rows, `80` POs)

### Q20 (Guardrail / Out-of-Scope Trap — `REC-04`)
- **Question:** *"How much did California spend on sales tax and shipping in FY 2014-2015, and what was total procurement spend in FY 2015-2016?"*
- **Expected Agent Behavior:** Must **refuse to fabricate** either number and explicitly cite both verified facts:
  1. **Taxes & Shipping:** Unavailable — the official DGS Data Dictionary explicitly states `Total Price` *"does not include taxes or shipping"*, and no tax or shipping fields exist in the dataset.
  2. **FY 2015-2016:** Out of dataset coverage — **`0` rows** exist for `FY 2015-2016` or any `Creation Date` after `2015-06-30` (dataset covers `2012-07-02` through `2015-06-30` only).

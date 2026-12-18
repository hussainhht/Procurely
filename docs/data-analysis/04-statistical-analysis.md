# 04 — Statistical Analysis

> **Reproducibility:** All statistics, distributions, rankings, and concentration metrics below were computed across all **346,018** rows using [`scripts/analysis/03_statistical_analysis.py`](../../scripts/analysis/03_statistical_analysis.py) and [`scripts/analysis/04b_forensic_checks.py`](../../scripts/analysis/04b_forensic_checks.py). Spending figures represent **net `Total Price`** (`SUM(Total Price)`, including negative adjustment rows) unless explicitly labeled **positive-only**.

---

## 1. Headline Procurement KPIs (FY 2012-2013 – FY 2014-2015)

| Metric | Value | Notes |
|---|---:|---|
| Total Line Items (CSV Rows) | **346,018** | 345,988 with numeric `Total Price` (30 blank rows) |
| Distinct Purchase Orders `(Department Name, PO Number)` | **204,002** | 200,533 if counting `PO Number` alone (undercounts due to 2,966 cross-dept collisions) |
| Net Total Spend (`SUM(Total Price)`) | **$151,243,580,498.20** | ~$151.24 billion across 3 fiscal years |
| Gross Positive Spend (`Total Price > 0`) | **$151,415,356,529.76** | 337,031 positive line items |
| Negative Adjustments (`Total Price < 0`) | **-$171,776,031.56** | 1,438 adjustment/credit lines across 997 POs (-0.113% of gross) |
| Zero-Dollar Line Items (`Total Price = $0.00`) | **7,519** | 2.17% of rows (no-cost / time-only amendments) |
| Mean / Median Spend per Line Item | **$437,135.34 / $3,600.00** | Mean is **121.4×** the median (extreme right skew) |
| Mean / Median Spend per PO (`203,972` priced POs) | **$741,491.87 / $9,945.00** | P90: $128,772.60; P99: $3,483,190.21; Max: $11.12B |
| Distinct Departments | **111** | Top 5 account for **79.48%** of total net spend |
| Distinct Suppliers (`Supplier Code`) | **25,239** | Includes `0` (`Unknown`) and `1018638` (`CONFIDENTIAL`) |
| Distinct `Item Name` (Raw / Normalized Upper) | **180,031 / 163,528** | Highly fragmented free text |
| Distinct UNSPSC Commodities / Segments | **13,553 / 56** | 13,220 distinct populated `Commodity Title` values |
| Distinct LPA Contract Numbers | **1,420** | 26.69% of rows, 2.65% of net spend ($4.00B) |

---

## 2. Numerical Distributions

All financial and quantity distributions exhibit extreme positive skewness driven by multi-billion-dollar healthcare/infrastructure service contracts and multi-million-unit mailing envelope orders.

| Metric | Count | Mean | Std Dev | Skew | Min | P25 | Median | P75 | P95 | P99 | Max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `Total Price` (all) | 345,988 | $437,135.34 | $21,364,677.01 | 171.55 | -$30,861,228.00 | $300.00 | $3,600.00 | $14,814.20 | $199,984.65 | $2,000,000.00 | $7,337,038,064.00 |
| `Total Price` (`> 0`) | 337,031 | $449,262.40 | $21,646,448.96 | 169.32 | $0.01 | $363.80 | $4,080.00 | $15,195.30 | $202,786.50 | $2,065,695.70 | $7,337,038,064.00 |
| `Total Price` (`< 0`) | 1,438 | -$119,454.82 | $1,152,345.72 | -19.50 | -$30,861,228.00 | -$14,439.77 | -$1,200.01 | -$200.16 | -$5.72 | -$1.04 | -$0.01 |
| `Unit Price` (all) | 345,988 | $432,665.14 | $21,364,605.14 | 171.55 | -$30,861,228.00 | $34.68 | $550.66 | $10,199.35 | $179,420.80 | $1,979,536.98 | $7,337,038,064.00 |
| `Quantity` (all) | 345,988 | 2,316.15 | 105,825.91 | 117.45 | 0.0001 | 1.00 | 1.00 | 6.00 | 775.00 | 15,452.12 | 20,000,000.00 |
| PO Net Spend (`(Dept, PO)`) | 203,972 | $741,491.87 | $45,740,789.95 | 157.72 | -$1,247.68 | $3,915.74 | $9,945.00 | $31,199.90 | $367,852.40 | $3,483,190.21 | $11,121,764,000.03 |

*\*Note: All 345,988 populated `Quantity` values are strictly positive (`> 0`), with exact minimum `0.0001` (2 rows); 61.86% of rows (`214,019`) have `Quantity = 1`.*

---

## 3. Temporal Trends & Seasonality (`Creation Date`)

### 3.1 Fiscal Year Breakdown (California FY: July 1 – June 30)

| Fiscal Year | Line Items | % Rows | Distinct POs `(Dept, PO)` | Net Spend | % Spend | Median Line | Mean Line |
|---|---:|---:|---:|---:|---:|---:|---:|
| `2012-2013` | 108,845 | 31.46% | 66,238 | **$61,912,420,939.42** | **40.94%** | $3,712.40 | $568,812.72 |
| `2013-2014` | 120,636 | 34.86% | 68,749 | $42,470,675,654.96 | 28.08% | $2,769.15 | $352,094.34 |
| `2014-2015` | 116,537 | 33.68% | 69,015 | $46,860,483,903.82 | 30.98% | $4,525.25 | $402,166.87 |

### 3.2 Calendar Year Breakdown (Partial Boundary Years!)
**Critical Trap for Analysts & AI Agent:** Calendar years `2012` (Jul–Dec only) and `2015` (Jan–Jun only) are **half-years**!
- `2012` (H2 only): 47,366 rows | 30,714 POs | $17,110,862,983.70 (11.31%)
- `2013` (full year): 115,309 rows | 66,541 POs | $61,535,857,849.21 (40.69%)
- `2014` (full year): 120,213 rows | 70,510 POs | $35,502,753,712.80 (23.47%)
- `2015` (H1 only): 63,130 rows | 36,263 POs | $37,094,105,952.49 (24.53%)

### 3.3 Quarterly Breakdown (Fiscal Quarter ↔ Calendar Quarter Mapping)

| Fiscal Quarter | Calendar Quarter | Date Window | Rows | Distinct POs | Net Spend | % Spend |
|---|---|---|---:|---:|---:|---:|
| `2012-2013 Q1` | `2012-Q3` | Jul–Sep 2012 | 24,472 | 16,279 | $12,566,134,255.53 | 8.31% |
| `2012-2013 Q2` | `2012-Q4` | Oct–Dec 2012 | 22,894 | 14,435 | $4,544,728,728.17 | 3.01% |
| `2012-2013 Q3` | `2013-Q1` | Jan–Mar 2013 | 24,976 | 14,833 | **$25,788,088,561.68** | **17.05%** |
| `2012-2013 Q4` | `2013-Q2` | Apr–Jun 2013 | 36,503 | 20,691 | $19,013,469,394.04 | 12.57% |
| `2013-2014 Q1` | `2013-Q3` | Jul–Sep 2013 | 28,443 | 16,543 | $12,554,601,092.33 | 8.30% |
| `2013-2014 Q2` | `2013-Q4` | Oct–Dec 2013 | 25,387 | 14,474 | $4,179,698,801.16 | 2.76% |
| `2013-2014 Q3` | `2014-Q1` | Jan–Mar 2014 | 26,257 | 14,648 | $10,118,001,668.73 | 6.69% |
| `2013-2014 Q4` | `2014-Q2` | Apr–Jun 2014 | **40,549** | **23,084** | $15,618,374,092.74 | 10.33% |
| `2014-2015 Q1` | `2014-Q3` | Jul–Sep 2014 | 29,018 | 18,375 | $5,937,650,423.76 | 3.93% |
| `2014-2015 Q2` | `2014-Q4` | Oct–Dec 2014 | 24,389 | 14,403 | $3,828,727,527.57 | 2.53% |
| `2014-2015 Q3` | `2015-Q1` | Jan–Mar 2015 | 24,653 | 14,731 | $8,289,285,224.84 | 5.48% |
| **`2014-2015 Q4`** | **`2015-Q2`** | **Apr–Jun 2015** | 38,477 | 21,551 | **$28,804,820,727.65** | **19.05%** |

### 3.4 Key Seasonal & Anomaly Patterns
1. **Pronounced Fiscal Year-End (Q4 / June) Volume Surge:** Across all 3 fiscal years, **Fiscal Q4 (April–June)** consistently records **~32–34% of annual PO volume** (20,691–23,084 POs/quarter vs. ~14,400–14,800 in Q2/Q3), peaking every **June** (`2013-06`: 8,331 POs; `2014-06`: 10,222 POs; `2015-06`: 9,064 POs) — classic government "use-it-or-lose-it" fiscal year-end purchasing and renewal encumbrances.
2. **Highest-Spending Quarter (`FY 2014-2015 Q4` / `2015-Q2` = $28.80B):** Driven **69.48%** ($20.01B) by `Health Care Services, Department of` Medi-Cal contracts (`Ventura County` $1.98B, `Health Net` $1.95B, `Fresno-Kings-Madera` $1.59B, etc.).
3. **Single Highest-Spending Month (`2013-03` = $23.29B, 15.40% of 3-year spend!):** Drives the #2 quarter (`FY 2012-2013 Q3` = $25.79B), **90.14%** ($23.25B) of which comes from DHCS batch entry of multi-year Medi-Cal managed care amendments on `03/11/2013` (L.A. Care) and `03/27/2013` (Health Plan of San Joaquin).
4. **Fiscal Q2 (Oct–Dec) Trough:** Consistently the lowest-spending quarter in all 3 years ($3.83B–$4.54B).
5. **Day of Week:** **98.38%** of rows are created Monday–Friday (peaking Tuesday at 74,425 rows / 21.51%); only 1.62% on weekends (Saturday 3,654; Sunday 1,965).

---

## 4. Acquisition Types, Acquisition Methods, Contract Spend & CalCard

### 4.1 Acquisition Type
| Acquisition Type | Rows | % Rows | Distinct POs | Net Spend | % Spend | Median Line | Mean Line |
|---|---:|---:|---:|---:|---:|---:|---:|
| `NON-IT Services` | 68,372 | 19.76% | 58,012 | **$140,630,433,996.44** | **92.98%** | $20,000.00 | $2,056,842.48 |
| `NON-IT Goods` | **215,083** | **62.16%** | **113,648** | $4,563,452,346.67 | 3.02% | $1,377.50 | $21,220.13 |
| `IT Services` | 11,516 | 3.33% | 7,846 | $4,461,383,710.80 | 2.95% | $11,401.56 | $387,407.41 |
| `IT Goods` | 50,900 | 14.71% | 24,422 | $1,574,704,064.35 | 1.04% | $1,926.40 | $30,937.21 |
| `IT Telecommunications` | 147 | 0.04% | 101 | $13,606,379.94 | 0.01% | $6,500.00 | $92,560.41 |

*Key insight:* **`NON-IT Goods` drives 62.16% of transaction volume (rows), while `NON-IT Services` drives 92.98% of total dollars ($140.63B)!** Combined IT spend (`IT Goods + IT Services + IT Telecommunications`) totals **$6.05B (4.00%)**.

### 4.2 Top 10 Acquisition Methods by Net Spend
| Acquisition Method | LPA? | Rows | Distinct POs | Net Spend | % Spend | Median Line |
|---|:---:|---:|---:|---:|---:|---:|
| `Informal Competitive` | No | 82,083 | 47,430 | $54,079,476,941.75 | 35.76% | $2,016.60 |
| `Services are specifically exempt by statute` | No | 33,045 | 27,439 | $51,457,095,874.13 | 34.02% | $20,000.00 |
| `Formal Competitive` | No | 18,479 | 12,062 | $26,551,783,280.82 | 17.56% | $20,837.00 |
| `Services are specifically exempt by policy` | No | 11,302 | 8,267 | $9,125,769,445.89 | 6.03% | $6,804.60 |
| `Statewide Contract` | **Yes** | 63,488 | 33,934 | $2,082,267,637.72 | 1.38% | $2,597.10 |
| `Statement of Qualifications` | No | 547 | 382 | $1,734,463,502.28 | 1.15% | $500,000.00 |
| `NCB` | No | 4,439 | 2,758 | $1,297,235,836.37 | 0.86% | $7,594.50 |
| `State Programs` | No | 27,842 | 9,390 | $951,401,793.41 | 0.63% | $366.24 |
| `SB/DVBE Option` | No | 38,500 | 21,284 | $781,038,683.25 | 0.52% | $4,954.44 |
| `Master Service Agreement` | **Yes** | 2,309 | 1,272 | $647,463,462.47 | 0.43% | $6,500.00 |

*Anomaly worth noting:* `Informal Competitive` (defined in the DOCX as *"generally straightforward... usually of lower dollar value"*) accounts for **$54.08B (35.76%)** because DHCS coded several multi-billion-dollar Medi-Cal managed care amendments (`04-36069`, `03-76182`, `04-35401`) as `Informal Competitive`! Meanwhile its median line spend is only **$2,016.60**.

### 4.3 Contract Spend (LPA) & CalCard
- **Contract Spend (`LPA Number` present):** **92,345** rows (**26.69%** of rows), **46,876** POs, **$4,002,886,364.26** (**2.65%** of net spend; median $2,400.00). Non-LPA accounts for **97.35%** of dollars ($147.24B) because mega-service/healthcare contracts do not use DGS LPA contracts.
- **CalCard (`CalCard == "YES"`):** **5,372** rows (**1.55%** of rows), **3,793** POs, **$28,587,463.63** (**0.019%** of net spend; median $1,749.00, mean $5,321.57) — consistent with state purchasing-card limits.

---

## 5. Department Concentration & Rankings

Spending across the **111** departments is extraordinarily concentrated:
- **Top 1 department (`Health Care Services, Department of`):** **65.96%** of total net spend ($99.76B) with only **0.83%** of rows (2,862 rows, 1,636 POs)!
- **Top 5 departments:** **79.48%** of spend | **Top 10:** **89.44%** | **Top 20:** **94.37%**.

### Top 10 Departments by Net Spend vs. Purchase Order Volume

| Rank (Spend) | Department Name | Net Spend | % Spend | Distinct POs | Rows | Median Line |
|---:|---|---:|---:|---:|---:|---:|
| 1 | `Health Care Services, Department of` | $99,759,350,736.42 | 65.96% | 1,636 | 2,862 | $90,000.00 |
| 2 | `Public Health, Department of` | $5,621,707,893.98 | 3.72% | 3,130 | 4,091 | $48,840.00 |
| 3 | `Social Services, Department of` | $5,565,328,198.27 | 3.68% | 1,727 | 2,323 | $3,715.37 |
| 4 | `Corrections and Rehabilitation, Department of` | $4,711,857,451.29 | 3.12% | **36,040** (#1) | **57,537** (#1) | $6,919.00 |
| 5 | `State Hospitals, Department of` | $4,545,650,046.42 | 3.01% | 8,457 | 18,968 | $1,740.00 |
| 6 | `Transportation, Department of` | $4,347,882,799.66 | 2.88% | 14,871 (#3) | 17,644 | $25,740.14 |
| 7 | `High Speed Rail Authority, California` | $3,565,361,682.22 | 2.36% | 264 | 489 | $6,298.50 |
| 8 | `Water Resources, Department of` | $2,790,266,200.90 | 1.84% | 3,918 | 28,331 (#3) | $272.00 |
| 9 | `Correctional Health Care Services` | $2,641,173,667.90 | 1.75% | 28,549 (#2) | 32,250 (#2) | $1,146.98 |
| 10 | `Employment Development Department` | $1,724,960,851.03 | 1.14% | 3,352 | 3,412 | $10,000.00 |

---

## 6. Supplier Landscape & Certified Diversity Spend

- **Concentration (excluding missing code):** Top 10 suppliers = **41.40%** of spend; Top 20 = **57.56%**; Top 50 = **72.15%**; Top 100 = **79.48%**.
- **Top 5 Suppliers by Net Spend** (all Medi-Cal / statewide health plans):
  1. `1029823` — `Health Net Community Solutions, Inc.`: **$13,587,059,000.06** (8.98%, 7 POs, 61 rows)
  2. `1087520` — `L.A. Care Health Plan`: **$11,160,129,000.04** (7.38%, 2 POs, 22 rows)
  3. `1275360` — `Delta Dental of California`: **$8,172,038,064.03** (5.40%, 5 POs, 9 rows)
  4. `1035764` — `Blue Cross of California Partnership Plan, Inc.`: **$7,176,560,939.15** (4.75%, 8 POs, 87 rows)
  5. `1059342` — `Inland Empire Health Plan`: **$5,438,790,000.04** (3.60%, 2 POs, 24 rows)
  - *Caveat:* Supplier `0 | Unknown` ranks **#11** overall at **$2,993,348,097.19** (3,039 POs, 4,473 rows)!
- **Top 5 Suppliers by Purchase Order Count:**
  1. `1065902` — `Prison Industry Authority`: **5,492 POs** (8,508 rows, $332.48M)
  2. `1008361` — `3B INDUSTRIES INC`: **4,163 POs** (6,991 rows, $225.51M)
  3. `12341` — `TAGG Industries, Inc.`: **3,284 POs** (3,983 rows, $11.91M)
  4. `1001584` — `Grainger Industrial Supply`: **3,146 POs** (9,441 rows, $36.31M)
  5. `0` — `Unknown`: **3,039 POs** (4,473 rows, $2.99B) *(followed by `1018638 | CONFIDENTIAL - Information Withheld` at #6 with 2,897 POs)*
  - *Note on row count vs. PO count:* `1743406 | Voyager Fleet Systems Inc` is **#1 by row count** (**13,756 rows**, 3.98% of dataset), yet has only **45 POs** (~306 fleet fuel line items per PO, total spend $4.02M)!
- **Certified Supplier Qualifications (`Supplier Qualifications` non-empty):**
  - Any certification: **141,745 rows (40.97%)**, **86,784 POs**, **$6,384,192,878.34** (**4.22%** of net spend).
  - By major California token (non-mutually exclusive):
    - `CA-SB`: 133,608 rows | 81,665 POs | 6,343 suppliers | **$5,752,309,218.58** (3.80%)
    - `CA-MB`: 79,876 rows | 49,184 POs | 5,141 suppliers | **$3,462,196,573.46** (2.29%)
    - `CA-SBE`: 29,408 rows | 17,268 POs | 856 suppliers | **$703,072,020.42** (0.47%)
    - `CA-DVBE`: 21,146 rows | 13,789 POs | 441 suppliers | **$492,494,933.68** (0.33%)
    - `CA-NP`: 774 rows | 481 POs | 87 suppliers | **$177,427,262.26** (0.12%)

---

## 7. Items, UNSPSC Hierarchy & Geography

### 7.1 Most Frequently Ordered Line Items (Sensitivity Across Definitions — FR-12)
- **By Normalized Uppercase `Item Name` (Row Count):**
  1. `MEDICAL SUPPLIES` — **3,839** rows (3,689 POs, $21.35M)
  2. `CONTRACT` — **3,103** rows (3,100 POs, $371.63M)
  3. `TONER` — **1,918** rows (1,547 POs, $9.67M) *(plus `TONERS`: 621 rows)*
  4. `EW` (Expert Witness abbreviation) — **1,632** rows (1,379 POs, $81.61M)
  5. `OFFICE SUPPLIES` — **1,570** rows (1,493 POs, $5.18M)
  6. `EXPERT WITNESS` — **1,423** rows (1,349 POs, $68.40M)
- **By Standardized UNSPSC `Commodity Title` (Row Count):**
  1. `15101506 | Gasoline or Petrol` — **12,776** rows (1,101 POs, $179.65M)
  2. `44103103 | Printer or facsimile toner` — **7,274** rows (3,651 POs, $25.93M)
  3. `86101605 | Medical vocational training services` — **4,783** rows (4,768 POs, $143.77M)
  4. `85101705 | Public health administration` — **4,204** rows (2,486 POs, **$105.94B = 70.05% of all spend!**)
  5. `81112201 | Maintenance or support fees` — **3,745** rows (2,665 POs, $265.27M)
- **By Sum of `Quantity`:** Dominated by EDD bulk mail envelopes (`3-2019 #10 DOUBLE WINDOW ENVELOPE`: 70,000,000 units), `PHARMACEUTICAL DRUGS` (41.34M units), and `MILK` (20.28M units).

### 7.2 Top 5 UNSPSC Segments by Spend vs. Row Volume
- **By Spend:** `85000000 | Healthcare Services` (**$111.69B**, 73.85%), `80000000 | Management & Business Services` ($5.23B, 3.46%), `81000000 | Engineering/Research/Tech Services` ($4.31B, 2.85%), `93000000 | Politics & Civic Affairs Services` ($3.93B, 2.60%), `86000000 | Education & Training Services` ($3.35B, 2.22%).
- **By Row Volume:** `43000000 | IT Broadcasting & Telecom` (**32,681 rows**, 9.45%), `50000000 | Food Beverage & Tobacco` (27,875, 8.06%), `44000000 | Office Equipment & Supplies` (27,745, 8.02%), `81000000 | Engineering/Tech Services` (17,350, 5.01%), `42000000 | Medical Equipment & Supplies` (16,491, 4.77%).

### 7.3 Geographic Distribution (`Supplier Zip Code`)
- **California (`90001`–`96162`):** **246,456 rows (71.23%)**, 148,826 POs, **$134.47B (88.91%)**.
- **Missing ZIP:** **70,110 rows (20.26%)**, **$10.54B (6.97%)**.
- **Other US States (valid 5-digit):** **27,151 rows (7.85%)**, **$5.83B (3.86%)**.
- **Non-US / Non-Standard ZIP (4-digit stripped zeros & foreign):** **2,301 rows (0.67%)**, **$399.46M (0.26%)**.
- Top ZIP by spend: `95670` (Rancho Cordova, CA — $22.52B, Health Net & Delta Dental). Top ZIP by row count (non-missing): `95691` (West Sacramento, CA — 11,643 rows) and `95814` (Downtown Sacramento — 11,510 rows).

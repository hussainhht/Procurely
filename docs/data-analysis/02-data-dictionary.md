# 02 — Data Dictionary & Official Documentation Reconciliation

> **Sources:**
> - Official DGS PDF: `archive/DGS PURCHASING DATA DICTIONARY.pdf` (29 fields)
> - Official Acquisition Methods DOCX: `archive/Purchase_Order_Data_Extract__2012-2015_Acquistion_Methods.docx` (21 methods)
> - Complete CSV profiling: [`scripts/analysis/01_explore_overview.py`](../../scripts/analysis/01_explore_overview.py) & [`scripts/analysis/02_data_quality.py`](../../scripts/analysis/02_data_quality.py)

---

## 1. Complete 31-Column Data Dictionary

This table reconciles every column in `PURCHASE ORDER DATA EXTRACT 2012-2015_0.csv` against the official DGS Data Dictionary PDF and empirical findings from all 346,018 rows.

| # | CSV Column | Official PDF Description (Verbatim / Summarized) | Raw CSV Type & Format | Observed Reality & Discrepancies vs. Official Docs |
|---:|---|---|---|---|
| 1 | `Creation Date` | System Date | String `MM/DD/YYYY` | **Verified clean:** 0 missing, 0 invalid; range `07/02/2012`–`06/30/2015`. Primary date field. |
| 2 | `Purchase Date` | Date of purchase order entered by user; can be backdated, so Creation Date is primarily used | String `MM/DD/YYYY` | **Noisy:** 17,436 missing (5.04%), 26 unparseable (`07/01/2511`, `12/10/6070`), valid-format dates span `10/01/1911`–`02/15/2238`. |
| 3 | `Fiscal Year` | Derived from Creation Date; CA FY runs July 1 – June 30 | String `YYYY-YYYY` | **Verified clean:** 3 values (`2012-2013`, `2013-2014`, `2014-2015`); **0 mismatches** with `Creation Date`. |
| 4 | `LPA Number` | Leveraged Procurement Agreement (Contract) Number; presence denotes contract spend | String (len 2–16) | Populated in 92,345 rows (26.69%, 1,420 distinct contracts). **100% aligned** with the 7 LPA Acquisition Methods. |
| 5 | `Purchase Order Number` | PO Number; not unique across departments | String (len 1–32) | 0 missing; 200,533 distinct. **2,966** PO numbers shared across >1 department. **657** rows suffer Excel scientific notation (`8.26e+014`). |
| 6 | `Requisition Number` | Requisition Number; not unique across departments *(Note: PDF text contains copy-paste typo saying "same purchase order number")* | String (len 4–11) | 95.85% missing (14,369 populated; 5,997 distinct). Equals `Purchase Order Number` in 13,549 of 14,369 rows (94.29%). |
| 7 | `Acquisition Type` | Type of Acquisition: Non-IT Goods, Non-IT Services, IT Goods, IT Services | String (5 values) | **Discrepancy:** CSV uses uppercase `NON-IT` (`NON-IT Goods`, `NON-IT Services`) and includes a **5th undocumented value**: `IT Telecommunications` (147 rows). |
| 8 | `Sub-Acquisition Type` | Depends on Acquisition Type | String (25 values) | 80.25% missing; populated almost exclusively for `NON-IT Services` (68,337 rows). Contains source typo **`Expert Witneses`** (3,800 rows). |
| 9 | `Acquisition Method` | Type of acquisition used to make purchase (see supplemental DOCX) | String (20 values) | **Discrepancy:** CSV stores abbreviations (`CMAS`, `NCB`, `LCB`, `CRP`, `SB/DVBE Option`, `WSCA/Coop`, `Special Category Request (SCR)`) rather than full DOCX names (see Section 2). |
| 10 | `Sub-Acquisition Method` | Depends on Acquisition Method | String (16 values) | 91.07% missing (30,896 rows); populated only when `Acquisition Method` is `State Programs` or `NCB`. |
| 11 | `Department Name` | Name of purchasing department (normalized field) | String (111 values) | 0 missing. Standardized inverted naming (e.g., `Transportation, Department of`, `Health Care Services, Department of`). |
| 12 | `Supplier Code` | Supplier code (normalized field) | String (len 1–9) | 36 missing (all FY 2014-2015); 25,239 distinct. Includes placeholder **`0`** (`Unknown`, 4,473 rows, $2.99B) and redacted **`1018638`** (`CONFIDENTIAL - Information Withheld`, 3,426 rows). |
| 13 | `Supplier Name` | Supplier name entered at registration | String (len 3–80) | 36 missing (exact same 36 rows as `Supplier Code`). Strictly 1 name per `Supplier Code`, but 438 raw names (648 case-insensitive) map to >1 code. |
| 14 | `Supplier Qualifications` | Certified SB, SBE, DVBE, NP, MB; non-mutually exclusive combinations | Space-delimited string | 59.04% missing; 278 combinations from **16 distinct tokens** (far beyond the 5 listed in PDF; see Section 3). |
| 15 | `Supplier Zip Code` | Supplier Zip Code | String (len 3–12) | 20.26% missing (70,110 rows). 262,270 5-digit, 11,300 ZIP+4, **2,338** non-standard (4-digit stripped leading zeros like `1760`, Canadian postal codes like `V8V1P8`). |
| 16 | `CalCard` | State credit card used for purchase? Yes/No | String (`NO` / `YES`) | **Minor discrepancy:** Uppercase `NO` (340,646; 98.45%) and `YES` (5,372; 1.55%), not title-case `Yes`/`No`. 0 missing. |
| 17 | `Item Name` | Name of items being purchased | Free text (len 1–101) | 30 missing (all Correctional Health Care Services). High heterogeneity (180,031 raw / 163,528 uppercase distinct), includes abbreviations (`ew`, `tra`, `TAA`) and contract IDs (`04-36069 A10`). |
| 18 | `Item Description` | Description of items being purchased | Free text (len 1–3,380) | 45 missing (the 30 blank rows + 15 rows with `Item Name` only). 41,146 rows contain newlines; 1,637 rows say `"confidential"`. |
| 19 | `Quantity` | Quantity of items being purchased | Numeric string | 30 missing; 0 parse failures. Strictly positive (`> 0`, min `0.0001` across 2 rows, max `20,000,000`; 0 zero or negative rows). **2,397** rows are non-integer (e.g., `4.5`, `0.01`, `0.0001`). |
| 20 | `Unit Price` | Unit price of items | Currency string | 30 missing; 0 parse failures. Always `$` prefix, no commas, negative formatted as `$-X.XX` (1,438 rows). Rounded to 2 decimal places (`$0.01`). |
| 21 | `Total Price` | Total price of items. **Does not include taxes or shipping.** | Currency string | 30 missing; 0 parse failures. Same `$-X.XX` format. 7,519 zero-dollar rows; 1,438 negative rows; 337,031 positive rows. Authoritative spend field. |
| 22 | `Classification Codes` | UNSPSC v.14 codes; may hold multiple codes per row entered in eSCPRS | Newline-delimited string | 1,017 missing (0.29%). **58,848** rows contain >1 code separated by `\n`. Hard-truncated at **255 characters**. |
| 23 | `Normalized UNSPSC` | First 8 digits of classification code *(PDF claims "identifies the entire purchase order")* | Digit string (len 6–8) | 1,017 missing. **Discrepancy vs. PDF:** Actually varies per line item in 44.82% of multi-row POs! 18 rows have length 6 or 7; 2 rows differ from first 8 chars of `Classification Codes`. |
| 24 | `Commodity Title` | Correlated commodity title (UNSPSC v.14) | String (13,220 distinct) | 3,295 missing: 1,017 missing `Normalized UNSPSC` + **2,278** rows with unmapped/invalid UNSPSC codes (257 distinct codes). |
| 25 | `Class` | Correlated class number (8-digit `XXXXXX00`) | Digit string (len 8) | 3,295 missing; 2,363 distinct. 100% prefix-consistent with `Normalized UNSPSC`. |
| 26 | `Class Title` | Correlated class title (UNSPSC v.14) | String (2,360 distinct) | 3,295 missing. 3 fewer distinct titles than `Class` codes (duplicate titles across distinct class codes). |
| 27 | `Family` | Correlated family number (8-digit `XXXX0000`) | Digit string (len 7–8) | 3,295 missing; 409 distinct. **28 rows** have 7-digit typo **`3018000`** (`Plumbing fixtures`, missing a trailing `0`). |
| 28 | `Family Title` | Correlated family title (UNSPSC v.14) | String (411 distinct) | 3,295 missing. 2 more distinct titles than `Family` codes (minor title variations for same code). |
| 29 | `Segment` | Correlated segment number (8-digit `XX000000`) | Digit string (len 8) | 3,295 missing; 56 distinct. 100% prefix-consistent with `Normalized UNSPSC`. |
| 30 | `Segment Title` | **UNDOCUMENTED in PDF** | String (56 distinct) | 3,295 missing; 1-to-1 with `Segment`. Correlated UNSPSC v.14 segment title. |
| 31 | `Location` | **UNDOCUMENTED in PDF** | Multiline string | 70,110 missing (20.26%). Format `"<ZIP>\n(<lat>, <lon>)"` (272,706 with coords; 3,202 ZIP-only without coords). Derived from `Supplier Zip Code` (likely Socrata/open-data portal geocoding). |

---

## 2. Acquisition Methods Reconciliation (CSV vs. Official DOCX)

The supplemental DOCX (`Purchase_Order_Data_Extract__2012-2015_Acquistion_Methods.docx`) documents **21** acquisition methods, whereas the CSV contains **20** distinct values. **Every value reconciles cleanly once abbreviations and a DOCX typo are mapped**, with 1 documented method unused in 2012–2015:

| CSV Value | DOCX Full Name | DOCX Abbr. | LPA? | CSV Rows | Policy / Statutory Summary (from Official DOCX) |
|---|---|---|:---:|---:|---|
| `Informal Competitive` | Informal Competitive | — | No | 82,083 | Straightforward / lower-dollar solicitations (RFQ or IFB). |
| `Statewide Contract` | Statewide Contract | — | **Yes** | 63,488 | DGS-awarded competitively bid contracts for repetitive multi-dept goods; generally unlimited dollar threshold. |
| `SB/DVBE Option` | Small Business/Disabled Veterans Business Enterprise | `SB/DVBE Option` | No | 38,500 | GC §14838.5(a)–(b): competitive solicitation ($5,000.01–$249,999.99) targeting certified SB or DVBE suppliers. |
| `Services are specifically exempt by statute` | *Service* are specifically exempt by statute *(DOCX typo)* | — | No | 33,045 | Exempt from advertising/bidding/NCB by statute; purchasing authority thresholds still apply. |
| `State Programs` | State Programs | — | No | 27,842 | Property Reuse (Surplus), CALPIA (Prison Industry Authority), Office of State Publishing (OSP), Fleet, etc. |
| `Fair and Reasonable` | Fair and Reasonable | — | No | 25,400 | GC §14838.5(c): under $5,000.00 transactions; ≥2 quotes if single source not demonstrably fair/reasonable. |
| `WSCA/Coop` | Western States Contracting Alliance | `WSCA/Coop` | **Yes** | 19,478 | Multi-state cooperative contracts (WSCA/NASPO); 3 offers not required, price comparisons encouraged. |
| `Formal Competitive` | Formal Competitive | — | No | 18,479 | Complex, higher-risk, higher-dollar formal IFB solicitations. |
| `Services are specifically exempt by policy` | Services are specifically exempt by policy | — | No | 11,302 | Exempt from advertising/bidding/NCB by policy; purchasing authority dollar thresholds still apply. |
| `Emergency Purchase` | Emergency Purchase | — | No | 10,186 | Exempt from competition by law; under control agency oversight. |
| `NCB` | Non-Competitive Bid | `NCB` | No | 4,439 | PCC §10301–10302: emergencies protecting public health/safety/welfare, or sole-source goods/services. |
| `CMAS` | California Multiple Awards Schedule | `CMAS` | **Yes** | 3,514 | Federal GSA multiple award pricing with California T&Cs (IT & Non-IT goods/services). |
| `Master Service Agreement` | Master Service Agreement | — | **Yes** | 2,309 | DGS competitively bid pre-qualified vendor agreements for services. |
| `Software License Program` | Software License Program | — | **Yes** | 1,949 | Pre-qualified supplier list for software licensing *(Note: DOCX text states "further competition is required")*. |
| `Master Purchase/Price Agreement` | Master Purchase/Price Agreement | — | **Yes** | 1,528 | DGS competitively bid pre-qualified vendor agreements for goods/pricing. |
| `CRP` | Community-based Rehabilitation Program | `CRP` | No | 685 | WIC §19404: exempt from competition by law; under control agency oversight. |
| `Special Category Request (SCR)` | Special Category Request | `SCR` | No | 677 | DGS pre-approved category where viable competition is impossible or time-critical. |
| `Statement of Qualifications` | Statement of Qualifications | — | No | 547 | Qualification-based selection of professional services (e.g., A&E). |
| `LCB` | Limited Competitive Bidding | `LCB` | No | 488 | PCC §10301–10302 limited bidding for non-IT goods (emergencies or sole-meeting goods). *(DOCX text has "LTB" typo)*. |
| `State Price Schedule` | State Price Schedule | — | **Yes** | 79 | Non-competitively bid fixed-price agreements for goods established by DGS/PD. |
| *(Not present in CSV)* | `Master Rental Agreement` | — | — | **0** | Documented in DOCX ("Please see Master Purchase/Price Agreement"), 0 rows in 2012–2015 data. |

> **Agent Prompting Implication (Recommendation):** When users ask about "CMAS" vs. "California Multiple Awards Schedule", or "Non-Competitive Bid" vs. "NCB", or "WSCA", the future AI agent MUST map synonyms to the exact CSV string stored in MongoDB (e.g., `CMAS`, `NCB`, `WSCA/Coop`, `SB/DVBE Option`, `Special Category Request (SCR)`).

---

## 3. Supplier Qualifications Token Inventory

The PDF Data Dictionary mentions only 5 qualification categories (`SB`, `SBE`, `DVBE`, `NP`, `MB`), whereas the actual CSV contains **16 distinct whitespace-separated tokens** across 141,745 populated rows:

| Token | Row Count | Documented in PDF? | Observed Meaning / Source |
|---|---:|:---:|---|
| `CA-SB` | 133,608 | Yes (as `SB`) | California Certified Small Business |
| `CA-MB` | 79,876 | Yes (as `MB`) | California Certified Microbusiness |
| `CA-SBE` | 29,408 | Yes (as `SBE`) | California Small Business Enterprise |
| `CA-DVBE` | 21,146 | Yes (as `DVBE`) | California Disabled Veteran Business Enterprise |
| `SB` | 19,399 | Yes | Unprefixed Small Business code (often co-occurs with `CA-SB`) |
| `CDVBE` | 11,313 | No | Certified DVBE variant (frequently co-occurs with `CA-DVBE`) |
| `WBE` | 4,519 | No | Woman-Owned Business Enterprise |
| `SDVOSB` | 3,219 | No | Service-Disabled Veteran-Owned Small Business (federal) |
| `WOSB` | 3,003 | No | Women-Owned Small Business (federal) |
| `MBE` | 2,708 | No | Minority-Owned Business Enterprise |
| `MOSB` | 1,633 | No | Minority-Owned Small Business |
| `DBE` | 1,500 | No | Disadvantaged Business Enterprise |
| `CA-NP` | 774 | Yes (as `NP`) | California Nonprofit |
| `DVBE12324` | 577 | **No (Anomaly)** | Hardcoded/malformed certification ID token (`DVBE` + certification number) |
| `DVBE` | 406 | Yes | Unprefixed DVBE variant |
| `SBASDB` | 280 | No | SBA Small Disadvantaged Business (federal) |

---

## 4. Facts, Recommendations, and Uncertainties

- **Verified Facts:** All 31 columns profiled; exact reconciliation between CSV values, PDF Data Dictionary, and DOCX Acquisition Methods table established; 2 undocumented columns (`Segment Title`, `Location`), 1 undocumented `Acquisition Type` (`IT Telecommunications`), 11 undocumented `Supplier Qualifications` tokens, and 8 exact naming discrepancies in `Acquisition Method` identified.
- **Recommendations:**
  1. Include the reconciled synonym table (especially `Acquisition Method` full names ↔ abbreviations and `Supplier Qualifications` tokens) in the AI agent's schema context (`REC-02`).
  2. Store `Supplier Qualifications` as an array of tokens in MongoDB so `$in` / `$all` queries work reliably without fragile regexes.
- **Uncertainties:**
  - The official DOCX states under `Software License Program` that *"A pre-qualified list of suppliers exists and therefore further competition is required"* — likely a typo in the original DGS document ("is *not* required" or "further competition among pre-qualified suppliers is required"); we preserve the official wording verbatim without guessing intent.
  - The exact meaning of `Sub-Acquisition Type` values is deferred by the PDF to an external *"data dictionary for additional information"* not included in the Kaggle archive.

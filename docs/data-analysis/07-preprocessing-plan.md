# 07 — Data Preprocessing & Ingestion Plan

> **Guiding Principle:** Preserve the original raw CSV (`archive/PURCHASE ORDER DATA EXTRACT 2012-2015_0.csv`) completely untouched and read-only. Perform all cleaning, type conversion, normalization, and validation deterministically during the reproducible MongoDB import pipeline (`REC-01`), retaining all **346,018** rows while attaching explicit `data_quality` flags instead of silently dropping ambiguous records.

---

## 1. End-to-End Ingestion Architecture

```text
archive/PURCHASE ORDER DATA EXTRACT 2012-2015_0.csv  (READ-ONLY, 346,018 rows)
        |
        v
  1. Strict RFC 4180 CSV Reader (UTF-8, dtype=str, keep_default_na=False)
        |
        v
  2. Field-Level Parsing, Normalization & Derived Fields
        |
        v
  3. Non-Destructive Anomaly Flagging (data_quality subdocument)
        |
        v
  4. Batch Upsert / Bulk Write to MongoDB (purchase_order_lines, batch=5,000)
        |
        v
  5. Post-Import Verification Gate (Row count, PO count, Net Spend reconciliation)
        |
        v
  6. Index Creation (11–12 indexes defined in 06-mongodb-schema.md)
```

---

## 2. Issue-by-Issue Handling Matrix

Every data quality issue uncovered in [`03-data-quality.md`](./03-data-quality.md) has an explicit, deterministic handling rule:

| # | Identified Issue | Scope | Strategy | Exact Transformation Rule |
|---:|---|---:|---|---|
| 1 | Embedded newlines in quoted CSV fields | 275,908+ rows | **Parse safely** | Read with Python `csv.DictReader` / `pandas.read_csv(..., dtype=str, keep_default_na=False)`; never line-split. |
| 2 | Empty strings representing nulls | All optional cols | **Normalize to `null`** | Trim leading/trailing whitespace; convert `""` to BSON `null` (never store `""` or `"NaN"` strings). |
| 3 | `Creation Date` string (`MM/DD/YYYY`) | 346,018 rows | **Parse + enrich** | Parse strictly `%m/%d/%Y` → UTC `ISODate`. Derive `creation_year`, `creation_month`, `creation_year_month`, `calendar_quarter`, `fiscal_quarter_num`, `fiscal_quarter`. Assert 0 parse failures and 0 FY mismatches. |
| 4 | `Purchase Date` missing (17,436), unparseable (26), or extreme year typos (256: `1911`–`2238`) | 17,718 affected | **Preserve raw + sanitize typed field** | Store raw trimmed value in `purchase_date_raw`. Parse `%m/%d/%Y`: if valid AND year in `[1980, 2020]`, store `ISODate` in `purchase_date` and `purchase_date_status = "valid"`; if unparseable → `null` + `"invalid_format"`; if outside `[1980, 2020]` → `null` + `"out_of_range_typo"`; if empty → `null` + `"missing"`. |
| 5 | Currency strings (`$X.XX`, `$-X.XX`) | 345,988 rows | **Strict numeric parse** | Strip `$`, handle leading `-` after `$`, parse to `float64` (`Double`, or `Decimal128` if enabled). Assert 0 parse failures on non-empty values. |
| 6 | Negative `Unit Price` & `Total Price` | 1,438 rows | **Retain + flag** | Keep signed negative values faithfully (proven legitimate amendments/credits/cancellations). Set `is_negative_adjustment = (total_price < 0)`. |
| 7 | Zero-dollar rows (`$0.00`) | 7,519 rows | **Retain + flag** | Keep `0.0` (proven no-cost / time-only amendments). Set `is_zero_dollar = (total_price == 0)`. |
| 8 | `Quantity × Unit Price ≠ Total Price` | 4,256 rows (`>$0.01`) | **Keep `Total Price` authoritative** | Never overwrite `total_price` (4,254/4,256 are 2-decimal `unit_price` rounding). Store `data_quality.arithmetic_diff = round(abs(qty * unit_price - total_price), 2)` for auditability. |
| 9 | Blank item/price rows (all 5 fields empty) | 30 rows (CHCS) | **Retain + flag** | Keep row for PO count accuracy; set `quantity`, `unit_price`, `total_price`, `item.*` to `null` and `data_quality.has_missing_item_price = true`. |
| 10 | Exact duplicate rows (all 31 cols equal) | 2,084 excess rows | **Retain + flag (do NOT drop)** | Compute hash across raw 31 columns during staging pass: mark occurrences 2..N with `is_exact_duplicate_occurrence = true` and all members with `exact_duplicate_group_size = N`. Preserves exact raw totals while enabling deduplicated queries if desired. |
| 11 | Cross-department PO number collisions | 2,966 PO strings | **Composite key** | Generate `po_key = f"{department_name}||{purchase_order_number}"` on every document. |
| 12 | Excel scientific-notation PO numbers (`8.26e+014`) | 657 rows | **Preserve raw + flag** | Keep exact raw string (irreversible precision loss; cannot reconstruct original digits). Flag `data_quality.is_po_number_corrupted = true` when matching `^\d+(\.\d+)?[eE]\+\d+$` or known zero-truncated patterns. |
| 13 | Placeholder / missing suppliers (`0`/`Unknown`, `1018638`/`CONFIDENTIAL`, 36 missing) | 7,935 rows | **Retain + flag** | Store `supplier.code` as `String\|Null` and set `supplier.is_placeholder = true` for `code in {None, "0", "1018638"}`. |
| 14 | `Supplier Qualifications` space-delimited multi-values | 141,745 rows | **Tokenize to array** | Split on whitespace into deduplicated sorted array `supplier.qualifications` (e.g., `["CA-MB", "CA-SB"]`), `[]` if empty; set `supplier.is_certified = len(tokens) > 0`. Keep raw tokens intact (including `DVBE12324` without inventing corrections). |
| 15 | `Supplier Zip Code` 4-digit leading-zero stripping (`1760`) & ZIP+4 | 2,338 non-std + 11,300 ZIP+4 | **Preserve raw + normalize `zip_code_5`** | Store raw value in `supplier.zip_code_raw`. For `zip_code_5`: if `^\d{5}`, extract first 5 digits; if `^\d{4}$` (pure 4-digit US East Coast ZIP), left-pad with `"0"` (`"1760"` → `"01760"`) **only in `zip_code_5`**; if foreign/alphanumeric (e.g., Canadian `V8V1P8`), set `zip_code_5 = null`. |
| 16 | `Location` multiline geocoded string | 275,908 rows | **Parse to GeoJSON `Point`** | Extract `(lat, lon)` via regex `\((-?\d+\.\d+),\s*(-?\d+\.\d+)\)`; validate `lat in [-90, 90]`, `lon in [-180, 180]`, not `(0, 0)`. Store GeoJSON `{"type": "Point", "coordinates": [lon, lat]}` (note GeoJSON `[lon, lat]` order!). Set `null` for the 3,202 un-geocoded rows. |
| 17 | `CalCard` (`YES`/`NO`) | 346,018 rows | **Convert to Boolean** | `"YES"` → `true`, `"NO"` → `false`; assert no other values exist. |
| 18 | `Item Name` case/whitespace heterogeneity | 345,988 rows | **Preserve raw + add normalized** | Preserve trimmed `item.name` (collapsing embedded `\n` in 26 rows to single space in normalized form); add `item.name_normalized = re.sub(r"\s+", " ", name.strip()).upper()`. |
| 19 | `Classification Codes` multiline & `Family` 7-digit typo (`3018000`) | 58,848 multiline; 28 typo | **Array + safe code fix** | Split `Classification Codes` on `\n` into array `unspsc.classification_codes` (trimmed, non-empty). Fix confirmed 7-digit typo `Family == "3018000"` (`Plumbing fixtures`) → `"30180000"`. Leave the 2,278 unmapped `Normalized UNSPSC` titles as `null` (do NOT fabricate titles without an official UNSPSC v.14 table). |
| 20 | `Sub-Acquisition Type` typo (`Expert Witneses`) | 3,800 rows | **Preserve verbatim (with note)** | Keep raw value `"Expert Witneses"` (or normalize consistently if documented in agent schema). **Recommendation:** Preserve verbatim during ingestion so counts match the raw CSV 100%, and document the spelling in the AI agent's enum context! |

---

## 3. Post-Import Validation Gate (Automated Reconciliation Assertions)

Before marking any MongoDB import complete, the import script **must** run an automated verification gate against the database and fail loudly if any invariant deviates from the ground-truth raw CSV calculations:

| Check | Expected Ground Truth | Tolerance |
|---|---:|---|
| Total document count in `purchase_order_lines` | **346,018** | Exact (`0`) |
| Distinct `po_key` count | **204,002** | Exact (`0`) |
| Net `SUM(total_price)` | **$151,243,580,498.20** | `±$0.01` |
| Gross positive `SUM(total_price)` (`> 0`) | **$151,415,356,529.76** | `±$0.01` |
| Negative `SUM(total_price)` (`< 0`) | **-$171,776,031.56** (1,438 docs) | Exact (`0` docs, `±$0.01`) |
| Null `creation_date` count | **0** | Exact (`0`) |
| Distinct `fiscal_year` values | **3** (`2012-2013`: 108,845; `2013-2014`: 120,636; `2014-2015`: 116,537) | Exact (`0`) |
| Distinct `department_name` count | **111** | Exact (`0`) |
| `is_contract_spend == true` count | **92,345** ($4,002,886,364.26) | Exact (`0` docs, `±$0.01`) |
| `calcard == true` count | **5,372** ($28,587,463.63) | Exact (`0` docs, `±$0.01`) |
| `data_quality.has_missing_item_price == true` count | **30** | Exact (`0`) |

---

## 4. Idempotency & Raw Data Preservation

- **Raw dataset immutability:** `archive/PURCHASE ORDER DATA EXTRACT 2012-2015_0.csv`, `DGS PURCHASING DATA DICTIONARY.pdf`, and `Purchase_Order_Data_Extract__2012-2015_Acquistion_Methods.docx` are strictly read-only inputs and are never overwritten, moved, or deleted.
- **Re-runnability:** The import script supports `--drop` (clean rebuild) or idempotent upsert keyed by `source_row_number`, logging runtime, batch counts, anomaly counters, and post-import validation pass/fail results.

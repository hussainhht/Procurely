# 06 — MongoDB Schema Design

> **Design Goal:** Design a simple, query-friendly, index-optimized MongoDB schema grounded directly in the 31 verified CSV columns, the business rules in [`05-business-rules.md`](./05-business-rules.md), and the functional requirements (`FR-02`, `FR-05`, `FR-10`–`FR-13`, `REC-01`–`REC-08`) in [`docs/REQUIREMENTS.md`](../REQUIREMENTS.md).

---

## 1. Architectural Choice: Single Line-Item Collection (`purchase_order_lines`)

### Recommendation: One Primary Collection (`purchase_order_lines`) at Line-Item Grain
We recommend storing **all 346,018 rows as 346,018 documents** in a single primary collection named **`purchase_order_lines`** (database: `procurely`), rather than normalizing into separate `purchase_orders` + `line_items` collections or embedding line items inside PO documents.

### Reasoning Grounded in Actual Data
1. **Matches Analytical Workload Without `$lookup` or `$unwind`:**
   - **Line-item queries** (`FR-12` frequent items, UNSPSC commodity analysis, negative line adjustments, item search) run directly at document level with zero `$unwind` overhead.
   - **Spending aggregations** (`FR-11` quarterly spend, department/supplier/method spend) are simple `$match -> $group -> $sum: "$total_price"` pipelines — exact and fast.
   - **Purchase order counts** (`FR-10` orders created in a period) are clean, accurate 2-stage aggregations on the indexed composite field `po_key`: `$match -> $group: {_id: "$po_key"} -> $count: "order_count"`!
2. **Avoids Header-Inconsistency & Embedding Edge Cases:**
   - As verified in [`01-dataset-overview.md`](./01-dataset-overview.md), **78** `(Department, PO)` groups have >1 `Supplier Code` (Excel scientific notation collisions), **76** have >1 `Creation Date`, **47** have >1 `Acquisition Method`, and **4** have >1 `CalCard` value. Embedding line items under a single PO header would force arbitrary lossy choices for those conflicting headers.
   - Some POs contain up to **601 line items** (`Water Resources PO 4500211314`). While under MongoDB's 16 MB BSON limit, embedding makes LLM-generated queries far more error-prone (requiring `$unwind` before filtering by UNSPSC, Item Name, or `total_price`, and risking accidental double-counting of header fields).
3. **LLM Query-Generation Reliability (`FR-05`):**
   - A flat (lightly grouped) single-collection document model dramatically reduces hallucinated field paths and complex `$lookup` / `$unwind` bugs in LLM-generated MongoDB aggregation pipelines.
4. **Optional Pre-Aggregated Materialized View (`purchase_orders_summary`) — Deferred/Optional:**
   - With 346,018 documents (~180–250 MB uncompressed in WiredTiger, ~50–80 MB compressed on disk), MongoDB executes indexed `$match + $group` pipelines in tens to low hundreds of milliseconds. A second collection is unnecessary for the prototype and would complicate the LLM's collection-selection step.

---

## 2. Document Schema & BSON Data Types (`purchase_order_lines`)

Field names use clean, consistent `snake_case` (eliminating spaces and hyphens that cause quoting errors in LLM-generated JSON pipelines). Derived helper fields (`po_key`, `creation_year`, `creation_month`, `fiscal_quarter`, `calendar_quarter`, `is_contract_spend`, `item_name_normalized`, etc.) eliminate complex date-math and string-parsing bugs at query time!

```json
{
  "_id": ObjectId("..."),
  "source_row_number": NumberInt(1),

  "po_key": "Consumer Affairs, Department of||REQ0011118",
  "purchase_order_number": "REQ0011118",
  "requisition_number": "REQ0011118",
  "lpa_number": "7-12-70-26",
  "is_contract_spend": true,

  "creation_date": ISODate("2013-08-27T00:00:00Z"),
  "creation_year": NumberInt(2013),
  "creation_month": NumberInt(8),
  "creation_year_month": "2013-08",
  "calendar_quarter": "2013-Q3",
  "fiscal_year": "2013-2014",
  "fiscal_quarter_num": NumberInt(1),
  "fiscal_quarter": "2013-2014 Q1",

  "purchase_date": null,
  "purchase_date_raw": null,
  "purchase_date_status": "missing",

  "department_name": "Consumer Affairs, Department of",
  "acquisition_type": "IT Goods",
  "sub_acquisition_type": null,
  "acquisition_method": "WSCA/Coop",
  "sub_acquisition_method": null,
  "calcard": false,

  "supplier": {
    "code": "1740272",
    "name": "Pitney Bowes",
    "name_normalized": "PITNEY BOWES",
    "qualifications": ["CA-SB", "CA-MB"],
    "is_certified": true,
    "is_placeholder": false,
    "zip_code_raw": "95841",
    "zip_code_5": "95841",
    "location": {
      "type": "Point",
      "coordinates": [-121.346136, 38.662263]
    }
  },

  "item": {
    "name": "USB",
    "name_normalized": "USB",
    "description": "USB"
  },

  "quantity": Double(1.0),
  "unit_price": Double(1.00),
  "total_price": Double(1.00),
  "is_negative_adjustment": false,
  "is_zero_dollar": false,

  "unspsc": {
    "classification_codes": ["76121504"],
    "normalized_code": "76121504",
    "commodity_title": "Solid waste disposal",
    "class_code": "76121500",
    "class_title": "Refuse collection and disposal",
    "family_code": "76120000",
    "family_title": "Refuse disposal and treatment",
    "segment_code": "76000000",
    "segment_title": "Industrial Cleaning Services"
  },

  "data_quality": {
    "has_missing_item_price": false,
    "is_po_number_corrupted": false,
    "is_exact_duplicate_occurrence": false,
    "exact_duplicate_group_size": NumberInt(1),
    "arithmetic_diff": Double(0.0)
  }
}
```

### Field-by-Field BSON Type Rationale

| Field(s) | BSON Type | Why This Type? |
|---|---|---|
| `source_row_number` | `Int32` | 1-based CSV row index (`1..346,018`) for deterministic traceability & idempotent re-imports. |
| `po_key` | `String` | Precomputed `"<department_name>||<purchase_order_number>"`; enables 1-field `$group` / `distinct` order counts without cross-department collisions. |
| `creation_date` | `Date` (`ISODate`, UTC midnight) | Enables native MongoDB range queries (`$gte`/`$lt`) and `$dateTrunc`; 0 nulls guaranteed. |
| `creation_year`, `creation_month`, `fiscal_quarter_num` | `Int32` | Precomputed integer fields avoid `$year`/`$month` expressions on every query and allow index-backed filtering. |
| `fiscal_year`, `fiscal_quarter`, `calendar_quarter`, `creation_year_month` | `String` | Exact indexed labels (`"2014-2015 Q4"`, `"2015-Q2"`, `"2014-06"`) make `FR-10`/`FR-11` LLM pipelines trivial and bug-free! |
| `purchase_date` / `purchase_date_raw` / `purchase_date_status` | `Date\|Null`, `String\|Null`, `String` | Valid plausible dates (`1980–2020`) stored as `ISODate`; invalid/typo dates (`1911`, `2511`, `6070`) stored as `null` in `purchase_date` while preserving `purchase_date_raw` and tagging `purchase_date_status` (`"valid"`, `"missing"`, `"invalid_format"`, `"out_of_range_typo"`). |
| `calcard`, `is_contract_spend`, `is_negative_adjustment`, `is_zero_dollar`, `supplier.is_certified`, `supplier.is_placeholder` | `Boolean` | Replaces `"YES"`/`"NO"` and null-existence checks with clean boolean predicates. |
| `quantity`, `unit_price`, `total_price` | **`Double` (`float64`)** *(or `Decimal128`)* | **Decision rationale:** `Decimal128` eliminates binary float drift (exact cent precision), whereas `Double` is simpler in Python/JSON serialization (`json.dumps` fails on `bson.Decimal128` without custom encoders). **Recommendation:** Use **`Double`** for prototype simplicity (all totals round accurately to 2 decimals across 346k rows — max IEEE-754 error on $151B is `<$0.0001`), OR **`Decimal128`** if strict accounting precision is preferred (with a small FastAPI serializer). We recommend **`Double`** rounded to 2 decimals on display, and note `Decimal128` as an optional upgrade. |
| `supplier.code` | `String\|Null` | Must be `String`, NOT integer, to safely handle leading zeros or future alphanumeric codes. |
| `supplier.qualifications` | `Array<String>` | Tokenized array (`["CA-SB", "CA-MB"]`) enables fast indexed multikey `$in`/`$all` queries instead of regexes. |
| `supplier.location` | GeoJSON `Point` (`[lon, lat]`) or `Null` | Standard MongoDB GeoJSON (`[longitude, latitude]` order!) parsed from `"ZIP\n(lat, lon)"` for optional `2dsphere` queries; `null` when coordinates missing. |
| `unspsc.classification_codes` | `Array<String>` | Split on `\n` into clean array of codes; `unspsc.normalized_code` kept as `String` (preserves leading digits, avoids numeric coercion). |
| `unspsc.*_code` | `String\|Null` | Preserves 8-digit string format (`"85000000"`); fixes 28 rows of `"3018000"` → `"30180000"`. |

> **Flat vs. Nested Trade-off Note:** Grouping `supplier.*`, `item.*`, `unspsc.*`, and `data_quality.*` into 1-level subdocuments keeps the 31+ fields cleanly organized and readable in the agent's schema prompt without requiring `$unwind` (none of those subdocuments are arrays except `supplier.qualifications` and `unspsc.classification_codes`).

---

## 3. Recommended Index Strategy (`REC-08`)

With **346,018** documents, a focused set of **11 core indexes (+ 1 optional text index)** (total index footprint ~90–130 MB in RAM) covers >95% of procurement queries while avoiding index bloat:

| # | Index Key Specification | Type | Primary Queries Served |
|---:|---|---|---|
| 1 | `{ source_row_number: 1 }` | Unique | Idempotent ETL import & traceability back to raw CSV |
| 2 | `{ po_key: 1 }` | Single | Exact PO lookups, PO-level rollups (`Q14`, `Q16`), distinct order counts |
| 3 | `{ fiscal_year: 1, fiscal_quarter: 1, total_price: 1 }` | Compound (ESR) | `FR-11` quarterly spend, FY breakdowns (`Q03`, `Q05`), covered spend sums |
| 4 | `{ creation_date: 1, po_key: 1 }` | Compound | `FR-10` orders created in arbitrary date/month/quarter ranges (`Q01`, `Q02`, `Q17`) |
| 5 | `{ department_name: 1, fiscal_year: 1, total_price: 1 }` | Compound | Department spend & order rankings by FY (`Q07`, `Q11`, `Q14`, `Q18`) |
| 6 | `{ "item.name_normalized": 1, po_key: 1 }` | Compound | `FR-12` most frequently ordered line items by row count or distinct PO (`Q04`) |
| 7 | `{ "supplier.code": 1, fiscal_year: 1 }` | Compound | Supplier spend/PO rankings & filtering (`Q12`) |
| 8 | `{ "supplier.qualifications": 1, total_price: 1 }` | Multikey | Small Business / DVBE / Microbusiness diversity queries (`Q12`) |
| 9 | `{ acquisition_type: 1, acquisition_method: 1, fiscal_year: 1 }` | Compound | Acquisition type/method & IT trend queries (`Q08`, `Q09`, `Q13`) |
| 10 | `{ "unspsc.segment_code": 1, "unspsc.normalized_code": 1 }` | Compound | UNSPSC segment/commodity category analytics (`Q04`, `Q15`) |
| 11 | `{ is_contract_spend: 1, fiscal_year: 1 }` | Compound | LPA contract spend share analysis (`Q10`) |
| 12 | `{ "item.name": "text", "item.description": "text", "supplier.name": "text" }` | Text *(Optional)* | Keyword search over free-text item names/descriptions (if needed by agent) |

*Note on Index Efficiency (`EV-02`):* All high-frequency analytical pipelines (`FR-10`, `FR-11`, `FR-12`, department/supplier/method breakdowns) can satisfy `$match` via index scans (`IXSCAN`) and avoid full collection scans (`COLLSCAN`) for filtered queries. Unfiltered whole-dataset aggregations naturally scan all 346k documents (~50–150 ms locally in MongoDB).

---

## 4. Read-Only & Safety Guardrails (`REC-03`)

- Provision a dedicated **read-only MongoDB user** (`read` role on database `procurely` only) for the AI agent runtime; use a separate read-write credential only in the offline ETL import script.
- Allowlist only read operations (`aggregate`, `find`, `count_documents`, `distinct`) and disallow `$out`, `$merge`, `$where`, `$function`, and `$accumulator` in agent-generated pipelines.
- Enforce `maxTimeMS` (e.g., `10000` ms) and document output caps (`$limit <= 100` for raw `find` / ungrouped results).

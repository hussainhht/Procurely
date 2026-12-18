# Phase 2 implementation and verification

Local verification on 18 December 2026 used MongoDB Community 8.0.40, database `procurely`, collection `purchase_order_lines`. See the [runbook](README.md) for setup and commands.

## Architecture

1. **Extract.** Validate the release before writes and after ingestion. SHA-256 is `ca4f5b726b4871fcba6f595d4829933ee11533d41e1e588202c56e71fa76bc7e` for 163,414,906 bytes. The CSV, DGS PDF and methods DOCX each matched the corresponding ZIP entry. Strict UTF-8 CSV parsing preserves embedded newlines and source strings, checks all 31 ordered headers and checks each record's width. Logical numbers start at 1 after the header.
2. **Validate and transform.** [Transformation code](../../data_engineering/transform.py) checks required identifiers, creation dates, fiscal agreement, acquisition fields, CalCard, positive quantities, currency syntax and supplier identity. Fatal problems stop the run with a record number. Optional empty strings become null, missing lists become empty arrays. Source row number and release hash link every decision back to the original. Phase 1's in-memory pandas and float helpers remain for historical EDA. This pipeline reuses its column definitions, business rules and questions with streaming parsing and exact decimals.
3. **Enrich.** Keep one document per line. The [BSON validator](../../data_engineering/load.py) requires typed top-level fields and supplier, item, unspsc and data_quality subdocuments. Identifiers remain strings. Dates are UTC midnight. Creation date drives calendar year, month, YYYY-MM and quarter. July starts California Q1. LPA presence defines contract spend. Keep acquisition labels including Expert Witneses and IT Telecommunications. Normalize names by trimming, collapsing whitespace and uppercasing. Supplier codes identify vendors. Sorted unique qualification tokens preserve DVBE12324. Four-digit ZIPs get a leading zero only in the derived field. Extract the first five digits when present. Coordinates are validated GeoJSON longitude then latitude. Missing coordinates stay null.
4. **Flag.** Count SHA-256 signatures of the ordered raw values before trimming, then stream the rows again. This retains one counter per distinct signature instead of all expanded documents. Mark occurrences two onward and store group sizes on all rows. Quantity, unit price, total and absolute arithmetic difference use Decimal128. Compare the unrounded Decimal difference to one cent, then store its half-even cent rounding. Sum the signed recorded total. Missing amounts remain null.
5. **Load and check.** Ordered batches of 2,000 amortize round trips while bounding memory and retry scope. A unique source row index protects identity. Existing ranges are checked byte for byte on rerun. The initial insert took 118.7 s and a repeat inserted zero in 92.3 s, excluding subsequent reconciliation and secondary indexing. Only a passing reconciliation and successful index creation mark the manifest verified. The independent CSV controls use tuple keys and raw amount strings. The [benchmark reference](../../data_engineering/reference.py) calculates answers separately from MongoDB and the ETL.

## Reconciliation

All values below matched. Monetary tolerance was zero.

| Check | Observed |
|---|---:|
| Documents | 346,018 |
| Distinct department and PO pairs | 204,002 |
| Departments | 111 |
| Net recorded amount | $151,243,580,498.20 |
| Gross positive amount | $151,415,356,529.76 |
| Adjustments | 1,438 totaling −$171,776,031.56 |
| Zero-dollar lines | 7,519 |
| Missing amount and item | 30 |
| Missing creation date | 0 |
| FY 2012–13 / 2013–14 / 2014–15 | 108,845 / 120,636 / 116,537 |
| Contract lines | 92,345 totaling $4,002,886,364.26 |
| CalCard lines | 5,372 totaling $28,587,463.63 |
| Duplicate occurrences after first | 2,084 |

Nine contract lines have no amount. Counting only priced contract lines gives 92,336. Include all nine for volume. The 30 missing prices contribute nothing to sums and must stay out of price averages.

### Differences from Phase 1 and limitations

- **Arithmetic.** The old float comparison reported 4,256 differences above one cent. Exact decimal comparison gives 4,073. There are 328 differences exactly on the boundary, where binary representation can change a strict comparison. A separate diagnostic used exact rational numbers to simulate rounding the inputs, product and subtraction to a 53-bit significand. Of those 328 rows, 183 crossed above the threshold, accounting for the full gap of 4,256 minus 4,073. For example, 3 × $2,756.67 against $8,270.00 differs by exactly $0.01. Keep the source total in every case.
- **Purchase date.** The 26 years beyond pandas' timestamp range are calendar-parseable. The quality report's narrower 2000–2016 window flags 282 including those 26. Using the preprocessing plan's inclusive 1980–2020 window gives 206 out of range, zero malformed, 17,436 missing and 328,376 accepted. Retain raw text. Plausibility does not prove accuracy.
- **Order identity.** The key joins department and PO with `||`. Scientific notation affects 657 rows. Including two suspected rounded identifiers, 17000000000000 and 201500000000, flags 918 rows. Never reconstruct digits. Phase 1 found 78 keys with multiple supplier codes and 76 with multiple creation dates. Count distinct keys within each requested period. Amendments can count in two months, so monthly counts need not add to annual counts.
- **Ambiguity.** All 3,386 duplicate-group members remain because the public source lacks line sequence and delivery detail. Large Medi-Cal amendments may repeat contract ceilings. Report recorded procurement amounts, not disbursements. Negative reversals remain signed. There is no independently recoverable tax amount.
- **Supplier and classification.** Flag 7,935 missing, unknown or redacted suppliers including 36 missing. Missing coordinates affect 3,202 populated locations. Split multiline classification strings, retain malformed tokens and source normalized codes, flag two mismatches, and correct only 28 family values from 3018000 to 30180000. Leave 2,278 unmapped commodities untitled. A length of 255 signals possible truncation.

## Query plans and benchmarks

All 20 database checks matched the independent source answers. [Machine-readable results](benchmarks.json) include expected and actual values, pass status, elapsed milliseconds, chosen scan, index, document and key counts, and alternative plans where tested. The [question catalog](../data-analysis/08-benchmark-queries.md) defines each ID. The benchmark scores requested answers, not every optional sensitivity figure. Elapsed times include cursor consumption and answer formatting, excluding reference calculation and separate executionStats runs. The median across distinct cases was 639.16 ms, range 12.44–3,544.59 ms. These are single local observations with a warm database and other work running, not service guarantees.

| Ascending keys or scan | Purpose | Selected vs alternative cursor ms |
|---|---|---:|
| source_row_number, unique | Identity and resume | Integrity constraint |
| creation_date, po_key | Q01 quarter / Q02 month, zero fetched documents | 57 vs 448 / 32 vs 438 |
| department_name, fiscal_year, acquisition_method | Q11 method / Q14 multiline / Q18 alias | 11 vs 605 / 654 vs 1,362 / 183 vs 565 |
| acquisition_type, fiscal_year, total_price, po_key | Q08 and Q13 covered IT analytics | 114 vs 682 / 146 vs 678 |
| calcard, partial true | Q06 | 45 vs 572 |
| is_negative_adjustment, partial true | Q19 | 11 vs 648 |
| Forced collection scan | Q09 / Q15 broad predicates | 752 vs 1,360 / 1,531 vs 3,420 |

Alternatives use a natural scan for indexed queries and the unhinted planner for Q09 and Q15. Their initial index scans fetched 215,083 and 343,156 documents respectively. Explain cursor timing may exclude subsequent pipeline stages. The remaining broad groupings use collection scans. Phase 1's standalone PO, item, supplier, qualification, segment, contract, fiscal and text indexes were deferred because the measured workload largely aggregates broad populations or lacks those lookups. Revisit for new selective queries. MongoDB also maintains its default _id index.

**Interpretation checks.** Q01 returned 16,543 orders and Q02 returned 10,222. Q03 peaked in April–June 2015, FY 2014–2015 Q4, at $28,804,820,727.65. Q04 led with MEDICAL SUPPLIES at 3,839 lines. Q17 should clarify calendar versus fiscal Q1 or explicitly label the choice. Q18 maps Caltrans to Transportation, Department of and distinguishes 5,107 calendar 2013 orders from the two fiscal alternatives. Q20 found zero later records. The official dictionary excludes tax and shipping and the header contains neither field. Decline both unsupported amounts. Zero matching rows do not imply zero spend. No language generation was tested.

## Handoff

All ten stages completed. The final suite passed 7 fixture tests and 4 live tests in 179.538 seconds with zero failures or skips. It repeated all 20 queries, checked quality counts, tested permissions and reloaded all 346,018 rows. The reload inserted zero in 95.1 seconds. Reconciliation passed under both loader and reader. Ruff checks and formatting passed. No interruption was deliberately induced during a live write.

An unauthenticated read failed with code 13. The database rejected reader insert, update and delete attempts with MongoDB code 13. The development server and local credentials are described in the [runbook](README.md). Phase 3 should use only the reader identity, enforce query policy, preserve Decimal128 precision when serializing, and score ambiguity and unsupported answers separately from numerical agreement.

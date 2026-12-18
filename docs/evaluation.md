# Final evaluation

**18 December 2026 · Local prototype.** Final checks used the authenticated database, mocks and saved responses. There were no Gemini calls in this review. [Reproduction commands](setup.md#verify-offline) · [Reference questions](data-analysis/08-benchmark-queries.md) · [Turn-level evidence](phase5/continuation.json)

## Data and offline regression

Reconciliation on the existing release returned 346,018 line records, 204,002 department-plus-order identities and 111 departments. Gross positive amounts of $151,415,356,529.76 plus negative adjustments of −$171,776,031.56 yield **$151,243,580,498.20** net. All 1,438 negative rows and 30 missing amounts were retained. [Source verification and definitions](data-engineering/results.md)

| Suite | Final result | Scope |
| --- | ---: | --- |
| [Data engineering](../tests/data_engineering) | 10 passed | Extraction, transformation, quality, reader write denials and all 20 benchmark cases |
| [Backend](../backend/tests) | 39 passed | Real database integration, mocked SDK, 24 scripted cases, memory, plan validation, formatter, security and budget limits |
| [Browser and formatting](../frontend/tests/workspace.spec.ts) | 13 passed | Built React bundle, Chromium, real MongoDB with scripted provider, light/dark/system, responsive layouts, keyboard, manual recovery, selected axe checks |
| **Total** | **62 passed** | No failures or skips among selected tests |

The ingestion replay test was deliberately excluded. No new database was provisioned. The 20 benchmarks and 24 scenarios are inside the suites, not additional test counts. The [benchmark runner](../data_engineering/benchmark.py) compares aggregation outputs with [independent CSV calculations](../data_engineering/reference.py). The [scripted agent](../backend/evaluate.py) tests known plans, result projections and response behavior without measuring language understanding.

Ruff lint and formatting, TypeScript, ESLint and the Vite build passed. All six optional analysis scripts ran using isolated NumPy and pandas packages. A clean backend install passed the health check with inference off. An isolated npm clean install verified the lockfile with lifecycle scripts disabled. The application build and browser tests used the project dependencies. Other operating systems and a full fresh-server bootstrap were not exercised.

## Recorded application evaluation

The [initial session](phase5/results.json) answered June correctly and then stopped on HTTP 503. The [continuation](phase5/continuation.json) used the revised application. These five benchmark attempts include the earlier two questions. Do not add them as seven distinct benchmarks.

| Case | Reviewed outcome | Provider ms | DB ms | Browser ms | Reported tokens |
| --- | --- | ---: | ---: | ---: | ---: |
| Q02 | 10,222 distinct orders in June 2014 | 1,394.39 | 55.13 | 2,190 | 1,227 |
| Q03 | FY 2014–2015 Q4, $28,804,820,727.65 | 1,659.34 | 1,103.24 | 4,548 | 1,246 |
| Q04 | Top five matched, led by Medical Supplies with 3,839 lines | 5,952.79 | 2,033.55 | 9,198 | 1,221 |
| Q08 | IT Goods and IT Services amounts and order counts matched. Summary omitted one group. | 5,981.90 | 240.53 | 6,914 | 1,338 |
| Q07 | HTTP 503 during planning. No query executed. | 576.62 | — | 1,376 | Unknown |

Each successful case recorded the provider version `gemini-3.5-flash-lite`. Review compared metric, period, filter, grouping, ranking and values against [source controls](data-engineering/benchmarks.json). The peak-quarter question requires only the highest period. The two-group comparison accepts either row order. **All three requested examples passed.** Four of four scorable plans and numerical results matched. Three summaries fully passed, one was partial and one request was unavailable. The revised comparison passed offline replay only. Fifteen benchmark questions remain outside this live sample. No general accuracy estimate follows from these numbers.

The June 2015 follow-up preserved June and returned 9,064 in 158 ms. Two separate 2013 clarifications returned 66,541 calendar-year orders and 68,749 fiscal-year orders. Those five conversation turns used the real application with local resolution and no provider attempts. [Clarification and failure investigation](phase5/reliability.md)

## Performance, safety and limits

The original June query scanned 346,018 documents. An equivalent half-open creation-date range used the existing creation-date and PO-key index. The [three-run replay](phase5/results.json) reduced local median execution from 444.48 to 61.56 ms with 17,616 keys and zero documents fetched. The final Q02 database benchmark also examined 17,616 keys and zero documents in 46.80 ms of client elapsed time. Broad quarter and item rankings still scan the collection. The UI preserves historical reference timings. Browser timings above exclude scheduled pauses. In-request limiter waits were at most 0.01 ms.

Successful continuation requests used one planning call each. Python inserted database values locally. Total reported usage was 5,032 tokens, averaging 1,258 per completed planning request. This removes the separate answer call. The sample cannot establish a general percentage saving.

The combined Phase 5 ledger includes the original run, 15 intervening owner attempts and five continuation attempts. Flash Lite used 14/48, Helium 5/6 and Hydrogen 3/6. Of 22 attempts, 19 returned at the provider boundary and three failed with HTTP 503. Transport success can include unusable output. Reported usage was 37,146 tokens plus 26,408 reserved for failures, leaving 16,446 for admission at review time. Unknown usage remains unknown. The earlier Phase 3.1 ledger remains separate. Helium and Hydrogen have no completed cross-model comparison under the revised configuration.

Tests cover invalid plans, injection, oversized results, failed turns, disabled inference, duplicate submissions, provider pacing and budget exhaustion. Reader writes were denied. Credentials stay server-side. The app has no user authentication and conversation IDs grant access to their session. Use a private loopback instance. These tests are neither a production security assessment nor WCAG certification.

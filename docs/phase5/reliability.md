# Phase 5.1 reliability review

18 December 2026. [Recorded turns and budget snapshot](continuation.json) supplement the [original evaluation](results.json). The [startup and offline commands](README.md) still apply. Restart the backend to load changes. The default configuration refuses chat without reading the key. Only explicit submissions may use quota.

## Findings and fixes

- **A. Contextual 422 responses.** The original UI message maps to invalid_query. A bad client body, unsupported model, provider exception and result limit have separate codes. Before this change, blank or malformed text entered the same validation path as a bad field. A second failed plan produced HTTP 422. Owner-session calls 5-10 comprised two Helium pairs and one Hydrogen pair, each with a correction. All six reported 768-773 thinking tokens against a 768 output allowance and no candidate count. This strongly suggests exhausted generation space. Old records have no finish reason, output text, response version or correlation ID. They cannot prove truncation, identify the precise question per call or establish a schema incompatibility. Other calls on both selections did report output.
- The SDK still uses JSON with the strict Plan schema, one HTTP attempt, no fallback and disabled tools. Flash Lite keeps minimal thinking and 768 output tokens. Helium and Hydrogen use provider-default thinking and 2,048 output tokens, also reserved before dispatch. This is a bounded mitigation tested with SDK fixtures. Empty and MAX_TOKENS responses stop immediately. Other malformed plans still allow one counted correction. Only integer literals on integer fields normalize to strings. Date shapes, field allowlists, operators, result caps and read-only execution remain enforced. Logs and response metadata now distinguish selected model, provider-reported version when available, request ID, stage, category, validation classification, attempts and time. No raw output is logged.
- **B. Repeated clarification.** The prior planner received an ambiguous original question and a fragment, with no deterministic resolution. A further clarification replaced the original. Simple order counts now prompt for the year basis and resolve locally. Other single-year clarifications provide an explicit combined question. Failed turns do not replace context. Clear month changes reuse a validated query and preserve non-time filters across model changes. More complex language still depends on the planner. History is in-process, scoped by conversation ID and expires after 30 minutes of inactivity.
- **C and D. Answers.** The old renderer concatenated every result and a generic caveat, omitting filters. Python now labels scope, formats exact amounts and summarizes the lead result. Evidence keeps all returned rows. The workspace discloses new quality notes once and offers a table instead of simultaneous duplicate charts. Time series preserve gaps. Negative bars share a zero baseline. Recorded amounts are not proof of payment.
- **E. Recovery.** Previously only successful HTTP replies became turns. Failed questions now remain in history with the selected model, a safe explanation and editing. Only the latest failure offers direct manual retry with the current selection. There is no automatic resubmission. Gemini Neon reviewed the frontend and 11 rendered screenshots. Follow-up adjustments included chart insets, mobile composer height and side-by-side choices. Native dropdown appearance was not captured.

## Controlled continuation

The [one-session browser test](../../frontend/phase5/continuation.spec.ts) required the 17-attempt starting ledger and exclusive output creation. Do not replay or reset the ledger. Mandatory Q03 was interrupted previously, Q04 was new, and Q02 required a new live context to verify the changed month handling. Two fresh conversations repeated the same ambiguous question to test different choices. Expected benchmark answers came from [CSV controls](../data-engineering/benchmarks.json). An independent reader aggregation grouped department and purchase order number after half-open UTC date filtering for June 2015, calendar 2013 and July 2013 through June 2014. None of the controls went into the prompts.

| Case | Outcome | Provider ms | Database ms | Browser ms |
|---|---|---:|---:|---:|
| Q03 | FY 2014-2015 Q4, $28,804,820,727.65 | 1659.34 | 1103.24 | 4548 |
| Q04 | All five ranks correct, Medical Supplies led with 3,839 lines | 5952.79 | 2033.55 | 9198 |
| Q02 | June 2014, 10,222 distinct orders | 1394.39 | 55.13 | 2190 |
| Follow-up | June 2015, 9,064 distinct orders | Local | 58.11 | 158 |
| Calendar choice | 66,541 orders after clarification | Local | 704.33 | 778 |
| Fiscal choice | 68,749 orders after clarification | Local | 1044.46 | 1132 |
| Q08 | Both IT amounts and order counts correct, prose partial | 5981.90 | 240.53 | 6914 |
| Q07 | HTTP 503, stopped before model comparison | 576.62 | None | 1376 |

The two clarification prompts took 90 and 95 ms locally. Scheduled pauses are excluded. Four provider responses reported gemini-3.5-flash-lite, each with one planning call. Four of four scorable plans and numbers matched, three summaries fully passed. Q08 initially described only the leader. Offline replay after the fix gave IT Services $1,113,701,541.98 across 2,898 distinct orders and IT Goods $591,877,109.27 across 8,527. The saved answer remains the original. Five of twenty benchmarks attempted, fifteen untested. No live Helium or Hydrogen comparison, no inference for the five local conversation turns, no evidence of general accuracy.

## Limits and verification

Phase 5 began with two calls, followed by fifteen owner-session attempts, then five new calls. The continuation reported 5,032 tokens across four completed requests (1,258 mean). The fifth has unknown usage and an 8,896 reservation. The minimum continuation request interval was 17.18 seconds. At most five questions and three calls started in a rolling minute, with no overlapping calls, fallback or corrections. The original Phase 3.1 ledger remains separate at eight attempts.

| Model | Used | Attempt headroom | Reported tokens |
|---|---:|---:|---:|
| Flash Lite | 14 | 34 | 14,175 |
| Helium | 5 | 1 | 14,556 |
| Hydrogen | 3 | 3 | 8,415 |

Of 22 cumulative attempts, 19 returned at the provider boundary and three failed with HTTP 503. Transport success does not imply a valid plan. The 80,000 ceiling has 37,146 reported and 26,408 reserved, leaving 16,446 for admission. Attempt headroom is not a guarantee of usable requests. Stop on provider errors and obtain authorization before another automated session.

Offline checks covered 10 data tests, 39 backend tests and 13 browser and formatting tests, including selected axe checks, 20 database benchmark controls and 24 scripted scenarios. Reconciliation matched 346,018 lines and $151,243,580,498.20 net. The ingestion reload test was excluded. No database migration, raw file changes or new dependencies. The application is for private loopback use only.

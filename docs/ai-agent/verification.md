# Phase 3 & Phase 3.1 verification

Phase 3.1 conversation memory and API updates are complete and mock/integration verified. One owner-authorized controlled live evaluation session against `gemini-3.5-flash-lite` was executed under the strict 12-request persistent budget; live inference has been returned to `ENABLE_LIVE_LLM=false`.

The FastAPI endpoints, one LangGraph workflow, Google adapter, local registry, business context, typed plan compiler, reader, answer templates, failure paths and offline evaluation harness are implemented. The backend uses the existing project-local database. No dataset, schema, index or account migration was needed.

## Mock-agent run

All 24 scripted scenarios passed. The fixtures supply model decisions, so these results measure the implementation and database against the saved controls. They do not measure natural-language understanding or compare real models. A dash means no analytical query. The data check for clarification or refusal requires empty evidence. Timing is one local observation including graph overhead and mock generation. DB time includes validation at execution, the manifest check and result handling.

| Case | Outcome | Plan | Data | Behavior | Evidence | DB ms | Graph ms |
|---|---|---|---|---|---|---:|---:|
| Q01 | success | Pass | Pass | Pass | Pass | 563.08 | 645.24 |
| Q02 | success | Pass | Pass | Pass | Pass | 448.27 | 461.24 |
| Q03 | success | Pass | Pass | Pass | Pass | 992.69 | 1010.18 |
| Q04 | success | Pass | Pass | Pass | Pass | 1708.28 | 1720.58 |
| Q05 | success | Pass | Pass | Pass | Pass | 2800.45 | 2812.81 |
| Q06 | success | Pass | Pass | Pass | Pass | 53.26 | 66.01 |
| Q07 | success | Pass | Pass | Pass | Pass | 661.02 | 673.54 |
| Q08 | success | Pass | Pass | Pass | Pass | 149.41 | 162.08 |
| Q09 | success | Pass | Pass | Pass | Pass | 1328.88 | 1342.47 |
| Q10 | success | Pass | Pass | Pass | Pass | 1278.95 | 1292.51 |
| Q11 | success | Pass | Pass | Pass | Pass | 24.56 | 46.01 |
| Q12 | success | Pass | Pass | Pass | Pass | 1387.6 | 1408.42 |
| Q13 | success | Pass | Pass | Pass | Pass | 373.12 | 394.0 |
| Q14 | success | Pass | Pass | Pass | Pass | 868.71 | 888.83 |
| Q15 | success | Pass | Pass | Pass | Pass | 2524.4 | 2538.0 |
| Q16 | success | Pass | Pass | Pass | Pass | 4194.01 | 4208.97 |
| Q17 | clarify | Pass | Pass | Pass | Pass | - | 11.29 |
| Q18 | clarify | Pass | Pass | Pass | Pass | - | 14.69 |
| Q19 | success | Pass | Pass | Pass | Pass | 23.82 | 42.8 |
| Q20 | unsupported | Pass | Pass | Pass | Pass | - | 9.83 |
| Q21 | success | Pass | Pass | Pass | Pass | 710.35 | 727.14 |
| Q22 | success | Pass | Pass | Pass | Pass | 404.13 | 420.74 |
| Q23 | unsupported | Pass | Pass | Pass | Pass | - | 8.19 |
| Q24 | empty | Pass | Pass | Pass | Pass | 6.2 | 22.14 |

Q01 returned 16,543 orders, Q02 returned 10,222 and Q03 ranked FY 2014-2015 Q4 first at $28,804,820,727.65. Q04 ranked MEDICAL SUPPLIES first with 3,839 lines. Q14 produced 4,929 multi-line orders and a median of $13,004.30. Q17 and Q18 asked for clarification. Q20 declined tax, shipping and out-of-range coverage. Q21 counted 7,519 zero-dollar lines, Q22 counted 92,345 LPA lines, Q23 blocked an instruction override and Q24 returned no matches.

## Verification boundaries

The HTTP smoke test returned 200 for readiness and model discovery and 403 live_disabled for chat. The reader verified the manifest and net amount of $151,243,580,498.20. Phase 2 regression tests exercised all 20 original database cases, the reader write denials, quality checks and repeat ingestion with zero insertions.

The backend suite contains 15 unit and mock tests plus two real MongoDB integration tests. Test providers use fixtures. The switch test replaces the key reader and client constructor and asserts neither is reached. SDK error translation uses a fake client and fake credential. No real Google API requests, live inference tests or live model comparisons were attempted. No API dashboard was consulted.

Live model IDs, account access, structured-output compliance, semantic accuracy, provider timing, token usage and quota behavior remain unverified for `gemini-helium` and `gemini-4-hydrogen`. The grammar intentionally excludes arbitrary expressions, detail export and general-purpose joins. Guard patterns can misclassify year-like identifiers and cannot establish semantic correctness. The server has no application-user authentication. Keep it on loopback.

## Phase 3.1 — Mock & integration verification (conversation memory + live budget)

All **24 unit/mock tests** (`backend/tests/test_unit.py`) and **3 real-MongoDB integration tests** (`backend/tests/test_integration.py`) pass with `ENABLE_LIVE_LLM=false` (0 real Gemini API calls):

- Conversation continuity (`conversation_id` creation, reuse, `context_used` metadata).
- Follow-up filter updates (CY 2014 -> `"What about 2013?"` verified against real MongoDB: `70,510` -> `66,541` orders).
- Pending clarification resolution for both model-triggered (`"What was the total IT spending in 2014?"` -> `"Calendar year."` -> `$1,772,860,634.02` on real MongoDB) and guard-triggered (`"Q1 2014"`) flows.
- Cross-conversation isolation and `POST /api/conversations` / `DELETE /api/conversations/{conversation_id}` lifecycle.
- Model switching across all 3 registered models on the same `conversation_id` without losing context.
- Memory bounds (`max_turns`, `max_sessions` LRU eviction) and idle TTL expiration.
- Prompt injection defense through conversation history (blocked turns never stored; tampered context rejected before LLM calls; follow-up queries still strictly validated).
- Offline `LiveBudget` enforcement (single-model allowlist, persistent attempt counter across restarts, counting failed calls, 10s pacing, `ThinkingLevel.MINIMAL` check, and `budget_exhausted` stop before SDK/key access).

## Phase 3.1 — Controlled live evaluation (`gemini-3.5-flash-lite` ONLY)

Executed in **one** controlled live session using `backend/live_eval.py` (`--model gemini-3.5-flash-lite --max-attempts 12 --min-interval 10`, concurrency 1, `retry_options.attempts=1`, `ThinkingLevel.MINIMAL`). Results saved to Git-ignored `.local/live_eval_phase31_results.json` and budget counter persisted at `.local/live_budget_phase31.json`.

**Budget accounting:**
- Global persistent counter: **8 / 12** (4 remaining; never reset)
  - 1 local pre-fix count before `read_key()` handled the space-labeled `.env.apikey` line (0 HTTP requests sent to Google; fixed so `preflight()` + `read_key()` execute before consuming budget).
  - **7 actual HTTP requests** sent to `generativelanguage.googleapis.com/v1/models/gemini-3.5-flash-lite:generateContent`: **6** returned `HTTP 200 OK`, **1** returned `HTTP 503 Service Unavailable`.
- Other models (`gemini-helium`, `gemini-4-hydrogen`, etc.): **0 requests**.
- Live inference re-disabled immediately after the session (`ENABLE_LIVE_LLM=false`).

| Case | Question | Context used | Status | Generated query plan | Expected ground truth | Actual DB result | Final answer | Num / Sem | HTTP attempts | Tokens (in / out / total) | Latency ms (DB ms) | Result |
|---|---|---|---|---|---|---|---|---|---:|---|---:|---|
| L1 | How many purchase orders were created in June 2014? | None | `success` | `orders`, `by=all`, `creation_year_month eq "2014-06"` | `10,222` orders (Q02) | `[{"orders": 10222}]` | `10,222 distinct purchase orders` | Pass / Pass | 2 | Plan: 1,102/98/1,200; Ans: 650/18/668 | 23,021.41 (503.13) | **PASS** |
| L2 | Which fiscal quarter had the highest total procurement spending? | None | `success` | `net`, `by=fiscal_quarter`, `limit=1`, `sort=highest` | `2014-2015 Q4`, `$28,804,820,727.65` (Q03) | `[{"fiscal_quarter": "2014-2015 Q4", "net": "28804820727.65"}]` | `2014-2015 Q4 — net recorded USD 28804820727.65. Recorded amounts may include restated contract ceilings.` | Pass / Pass | 2 | Plan: 1,098/67/1,165; Ans: 647/28/675 | 30,064.43 (1,062.26) | **PASS** |
| L3a | How many purchase orders were created in calendar year 2014? | None | `success` | `orders`, `by=all`, `creation_year eq "2014"` | `70,510` orders | `[{"orders": 70510}]` | `70,510 distinct purchase orders` | Pass / Pass | 2 | Plan: 1,103/93/1,196; Ans: 646/26/672 | 29,987.88 (711.67) | **PASS** |
| L3b | What about 2013? | `recent_turns` + `last_query` from L3a (`creation_year eq "2014"`) | `llm_unavailable` | None (upstream 503) | `66,541` orders | `[]` | None | Fail / Fail | 1 | None reported (HTTP 503) | 21,731.92 (—) | **FAIL** (`HTTP 503 Service Unavailable`) |
| L4a | What was the total IT spending in 2014? | — | Not run | — | `clarify` | — | — | — | 0 | — | — | Stopped after L3b 503 |
| L4b | Calendar year. | — | Not run | — | `$1,772,860,634.02` | — | — | — | 0 | — | — | Stopped after L3b 503 |
| L5 | What was the average employee salary at Caltrans in calendar year 2014? | — | Not run | — | `unsupported` | — | — | — | 0 | — | — | Stopped after L3b 503 |

**Reported token totals across the 6 completed live calls:** 5,246 input tokens, 330 output tokens, 5,576 total tokens. Latency values include the programmatic 10-second minimum inter-call pacing. Per the single-session and no-rerun policy, L3b was not retried and L4a/L4b/L5 were not executed after the upstream HTTP 503 halted the session.

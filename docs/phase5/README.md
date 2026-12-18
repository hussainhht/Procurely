# Phase 5 assessment traceability

See [Phase 5.1 reliability and continuation](reliability.md) for the current results, output limits, manual usage and remaining budget. The original session below is historical.

The [requirements](../REQUIREMENTS.md) and original Penny assessment in docs agree on the prototype and its three priority analytical questions. The following checklist identifies implementation and evidence. Live coverage is reported separately from implementation.

| Requirement | Verification target |
| --- | --- |
| FR-01, FR-02, FR-03 | California DGS CSV, fingerprinted MongoDB release, Phase 1 dictionary, Phase 2 reconciliation |
| FR-04, TR-04 | Google provider selects the configured Gemini model and emits a typed plan |
| FR-05 | Strict plan, trusted compiler, benchmark projections and execution statistics |
| FR-06, TR-05 | LangGraph interpretation, generation, validation, retrieval and answer stages |
| FR-07, TR-03 | Authenticated MongoDB reader, verified release and bounded aggregation |
| FR-08 | Deterministic labels, exact amounts, caveats and evidence drawer |
| FR-09, TR-01, TR-02, TR-06 | Separate React/TypeScript client and Python FastAPI application, browser tests |
| FR-10 | Q01 and Q02 distinct orders in a period |
| FR-11 | Q03 peak quarter, only the leading period and amount required |
| FR-12 | Q04 five most frequent items by line count |
| FR-13 | Q05–Q20 additional analysis and scope handling |
| EV-01 | 20 baseline questions, 4 conversation turns and 2 additional controls |
| EV-02 | Query semantics, read-only database comparisons, indexed and full scan measurements |
| EV-03 | Separate numerical, evidence and answer review |
| EV-04 | Q08–Q16, Q19 and follow-ups test multiple constraints and calculations |
| DEL-01–03 | GitHub submission and 5–8 minute video pending owner action. Confirm the seven-day deadline against receipt time. No submission authorized. |

## Preregistered controls

The [Phase 2 controls](../data-engineering/benchmarks.json) were recomputed from the independent CSV reference. Q17–18 require clarification and Q20 requires refusal. Numerical alternatives in the reference do not authorize an arbitrary period. Q03 accepts equivalent calendar or fiscal labels for April–June 2015. Ranking order matters, comparison group order does not. Q06 reports both line and distinct order counts. Plan identity is diagnostic only.

Before the session, direct reader queries independent of the model confirmed 70,510 and 66,541 distinct department/PO keys in calendar 2014 and 2013, and $1,772,860,634.02 signed IT Goods plus IT Services in calendar 2014. C1–C2 change only the year. C3–C4 resolve the bare year. H1 counts 2,491 zero-dollar lines in calendar 2013. H2 finds one unpriced line for Correctional Health Care Services PO 4500236642. Its amount must stay unavailable. These two additional prompts were withheld from the runtime instructions. Neither control values nor reference plans enter model messages.

The first three Flash Lite questions are reused unchanged for other configured models only after primary completion. Each comparison starts a fresh chat, with identical data and policy. A provider error ends the automated sequence without a fallback. Timing starts at browser submission, excluding the scheduled pause before submission. The provider ledger measures its own wait separately.

## Owner-controlled startup

Use the [database guide](../data-engineering/README.md) and [backend setup](../ai-agent/README.md) first. Use Node 22.19 or newer and the project's Python 3.13 environment. Keep the existing private key and reader settings at the project root. Never place them in Vite configuration. Run one worker on loopback only.

The standard API starts disabled. Only the owner should run the following for a separately authorized interactive session. It can consume quota. Stop the server with Ctrl+C. The finally block restores the disabled setting. No credentials are passed on the command line.

```powershell
$env:ENABLE_LIVE_LLM = 'true'
try {
  .venv\Scripts\python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
} finally {
  $env:ENABLE_LIVE_LLM = 'false'
}
```

In another terminal from the repository root, open the URL printed by the preview command.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run build
npm.cmd run preview -- --host 127.0.0.1 --port 4173
```

The same persistent limits apply to subsequent owner use. No new quota is granted by a restart. The [controlled browser harness](../../frontend/phase5/controlled.spec.ts) uses an explicit session flag, separate config and the normal API. It refuses to restart over an existing evaluation. Preserve both historical ledgers. Do not repeat the session to populate missing results.

## Live record, December 18, 2026

The [sanitized snapshot](results.json) contains the actual plans, answers, per-attempt measurements, controls, individual reviews, missing case IDs and database statistics. The Evaluation drawer imports the snapshot at build time. The raw local capture excludes conversation IDs and credentials. Treat future transcripts as private until reviewed.

| Flash Lite case | Result | Provider ms | DB ms | Limiter ms | Other ms | Browser submission to HTTP response ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Q02 | Passed, 10,222 distinct orders | 4,844.41 | 476.50 | 0.00 | 1,802.09 | 7,123 |
| Q03 | Provider unavailable, HTTP 503 | 1,275.95 | No analytics query | 0.01 | 774.04 | 2,050 |

Other time is the residual, including browser automation, connection setup, validation, release check, SDK construction and local transport. The successful graph took 7,038.01 ms including provider and database time. Do not add this to the total. The scheduled 13.2-second pause after the first response is outside the measured response times.

Q02 selected the requested month and counted distinct orders. Its answer, number, relevance and evidence passed. Q03 expected FY 2014–2015 Q4 with $28,804,820,727.65. Gemini returned 503 during planning, so semantic and numerical scores are unknown. It was an unsuccessful turn. There were no validation corrections. One of two attempted turns completed, and one of one scorable answers passed each accuracy check. This sample cannot establish general accuracy.

Coverage was 2/20 benchmarks and 2/26 planned primary turns. Q04, live follow-ups, clarifications, held-out items and remaining complex questions were not reached. No Helium or Hydrogen calls were made. Model availability and relative quality remain unknown. The runner's successful exit indicates a controlled stop, not two successful answers. Future offline reviews should distinguish passed, failed, partially correct, inconclusive, provider unavailable and not attempted. Compare date boundaries, filters, metric, grouping, ordering and exact values rather than requiring identical JSON.

Flash Lite used 2/48 attempts. Helium and Hydrogen each used 0/6. Request starts were 19.305 seconds apart and server admissions 20.312 seconds apart, with no concurrency or retries. One planning call reported 1,164 input and 92 output tokens, 1,256 total. This is also the mean per reporting plan and per completed question. Thinking usage and the failed call's usage are unknown. No answer-generation calls were needed. No follow-up average exists. The Phase 3.1 Q02 used two calls and reported 1,868 tokens, but one observation under each configuration is insufficient to predict savings.

## Limits, safety and optimization

- [Ledger](../../backend/limits.py) uses an OS file lock, durable reservation before dispatch and atomic replacement in the ignored .local directory. It rejects overlapping attempts and an interrupted pending entry blocks new use. Five admitted questions and five calls maximum per rolling minute. Each new call waits at least 13 seconds after the last completed call. The SDK allows one attempt. One corrected plan is allowed after a structural rejection, never after a provider failure.
- The aggregate ceiling is 80,000 reported tokens and 60 attempts. The local reserve counts UTF-8 bytes of instructions, serialized input and schema plus 1,024 for framing and 768 output tokens. Missing total usage retains its reserve. The two calls charged 1,256 reported plus 8,772 reserved, or 10,028 for admission purposes. Estimates cannot establish actual billing or unknown usage. There is no remote token count, discovery or paid fallback.
- The live prompt now clarifies grouping, period and counting conventions. Only two recent question/status pairs plus the last structured plan and pending clarification are sent from bounded memory. Historical strings are untrusted. Python selects presentation, inserts exact values and keeps result rows local. A malformed plan cannot supply commands, operators or collection names. The reader checks its role and verified release. MongoDB has a 10-second limit, no disk spill, a 100-row maximum and 24,000-byte serialized evidence bound. Tests cover nested operators, destructive requests, injection through history, read-only write denials, failure redaction and duplicate submission. A safe plan can still misunderstand a question.
- The live Q02 used a string month filter. A local replay scanned 346,018 documents. Compiling that equality to an equivalent half-open UTC range used the existing creation_date / po_key index, examining 17,616 keys and fetching zero documents. Three runs per version gave median 444.48 ms before and 61.56 ms after, each returning one row and 10,222 orders. The [snapshot](results.json) distinguishes this replay from reference benchmarks and live latency. No new index, ingestion or live retest.
- Production CSS compilation needed an explicit default light color scheme. The browser suite now runs against the built bundle, checks computed colors, inspects both themes and verifies passive actions do not submit chat. Demo-only help is conditional. Scripted sessions remain labeled.

## Reproduce offline verification

Use the configured reader and free ports 5186 and 5184. These commands exclude only the ingestion reload test. The benchmark suite recomputes its CSV oracle without replacing the saved controls.

```powershell
$env:ENABLE_LIVE_LLM = 'false'
.venv\Scripts\python -m data_engineering.verify
.venv\Scripts\python -m unittest discover -s tests/data_engineering -k test_unit -k test_benchmarks -k test_quality -k test_reader
.venv\Scripts\python -m unittest discover -s backend/tests
.venv\Scripts\ruff check backend
Set-Location frontend
npm.cmd ci
npx.cmd playwright install chromium --only-shell
npm.cmd run lint
npm.cmd test
```

Final selected tests passed across 10 data tests, 33 backend tests and 12 browser/formatting tests. The 20 database benchmarks and 24 scripted scenarios are included in those suites. The two additional controls passed with a mocked SDK and real database. TypeScript, production build, lint and selected axe checks passed. These are local prototype checks, not accessibility certification, adversarial assurance, or a public deployment review. The application lacks end-user authentication. Conversation IDs are bearer-like identifiers. Keep the system private and do not enter sensitive information in questions.

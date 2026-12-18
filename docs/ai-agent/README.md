# Procurement backend

**Phase 3.1 complete and mock/integration verified; controlled `gemini-3.5-flash-lite` smoke evaluation recorded (3/4 attempted turns passed, 1 halted on transient HTTP 503); live inference disabled by default.**

## Local setup

Use Python 3.13 from the repository root and the [Phase 2 server](../data-engineering/README.md). The data directory is .local/mongodb/data and the authenticated listener is 127.0.0.1 on port 27028. Do not bootstrap again on an existing instance.

```powershell
uv pip install -r backend/requirements.txt
$env:ENABLE_LIVE_LLM = 'false'
.venv\Scripts\python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

On this workstation .env.reader is already configured. For a fresh checkout the owner can extract only the two reader settings once from the existing offline configuration in PowerShell.

```powershell
if (!(Test-Path .env.reader)) {
    Get-Content .env | Where-Object { $_ -match '^PROCURELY_(PORT|READER_PASSWORD)=' } | Set-Content .env.reader -Encoding ascii
}
```

Alternatively provide PROCURELY_READER_PASSWORD and PROCURELY_PORT in the process environment. The backend never loads .env or .env.admin. Keep both outside the application's filesystem permissions in a separate runtime. A shared workstation account is not an OS sandbox. Do not use a server-wide dotenv loader. Keep tracing and third-party debug logs off.

## HTTP contract

| Endpoint | Behavior |
|---|---|
| GET /api/health | Readiness of authenticated reader and verified release. Returns status, live and mock. A ready database can coexist with disabled inference. |
| GET /api/models | Local provider, default and model IDs with configuration availability. No network discovery. |
| POST /api/conversations | Creates a new isolated session and returns `{status, conversation_id, mock}`. |
| DELETE /api/conversations/{conversation_id} | Clears the session's conversation memory and returns `{status, conversation_id, existed, mock}`. Rejects malformed IDs with HTTP 422. |
| POST /api/chat | JSON `question` (1–1,000 chars), optional `model`, optional `conversation_id` (1–64 chars `[A-Za-z0-9_-]`). Creates a new conversation when `conversation_id` is omitted. Extra fields rejected. Live access defaults to HTTP 403. |

Example request body

```json
{"conversation_id":"existing-conversation-id","question":"What about 2013?","model":"gemini-3.5-flash-lite"}
```

A successful response includes `conversation_id`, `status`, `model`, `mock`, `answer`, `query`, `data`, `notes` and `metadata`. The query is the validated analytical plan. Decimal amounts and percentages are strings, counts are integers, and missing measures are null. Metadata includes database and graph milliseconds, correction count, completed provider interactions, `context_used`, and per-call token usage if reported. Mock calls have null usage. Treat displayed database text as untrusted plain text in future clients.

HTTP 200 outcomes include success, clarify, unsupported and empty. Errors carry status, message and mock. HTTP 422 covers invalid requests, unavailable model selection, rejected plans and result limits. Other responses include 403 live_disabled, 429 rate_limit, 502 invalid_answer, 503 release_unverified, db_unavailable or llm_unavailable, and 504 db_timeout. The backend logs stable failure codes without request bodies, raw provider exceptions or secrets. There is no public endpoint for direct database queries, changing credentials, switching live mode or injecting mock responses.

## Workflow and trust boundaries

One LangGraph is built per request. State holds question, selected model, optional structured conversation context, raw plan, validated query, retry count, rows, timings, notes, status and answer. Controlled exceptions become API errors.

### Conversation memory

Session memory lives in [memory.py](../../backend/memory.py) (`ConversationStore`):

- Scoped strictly per `conversation_id` (isolated `OrderedDict`, thread-safe via `threading.Lock`).
- Bounded to at most `6` recent turns per conversation, `200` active sessions (LRU eviction), and a `1,800`-second idle TTL.
- Stores only compact structured turn context (`question`, `status`, validated `query` dict, and `clarification` prompt when `status == "clarify"`). Raw database rows are never stored in memory.
- Tracks `last_query` for follow-ups (e.g. `"What about 2013?"`) and `pending_clarification` for unresolved ambiguous turns (e.g. `"Calendar year."`), clearing `pending_clarification` once resolved.
- Provider-agnostic: switching `model` on the same `conversation_id` retains conversation context.
- Security: `unsupported` turns (including blocked prompt injections) are never stored in memory; `guard()` inspects both the current question and stored context; and every follow-up query still goes through strict Pydantic `parse_plan()`, `compile_query()`, manifest verification, and read-only MongoDB execution.

1. Interpret obvious unsupported or ambiguous requests locally (checking current input and any prior context for injection patterns). Check the reader role and the pinned manifest before generating a plan.
2. Combine intent classification and query generation in one structured output (`Plan` with optional `clarification` when `outcome == "clarify"`). Parse JSON recursively, reject expression keys and enforce strict Pydantic types with constrained field/group allowlists. Allow one correction for invalid plans. The graph has a 12-step ceiling.
3. Revalidate, compile with trusted Python builders, recheck the release and execute the read. Only purchase_order_lines is available for analytics. The separate imports lookup is fixed. The role must be exactly read on procurely. The manifest must be verified with the known fingerprint, schema version and 346,018 records.
4. Calculate exact metrics in Python. Return empty without a second provider call if no rows match. Otherwise give the original question, structured intent and bounded evidence to the answer step. It chooses the leading measure, layout and optional caveat. Python inserts the labels and values. Free-form model claims cannot enter the answer. Two model calls are the intended usual path, with at most three after correction.
5. Return evidence alongside the answer. Inspect filters for semantic fit. A safe, correctly executed plan can still misunderstand the question.

### Query language

Example structured plan

```json
{"outcome":"query","query":{"metric":"orders","by":"all","filters":[{"field":"creation_year_month","op":"eq","values":["2014-06"]}]}}
```

Supported metrics are orders, lines, net, summary, growth, contract_share, multiline and adjustments. Group by an allowed dimension or all. Use key, highest or lowest ordering. Eight AND filters maximum. Each accepts eq, ne or in, with ordered comparisons gt, gte, lt and lte for dates and numbers. Values are arrays of at most ten strings, each at most 160 characters. Dates use YYYY-MM-DD and amounts accept up to two decimal places. Expressions, commands, stage containers, hints, arbitrary field references and foreign collections have no representation. The parser rejects operator keys at any depth, limits depth to five and checks all nested objects against closed schemas. The executor never accepts a model pipeline.

MongoDB stages are built from fixed match, group, sort, limit and bounded facet patterns. The model cannot select $out, $merge, $lookup, $unionWith, $where, $function, $accumulator, JavaScript or database commands. Read operations have a 10,000 ms server limit, no disk spill, at most 100 returned rows, and a 24,000-byte ASCII JSON evidence budget. Negative adjustment rankings have at most 100 entries. Exact multiline medians require a single department and use an internal array capped at 10,001 values, rejecting more than 10,000 before model exposure. The model output cap is 16,000 characters per response. Stop readers during ingestion as documented in Phase 2.

### Business context

[Runtime instructions](../../backend/prompts.py) and [field allowlists](../../backend/query.py) cover the verified subset. One document represents one line. Count distinct department-plus-PO keys after filtering. Creation dates range from 2012-07-02 through 2015-06-30. July starts California fiscal Q1. Calendar 2012 and 2015 are partial. Negative adjustments and possible duplicates stay in recorded net USD. Total Price excludes shipping and tax. Missing amounts are unavailable. Contract presence means an LPA number. Supplier rankings exclude placeholders, and certified status uses exact tokens. Standard item frequency counts normalized names by line. Corrupt keys, amendments crossing periods and potentially repeated contract ceilings limit interpretation. See [business rules](../data-analysis/05-business-rules.md).

## Model configuration and future activation

The [registry](../../backend/config.py) approves gemini-3.5-flash-lite by default, gemini-helium and gemini-4-hydrogen. Selection is manual. Service availability, model names and account access have not been verified remotely. LLM_MODELS can restrict the local list using comma-separated IDs including the configured default. Environment variables override .env.backend. Use only the backend settings from .env.example. The defaults are LLM_PROVIDER=google, LLM_MODEL=gemini-3.5-flash-lite and ENABLE_LIVE_LLM=false.

Only **after owner authorization**, set ENABLE_LIVE_LLM to the exact value true in a dedicated process and restart the server. The SDK then reads the existing .env.apikey on demand. It accepts GEMINI_API_KEY, GOOGLE_API_KEY, API_KEY, a bare single-line token, or a single-line labeled `label = token` entry without modifying `.env.apikey`. For `gemini-3.5-flash-lite`, `ThinkingLevel.MINIMAL` is configured for low-latency structured output. `LiveBudget` enforces a persistent global attempt cap, single-model allowlist, concurrency limit of 1, and minimum inter-call interval (10 seconds) for controlled live evaluations. Do not pass credentials through chat or command arguments. Live operation sends the question, compact schema, compact conversation context, and bounded results to Google. Review data handling and quota first. One SDK attempt is configured per provider call. There is no provider routing, account discovery or paid fallback. Set the flag back to false and restart to disable.

## Tests and evaluation

```powershell
.venv\Scripts\python -m unittest discover -s backend/tests -p test_unit.py -v
.venv\Scripts\python -m unittest discover -s backend/tests -p test_integration.py -v
.venv\Scripts\python -m backend.evaluate
```

Mock evaluation always constructs scripted providers and uses MongoDB. It reads the original 20 questions and the saved Phase 2 expected results. Q17 and Q18 score clarification, and Q20 scores refusal. Four held-out cases check zero-dollar lines, LPA volume, an injection attempt and no results. No benchmarks are embedded in runtime prompts.

Future owner-authorized controlled live evaluation (strictly capped at 12 total attempts, 10s pacing, `gemini-3.5-flash-lite` only):

```powershell
$env:ENABLE_LIVE_LLM = 'true'
.venv\Scripts\python -m backend.live_eval --live --model gemini-3.5-flash-lite --max-attempts 12 --min-interval 10
$env:ENABLE_LIVE_LLM = 'false'
```

Full 24-case future owner-authorized comparison (do not run without explicit owner authorization):

```powershell
.venv\Scripts\python -m backend.evaluate --live --model gemini-3.5-flash-lite
```

Repeat manually with another registry ID if authorized. Both the live flag and runtime switch are necessary. The runner stops on a live provider failure. Save JSON lines under .local for comparison. Inspect exact_plan, correct_data, behavior, security_ok, evidence_present, timings and reported token usage. Count completed provider calls separately from billable requests. Failed calls may lack usage. Review equivalent queries manually. Score answer_review for accurate facts, units and labels and semantic_review for intended filters, periods, definitions and appropriate clarification or refusal. Evidence substring checks alone cannot establish these qualities. See [verification](verification.md).

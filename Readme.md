# Procurely

## Run Procurely

Use the [Phase 5 setup and evaluation report](docs/phase5/README.md). Start the normal FastAPI application with the authenticated MongoDB reader configured. Inference defaults to disabled. For an authorized interactive session, use the scoped command in the report.

```powershell
.venv\Scripts\python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

In a second terminal run `cd frontend`, `npm.cmd ci`, `npm.cmd run build` and `npm.cmd run preview -- --host 127.0.0.1`. The Evaluation panel uses [saved Phase 5.1 evidence](docs/phase5/continuation.json). All three priority examples passed. A later HTTP 503 stopped the run before model comparison. See the [reliability report](docs/phase5/reliability.md) for the remaining limits and verification scope.

## Optional Phase 4 scripted workspace

The [frontend guide](docs/frontend/README.md) covers the React workspace, keyboard controls, offline testing and usability review. With the local MongoDB reader configured, run the scripted demo from the repository root.

```powershell
.venv\Scripts\python -m uvicorn frontend.demo:app --host 127.0.0.1 --port 8000
```

In a second terminal, run `cd frontend`, `npm.cmd ci` and `npm.cmd run dev`. Open the printed loopback URL and select a suggested question. Scripted plans use the real read-only database without model requests. The regular backend below keeps live chat disabled by default.

## Phase 3 & 3.1 backend

Phase 3.1 conversation memory, session management endpoints, and persistent live-budget controls are implemented and mock/integration verified. One controlled live smoke test was executed against `gemini-3.5-flash-lite`; live inference defaults to `ENABLE_LIVE_LLM=false`.

Start the existing MongoDB instance and configure the reader-only settings using the [backend guide](docs/ai-agent/README.md). From the project root, install dependencies and start FastAPI on loopback.

```powershell
uv pip install -r backend/requirements.txt
$env:ENABLE_LIVE_LLM = 'false'
.venv\Scripts\python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Use `GET /api/health` and `GET /api/models` to check readiness and configuration, `POST /api/conversations` and `DELETE /api/conversations/{conversation_id}` to manage session memory, and `POST /api/chat` (with optional `conversation_id` and `model`) to submit questions. `POST /api/chat` returns `live_disabled` until explicitly enabled. Run the offline tests and mock evaluation in a second terminal.

```powershell
.venv\Scripts\python -m unittest discover -s backend/tests -p test_unit.py -v
.venv\Scripts\python -m unittest discover -s backend/tests -p test_integration.py -v
.venv\Scripts\python -m backend.evaluate
```

See the [verification report](docs/ai-agent/verification.md) for results and the [owner guide](docs/ai-agent/README.md#tests-and-evaluation) for future authorized live evaluation.

## Phase 2 data engineering

Phase 2 loads the California DGS procurement extract into local MongoDB and checks it against the original CSV. The local database lives in `.local\mongodb\` (Git-ignored): data in `data\`, logs in `logs\`. See the [setup and recovery guide](docs/data-engineering/README.md) for the dataset, authenticated server and credentials.

From the project root after setup, run the pipeline, read-only reconciliation, full test suite and benchmark report with these commands.

```powershell
.venv\Scripts\python -m data_engineering.pipeline
.venv\Scripts\python -m data_engineering.verify
.venv\Scripts\python -m unittest discover -s tests/data_engineering -v
.venv\Scripts\python -m data_engineering.benchmark
```

[Requirements](docs/REQUIREMENTS.md) · [Phase 1 analysis](docs/data-analysis/SUMMARY.md) · [Phase 2 results](docs/data-engineering/results.md)

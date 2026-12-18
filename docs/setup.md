# Local setup and verification

These PowerShell commands target Windows, Python 3.13, MongoDB Community 8.0, Node.js 22.19 and npm 10. Use a dedicated local database and a single API worker. On another OS, use the corresponding virtual environment executable and shell syntax. The backend and offline pipeline require Python 3.12 or later.

## Install and obtain the data

Install [Python](https://www.python.org/downloads/), [Node.js](https://nodejs.org/en/download) and [MongoDB Community Server](https://www.mongodb.com/try/download/community). Install the server binary or extract the Community ZIP and add its bin directory to PATH. The following commands run a separate authenticated instance, independent of any default MongoDB service.

```powershell
git clone https://github.com/hussainhht/Procurely.git
Set-Location Procurely
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r backend/requirements.txt ruff==0.17.8
Push-Location frontend
npm.cmd ci
npx.cmd playwright install chromium --only-shell
npm.cmd run build
Pop-Location
```

Download [Large Purchases by the State of CA](https://www.kaggle.com/datasets/sohier/large-purchases-by-the-state-of-ca) from the assessment hyperlink. Extract the files directly into `archive/` at the project root. Leave the original CSV unchanged. Check for a nested folder if the file is missing.

```powershell
Get-FileHash 'archive/PURCHASE ORDER DATA EXTRACT 2012-2015_0.csv' -Algorithm SHA256
```

The [extractor](../data_engineering/extract.py) checks SHA-256 `ca4f5b726b4871fcba6f595d4829933ee11533d41e1e588202c56e71fa76bc7e`. A different release needs independent reconciliation. Optional [exploratory analysis](data-analysis/SUMMARY.md) uses separate dependencies. Run `.venv\Scripts\python -m pip install -r scripts/analysis/requirements.txt` then `.venv\Scripts\python scripts/analysis/run_all.py --output-dir .local/analysis`.

## Start MongoDB

From the repository root, leave this terminal running. Skip this step if the dedicated authenticated instance is already listening on port 27028.

```powershell
New-Item -ItemType Directory -Force .local/mongodb/data | Out-Null
mongod --auth --bind_ip 127.0.0.1 --port 27028 --dbpath .local/mongodb/data
```

### Fresh instance only

In a second terminal at the root, wait for MongoDB to accept connections. The following bootstrap uses the localhost exception on a new server with no users. It generates private credentials in `.env.admin` and `.env`. Do not copy [the variable reference](../.env.example) to `.env` first. Do not run bootstrap against an existing server. If initialization fails, preserve generated files and see [database recovery](data-engineering/README.md).

```powershell
.venv\Scripts\python -m data_engineering.db
if ($LASTEXITCODE -ne 0) { throw 'Stop and inspect bootstrap state' }
if (!(Test-Path .env.reader)) {
  Get-Content .env | Where-Object { $_ -match '^PROCURELY_(PORT|READER_PASSWORD)=' } | Set-Content .env.reader -Encoding ascii
}
.venv\Scripts\python -m data_engineering.pipeline
```

The pipeline uses the loader, validates the release, imports batches of 2,000, reconciles values and builds indexes. A successful run marks the release verified. On existing installations, use the matching credentials and run verification alone. The API reads only `.env.reader` for database access. Keep credentials private and outside any screen recording.

## Start the application

Run one of these backend commands from the project root. Stop the previous process with Ctrl+C before switching modes.

**Scripted walkthrough** uses the real database and needs no Gemini key. The header identifies the fixture. Try a suggested question, then the [supported follow-ups](frontend/README.md).

```powershell
$env:ENABLE_LIVE_LLM = 'false'
.venv\Scripts\python -m uvicorn frontend.demo:app --host 127.0.0.1 --port 8000
```

**Normal API with inference disabled** supports health checks and model listing. Chat returns HTTP 403.

```powershell
$env:ENABLE_LIVE_LLM = 'false'
.venv\Scripts\python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

### Real inference

Create a private `.env.apikey` file at the repository root using an editor. Enter `GEMINI_API_KEY=` followed by your own key from [Google AI Studio](https://aistudio.google.com/apikey). Never place it in a frontend file. Optional `.env.backend` settings are listed in [the example](../.env.example). Leave the default model unchanged unless your account requires another registered selection. Availability varies.

Only start this mode for authorized use. Explicit submissions can consume quota. No key is required for the offline checks below.

```powershell
$env:ENABLE_LIVE_LLM = 'true'
try {
  .venv\Scripts\python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
} finally {
  $env:ENABLE_LIVE_LLM = 'false'
}
```

### Frontend for either mode

In another terminal at the root, check the reported mode and start the built frontend.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
Set-Location frontend
npm.cmd run preview -- --host 127.0.0.1 --port 4173 --strictPort
```

Open [Procurely](http://127.0.0.1:4173). The preview proxies API calls to port 8000. Stop the API after use. Keep the server private. The app has no login, in-memory chat sessions expire after 30 idle minutes and a restart clears them. Do not delete the local budget ledgers to regain quota.

## Verify offline

Use the populated database, source archive and free ports 5184 and 5186. These commands select read-only regression checks and exclude the import replay. The browser suite builds the frontend and starts its own labeled scripted server. It does not need the normal server or a key.

```powershell
$env:ENABLE_LIVE_LLM = 'false'
.venv\Scripts\python -m data_engineering.verify
.venv\Scripts\python -m unittest discover -s tests/data_engineering -k test_unit -k test_benchmarks -k test_quality -k test_reader
.venv\Scripts\python -m unittest discover -s backend/tests
.venv\Scripts\ruff check backend data_engineering scripts tests frontend/demo.py
.venv\Scripts\ruff format --check backend data_engineering scripts tests frontend/demo.py
Push-Location frontend
npm.cmd run lint
npm.cmd test
Pop-Location
```

The live evaluation configurations are historical, separately gated tools. Do not run them as part of setup. For database access failures check the listener, reader settings and verified manifest. For HTTP 503 check health before attributing the failure to the provider. Avoid repeated resubmissions.

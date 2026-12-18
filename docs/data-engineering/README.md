# Phase 2 operating guide

## Local setup

Use Python 3.12+ and MongoDB Community. This run used Python 3.13.2, PyMongo 4.20.3 and MongoDB 8.0.40 on Windows. Work from the repository root. Keep the original Kaggle files in `archive/`, including `PURCHASE ORDER DATA EXTRACT 2012-2015_0.csv`. They are excluded from Git.

```powershell
uv venv --python 3.13
uv pip install -r requirements.txt
```

For a new installation follow the [fresh-machine setup](../setup.md). The original local setup used an executable in `%LOCALAPPDATA%\Procurely\mongod.exe`. Its database files and logs live inside the project, in Git-ignored `.local\mongodb\`:

- `.local\mongodb\data` holds the database files (`--dbpath`).
- `.local\mongodb\logs\mongo.log` holds the server log (`--logpath`).

For that installation layout only, start the server from the repository root.

```powershell
$root = (Get-Location).Path
$exe = "$env:LOCALAPPDATA\Procurely\mongod.exe"
$data = Join-Path $root ".local\mongodb\data"
$log = Join-Path $root ".local\mongodb\logs\mongo.log"
New-Item -ItemType Directory -Force $data, (Split-Path $log) | Out-Null
Start-Process -WindowStyle Hidden -WorkingDirectory $root -FilePath $exe -ArgumentList "--auth --bind_ip 127.0.0.1 --port 27028 --dbpath `"$data`" --logpath `"$log`" --logappend"
```

To stop only this instance, find its process ID on port 27028 and send a normal (non-forced) termination request. The server then closes WiredTiger cleanly and logs `mongod shutdown complete`:

```powershell
$pid_ = (Get-NetTCPConnection -LocalPort 27028 -State Listen).OwningProcess
taskkill /PID $pid_
```

Do not use `/F` unless the normal request fails. On another Windows host, copy the Community server executable from the official ZIP into `%LOCALAPPDATA%\Procurely` first. Use an empty dedicated data directory for a new instance. The downloaded Windows 8.0.40 ZIP matched the MongoDB release manifest SHA-256 `24f564e8287ffde78bf7504452ca077f81e3f9f80412fac52b278691da9b2720`.

Only once, **on a fresh authenticated server with no users**, run `.venv\Scripts\python -m data_engineering.db`. It uses MongoDB's localhost exception to create a setup user in admin, then provisions loader and reader in procurely. It creates local secrets with exclusive file creation. Do not precreate .env or run bootstrap again on this workstation. If provisioning fails midway, inspect `.local\mongodb\logs\mongo.log` and the accounts already created before retrying.

The pre-migration data directory `%LOCALAPPDATA%\Procurely\db` (about 407 MB) was copied, not moved, to `.local\mongodb\data` and verified file by file. Delete the old directory only after you have confirmed the new server works. The old log is preserved at `.local\mongodb\logs\mongo-pre-migration.log`. On a preconfigured server use the variable names in .env.example and the roles below. Environment values override .env.

## Run and verify

```powershell
.venv\Scripts\python -m data_engineering.pipeline
.venv\Scripts\python -m data_engineering.verify
.venv\Scripts\python -m unittest discover -s tests/data_engineering -v
.venv\Scripts\python -m data_engineering.benchmark
```

The first command loads, reconciles and builds indexes. The second is read-only. The suite requires the loaded release, runs all queries and repeats ingestion. For fixtures alone append `-p test_unit.py` to the test command. The last command refreshes [benchmark evidence](benchmarks.json). Timings vary. Do not run simultaneous imports.

## Recovery and safety

- The imports manifest holds filename, byte size, ordered columns, encoding, SHA-256, schema version, state and verified row count. Only serve the release when state is verified. An interrupted load can expose partial data. Stop consumers during ingestion.
- On failure, inspect the reported record or batch and server log. Restore access or the original unmodified source and repeat the pipeline. It compares every existing row in order as BSON excluding _id, inserts only absent rows and rejects changed contents, including field reordering. There is no reset or automatic migration. For another release, review its fingerprint, controls and schema and use a separately authorized migration.
- Loader has readWrite on procurely. Reader has read on procurely, including non-secret import metadata. Never give an application the offline .env or .env.admin. Supply only PROCURELY_READER_PASSWORD and PROCURELY_PORT to the future runtime, isolated from this checkout's secret files. Keep the setup user's userAdminAnyDatabase credential offline and restrict file access to the local owner. This development instance uses loopback only and has no remote TLS configuration.
- For Phase 3 allow only find, count_documents, bounded distinct and read-only aggregate on purchase_order_lines. Enforce 10,000 ms and at most 100 returned documents, bound nested arrays and bytes too, and use grouped limits for high-cardinality distinct. Validate every nested stage and expression against an allowlist. Reject writes, admin commands, cross-collection access, $out, $merge, $where, $function, $accumulator, $lookup, $unionWith and unrestricted JavaScript. Never accept arbitrary commands or hints.
- The benchmark harness accepts only fixed pipelines and applies maxTimeMS and a final limit. Q14 computes an exact median from a trusted internal group of 4,929 PO amounts. Keep that array internal. Database roles enforce read access. Query cost and output policy must also be enforced by the future application. Offline reconciliation has separate limits.

See [implementation and results](results.md) and the [Phase 1 questions](../data-analysis/08-benchmark-queries.md).

# Procurely

Phase 2 loads the California DGS procurement extract into local MongoDB and checks it against the original CSV. The local database lives in `.local\mongodb\` (Git-ignored): data in `data\`, logs in `logs\`. See the [setup and recovery guide](docs/data-engineering/README.md) for the dataset, authenticated server and credentials.

From the project root after setup, run the pipeline, read-only reconciliation, full test suite and benchmark report with these commands.

```powershell
.venv\Scripts\python -m data_engineering.pipeline
.venv\Scripts\python -m data_engineering.verify
.venv\Scripts\python -m unittest discover -s tests/data_engineering -v
.venv\Scripts\python -m data_engineering.benchmark
```

[Requirements](docs/REQUIREMENTS.md) · [Phase 1 analysis](docs/data-analysis/SUMMARY.md) · [Phase 2 results](docs/data-engineering/results.md)

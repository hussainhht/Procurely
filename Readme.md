# Procurely

Procurely answers questions about California state purchasing from July 2012 through June 2015. Ask how many orders a department created, compare acquisition methods or find the quarter with the highest recorded amount. Each analytical answer comes with the filters, result rows and timing behind it.

This independent prototype was built for Penny Software’s AI Engineering assessment. [Assessment guide](docs/assessment.md) · [Setup](docs/setup.md) · [Evaluation](docs/evaluation.md) · [Recording guide](docs/demo.md)

![Procurely workspace with suggested procurement questions](docs/screenshots/workspace.png)

## From question to evidence

“How many purchase orders were created in June 2014?” returns **10,222** distinct orders. “What about 2015?” keeps June and the count metric, returning **9,064**. That follow-up reuses the validated plan without a second model request.

| Fiscal quarter ranking | Evidence and exact amounts |
| --- | --- |
| ![Ranked fiscal quarters by recorded amount](docs/screenshots/quarter.png) | ![Evidence panel with validated scope and database results](docs/screenshots/evidence.png) |

Screenshots use the labeled scripted planner and the real read-only database. [Dark mode](docs/screenshots/dark.png) · [Conversation](docs/screenshots/conversation.png) · [Saved evaluation](docs/screenshots/evaluation.png)

## Architecture

```mermaid
flowchart TD
  CSV[California DGS CSV] --> ETL[Validate, transform and reconcile]
  ETL -->|Loader account| DB[(MongoDB)]
  User --> UI[React and TypeScript]
  UI --> API[FastAPI and session memory]
  API --> Context
  subgraph LangGraph
    Context[Guard and resolve context] -->|New analysis| Gemini[Gemini planning]
    Context -->|Clear period change| Plan[Strict analytical plan]
    Gemini --> Plan
    Plan --> Compiler[Trusted Python compiler]
    Compiler --> Reader[Bounded read-only aggregation]
    Reader --> Answer[Deterministic Python answer]
  end
  Reader -->|Read| DB
  DB -->|Verified rows| Reader
  Answer --> Response[API response]
  Context -->|Clarification or refusal| Response
  Response --> View[React chat, evidence, charts and tables]
```

- **Python, FastAPI and LangGraph** manage bounded conversation memory, clarification, planning, retrieval and response formatting. Gemini 3.5 Flash Lite is the default. Model selection preserves the conversation.
- **Pydantic and PyMongo** separate model output from executable operations. Only the compiler chooses MongoDB stages. A dedicated reader, timeouts and result limits constrain execution. Decimal128 preserves money.
- **React, Vite and Recharts** present concise summaries, exact tables and expandable evidence. The Evaluation view reads saved results without inference.

## Run locally

Use Python 3.13, MongoDB Community 8, Node.js 22.19+ and npm. The [fresh-machine guide](docs/setup.md) covers [the Kaggle extract](https://www.kaggle.com/datasets/sohier/large-purchases-by-the-state-of-ca), dependencies, authenticated bootstrap, import, Gemini key setup and offline tests. The data and credentials are excluded from Git.

After setup, run these commands from the project root in separate PowerShell terminals for a zero-token walkthrough.

```powershell
.venv\Scripts\python -m uvicorn frontend.demo:app --host 127.0.0.1 --port 8000
```

```powershell
Set-Location frontend
npm.cmd run build
npm.cmd run preview -- --host 127.0.0.1 --port 4173
```

Open [the workspace](http://127.0.0.1:4173) and select a suggested question. For natural-language inference, [start the real backend](docs/setup.md#real-inference) with your own key. Live mode defaults to off. A persistent ledger enforces request pacing, model caps and conservative token reservations.

## What was verified

The database contains **346,018 lines**, **204,002 department-and-order identities** and **111 departments**. Net recorded procurement totals **$151,243,580,498.20**. Credits and duplicate occurrences are retained. Contract ceilings may be restated, so these amounts do not establish payments.

All 62 selected offline tests passed, including 20 database benchmarks and 24 scripted agent scenarios. In the recorded Flash Lite evaluation, all three priority examples passed. A fourth comparison had correct data but incomplete prose. A fifth request stopped on HTTP 503. [Results, timings and limits](docs/evaluation.md) distinguish these runs from the scripted examples.

This local prototype has no end-user authentication. Keep it on loopback. Conversation state expires, damaged order numbers can merge purchases, and valid plans can still misunderstand a question. Helium and Hydrogen have limited live evidence under the current settings.

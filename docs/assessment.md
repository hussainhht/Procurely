# Assessment guide

[Public repository](https://github.com/hussainhht/Procurely) · [Architecture](../Readme.md#architecture) · [Setup and tests](setup.md) · [Final evaluation](evaluation.md) · [Recording plan](demo.md)

Start with the June order count, inspect the quarter ranking and then open **View evidence**. The [scripted walkthrough](frontend/README.md) runs without a key. The [saved Gemini results](phase5/continuation.json) contain the actual validated plans and answers from a separate session.

## Requirements traceability

IDs follow the [requirements specification](REQUIREMENTS.md) derived from the [original brief](%5BInternship%5D%20Assessment%20for%20AI%20Engineer%20Candidates.docx). “Verified” applies to the stated evidence only. The [evaluation record](evaluation.md) explains the sample size and failure cases.

| ID | Requirement | Implementation | Verification | Status | Limitation |
| --- | --- | --- | --- | --- | --- |
| FR-01 | Use the specified California data | [Extractor](../data_engineering/extract.py) | SHA-256, 31 columns, 346,018 rows | Verified | One release |
| FR-02 | Load MongoDB | [Pipeline](../data_engineering/pipeline.py) | [Reconciliation](data-engineering/results.md) and final readback | Verified | No reload in final review |
| FR-03 | Explore and document the data | [Analysis](../scripts/analysis/run_all.py) | [Findings](data-analysis/SUMMARY.md) | Verified | Historical extract |
| FR-04 | Interpret natural language with an LLM | [Provider](../backend/provider.py) | Recorded Flash Lite responses Q02–04 and Q08 | Verified | Other models incompletely tested |
| FR-05 | Generate accurate, efficient queries | [Plan and compiler](../backend/query.py) | Q02 indexed replay and four live plan reviews | Sample verified | Broad aggregates scan |
| FR-06 | Use an agentic framework | [LangGraph graph](../backend/agent.py) | [Integration suite](../backend/tests/test_integration.py) | Verified | Bounded workflow |
| FR-07 | Execute against MongoDB | [Reader](../backend/database.py) | Verified release, real aggregates and write denials | Verified | Dedicated local instance |
| FR-08 | Generate clear grounded answers | [Formatter](../backend/answers.py) | Q02–04 passed, Q08 corrected in replay | Partial live verification | Revised comparison tested offline |
| FR-09 | Provide conversational UI | [Workspace](../frontend/src/main.tsx) | [Browser tests](../frontend/tests/workspace.spec.ts), recorded follow-up | Verified | In-memory history |
| FR-10 | Count orders in a period | [Distinct order grouping](../backend/query.py) | Live Q02, 10,222 in June 2014 | Verified live | Damaged IDs may collide |
| FR-11 | Find peak spending quarter | [Net ranking](../backend/query.py) | Live Q03, FY 2014–2015 Q4, $28,804,820,727.65 | Verified live | Recorded amounts |
| FR-12 | Rank frequent line items | [Item normalization](../data_engineering/transform.py) | Live Q04, all five ranks matched | Verified live | Counts lines, not units |
| FR-13 | Additional questions | [Query vocabulary](../backend/query.py) | Live Q08 and 24 scripted scenarios | Sample verified | Q07 provider failure |
| TR-01 | Separate frontend and backend | [Frontend](../frontend/src) and [backend](../backend) | HTTP integration via Vite proxy | Verified | Local preview |
| TR-02 | Python framework | [FastAPI](../backend/main.py) | Health, validation and chat tests | Verified | Single worker |
| TR-03 | MongoDB | [Schema](../data_engineering/load.py) | Full reconciliation on MongoDB 8 | Verified | Local server |
| TR-04 | LLM of choice | [Google SDK](../backend/provider.py) | Four saved Flash Lite responses | Verified | Provider availability |
| TR-05 | Agent framework | [LangGraph](../backend/agent.py) | Guard, plan, retrieval and answer tests | Verified | No unrestricted tools |
| TR-06 | Frontend technology | [React and TypeScript](../frontend/package.json) | Production build and Chromium | Verified | Other browsers untested |
| EV-01 | Varied procurement questions | [Cases](data-analysis/08-benchmark-queries.md) | 20 controls and 24 scripted scenarios | Evaluated | Five benchmark questions attempted live in the continuation |
| EV-02 | Query correctness and efficiency | [Benchmark runner](../data_engineering/benchmark.py) | [Execution plans](data-engineering/benchmarks.json) and June replay | Evaluated | Local timings only |
| EV-03 | Answer correctness and relevance | [Saved turns](phase5/continuation.json) | Four scorable live answers, three fully satisfactory | Evaluated | One partial, one unavailable |
| EV-04 | Complex or multi-step analysis | [Agent evaluation](../backend/evaluate.py) | Q08 and offline growth, contract share and multi-filter cases | Evaluated | Limited live coverage |
| DEL-01 | Documented GitHub repository link | [Repository](https://github.com/hussainhht/Procurely) | Public main branch and setup guide | Prepared | Owner must submit link |
| DEL-02 | 5–8 minute English walkthrough | [Script and checklist](demo.md) | Timed plan only | Owner pending | Over eight minutes disqualifies |
| DEL-03 | Submit within seven days of receipt | Original email and brief | Owner handoff includes calculated cutoff | Owner pending | No submission sent |

## Engineering decisions

- The [data dictionary](data-analysis/02-data-dictionary.md) and [business rules](data-analysis/05-business-rules.md) explain the source. The [ingestion guide](data-engineering/README.md) records the final release contract. Streaming extraction and duplicate counting require multiple passes but retain source provenance.
- [LangGraph](../backend/agent.py) can short-circuit clarification, unsupported requests and unambiguous period changes. A typed plan limits the available analyses and keeps MongoDB syntax under application control. The [reader](../backend/database.py) independently checks its role and release state.
- Deterministic formatting avoids passing result rows back to Gemini. Rich comparisons need explicit formatter support. The [Q08 review](phase5/reliability.md) illustrates that trade-off.
- [Session memory](../backend/memory.py) stores six recent turns with a 30-minute idle lifetime. Process restarts clear memory. [Interface notes](frontend/README.md) cover keyboard behavior, responsive layouts and recovery.
- [Backend configuration](ai-agent/README.md), [budget enforcement](../backend/limits.py) and [historical evaluation](phase5/README.md) document the security boundary and earlier runs. Use the [final setup guide](setup.md) for a new checkout.

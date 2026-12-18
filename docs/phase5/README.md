# Phase 5 assessment traceability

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

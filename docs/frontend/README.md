# Procurely workspace

See [setup](../setup.md) for the normal FastAPI application and [evaluation](../evaluation.md) for the latest results. This walkthrough intentionally uses the scripted test provider.

## Local walkthrough

Use Node 22.19+, npm, the project's Python environment and the [authenticated local MongoDB instance](../data-engineering/README.md). Follow [backend setup](../ai-agent/README.md) for the reader account and Python packages. Keep both servers on loopback. No browser secrets or frontend environment file are required.

From the repository root in PowerShell, start the scripted provider.

```powershell
$env:ENABLE_LIVE_LLM = 'false'
.venv\Scripts\python -m uvicorn frontend.demo:app --host 127.0.0.1 --port 8000
```

In a second terminal run the following and open the URL printed by Vite.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

The header should say **Scripted demo**. Select any starter, then press Enter. Try “How many orders in calendar year 2014?” followed by “What about 2013?” in the same conversation. For clarification, try “IT spending in 2014?” then “Calendar year.” For a trend use “Show spending by fiscal year.” Match punctuation. Additional prompts can trigger the backend guard or a scripted refusal. Selecting a model changes the submitted ID without contacting a model.

The optional [demo adapter](../../frontend/demo.py) injects fixed decisions into the existing FastAPI factory. It shares the four [starter questions](../../frontend/questions.json) with the browser. Validation, database queries, conversation memory and answer rendering run normally. To inspect the standard disabled application, substitute `backend.main:app` for `frontend.demo:app` and reload. A ready database alone does not enable chat. Do not run both servers on the same port.

## Architecture and design

- [React shell](../../frontend/src/main.tsx) owns navigation, composer, shortcuts and theme. [Brand](../../frontend/src/Brand.tsx) draws an original mark and California Capitol. [Panels](../../frontend/src/Panel.tsx) use native modal dialogs. The desktop rail collapses, and navigation moves into a drawer at 860 px.
- [Semantic CSS](../../frontend/src/style.css) uses light-dark color pairs, a gold primary action with dark ink, teal analytics, visible focus and reduced motion. A pre-render script restores the only stored preference, theme. System mode follows the OS. Local Inter and Newsreader fonts avoid third-party font requests. Plain CSS keeps this small design system independent of a utility framework.
- [Workspace state](../../frontend/src/useWorkspace.ts) keeps transcripts in memory for this tab. Reload drops local history. New chat creates a server ID. First send can also allocate one. Clear requires confirmation and server deletion before local removal. Server context holds six turns, expires after 30 idle minutes and can disappear earlier on restart or eviction. No authentication, durable history or multi-worker coordination is provided.
- [HTTP client](../../frontend/src/api.ts) uses the Vite proxy to 127.0.0.1:8000. GET models and health establish configuration and readiness. POST chat sends question, model and optional conversation_id. POST conversations and DELETE conversations/{id} manage memory. No automatic client retry or model fallback. Timeouts stop waiting locally and cannot cancel server work. A failed request may already have reached the server.
- [Results](../../frontend/src/Results.tsx) show answers, ranked bars, exact tables and per-turn evidence. [Recharts](../../frontend/src/Trend.tsx) loads for consecutive ordered periods. Numeric chart coordinates are approximate. Currency labels group the integer part with BigInt and preserve decimal digits. Null values stay unavailable. Larger sets and incomplete measures use tables. Evidence shows only returned plans, data, notes, timings and reported tokens.
- Dataset and evaluation copy summarizes the [analysis](../data-analysis/SUMMARY.md), [database checks](../data-engineering/results.md) and [agent evaluation](../ai-agent/verification.md). These are historical snapshots. Update them if the release changes.

## Verification

Stop development servers first. Tests require ports 5184 and 5186 free and the configured local database. Playwright serves the built bundle with Vite preview and starts the scripted API, checks mock mode, runs Chromium and writes screenshots to the ignored `.local/phase6/` directory.

```powershell
# From frontend
npx.cmd playwright install chromium --only-shell
npm.cmd run lint
npm.cmd run build
npm.cmd test
Set-Location ..
$env:ENABLE_LIVE_LLM = 'false'
.venv\Scripts\python -m unittest discover -s backend/tests
```

December 18, 2026 · 11 Playwright tests and 27 backend tests passed. Strict TypeScript, Vite production build and ESLint passed. The first database startup crashed in MongoDB's diagnostic thread. Starting the same authenticated instance with `--setParameter diagnosticDataCollectionEnabled=false` for that process restored service. The original backend run had three database failures before recovery. No import or migration was needed.

Gemini Neon reviewed the proposed layout and 12 rendered screenshots. Follow-up changes included clearer disabled controls, mobile branding, separated list entries and stronger drawer contrast. Chromium viewport checks covered 1440×900, 768×900, 390×844 and 320×680. Desktop and mobile light/dark captures include empty, result and evidence states. Loading, rate-limit and trend screenshots supplement these. Automated axe checks found no violations under the selected WCAG A/AA tags on tested empty, ranked result and evidence screens. This is not a conformance certification. Physical touch devices, assistive technology, Safari, Firefox and live inference remain untested.

## Nielsen heuristic review

| Principle | Implementation and verification | Remaining limit |
| --- | --- | --- |
| System status | Header mode, pending text and error alerts checked with delayed and offline requests | No server stage progress |
| Real-world language | Dataset definitions, readable labels and exact currency checked against June orders and quarter totals | Raw field names in optional plan JSON |
| Control and freedom | Tested new chat, history selection, confirmed clear, Escape and focus return | No undo after deletion |
| Consistency | Shared dialogs, icons and theme tokens inspected in both themes | Native select varies by browser |
| Error prevention | Duplicate Enter blocked, unavailable model and disabled chat tested | Server can change after readiness checks |
| Recognition | Four tested starters, recent questions and clarification option | History disappears on reload |
| Efficiency | Keyboard send, newline, focus shortcut, follow-up and table toggle tested | No export or bulk input |
| Minimal design | Reviewed empty, ranked and evidence views with technical detail on demand | Very long lists require scrolling |
| Error recovery | Simulated 429, invalid input, provider failure, database timeout and offline errors. Failed questions stay editable in the thread | No automatic retry or server cancellation |
| Help | Opened dataset, evaluation, settings and shortcut panels. Tested scripted examples | No user study or guided tutorial |

The browser suite exercises model ID propagation using scripts. It provides no evidence of live model availability or accuracy.

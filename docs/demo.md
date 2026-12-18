# Recording guide · 6 minutes 30 seconds

Record in English. The brief requires **5–8 minutes** and disqualifies videos longer than eight minutes. Aim for 6:30 including pauses and transitions. The following narration leaves time to type, show results and wait for responses.

## Prepare the screen

Use [setup](setup.md) to launch the **scripted walkthrough** for a reliable zero-token recording. Keep the Scripted demo label visible. Pre-open the [architecture diagram](../Readme.md#architecture), [workflow](../backend/agent.py), [validation and compiler](../backend/query.py), [database reader](../backend/database.py), [formatter](../backend/answers.py) and [recorded results](evaluation.md). Use a clean browser profile, hide notifications and bookmarks, and close terminals, credential files and private tabs. Increase code zoom until a viewer can read the selected function.

Real inference requires separate authorization. If authorized, use Flash Lite and explicitly identify the live run instead. Allow 10–20 seconds per planning request. Stop on a provider error. The backup below uses the saved evaluation and visibly labeled scripted mode. Do not present those as new Gemini responses.

## Speaking script and screen cues

### 00:00–00:30 · The problem

**Show** the light workspace and suggested questions.

> Hi, I’m Hussain. I built Procurely to help a procurement analyst answer questions about California’s purchasing records. For example, how many orders did the state create in a given month, and which quarter had the highest recorded value? I wanted an analyst to be able to ask that in plain English and still inspect the calculation behind the answer.

### 00:30–01:15 · Understand the data

**Open Dataset.** Point to the record count, fiscal calendar and amount. Close the panel.

> The source is California’s Department of General Services extract, covering July 2012 through June 2015. It contains just over 346,000 lines across 111 departments. One purchase order can span several lines. I count unique combinations of department and order number, which gives 204,002 identities across the release.
>
> The Python importer checks the file fingerprint, validates fields and preserves the original row number. It keeps duplicate occurrences and negative adjustments so the totals can be reconciled. Monetary amounts use Decimal128 in MongoDB. The source records procurement amounts, which can include amended contract ceilings. They don’t prove that money was paid.

### 01:15–03:15 · Walk through the application

**01:15–01:50.** Select **How many purchase orders were created in June 2014?** Submit once. Open the quality note and then View evidence. Point to the month filter, order metric and result. Close the panel.

> For this walkthrough I’m using the labeled scripted planner against the real database. I’ll show the separately recorded Gemini results shortly. Here the answer is 10,222 distinct orders in June 2014. I can see exactly what was counted and which period was used. The note explains why damaged identifiers can affect this count.

**01:50–02:10.** In the same conversation, type **What about 2015?** Show both answers together.

> I only changed the year. Procurely preserves June and the distinct-order metric. The new result is 9,064 orders in June 2015. Since that change is unambiguous, the application can apply it locally without another model call.

**02:10–02:45.** Start a new chat. Select **Which fiscal quarter had the highest spending?** Switch chart to table. Pause on the exact value.

> California’s fiscal year starts in July. The fourth quarter of fiscal 2014–2015 covers April through June 2015. It leads at about 28.8 billion dollars. The chart shows the ranking, and the table preserves the exact amount down to the cent. The scripted example shows three quarters for comparison. The saved Gemini query requested just the winner.

**02:45–03:15.** Start a new chat. Select **What were the five most frequently ordered line items?** Show the ranking.

> Medical Supplies leads with 3,839 lines. Here frequency means the number of appearances in the extract. It doesn’t measure the number of units bought. The system normalizes item names before grouping, so differences in case and spacing don’t split the same label. The short answer highlights the leader while the chart keeps the other four results available.

### 03:15–04:30 · Architecture and code

**Show** the diagram, then the graph nodes in [agent.py](../backend/agent.py). Switch to Query, parse_plan and compile_query in [query.py](../backend/query.py). Point briefly to execute in [database.py](../backend/database.py) and render in [answers.py](../backend/answers.py).

> React sends the question and the selected model to FastAPI. The server retrieves a bounded conversation history. LangGraph coordinates interpretation, planning, retrieval and answer formatting. It can ask for clarification before querying. For a new analysis in live mode, Gemini produces a structured plan with a metric, grouping, filters, sort order and limit.
>
> This is the boundary I want to highlight. Pydantic checks the plan, including the allowed fields and value types. Python builds the actual MongoDB pipeline. The model can’t supply an arbitrary operator or select a different collection.
>
> The reader checks that it has the expected role and the verified dataset. It executes the aggregation with a time limit. The formatter uses the returned values to write the answer. This keeps financial values exact and avoids sending the result rows back for another generation step.

### 04:30–05:45 · Evaluation and reliability

**Open Evaluation.** Expand Q02, Q03 and Q04. Show Q08 and Q07, then the [June replay comparison](evaluation.md#performance-safety-and-limits).

> These are saved measurements. I compared the database results against independent calculations from the CSV. All twenty database benchmarks passed. The offline suite also exercises twenty-four scripted agent scenarios, including complex filters and calculations. These tests check the application independently of Gemini.
>
> In the recorded Flash Lite session, all three requested examples passed. Four answers had correct numbers and analytical plans. One IT comparison initially described only the leading group, even though both groups were in the evidence. I changed the formatter and checked the new wording offline. A fifth request returned a service error, so the run stopped.
>
> I also investigated a slow month filter. Using an equivalent date range let MongoDB use the existing index. The median in three local runs dropped from about 444 to 62 milliseconds, with the same order count. The read-only account, query limits and persistent request budget add independent safeguards.

### 05:45–06:30 · Trade-offs and close

**Return** to the conversation, then show the repository and its assessment guide.

> The main trade-off is flexibility. Restricting plans makes the supported calculations easier to test, but some questions need clarification or fall outside the available fields. The dataset also has a fixed time range and known identifier issues.
>
> This is a local prototype. It doesn’t provide end-user authentication, and the other model configurations still need more live verification. My next step would be a broader evaluation on unseen questions. The repository includes setup instructions, the test commands and the original measurements so reviewers can reproduce the database checks. Thank you for watching.

## Provider fallback

If an authorized live request fails, show the inline error once and say “The provider is unavailable. I’ll use the saved evaluation from the earlier Gemini run.” Open [the recorded cases](phase5/continuation.json) or Evaluation. For interaction, switch to the separately labeled scripted application and say “These plans are scripted. The database queries still run locally.” Do not retry repeatedly, switch providers to evade limits or conceal the change of mode.

## Before sharing

- [ ] Play the exported video from beginning to end. Confirm audible English, legible code and a duration between 5:00 and 8:00. Trim or re-record before sharing if needed.
- [ ] Confirm the three examples, follow-up, evidence, chart, code and design trade-offs are visible. Check that no key, log, personal tab or private notification appears.
- [ ] Upload to Loom or Google Drive. Give anyone with the link viewing access. Test both the video and [repository](https://github.com/hussainhht/Procurely) in a signed-out browser.
- [ ] Submit both public links in the original assessment email thread within seven days of receipt. Verify the sent message and keep a copy.

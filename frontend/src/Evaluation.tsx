import current from "../../docs/phase5/continuation.json";
import report from "../../docs/phase5/results.json";
import { modelName } from "./api";

export function Evaluation() {
  const { turns, models, combined, owner } = current;
  const planned = turns.filter((t) => t.attempts.length > 0);
  const local = turns.filter((t) => !t.attempts.length);
  const score = (key: "semantic" | "numerical") =>
    planned.filter((t) => t[key]).length +
    " of " +
    planned.filter((t) => t[key] !== null).length;
  const untested = Object.keys(report.database).filter(
    (id) => !turns.some((t) => t.id === id),
  );
  const db = Object.keys(report.database).length;
  return (
    <section className="evaluation">
      <p>
        Saved results from {report.date}. Opening this report makes no model
        requests.
      </p>
      <h3>Live evaluation</h3>
      <p>
        {20 - untested.length} of 20 benchmark questions attempted in the
        continuation. {planned.length} turns used Gemini. Four returned answers.
        HTTP 503 stopped the department ranking before any model comparison.
        This sample is too small to estimate overall accuracy.
      </p>
      <p>
        Numerical accuracy {score("numerical")} scorable answers.
        <br />
        Semantic accuracy {score("semantic")} scorable answers.
      </p>
      {planned.map((t) => (
        <details key={t.model + t.id}>
          <summary>
            {t.id} / {modelName(t.model)} / {t.result}
          </summary>
          <p>{t.question}</p>
          <p>
            {t.answer ??
              "Provider unavailable (HTTP 503). No database query ran."}
          </p>
          {t.id === "Q08" && (
            <p>
              The original summary omitted one group. The revised wording was
              verified offline.
            </p>
          )}
          <p>
            Provider {t.provider_ms} ms, database{" "}
            {t.metadata?.db_ms == null
              ? "not queried"
              : t.metadata.db_ms + " ms"}
            , pacing {t.wait_ms} ms, total {t.total_ms} ms.
          </p>
          <p>
            {t.tokens?.toLocaleString("en-US") ?? "Unknown"} reported tokens
            across {t.attempts.length} attempt.
          </p>
        </details>
      ))}
      <details>
        <summary>
          Conversation checks without inference ({local.length})
        </summary>
        {local.map((t) => (
          <p key={t.id}>
            {t.question} / {t.answer} ({t.result})
          </p>
        ))}
      </details>
      <details>
        <summary>{untested.length} benchmarks not attempted</summary>
        <p>{untested.join(", ")}</p>
      </details>
      <details>
        <summary>Earlier evaluation and manual testing</summary>
        <p>
          Phase 5 returned 10,222 orders for June 2014 using 1,256 tokens. Q03
          stopped with HTTP 503 (Provider unavailable).
        </p>
        <p>
          The owner reported repeated clarification and failed follow-ups. The
          ledger recorded {owner.attempts} additional attempts before the
          continuation, including one more HTTP 503. Six contextual calls had no
          reported output count. Their finish reasons are unknown.
        </p>
        <p>
          Simple year changes and order-count clarifications now use validated
          filters locally. Offline tests cover incomplete model output and
          manual recovery.
        </p>
      </details>
      <h3>Combined provider usage</h3>
      <div className="table">
        <table aria-label="Provider usage">
          <thead>
            <tr>
              <th>Model</th>
              <th>Attempts</th>
              <th>Reported tokens</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(models).map(([id, usage]) => (
              <tr key={id}>
                <td>{modelName(id)}</td>
                <td>
                  {usage.attempts} /{" "}
                  {report.limits.models[id as keyof typeof models]}
                </td>
                <td>{usage.reported.toLocaleString("en-US")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        {combined.failed} failed provider requests.{" "}
        {combined.reported.toLocaleString("en-US")} tokens reported, plus{" "}
        {combined.reserved.toLocaleString("en-US")} reserved for unknown usage.
        Totals include manual sessions. Helium and Hydrogen have not completed
        live verification with the revised settings.
      </p>
      <h3>Database and offline checks</h3>
      <p>
        Passed · {report.offlinePassed.data} data tests, 39 backend tests and 13
        browser and formatting tests.
      </p>
      <p>
        {db} of 20 database benchmarks passed against source controls. All{" "}
        {report.mockCases} scripted agent scenarios passed. These checks do not
        measure live model accuracy.
      </p>
      <details>
        <summary>Database performance</summary>
        <p>
          Read-only reference queries. Timings exclude language model calls and
          interface interaction.
        </p>
        <table aria-label="Reference query measurements">
          <thead>
            <tr>
              <th>Case</th>
              <th>Scan</th>
              <th>Time (ms)</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(report.database).map(([id, d]) => (
              <tr key={id}>
                <td>{id}</td>
                <td>{d.scan === "IXSCAN" ? "Index" : "Collection"}</td>
                <td>{d.ms.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </section>
  );
}

import { lazy, Suspense, useState } from "react";
import { modelName, type Reply, type Row } from "./api";
const Trend = lazy(() => import("./Trend"));
const labels: Record<string, string> = {
  _id: "Department",
  value: "Recorded amount",
  net: "Recorded amount",
  orders: "Distinct orders",
  lines: "Line items",
  contract: "Contract amount",
  contract_pct: "Contract share",
  growth_pct: "Growth",
  creation_year_month: "Month",
  department_name: "Department",
};
function label(k: string) {
  return (
    labels[k] ?? k.replace(/[_.]/g, " ").replace(/^./, (c) => c.toUpperCase())
  );
}
export function format(k: string, v: unknown): string {
  if (v == null) return "Unavailable";
  if (Array.isArray(v)) return v.map((x) => format("", x)).join(" / ");
  if (typeof v === "object") return JSON.stringify(v);
  if (
    ["net", "average", "median", "contract", "value", "total_price"].includes(k)
  ) {
    const match = /^(-?)(\d+)(?:\.(\d+))?$/.exec(String(v));
    if (match)
      return (
        match[1] +
        "$" +
        BigInt(match[2]).toLocaleString("en-US") +
        "." +
        (match[3] ?? "").padEnd(2, "0")
      );
  }
  if (k.endsWith("_pct")) return v + "%";
  if (k === "creation_year_month" && /^\d{4}-\d\d$/.test(String(v)))
    return new Date(v + "-01T00:00:00Z").toLocaleDateString("en-US", {
      month: "short",
      year: "numeric",
      timeZone: "UTC",
    });
  return typeof v === "number" && k !== "creation_year"
    ? v.toLocaleString("en-US")
    : String(v);
}
function Table({ rows, by }: { rows: Row[]; by: string }) {
  const keys = [...new Set(rows.flatMap(Object.keys))].sort(
    (a, b) => Number(b === by) - Number(a === by),
  );
  return (
    <div
      className="table"
      tabIndex={0}
      role="region"
      aria-label="Database results"
    >
      <table>
        <thead>
          <tr>
            {keys.map((k) => (
              <th key={k}>{label(k)}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {keys.map((k) => (
                <td key={k}>
                  {k === "departments" && Array.isArray(row[k]) ? (
                    <Table rows={row[k]} by="_id" />
                  ) : (
                    format(k, row[k])
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export function Results({ reply }: { reply: Reply }) {
  const [table, set] = useState(false);
  const { data, query } = reply;
  if (!query || data.length < 2) return null;
  const { by, metric } = query;
  const key =
    (
      {
        growth: "growth_pct",
        summary: "net",
        contract_share: "contract_pct",
      } as Record<string, string>
    )[metric] ?? metric;
  const points = data.map((r) => ({
    name: format(by, r[by]),
    raw: String(r[by]),
    value: r[key] == null ? NaN : Number(r[key]),
    exact: format(key, r[key]),
  }));

  // Do not connect missing periods with an implied trend.
  function period(raw: string) {
    const [year, part] = raw.match(/\d+/g)?.map(Number) ?? [];
    if (by === "creation_year_month") return year * 12 + part;
    if (by.endsWith("quarter")) return year * 4 + Number(raw.at(-1));
    return year;
  }
  const ordered = [...points].sort((a, b) => period(a.raw) - period(b.raw));
  const line =
    [
      "creation_year_month",
      "calendar_quarter",
      "creation_year",
      "fiscal_quarter",
      "fiscal_year",
    ].includes(by) &&
    (query.sort === "key" ||
      metric === "growth" ||
      metric === "contract_share") &&
    points.length >= 3 &&
    ordered.every(
      (p, i) => i === 0 || period(p.raw) === period(ordered[i - 1].raw) + 1,
    );
  const chart =
    by !== "all" &&
    (line
      ? points.length <= 36 &&
        points.filter((p) => Number.isFinite(p.value)).length >= 2
      : points.length <= 12 && points.every((p) => Number.isFinite(p.value)));
  const min = Math.min(0, ...points.map((p) => p.value)),
    span = Math.max(0, ...points.map((p) => p.value)) - min || 1;
  return (
    <section className="results">
      <div className="row">
        <strong>
          {label(key)}
          {key === "net"
            ? " (USD)"
            : key.endsWith("_pct")
              ? " (%)"
              : ""} by {label(by).toLowerCase()}
        </strong>
        {chart && (
          <button onClick={() => set(!table)}>
            {table ? "View chart" : "View table"}
          </button>
        )}
      </div>
      {!chart || table ? (
        <Table rows={data} by={by} />
      ) : line ? (
        <Suspense fallback={<div style={{ height: 240 }}>Loading chart…</div>}>
          <Trend
            points={ordered.map((p) => ({
              ...p,
              value: Number.isFinite(p.value) ? p.value : null,
            }))}
            unit={key === "net" ? "$" : key.endsWith("_pct") ? "%" : ""}
          />
        </Suspense>
      ) : (
        points.map((p, i) => (
          <div className="bar" key={i}>
            <div className="row">
              <span>{p.name}</span>
              <b>{p.exact}</b>
            </div>
            <div className="track">
              {min < 0 && (
                <span
                  className="zero"
                  style={{ left: (-100 * min) / span + "%" }}
                />
              )}
              <div
                style={{
                  marginLeft: (100 * (Math.min(0, p.value) - min)) / span + "%",
                  width: (100 * Math.abs(p.value)) / span + "%",
                  background: p.value < 0 ? "var(--negative)" : "var(--chart)",
                }}
              />
            </div>
          </div>
        ))
      )}
    </section>
  );
}
export function Evidence({ reply: r }: { reply: Reply }) {
  const { query: q, metadata: m } = r;
  return (
    <>
      <h3>Response</h3>
      <p>
        {m.provider_calls === 0
          ? "Local analysis (no model request)"
          : modelName(r.model)}
        {m.response_model && (
          <small> (reported version {m.response_model})</small>
        )}{" "}
        {r.mock ? "· Scripted demo" : ""}
      </p>
      <p>
        {m.context_used
          ? "Earlier context supplied"
          : "No earlier context supplied"}
      </p>
      {q && (
        <>
          <h3>Validated plan</h3>
          <p>
            {label(q.metric)} · Group by {label(q.by)} · Sort {q.sort} · Limit{" "}
            {q.limit}
          </p>
          {q.filters.map((f, i) => (
            <p key={i}>
              {label(f.field)}{" "}
              {{
                eq: "equals",
                ne: "excludes",
                in: "in",
                lt: "<",
                lte: "≤",
                gt: ">",
                gte: "≥",
              }[f.op] ?? f.op}{" "}
              {f.values.map((v) => format(f.field, v)).join(", ")}
            </p>
          ))}
          <details>
            <summary>Query JSON</summary>
            <pre>{JSON.stringify(q, null, 2)}</pre>
          </details>
          <h3>Database results</h3>
          {r.data.length ? (
            <Table rows={r.data} by={q.by} />
          ) : (
            <p>No matching records.</p>
          )}
        </>
      )}
      <h3>Processing</h3>
      {m.db_ms != null && <p>Database · {m.db_ms.toFixed(2)} ms</p>}
      <p>Total workflow · {m.elapsed_ms.toFixed(2)} ms</p>
      {m.usage.map(
        (u, i) =>
          u &&
          Object.values(u).some((n) => n != null) && (
            <p key={i}>
              Call {i + 1} tokens ·{" "}
              {Object.entries(u)
                .filter(([, v]) => v != null)
                .map(([k, v]) => k + " " + v)
                .join(" · ")}
            </p>
          ),
      )}
      {!!r.notes.length && <h3>Interpretation</h3>}
      {r.notes.map((n) => (
        <p key={n}>{n}</p>
      ))}
    </>
  );
}

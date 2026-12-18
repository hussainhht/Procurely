import {
  ReferenceLine,
  LineChart,
  Line,
  ResponsiveContainer,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
export default function Trend({
  points,
  unit,
}: {
  points: { name: string; value: number | null; exact: string }[];
  unit: string;
}) {
  return (
    <ResponsiveContainer width="100%" height={240}>
      <LineChart data={points} margin={{ right: 42, top: 18 }}>
        <CartesianGrid vertical={false} stroke="var(--border)" />
        <XAxis
          padding={{ left: 16, right: 16 }}
          dataKey="name"
          stroke="var(--muted)"
          fontSize={11}
          minTickGap={14}
        />
        <YAxis
          domain={[
            points.some((p) => p.value != null && p.value < 0) ? "auto" : 0,
            points.some((p) => p.value != null && p.value > 0) ? "auto" : 0,
          ]}
          stroke="var(--muted)"
          fontSize={11}
          tickFormatter={(n) =>
            (unit === "$" ? "$" : "") +
            Intl.NumberFormat("en", {
              notation: "compact",
              maximumFractionDigits: 2,
            }).format(n) +
            (unit === "%" ? "%" : "")
          }
        />
        {points.some((p) => p.value != null && p.value < 0) && (
          <ReferenceLine y={0} stroke="var(--muted)" />
        )}
        <Tooltip
          content={({ payload }) =>
            payload?.length ? (
              <div className="tip">
                {payload[0].payload.name} · {payload[0].payload.exact}
              </div>
            ) : null
          }
        />
        <Line
          dataKey="value"
          isAnimationActive={false}
          stroke="var(--chart)"
          strokeWidth={3}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}

import {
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
}: {
  points: { name: string; value: number; exact: string }[];
}) {
  return (
    <ResponsiveContainer width="100%" height={240}>
      <LineChart data={points} margin={{ right: 42, top: 18 }}>
        <CartesianGrid vertical={false} stroke="var(--border)" />
        <XAxis
          dataKey="name"
          stroke="var(--muted)"
          fontSize={11}
          minTickGap={14}
        />
        <YAxis
          domain={[
            (v: number) => Math.min(0, v),
            (v: number) => Math.max(0, v),
          ]}
          stroke="var(--muted)"
          fontSize={11}
          tickFormatter={(n) =>
            Intl.NumberFormat("en", {
              notation: "compact",
              maximumFractionDigits: 2,
            }).format(n)
          }
        />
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

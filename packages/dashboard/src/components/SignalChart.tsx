import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import type { Signal } from "../api/types";

interface Props {
  signals: Signal[];
}

export function SignalChart({ signals }: Props) {
  const countsByName: Record<string, number> = {};
  for (const s of signals) {
    countsByName[s.signal_name] = (countsByName[s.signal_name] ?? 0) + 1;
  }

  const data = Object.entries(countsByName)
    .map(([name, count]) => ({ name, count }))
    .sort((a, b) => b.count - a.count);

  if (data.length === 0) {
    return (
      <p className="text-text-muted text-sm py-8 text-center">
        No signal data to chart
      </p>
    );
  }

  return (
    <ResponsiveContainer width="100%" height={280}>
      <BarChart data={data} margin={{ top: 8, right: 16, bottom: 8, left: 0 }}>
        <XAxis
          dataKey="name"
          tick={{ fill: "#64748b", fontSize: 11, fontFamily: "JetBrains Mono" }}
          axisLine={{ stroke: "rgba(148,163,184,0.08)" }}
          tickLine={false}
        />
        <YAxis
          allowDecimals={false}
          tick={{ fill: "#64748b", fontSize: 11 }}
          axisLine={{ stroke: "rgba(148,163,184,0.08)" }}
          tickLine={false}
        />
        <Tooltip
          contentStyle={{
            backgroundColor: "#11131a",
            border: "1px solid rgba(148,163,184,0.12)",
            borderRadius: 10,
            color: "#e2e8f0",
            fontSize: 13,
            fontFamily: "Plus Jakarta Sans",
          }}
          cursor={{ fill: "rgba(6,182,212,0.06)" }}
        />
        <Bar dataKey="count" fill="#06b6d4" radius={[6, 6, 0, 0]} opacity={0.85} />
      </BarChart>
    </ResponsiveContainer>
  );
}

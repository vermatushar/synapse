import { useState, useMemo } from "react";
import { Link } from "react-router-dom";
import { useSignals } from "../api/hooks";
import type { Signal } from "../api/types";
import { SignalBadge } from "../components/SignalBadge";
import {
  AreaChart,
  Area,
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import clsx from "clsx";

/* ------------------------------------------------------------------ */
/*  Constants                                                          */
/* ------------------------------------------------------------------ */

const SIGNAL_PALETTE: Record<string, { stroke: string; fill: string }> = {
  hallucination:    { stroke: "#f43f5e", fill: "rgba(244,63,94,0.15)" },
  laziness:         { stroke: "#f59e0b", fill: "rgba(245,158,11,0.15)" },
  refusal:          { stroke: "#8b5cf6", fill: "rgba(139,92,246,0.15)" },
  task_failure:     { stroke: "#ef4444", fill: "rgba(239,68,68,0.15)" },
  user_frustration: { stroke: "#ec4899", fill: "rgba(236,72,153,0.15)" },
  user_praise:      { stroke: "#10b981", fill: "rgba(16,185,129,0.15)" },
  forgetting:       { stroke: "#6366f1", fill: "rgba(99,102,241,0.15)" },
  bad_grammar:      { stroke: "#f97316", fill: "rgba(249,115,22,0.15)" },
};

const DEFAULT_COLORS = [
  { stroke: "#06b6d4", fill: "rgba(6,182,212,0.15)" },
  { stroke: "#a78bfa", fill: "rgba(167,139,250,0.15)" },
  { stroke: "#34d399", fill: "rgba(52,211,153,0.15)" },
  { stroke: "#fb923c", fill: "rgba(251,146,60,0.15)" },
  { stroke: "#f472b6", fill: "rgba(244,114,182,0.15)" },
  { stroke: "#38bdf8", fill: "rgba(56,189,248,0.15)" },
];

function getSignalColor(name: string, idx: number) {
  const key = name.toLowerCase().replace(/[\s-]+/g, "_");
  return SIGNAL_PALETTE[key] ?? DEFAULT_COLORS[idx % DEFAULT_COLORS.length];
}

const TIME_RANGES = [
  { label: "24H", hours: 24 },
  { label: "7D", hours: 168 },
  { label: "30D", hours: 720 },
  { label: "All", hours: 0 },
] as const;

/* ------------------------------------------------------------------ */
/*  Helpers                                                            */
/* ------------------------------------------------------------------ */

interface BreakdownRow {
  signal_name: string;
  count: number;
  most_recent: string;
  avg_confidence: number | null;
  sentiment: string | null;
}

function buildBreakdown(signals: Signal[]): BreakdownRow[] {
  const map = new Map<
    string,
    { count: number; latest: string; confidenceSum: number; confidenceCount: number; sentiment: string | null }
  >();

  for (const s of signals) {
    const entry = map.get(s.signal_name) ?? {
      count: 0,
      latest: s.created_at,
      confidenceSum: 0,
      confidenceCount: 0,
      sentiment: s.sentiment,
    };
    entry.count += 1;
    if (s.created_at > entry.latest) entry.latest = s.created_at;
    if (s.confidence != null) {
      entry.confidenceSum += s.confidence;
      entry.confidenceCount += 1;
    }
    if (s.sentiment) entry.sentiment = s.sentiment;
    map.set(s.signal_name, entry);
  }

  return Array.from(map.entries())
    .map(([signal_name, v]) => ({
      signal_name,
      count: v.count,
      most_recent: v.latest,
      avg_confidence:
        v.confidenceCount > 0
          ? Math.round((v.confidenceSum / v.confidenceCount) * 100) / 100
          : null,
      sentiment: v.sentiment,
    }))
    .sort((a, b) => b.count - a.count);
}

/** Bucket signals into time slots for charts */
function bucketByTime(signals: Signal[], bucketCount: number) {
  if (signals.length === 0) return [];

  const sorted = [...signals].sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime());
  const minT = new Date(sorted[0].created_at).getTime();
  const maxT = new Date(sorted[sorted.length - 1].created_at).getTime();
  const span = Math.max(maxT - minT, 1);
  const bucketSize = span / bucketCount;

  const buckets: { time: string; timestamp: number; [key: string]: string | number }[] = [];
  for (let i = 0; i < bucketCount; i++) {
    const t = minT + bucketSize * i;
    const d = new Date(t);
    buckets.push({
      time: bucketCount <= 24
        ? d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
        : d.toLocaleDateString([], { month: "short", day: "numeric" }),
      timestamp: t,
    });
  }

  for (const s of sorted) {
    const t = new Date(s.created_at).getTime();
    const idx = Math.min(Math.floor(((t - minT) / span) * bucketCount), bucketCount - 1);
    const key = s.signal_name;
    buckets[idx][key] = ((buckets[idx][key] as number) || 0) + 1;
  }

  return buckets;
}

/** Bucket signals for a single signal type */
function bucketSingle(signals: Signal[], bucketCount: number) {
  if (signals.length === 0) return [];

  const sorted = [...signals].sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime());
  const minT = new Date(sorted[0].created_at).getTime();
  const maxT = new Date(sorted[sorted.length - 1].created_at).getTime();
  const span = Math.max(maxT - minT, 1);
  const bucketSize = span / bucketCount;

  const buckets: { time: string; count: number }[] = [];
  for (let i = 0; i < bucketCount; i++) {
    const t = minT + bucketSize * i;
    const d = new Date(t);
    buckets.push({
      time: bucketCount <= 24
        ? d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
        : d.toLocaleDateString([], { month: "short", day: "numeric" }),
      count: 0,
    });
  }

  for (const s of sorted) {
    const t = new Date(s.created_at).getTime();
    const idx = Math.min(Math.floor(((t - minT) / span) * bucketCount), bucketCount - 1);
    buckets[idx].count += 1;
  }

  return buckets;
}

/* ------------------------------------------------------------------ */
/*  Custom tooltip                                                     */
/* ------------------------------------------------------------------ */

function ChartTooltip({ active, payload, label }: { active?: boolean; payload?: Array<{ name: string; value: number; color: string }>; label?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border border-border bg-surface/95 backdrop-blur px-3 py-2 shadow-xl">
      <p className="text-[11px] text-text-muted mb-1">{label}</p>
      {payload.map((p) => (
        <div key={p.name} className="flex items-center gap-2 text-xs">
          <span className="w-2 h-2 rounded-full" style={{ backgroundColor: p.color }} />
          <span className="text-text-secondary">{p.name}</span>
          <span className="text-text-primary font-semibold tabular-nums ml-auto">{p.value}</span>
        </div>
      ))}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Main Signals View                                                  */
/* ------------------------------------------------------------------ */

export function Signals() {
  const { data, isLoading, error } = useSignals();
  const allSignals = data?.signals ?? [];
  const [timeRange, setTimeRange] = useState<number>(0); // hours, 0 = all
  const [activeTab, setActiveTab] = useState<"all" | "positive" | "negative">("all");

  // Filter by time range
  const signals = useMemo(() => {
    let filtered = allSignals;
    if (timeRange > 0) {
      const cutoff = Date.now() - timeRange * 60 * 60 * 1000;
      filtered = filtered.filter((s) => new Date(s.created_at).getTime() >= cutoff);
    }
    if (activeTab === "positive") {
      filtered = filtered.filter((s) => s.sentiment === "positive");
    } else if (activeTab === "negative") {
      filtered = filtered.filter((s) => s.sentiment === "negative");
    }
    return filtered;
  }, [allSignals, timeRange, activeTab]);

  const signalNames = useMemo(() => {
    const set = new Set<string>();
    for (const s of signals) set.add(s.signal_name);
    return Array.from(set).sort();
  }, [signals]);

  const signalsByName = useMemo(() => {
    const map: Record<string, Signal[]> = {};
    for (const s of signals) {
      (map[s.signal_name] ??= []).push(s);
    }
    return map;
  }, [signals]);

  const breakdown = useMemo(() => buildBreakdown(signals), [signals]);
  const maxCount = Math.max(...breakdown.map((b) => b.count), 1);

  const timelineBuckets = useMemo(() => {
    const count = timeRange <= 24 ? 24 : timeRange <= 168 ? 28 : 30;
    return bucketByTime(signals, count);
  }, [signals, timeRange]);

  if (isLoading) {
    return (
      <div>
        <h2 className="text-2xl font-bold tracking-tight mb-6">Signals</h2>
        <p className="text-text-muted">Loading signals...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div>
        <h2 className="text-2xl font-bold tracking-tight mb-6">Signals</h2>
        <div className="rounded-xl bg-red-500/5 border border-red-500/20 p-4 text-red-400 text-sm">Failed to load signals.</div>
      </div>
    );
  }

  return (
    <div>
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div>
          <h2 className="text-2xl font-bold tracking-tight">Signals</h2>
          <p className="text-text-muted text-sm mt-1">{signals.length} detection{signals.length !== 1 ? "s" : ""} across {signalNames.length} signal type{signalNames.length !== 1 ? "s" : ""}</p>
        </div>

        {/* Time range tabs */}
        <div className="flex items-center gap-1 rounded-lg bg-elevated p-1">
          {TIME_RANGES.map((r) => (
            <button
              key={r.label}
              onClick={() => setTimeRange(r.hours)}
              className={clsx(
                "px-3 py-1.5 rounded-md text-xs font-semibold transition-all",
                timeRange === r.hours
                  ? "bg-surface text-text-primary shadow-sm"
                  : "text-text-muted hover:text-text-secondary",
              )}
            >
              {r.label}
            </button>
          ))}
        </div>
      </div>

      {/* Sentiment tabs */}
      <div className="flex items-center gap-1 mb-6">
        {(["all", "positive", "negative"] as const).map((tab) => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={clsx(
              "px-3 py-1.5 rounded-lg text-xs font-semibold transition-all capitalize",
              activeTab === tab
                ? "bg-accent-dim text-accent ring-1 ring-inset ring-accent/20"
                : "text-text-muted hover:text-text-secondary hover:bg-hover",
            )}
          >
            {tab === "all" ? "All Signals" : tab}
          </button>
        ))}
        <span className="text-text-muted text-[11px] ml-3 tabular-nums">{signals.length} events</span>
      </div>

      {signals.length === 0 ? (
        <div className="rounded-xl border border-border bg-surface p-16 text-center">
          <svg className="mx-auto mb-3 w-10 h-10 text-text-muted opacity-30" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.5">
            <polyline points="2,12 5,12 8,4 11,20 14,8 17,12 22,12" />
          </svg>
          <p className="text-text-muted text-sm">No signals detected in this time range</p>
        </div>
      ) : (
        <>
          {/* Mini area charts grid — one per signal type */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4 mb-8">
            {signalNames.map((name, idx) => (
              <MiniSignalCard
                key={name}
                name={name}
                signals={signalsByName[name]}
                color={getSignalColor(name, idx)}
                timeRange={timeRange}
              />
            ))}
          </div>

          {/* Timeline — stacked bar chart */}
          <section className="rounded-xl border border-border bg-surface p-5 mb-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-semibold tracking-tight text-text-primary">Signal Timeline</h3>
              <span className="text-[11px] text-text-muted tabular-nums">
                {timeRange === 0 ? "All time" : `Last ${TIME_RANGES.find((r) => r.hours === timeRange)?.label}`}
              </span>
            </div>
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={timelineBuckets} margin={{ top: 4, right: 4, bottom: 0, left: -20 }}>
                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="var(--color-border)"
                  vertical={false}
                />
                <XAxis
                  dataKey="time"
                  tick={{ fill: "var(--color-text-muted)", fontSize: 10 }}
                  axisLine={false}
                  tickLine={false}
                  interval="preserveStartEnd"
                />
                <YAxis
                  allowDecimals={false}
                  tick={{ fill: "var(--color-text-muted)", fontSize: 10 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip content={<ChartTooltip />} />
                {signalNames.map((name, idx) => {
                  const c = getSignalColor(name, idx);
                  return (
                    <Bar
                      key={name}
                      dataKey={name}
                      stackId="signals"
                      fill={c.stroke}
                      opacity={0.8}
                      radius={idx === signalNames.length - 1 ? [3, 3, 0, 0] : [0, 0, 0, 0]}
                    />
                  );
                })}
              </BarChart>
            </ResponsiveContainer>
          </section>

          {/* Confidence trend — line chart */}
          <section className="rounded-xl border border-border bg-surface p-5 mb-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-semibold tracking-tight text-text-primary">Confidence Trend</h3>
              <div className="flex items-center gap-3">
                {signalNames.slice(0, 5).map((name, idx) => {
                  const c = getSignalColor(name, idx);
                  return (
                    <span key={name} className="flex items-center gap-1.5 text-[11px] text-text-muted">
                      <span className="w-2 h-2 rounded-full" style={{ backgroundColor: c.stroke }} />
                      {name}
                    </span>
                  );
                })}
              </div>
            </div>
            <ConfidenceTrendChart signals={signals} signalNames={signalNames} timeRange={timeRange} />
          </section>

          {/* Signal Breakdown Table */}
          <section className="rounded-xl border border-border bg-surface mb-6">
            <div className="px-5 py-4 border-b border-border">
              <h3 className="text-sm font-semibold tracking-tight text-text-primary">Signal Breakdown</h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead>
                  <tr className="border-b border-border">
                    <th className="px-5 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Signal</th>
                    <th className="px-5 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Sentiment</th>
                    <th className="px-5 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted w-64">Events</th>
                    <th className="px-5 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Confidence</th>
                    <th className="px-5 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Last Seen</th>
                  </tr>
                </thead>
                <tbody>
                  {breakdown.map((row, idx) => {
                    const c = getSignalColor(row.signal_name, idx);
                    const pct = (row.count / maxCount) * 100;
                    return (
                      <tr key={row.signal_name} className="border-b border-border/50 last:border-0 hover:bg-hover transition-colors">
                        <td className="px-5 py-3.5">
                          <div className="flex items-center gap-2.5">
                            <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: c.stroke }} />
                            <span className="font-mono text-xs font-medium text-text-primary">{row.signal_name}</span>
                          </div>
                        </td>
                        <td className="px-5 py-3.5">
                          {row.sentiment ? <SignalBadge sentiment={row.sentiment} /> : <span className="text-text-muted text-xs">&mdash;</span>}
                        </td>
                        <td className="px-5 py-3.5">
                          <div className="flex items-center gap-3">
                            <div className="flex-1 h-1.5 rounded-full bg-elevated overflow-hidden">
                              <div
                                className="h-full rounded-full transition-all duration-500"
                                style={{ width: `${pct}%`, backgroundColor: c.stroke, opacity: 0.7 }}
                              />
                            </div>
                            <span className="text-text-primary tabular-nums text-xs font-semibold w-8 text-right">{row.count}</span>
                          </div>
                        </td>
                        <td className="px-5 py-3.5">
                          {row.avg_confidence != null ? (
                            <span className="text-text-secondary tabular-nums font-mono text-xs">{Math.round(row.avg_confidence * 100)}%</span>
                          ) : (
                            <span className="text-text-muted text-xs">&mdash;</span>
                          )}
                        </td>
                        <td className="px-5 py-3.5 text-text-muted text-xs whitespace-nowrap">
                          {new Date(row.most_recent).toLocaleString()}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>

          {/* Recent Detections */}
          <section className="rounded-xl border border-border bg-surface">
            <div className="px-5 py-4 border-b border-border flex items-center justify-between">
              <h3 className="text-sm font-semibold tracking-tight text-text-primary">Recent Detections</h3>
              <span className="text-[11px] text-text-muted">Last {Math.min(signals.length, 30)} of {signals.length}</span>
            </div>
            <SignalList signals={signals.slice(0, 30)} />
          </section>
        </>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Mini Signal Card with Area Chart                                   */
/* ------------------------------------------------------------------ */

function MiniSignalCard({
  name,
  signals,
  color,
  timeRange,
}: {
  name: string;
  signals: Signal[];
  color: { stroke: string; fill: string };
  timeRange: number;
}) {
  const buckets = useMemo(() => {
    const count = timeRange <= 24 ? 12 : timeRange <= 168 ? 14 : 20;
    return bucketSingle(signals, count);
  }, [signals, timeRange]);

  const total = signals.length;
  const maxVal = Math.max(...buckets.map((b) => b.count), 1);

  return (
    <div className="rounded-xl border border-border bg-surface p-4 group hover:border-border-hover transition-colors">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2 min-w-0">
          <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: color.stroke }} />
          <span className="text-xs font-semibold text-text-primary truncate">{name}</span>
        </div>
        <span className="text-lg font-bold text-text-primary tabular-nums">{total}</span>
      </div>

      <div className="h-16">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={buckets} margin={{ top: 2, right: 0, bottom: 0, left: 0 }}>
            <defs>
              <linearGradient id={`grad-${name}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={color.stroke} stopOpacity={0.3} />
                <stop offset="100%" stopColor={color.stroke} stopOpacity={0} />
              </linearGradient>
            </defs>
            <Area
              type="monotone"
              dataKey="count"
              stroke={color.stroke}
              strokeWidth={1.5}
              fill={`url(#grad-${name})`}
              dot={false}
              animationDuration={800}
            />
            <YAxis domain={[0, maxVal]} hide />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      <div className="flex items-center justify-between mt-2 text-[11px] text-text-muted">
        <span>{buckets[0]?.time}</span>
        <span>Today</span>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Confidence Trend Line Chart                                        */
/* ------------------------------------------------------------------ */

function ConfidenceTrendChart({
  signals,
  signalNames,
  timeRange,
}: {
  signals: Signal[];
  signalNames: string[];
  timeRange: number;
}) {
  const data = useMemo(() => {
    const withConf = signals.filter((s) => s.confidence != null);
    if (withConf.length === 0) return [];

    const sorted = [...withConf].sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime());
    const bucketCount = timeRange <= 24 ? 12 : timeRange <= 168 ? 14 : 20;
    const minT = new Date(sorted[0].created_at).getTime();
    const maxT = new Date(sorted[sorted.length - 1].created_at).getTime();
    const span = Math.max(maxT - minT, 1);

    const buckets: Array<{ time: string; [key: string]: string | number | null }> = [];
    for (let i = 0; i < bucketCount; i++) {
      const t = minT + (span / bucketCount) * i;
      const d = new Date(t);
      buckets.push({
        time: bucketCount <= 24
          ? d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
          : d.toLocaleDateString([], { month: "short", day: "numeric" }),
      });
    }

    const accum: Record<string, { sum: number; count: number }[]> = {};
    for (const name of signalNames) {
      accum[name] = Array.from({ length: bucketCount }, () => ({ sum: 0, count: 0 }));
    }

    for (const s of sorted) {
      const t = new Date(s.created_at).getTime();
      const idx = Math.min(Math.floor(((t - minT) / span) * bucketCount), bucketCount - 1);
      const a = accum[s.signal_name]?.[idx];
      if (a && s.confidence != null) {
        a.sum += s.confidence;
        a.count += 1;
      }
    }

    for (let i = 0; i < bucketCount; i++) {
      for (const name of signalNames) {
        const a = accum[name][i];
        buckets[i][name] = a.count > 0 ? Math.round((a.sum / a.count) * 100) : null;
      }
    }

    return buckets;
  }, [signals, signalNames, timeRange]);

  if (data.length === 0) {
    return <p className="text-text-muted text-sm py-8 text-center">No confidence data available</p>;
  }

  return (
    <ResponsiveContainer width="100%" height={200}>
      <LineChart data={data} margin={{ top: 4, right: 4, bottom: 0, left: -20 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border)" vertical={false} />
        <XAxis
          dataKey="time"
          tick={{ fill: "var(--color-text-muted)", fontSize: 10 }}
          axisLine={false}
          tickLine={false}
          interval="preserveStartEnd"
        />
        <YAxis
          domain={[0, 100]}
          tick={{ fill: "var(--color-text-muted)", fontSize: 10 }}
          axisLine={false}
          tickLine={false}
          tickFormatter={(v) => `${v}%`}
        />
        <Tooltip content={<ChartTooltip />} />
        {signalNames.slice(0, 5).map((name, idx) => {
          const c = getSignalColor(name, idx);
          return (
            <Line
              key={name}
              type="monotone"
              dataKey={name}
              stroke={c.stroke}
              strokeWidth={2}
              dot={false}
              connectNulls
              animationDuration={800}
            />
          );
        })}
      </LineChart>
    </ResponsiveContainer>
  );
}

/* ------------------------------------------------------------------ */
/*  Signal List (expandable rows)                                      */
/* ------------------------------------------------------------------ */

function SignalList({ signals }: { signals: Signal[] }) {
  const [expandedId, setExpandedId] = useState<string | null>(null);

  return (
    <ul className="divide-y divide-border/50">
      {signals.map((s) => {
        const isExpanded = expandedId === s.id;
        return (
          <li key={s.id}>
            <button
              type="button"
              onClick={() => setExpandedId(isExpanded ? null : s.id)}
              className="w-full text-left px-5 py-3.5 hover:bg-hover transition-colors cursor-pointer"
            >
              <div className="flex items-center gap-3 text-sm">
                <SignalBadge sentiment={s.sentiment} />
                <span className="font-mono text-xs font-medium text-text-primary">{s.signal_name}</span>
                {s.confidence != null && (
                  <span className="text-text-muted text-xs font-mono tabular-nums">{Math.round(s.confidence * 100)}%</span>
                )}
                <span className="text-text-muted text-xs ml-auto whitespace-nowrap">{new Date(s.created_at).toLocaleString()}</span>
                <svg className={clsx("w-3.5 h-3.5 text-text-muted transition-transform", isExpanded && "rotate-180")} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2"><path d="M19 9l-7 7-7-7" /></svg>
              </div>
              {!isExpanded && s.explanation && (
                <p className="text-text-muted text-xs mt-1.5 truncate pl-[calc(0.75rem+40px)]">{s.explanation}</p>
              )}
            </button>

            {isExpanded && (
              <div className="px-5 pb-4 border-t border-border/50">
                {s.explanation && (
                  <div className="mt-3">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-text-muted mb-1.5">Explanation</p>
                    <p className="text-sm text-text-primary whitespace-pre-wrap leading-relaxed">{s.explanation}</p>
                  </div>
                )}
                <div className="mt-3 flex flex-wrap gap-4 text-xs text-text-muted">
                  <span>Source: <code className="text-text-secondary font-mono">{s.source}</code></span>
                  <span>Run: <code className="text-text-secondary font-mono">{s.agent_run_id}</code></span>
                </div>
                <div className="mt-3">
                  <Link to={`/runs/${s.agent_run_id}`} className="text-sm text-accent hover:text-cyan-300 transition-colors">
                    View Run Details &rarr;
                  </Link>
                </div>
              </div>
            )}
          </li>
        );
      })}
    </ul>
  );
}

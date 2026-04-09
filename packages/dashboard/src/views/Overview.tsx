import { useRuns, useSignals, useAlerts, useJobs } from "../api/hooks";
import { StatusBadge } from "../components/StatusBadge";

export function Overview() {
  const { data: runsData } = useRuns();
  const { data: signalsData } = useSignals();
  const { data: alertsData } = useAlerts();
  const { data: jobsData } = useJobs();

  const runs = runsData?.runs ?? [];
  const signals = signalsData?.signals ?? [];
  const alerts = alertsData?.rules ?? [];
  const jobs = jobsData?.jobs ?? [];

  const successCount = runs.filter((r) => r.status === "success").length;
  const errorCount = runs.filter((r) => r.status === "error").length;
  const totalRuns = runs.length;
  const activeAlerts = alerts.filter((a) => a.enabled).length;
  const deadJobs = jobs.filter((j) => j.status === "dead").length;

  return (
    <div>
      <h2 className="text-2xl font-bold tracking-tight mb-8">Overview</h2>

      {/* Stat cards */}
      <div className="grid grid-cols-4 gap-4 mb-10">
        <StatCard
          label="Total Runs"
          value={totalRuns}
          detail={`${successCount} success / ${errorCount} error`}
          accent="cyan"
        />
        <StatCard
          label="Signals Detected"
          value={signals.length}
          detail="Across all runs"
          accent="violet"
        />
        <StatCard
          label="Active Alerts"
          value={activeAlerts}
          detail={`${alerts.length} total rules`}
          accent="amber"
        />
        <StatCard
          label="Dead Jobs"
          value={deadJobs}
          detail={`${jobs.length} total jobs`}
          accent={deadJobs > 0 ? "red" : "emerald"}
        />
      </div>

      {/* Recent sections */}
      <div className="grid grid-cols-2 gap-6">
        <Section title="Recent Signals">
          {signals.length === 0 ? (
            <EmptyState text="No signals detected yet" />
          ) : (
            <ul className="space-y-2">
              {signals.slice(0, 10).map((s) => (
                <li key={s.id} className="flex items-center gap-2.5 text-sm py-1">
                  <StatusBadge status={s.sentiment === "POSITIVE" ? "success" : "error"} />
                  <span className="font-mono text-xs text-text-primary">{s.signal_name}</span>
                  <span className="text-text-muted text-xs truncate flex-1">{s.explanation}</span>
                </li>
              ))}
            </ul>
          )}
        </Section>

        <Section title="Recent Runs">
          {runs.length === 0 ? (
            <EmptyState text="No runs yet" />
          ) : (
            <ul className="space-y-2">
              {runs.slice(0, 10).map((r) => (
                <li key={r.id} className="flex items-center gap-2.5 text-sm py-1">
                  <StatusBadge status={r.status} />
                  <span className="font-mono text-xs text-text-primary">{r.agent_name}</span>
                  <span className="text-text-muted text-xs">{r.model}</span>
                </li>
              ))}
            </ul>
          )}
        </Section>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Stat Card                                                          */
/* ------------------------------------------------------------------ */

const ACCENT_MAP: Record<string, { ring: string; text: string; glow: string }> = {
  cyan:    { ring: "ring-cyan-500/20",    text: "text-cyan-400",    glow: "from-cyan-500/5" },
  violet:  { ring: "ring-violet-500/20",  text: "text-violet-400",  glow: "from-violet-500/5" },
  amber:   { ring: "ring-amber-500/20",   text: "text-amber-400",   glow: "from-amber-500/5" },
  emerald: { ring: "ring-emerald-500/20", text: "text-emerald-400", glow: "from-emerald-500/5" },
  red:     { ring: "ring-red-500/20",     text: "text-red-400",     glow: "from-red-500/5" },
};

function StatCard({
  label,
  value,
  detail,
  accent = "cyan",
}: {
  label: string;
  value: number;
  detail: string;
  accent?: string;
}) {
  const a = ACCENT_MAP[accent] ?? ACCENT_MAP.cyan;
  return (
    <div className={`relative overflow-hidden rounded-xl border border-border bg-surface p-5 ring-1 ring-inset ${a.ring}`}>
      <div className={`absolute inset-0 bg-gradient-to-br ${a.glow} to-transparent pointer-events-none`} />
      <p className="text-[11px] font-semibold uppercase tracking-wider text-text-muted mb-2 relative">{label}</p>
      <p className={`text-3xl font-bold tabular-nums tracking-tight relative ${a.text}`}>
        {value.toLocaleString()}
      </p>
      <p className="text-xs text-text-muted mt-1.5 relative">{detail}</p>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Section                                                            */
/* ------------------------------------------------------------------ */

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="rounded-xl border border-border bg-surface p-5">
      <h3 className="text-sm font-semibold tracking-tight text-text-primary mb-4">{title}</h3>
      {children}
    </section>
  );
}

function EmptyState({ text }: { text: string }) {
  return <p className="text-text-muted text-sm py-4 text-center">{text}</p>;
}

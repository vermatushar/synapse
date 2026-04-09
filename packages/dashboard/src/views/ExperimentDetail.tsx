import { useParams, Link } from "react-router-dom";
import { useExperiments, useExperimentReport } from "../api/hooks";
import { StatusBadge } from "../components/StatusBadge";
import { format } from "date-fns";

export function ExperimentDetail() {
  const { experimentId } = useParams<{ experimentId: string }>();
  const { data: expData, isLoading: expLoading, error: expError } = useExperiments();
  const { data: report, isLoading: reportLoading } = useExperimentReport(experimentId ?? "");

  const experiment = expData?.experiments?.find((e) => e.id === experimentId);

  if (expLoading) {
    return <div className="flex items-center justify-center h-64"><span className="text-text-muted">Loading experiment...</span></div>;
  }

  if (expError) {
    return <div className="rounded-xl bg-red-500/5 border border-red-500/20 p-4 text-red-400 text-sm">Failed to load experiment: {(expError as Error).message}</div>;
  }

  if (!experiment) {
    return <div className="text-text-muted text-center py-16">Experiment not found.</div>;
  }

  return (
    <div className="space-y-8">
      {/* Back link */}
      <div className="flex items-center gap-2 text-sm">
        <Link to="/experiments" className="text-text-muted hover:text-text-primary transition-colors">Experiments</Link>
        <svg className="w-3.5 h-3.5 text-text-muted" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2"><path d="M9 5l7 7-7 7" /></svg>
        <span className="text-text-secondary">{experiment.name}</span>
      </div>

      {/* Header */}
      <div className="flex items-center gap-4">
        <h2 className="text-2xl font-bold tracking-tight">{experiment.name}</h2>
        <StatusBadge status={experiment.status} />
      </div>

      {/* Metadata cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <MetaCard label="Created" value={format(new Date(experiment.created_at), "MMM d, yyyy HH:mm")} />
        <MetaCard label="Variants" value={String(experiment.variants.length)} />
        <MetaCard label="Allocation" value={Object.entries(experiment.allocation).map(([name, pct]) => `${name}: ${pct}%`).join(" / ")} />
      </div>

      {/* Variants table */}
      <section>
        <h3 className="text-sm font-semibold tracking-tight text-text-primary mb-4">Variants</h3>
        <div className="overflow-x-auto rounded-xl border border-border bg-surface">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border text-left">
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Name</th>
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Traffic</th>
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Metadata</th>
              </tr>
            </thead>
            <tbody>
              {experiment.variants.map((variant) => (
                <tr key={variant.name} className="border-b border-border/50">
                  <td className="px-4 py-3 font-medium text-text-primary">{variant.name}</td>
                  <td className="px-4 py-3 text-text-secondary tabular-nums font-mono text-xs">
                    {experiment.allocation[variant.name] != null ? `${experiment.allocation[variant.name]}%` : "N/A"}
                  </td>
                  <td className="px-4 py-3 text-text-muted">
                    {Object.keys(variant.metadata).length > 0 ? (
                      <code className="text-xs bg-elevated rounded-md px-2 py-1 font-mono">{JSON.stringify(variant.metadata)}</code>
                    ) : (
                      <span className="text-text-muted italic text-xs">none</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Report */}
      <section>
        <h3 className="text-sm font-semibold tracking-tight text-text-primary mb-4">Report</h3>
        {reportLoading ? (
          <div className="text-text-muted py-4">Loading report...</div>
        ) : report && Object.keys(report.variant_stats).length > 0 ? (
          <div className="space-y-4">
            <div className="overflow-x-auto rounded-xl border border-border bg-surface">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-left">
                    <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Variant</th>
                    {allStatKeys(report.variant_stats).map((key) => (
                      <th key={key} className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">{key}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(report.variant_stats).map(([variant, stats]) => (
                    <tr key={variant} className="border-b border-border/50">
                      <td className="px-4 py-3 font-medium text-text-primary">{variant}</td>
                      {allStatKeys(report.variant_stats).map((key) => (
                        <td key={key} className="px-4 py-3 text-text-secondary tabular-nums font-mono text-xs">{formatStatValue(stats[key])}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {report.summary && (
              <div className="rounded-xl border border-border bg-surface p-5">
                <h4 className="text-[11px] font-semibold uppercase tracking-wider text-text-muted mb-2">Summary</h4>
                <p className="text-text-primary text-sm whitespace-pre-wrap leading-relaxed">{report.summary}</p>
              </div>
            )}
          </div>
        ) : (
          <div className="rounded-xl border border-border bg-surface p-8 text-center text-text-muted text-sm">
            No report data available yet.
          </div>
        )}
      </section>
    </div>
  );
}

function allStatKeys(variantStats: Record<string, Record<string, unknown>>): string[] {
  const keys = new Set<string>();
  for (const stats of Object.values(variantStats)) {
    for (const key of Object.keys(stats)) keys.add(key);
  }
  return [...keys];
}

function formatStatValue(value: unknown): string {
  if (value == null) return "-";
  if (typeof value === "number") return Number.isInteger(value) ? String(value) : value.toFixed(4);
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function MetaCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-border bg-surface p-4">
      <p className="text-[11px] font-semibold uppercase tracking-wider text-text-muted mb-1">{label}</p>
      <p className="text-sm font-medium text-text-primary">{value}</p>
    </div>
  );
}

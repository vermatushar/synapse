import { useNavigate } from "react-router-dom";
import { useExperiments } from "../api/hooks";
import { StatusBadge } from "../components/StatusBadge";
import { format } from "date-fns";

export function Experiments() {
  const { data, isLoading, error } = useExperiments();
  const navigate = useNavigate();

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <span className="text-text-muted">Loading experiments...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl bg-red-500/5 border border-red-500/20 p-4 text-red-400 text-sm">
        Failed to load experiments: {(error as Error).message}
      </div>
    );
  }

  const experiments = data?.experiments ?? [];

  return (
    <div>
      <h2 className="text-2xl font-bold tracking-tight mb-8">Experiments</h2>

      {experiments.length === 0 ? (
        <div className="text-text-muted text-center py-16 text-sm">No experiments found.</div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-border bg-surface">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border text-left">
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Name</th>
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Status</th>
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Variants</th>
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Allocation</th>
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Created</th>
              </tr>
            </thead>
            <tbody>
              {experiments.map((exp) => (
                <tr
                  key={exp.id}
                  onClick={() => navigate(`/experiments/${exp.id}`)}
                  className="border-b border-border/50 hover:bg-hover cursor-pointer transition-colors"
                >
                  <td className="px-4 py-3 font-medium text-text-primary">{exp.name}</td>
                  <td className="px-4 py-3"><StatusBadge status={exp.status} /></td>
                  <td className="px-4 py-3 text-text-secondary tabular-nums">{exp.variants.length}</td>
                  <td className="px-4 py-3 text-text-secondary text-xs font-mono">
                    {Object.entries(exp.allocation).map(([name, pct]) => `${name}: ${pct}%`).join(", ")}
                  </td>
                  <td className="px-4 py-3 text-text-muted text-xs">{format(new Date(exp.created_at), "MMM d, yyyy HH:mm")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

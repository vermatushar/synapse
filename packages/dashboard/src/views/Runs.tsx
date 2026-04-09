import { useState, useMemo } from "react";
import { useNavigate } from "react-router-dom";
import { useRuns } from "../api/hooks";
import type { Run } from "../api/types";
import type { Column } from "../components/DataTable";
import { DataTable } from "../components/DataTable";
import type { Filter } from "../components/FilterBar";
import { FilterBar } from "../components/FilterBar";
import { StatusBadge } from "../components/StatusBadge";
import { format } from "date-fns";

const STATUS_OPTIONS = [
  { label: "Running", value: "running" },
  { label: "Success", value: "success" },
  { label: "Error", value: "error" },
  { label: "Pending", value: "pending" },
  { label: "Cancelled", value: "cancelled" },
];

const filters: Filter[] = [
  { key: "status", label: "Status", type: "select", options: STATUS_OPTIONS },
  { key: "agent_name", label: "Agent", type: "text" },
];

function formatCost(cost: number | null): string {
  if (cost == null) return "\u2014";
  return cost < 0.01 ? `$${cost.toFixed(4)}` : `$${cost.toFixed(2)}`;
}

const columns: Column<Run>[] = [
  {
    key: "status",
    header: "Status",
    render: (run) => <StatusBadge status={run.status} />,
    className: "w-28",
  },
  {
    key: "agent_name",
    header: "Agent",
    render: (run) => <span className="font-medium text-text-primary">{run.agent_name}</span>,
  },
  {
    key: "model",
    header: "Model",
    render: (run) => <span className="font-mono text-xs text-text-secondary">{run.model ?? "N/A"}</span>,
  },
  {
    key: "tokens",
    header: "Tokens",
    render: (run) => (
      <span className="font-mono text-xs text-text-secondary tabular-nums">
        {(run.total_input_tokens ?? 0).toLocaleString()} / {(run.total_output_tokens ?? 0).toLocaleString()}
      </span>
    ),
  },
  {
    key: "cost",
    header: "Cost",
    render: (run) => <span className="font-mono text-xs text-text-secondary tabular-nums">{formatCost(run.total_cost_usd)}</span>,
  },
  {
    key: "created_at",
    header: "Created",
    render: (run) => (
      <span className="text-text-muted text-xs">{format(new Date(run.created_at), "MMM d, HH:mm:ss")}</span>
    ),
  },
];

export function Runs() {
  const navigate = useNavigate();
  const [filterValues, setFilterValues] = useState<Record<string, string>>({});

  const queryParams = useMemo(() => {
    const params: Record<string, string> = {};
    if (filterValues.status) params.status = filterValues.status;
    if (filterValues.agent_name) params.agent_name = filterValues.agent_name;
    return params;
  }, [filterValues]);

  const { data, isLoading, error } = useRuns(queryParams);

  return (
    <div>
      <h2 className="text-2xl font-bold tracking-tight mb-6">Runs</h2>

      <FilterBar
        filters={filters}
        values={filterValues}
        onChange={(key, value) => setFilterValues((prev) => ({ ...prev, [key]: value }))}
      />

      {isLoading && (
        <div className="flex items-center justify-center py-16 text-text-muted">Loading runs...</div>
      )}

      {error && (
        <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-4 text-red-400 text-sm">
          Failed to load runs: {error.message}
        </div>
      )}

      {data && (
        <>
          <p className="text-[11px] font-semibold uppercase tracking-wider text-text-muted mb-3">
            {data.total} run{data.total !== 1 ? "s" : ""}
          </p>
          <DataTable
            columns={columns}
            data={data.runs}
            onRowClick={(run) => navigate(`/runs/${run.id}`)}
            emptyMessage="No runs found"
          />
        </>
      )}
    </div>
  );
}

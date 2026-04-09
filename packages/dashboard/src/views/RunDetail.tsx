import { useState } from "react";
import { useParams, Link } from "react-router-dom";
import { useRun, useRunTraces, useRunToolCalls, useRunSignals } from "../api/hooks";
import { StatusBadge } from "../components/StatusBadge";
import { JsonViewer } from "../components/JsonViewer";
import { format } from "date-fns";
import clsx from "clsx";

function SentimentBadge({ sentiment }: { sentiment: string | null }) {
  if (!sentiment) return <span className="text-text-muted text-xs">N/A</span>;
  const colors: Record<string, string> = {
    positive: "bg-emerald-500/10 text-emerald-400 ring-emerald-500/20",
    negative: "bg-red-500/10 text-red-400 ring-red-500/20",
    neutral: "bg-slate-500/10 text-slate-400 ring-slate-500/20",
    mixed: "bg-amber-500/10 text-amber-400 ring-amber-500/20",
  };
  return (
    <span className={clsx("inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium ring-1 ring-inset", colors[sentiment] ?? colors.neutral)}>
      {sentiment}
    </span>
  );
}

function ConfidenceBar({ confidence }: { confidence: number | null }) {
  if (confidence === null) return <span className="text-text-muted text-xs">N/A</span>;
  const pct = Math.round(confidence * 100);
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-16 rounded-full bg-elevated overflow-hidden">
        <div className="h-full rounded-full bg-accent transition-all" style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs text-text-secondary tabular-nums font-mono">{pct}%</span>
    </div>
  );
}

const ROLE_STYLES: Record<string, string> = {
  user: "border-l-cyan-500/60 bg-cyan-500/[0.03]",
  assistant: "border-l-emerald-500/60 bg-emerald-500/[0.03]",
  tool: "border-l-slate-500/40 bg-slate-500/[0.03]",
  system: "border-l-violet-500/60 bg-violet-500/[0.03]",
};

function ToolCallCard({ toolCall }: { toolCall: { id: string; tool_name: string; target: string; params: Record<string, unknown>; result: Record<string, unknown>; success: boolean; duration_ms: number; error_message: string | null } }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="rounded-xl border border-border overflow-hidden bg-surface">
      <button
        type="button"
        onClick={() => setExpanded(!expanded)}
        className="flex w-full items-center justify-between px-4 py-3 text-left hover:bg-hover transition-colors"
      >
        <div className="flex items-center gap-3">
          <span className={clsx("h-2 w-2 rounded-full", toolCall.success ? "bg-emerald-400" : "bg-red-400")} />
          <span className="font-medium text-sm text-text-primary">{toolCall.tool_name}</span>
          <span className="text-xs text-text-muted">{toolCall.target}</span>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-xs text-text-muted tabular-nums font-mono">{toolCall.duration_ms}ms</span>
          <svg className={clsx("w-3.5 h-3.5 text-text-muted transition-transform", expanded && "rotate-180")} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2"><path d="M19 9l-7 7-7-7" /></svg>
        </div>
      </button>
      {expanded && (
        <div className="border-t border-border px-4 py-4 space-y-3">
          {toolCall.error_message && (
            <div className="rounded-lg border border-red-500/20 bg-red-500/5 p-3 text-sm text-red-400">
              {toolCall.error_message}
            </div>
          )}
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-text-muted mb-2">Parameters</p>
            <JsonViewer data={toolCall.params} collapsed={1} />
          </div>
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-text-muted mb-2">Result</p>
            <JsonViewer data={toolCall.result} collapsed={1} />
          </div>
        </div>
      )}
    </div>
  );
}

export function RunDetail() {
  const { runId } = useParams<{ runId: string }>();
  const { data: run, isLoading, error } = useRun(runId ?? "");
  const { data: tracesData } = useRunTraces(runId ?? "");
  const { data: toolCallsData } = useRunToolCalls(runId ?? "");
  const { data: signalsData } = useRunSignals(runId ?? "");

  if (isLoading) {
    return <div className="flex items-center justify-center py-16 text-text-muted">Loading run...</div>;
  }

  if (error || !run) {
    return (
      <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-4 text-red-400 text-sm">
        {error ? `Failed to load run: ${error.message}` : "Run not found"}
      </div>
    );
  }

  const traces = tracesData?.traces ?? [];
  const toolCalls = toolCallsData?.tool_calls ?? [];
  const signals = signalsData?.signals ?? [];

  return (
    <div className="space-y-8">
      {/* Breadcrumb */}
      <div className="flex items-center gap-2 text-sm">
        <Link to="/runs" className="text-text-muted hover:text-text-primary transition-colors">Runs</Link>
        <svg className="w-3.5 h-3.5 text-text-muted" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2"><path d="M9 5l7 7-7 7" /></svg>
        <span className="text-text-secondary font-mono text-xs">{runId?.slice(0, 12)}...</span>
      </div>

      {/* Run Metadata */}
      <section className="rounded-xl border border-border bg-surface p-6 space-y-5">
        <div className="flex items-center gap-4 flex-wrap">
          <StatusBadge status={run.status} />
          <span className="font-semibold text-lg text-text-primary tracking-tight">{run.agent_name}</span>
          {run.model && <span className="font-mono text-xs text-text-muted px-2 py-0.5 bg-elevated rounded-md">{run.model}</span>}
        </div>

        <div className="grid grid-cols-2 gap-5 sm:grid-cols-4">
          <MetaItem label="Input Tokens" value={(run.total_input_tokens ?? 0).toLocaleString()} />
          <MetaItem label="Output Tokens" value={(run.total_output_tokens ?? 0).toLocaleString()} />
          <MetaItem label="Cost" value={run.total_cost_usd == null ? "\u2014" : run.total_cost_usd < 0.01 ? `$${run.total_cost_usd.toFixed(4)}` : `$${run.total_cost_usd.toFixed(2)}`} />
          <MetaItem label="Iterations" value={String(run.iteration_count)} />
        </div>

        <div className="grid grid-cols-2 gap-5 sm:grid-cols-4">
          <MetaItem label="Created" value={format(new Date(run.created_at), "MMM d, yyyy HH:mm:ss")} />
          <MetaItem label="Updated" value={format(new Date(run.updated_at), "MMM d, yyyy HH:mm:ss")} />
          {run.parent_run_id && (
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-text-muted mb-1">Parent Run</p>
              <Link to={`/runs/${run.parent_run_id}`} className="text-sm text-accent hover:underline font-mono text-xs">
                {run.parent_run_id.slice(0, 12)}...
              </Link>
            </div>
          )}
          {run.error && (
            <div className="col-span-2 sm:col-span-4">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-text-muted mb-1">Error</p>
              <p className="text-red-400 text-sm">{run.error}</p>
            </div>
          )}
        </div>
      </section>

      {/* Conversation Traces */}
      <section>
        <SectionTitle>Conversation Traces</SectionTitle>
        {traces.length === 0 ? (
          <p className="text-text-muted text-sm">No traces recorded</p>
        ) : (
          <div className="space-y-2">
            {traces
              .sort((a, b) => a.order_index - b.order_index)
              .map((trace) => (
                <div
                  key={trace.id}
                  className={clsx("rounded-xl border-l-[3px] p-4", ROLE_STYLES[trace.role] ?? ROLE_STYLES.tool)}
                >
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-text-muted mb-1.5">{trace.role}</p>
                  <p className="text-sm text-text-primary whitespace-pre-wrap leading-relaxed">{trace.content}</p>
                </div>
              ))}
          </div>
        )}
      </section>

      {/* Tool Calls */}
      <section>
        <SectionTitle>Tool Calls ({toolCalls.length})</SectionTitle>
        {toolCalls.length === 0 ? (
          <p className="text-text-muted text-sm">No tool calls recorded</p>
        ) : (
          <div className="space-y-2">
            {toolCalls.map((tc) => (
              <ToolCallCard key={tc.id} toolCall={tc} />
            ))}
          </div>
        )}
      </section>

      {/* Signals */}
      <section>
        <SectionTitle>Signals ({signals.length})</SectionTitle>
        {signals.length === 0 ? (
          <p className="text-text-muted text-sm">No signals recorded</p>
        ) : (
          <div className="rounded-xl border border-border bg-surface overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border">
                  <th className="px-4 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-text-muted">Signal</th>
                  <th className="px-4 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-text-muted">Sentiment</th>
                  <th className="px-4 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-text-muted">Confidence</th>
                  <th className="px-4 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-text-muted">Source</th>
                  <th className="px-4 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-text-muted">Explanation</th>
                </tr>
              </thead>
              <tbody>
                {signals.map((sig) => (
                  <tr key={sig.id} className="border-b border-border/50">
                    <td className="px-4 py-3 font-mono text-xs text-text-primary">{sig.signal_name}</td>
                    <td className="px-4 py-3"><SentimentBadge sentiment={sig.sentiment} /></td>
                    <td className="px-4 py-3"><ConfidenceBar confidence={sig.confidence} /></td>
                    <td className="px-4 py-3 text-text-muted text-xs">{sig.source}</td>
                    <td className="px-4 py-3 text-text-secondary text-xs max-w-xs truncate">{sig.explanation ?? "N/A"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

function MetaItem({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-[11px] font-semibold uppercase tracking-wider text-text-muted mb-1">{label}</p>
      <p className="text-sm text-text-primary tabular-nums font-mono">{value}</p>
    </div>
  );
}

function SectionTitle({ children }: { children: React.ReactNode }) {
  return <h3 className="text-sm font-semibold tracking-tight text-text-primary mb-4">{children}</h3>;
}

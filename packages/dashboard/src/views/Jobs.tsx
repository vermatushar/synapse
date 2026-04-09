import { useState, useMemo } from "react";
import { useJobs, useReplayJob } from "../api/hooks";
import { StatusBadge } from "../components/StatusBadge";
import type { Job } from "../api/types";

const STATUS_BAR_COLORS: Record<string, string> = {
  pending: "bg-amber-500",
  running: "bg-cyan-500",
  completed: "bg-emerald-500",
  dead: "bg-red-500",
};

function QueueHealthBar({ queue, jobs }: { queue: string; jobs: Job[] }) {
  const counts: Record<string, number> = {};
  for (const j of jobs) {
    counts[j.status] = (counts[j.status] ?? 0) + 1;
  }
  const total = jobs.length;
  const statuses = ["pending", "running", "completed", "dead"];

  return (
    <div className="rounded-xl border border-border bg-surface p-4">
      <div className="flex items-center justify-between mb-3">
        <h4 className="text-xs font-semibold font-mono text-text-primary">{queue}</h4>
        <span className="text-[11px] text-text-muted tabular-nums">{total} jobs</span>
      </div>
      <div className="flex h-2 rounded-full overflow-hidden gap-px bg-elevated">
        {statuses.map((s) =>
          counts[s] ? (
            <div
              key={s}
              className={`${STATUS_BAR_COLORS[s] ?? "bg-slate-600"} transition-all`}
              style={{ width: `${(counts[s] / total) * 100}%` }}
              title={`${s}: ${counts[s]}`}
            />
          ) : null,
        )}
      </div>
      <div className="flex gap-3 mt-2.5">
        {statuses.map((s) =>
          counts[s] ? (
            <span key={s} className="text-[11px] text-text-muted flex items-center gap-1.5">
              <span className={`inline-block w-1.5 h-1.5 rounded-full ${STATUS_BAR_COLORS[s]}`} />
              {s} {counts[s]}
            </span>
          ) : null,
        )}
      </div>
    </div>
  );
}

export function Jobs() {
  const [queueFilter, setQueueFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const params = useMemo(() => {
    const p: Record<string, string> = {};
    if (queueFilter) p.queue = queueFilter;
    if (statusFilter) p.status = statusFilter;
    return p;
  }, [queueFilter, statusFilter]);

  const { data, isLoading } = useJobs(params);
  const { data: allData } = useJobs();
  const replayJob = useReplayJob();

  const jobs = data?.jobs ?? [];
  const allJobs = allData?.jobs ?? [];

  const queues = useMemo(() => {
    const set = new Set<string>();
    for (const j of allJobs) set.add(j.queue);
    return Array.from(set).sort();
  }, [allJobs]);

  const jobsByQueue = useMemo(() => {
    const map: Record<string, Job[]> = {};
    for (const j of allJobs) {
      (map[j.queue] ??= []).push(j);
    }
    return map;
  }, [allJobs]);

  const statuses = ["pending", "running", "completed", "dead"];

  return (
    <div>
      <h2 className="text-2xl font-bold tracking-tight mb-8">Jobs</h2>

      {/* Queue health summary */}
      {queues.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 mb-8">
          {queues.map((q) => (
            <QueueHealthBar key={q} queue={q} jobs={jobsByQueue[q]} />
          ))}
        </div>
      )}

      {/* Filters */}
      <div className="flex gap-3 mb-5">
        <select
          value={queueFilter}
          onChange={(e) => setQueueFilter(e.target.value)}
          className="rounded-lg border border-border bg-surface px-3 py-1.5 text-sm text-text-primary outline-none transition-colors focus:border-accent-muted"
        >
          <option value="">All queues</option>
          {queues.map((q) => (
            <option key={q} value={q}>{q}</option>
          ))}
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-border bg-surface px-3 py-1.5 text-sm text-text-primary outline-none transition-colors focus:border-accent-muted"
        >
          <option value="">All statuses</option>
          {statuses.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
      </div>

      {/* Job list table */}
      {isLoading ? (
        <p className="text-text-muted text-sm">Loading jobs...</p>
      ) : jobs.length === 0 ? (
        <div className="rounded-xl border border-border bg-surface p-12 text-center">
          <p className="text-text-muted text-sm">No jobs found</p>
        </div>
      ) : (
        <div className="rounded-xl border border-border bg-surface overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead>
              <tr className="border-b border-border">
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">ID</th>
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Queue</th>
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Handler</th>
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Status</th>
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Attempts</th>
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Last Error</th>
                <th className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-text-muted">Created</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody>
              {jobs.map((job) => (
                <tr key={job.id} className="border-b border-border/50 hover:bg-hover transition-colors">
                  <td className="px-4 py-3 font-mono text-xs text-text-secondary">{job.id.slice(0, 8)}</td>
                  <td className="px-4 py-3 font-mono text-xs text-text-primary">{job.queue}</td>
                  <td className="px-4 py-3 font-mono text-xs text-text-secondary">{job.handler}</td>
                  <td className="px-4 py-3"><StatusBadge status={job.status} /></td>
                  <td className="px-4 py-3 text-text-muted tabular-nums">{job.attempt}</td>
                  <td className="px-4 py-3 text-xs text-text-muted max-w-[200px] truncate">{job.last_error ?? "\u2014"}</td>
                  <td className="px-4 py-3 text-xs text-text-muted whitespace-nowrap">{new Date(job.created_at).toLocaleString()}</td>
                  <td className="px-4 py-3">
                    {(job.status === "dead" || job.status === "error") && (
                      <button
                        onClick={() => replayJob.mutate(job.id)}
                        disabled={replayJob.isPending}
                        className="px-3 py-1 text-[11px] font-semibold rounded-lg bg-accent/10 text-accent hover:bg-accent/20 disabled:opacity-50 disabled:cursor-not-allowed transition-colors ring-1 ring-inset ring-accent/20"
                      >
                        Replay
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

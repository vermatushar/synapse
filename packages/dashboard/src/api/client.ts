import type { Run, Trace, ToolCall, Signal, SearchResult, Experiment, ExperimentReport, AlertRule, AlertEvent, Job } from "./types";

const BASE_URL = "/api/v1";

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!resp.ok) throw new Error(`API error: ${resp.status} ${resp.statusText}`);
  return resp.json();
}

export const api = {
  listRuns: (params?: Record<string, string>) =>
    fetchJson<{ runs: Run[]; total: number }>(`/runs?${new URLSearchParams(params)}`),
  getRun: (id: string) => fetchJson<Run>(`/runs/${id}`),
  getRunTraces: (id: string) => fetchJson<{ traces: Trace[] }>(`/runs/${id}/traces`),
  getRunToolCalls: (id: string) => fetchJson<{ tool_calls: ToolCall[] }>(`/runs/${id}/tool-calls`),
  getRunSignals: (id: string) => fetchJson<{ signals: Signal[] }>(`/runs/${id}/signals`),
  listSignals: () => fetchJson<{ signals: Signal[] }>("/signals"),
  trackSignal: (data: Record<string, unknown>) =>
    fetchJson("/signals/track", { method: "POST", body: JSON.stringify(data) }),
  search: (query: string, limit = 20) =>
    fetchJson<{ results: SearchResult[] }>("/search", {
      method: "POST",
      body: JSON.stringify({ query, limit }),
    }),
  listExperiments: () => fetchJson<{ experiments: Experiment[] }>("/experiments"),
  getExperiment: (id: string) => fetchJson<Experiment>(`/experiments/${id}`),
  getExperimentReport: (id: string) => fetchJson<ExperimentReport>(`/experiments/${id}/report`),
  createExperiment: (data: Record<string, unknown>) =>
    fetchJson("/experiments", { method: "POST", body: JSON.stringify(data) }),
  listAlerts: () => fetchJson<{ rules: AlertRule[] }>("/alerts"),
  createAlert: (data: Record<string, unknown>) =>
    fetchJson("/alerts", { method: "POST", body: JSON.stringify(data) }),
  getAlertEvents: (id: string) => fetchJson<{ events: AlertEvent[] }>(`/alerts/${id}/events`),
  listJobs: (params?: Record<string, string>) =>
    fetchJson<{ jobs: Job[] }>(`/jobs?${new URLSearchParams(params)}`),
  replayJob: (id: string) => fetchJson(`/jobs/${id}/replay`, { method: "POST" }),
  health: () => fetchJson<{ status: string; version: string }>("/health"),
};

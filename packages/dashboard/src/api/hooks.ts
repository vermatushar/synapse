import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

export const useRuns = (params?: Record<string, string>) =>
  useQuery({ queryKey: ["runs", params], queryFn: () => api.listRuns(params) });

export const useRun = (id: string) =>
  useQuery({ queryKey: ["run", id], queryFn: () => api.getRun(id), enabled: !!id });

export const useRunTraces = (id: string) =>
  useQuery({ queryKey: ["run-traces", id], queryFn: () => api.getRunTraces(id), enabled: !!id });

export const useRunToolCalls = (id: string) =>
  useQuery({ queryKey: ["run-tool-calls", id], queryFn: () => api.getRunToolCalls(id), enabled: !!id });

export const useRunSignals = (id: string) =>
  useQuery({ queryKey: ["run-signals", id], queryFn: () => api.getRunSignals(id), enabled: !!id });

export const useSignals = () =>
  useQuery({ queryKey: ["signals"], queryFn: api.listSignals });

export const useSearch = () => {
  return useMutation({
    mutationFn: ({ query, limit }: { query: string; limit?: number }) => api.search(query, limit),
  });
};

export const useExperiments = () =>
  useQuery({ queryKey: ["experiments"], queryFn: api.listExperiments });

export const useExperimentReport = (id: string) =>
  useQuery({ queryKey: ["experiment-report", id], queryFn: () => api.getExperimentReport(id), enabled: !!id });

export const useAlerts = () =>
  useQuery({ queryKey: ["alerts"], queryFn: api.listAlerts });

export const useAlertEvents = (id: string) =>
  useQuery({ queryKey: ["alert-events", id], queryFn: () => api.getAlertEvents(id), enabled: !!id });

export const useJobs = (params?: Record<string, string>) =>
  useQuery({ queryKey: ["jobs", params], queryFn: () => api.listJobs(params) });

export const useReplayJob = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.replayJob(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["jobs"] }),
  });
};

export interface Run {
  id: string;
  agent_name: string;
  status: string;
  model: string | null;
  input_data: Record<string, unknown>;
  output_data: Record<string, unknown>;
  iteration_count: number;
  total_input_tokens: number | null;
  total_output_tokens: number | null;
  total_cost_usd: number | null;
  parent_run_id: string | null;
  delegation_level: number;
  meta: Record<string, unknown>;
  error: string | null;
  created_at: string;
  updated_at: string;
}

export interface Trace {
  id: string;
  role: string;
  content: string;
  order_index: number;
  meta: Record<string, unknown> | null;
}

export interface ToolCall {
  id: string;
  tool_name: string;
  target: string;
  params: Record<string, unknown>;
  result: Record<string, unknown>;
  success: boolean;
  duration_ms: number;
  error_message: string | null;
}

export interface Signal {
  id: string;
  agent_run_id: string;
  signal_name: string;
  sentiment: string | null;
  confidence: number | null;
  explanation: string | null;
  source: string;
  created_at: string;
}

export interface SearchResult {
  run_id: string;
  relevance_score: number;
  snippet: string;
  meta: {
    vector_score?: number;
    agent_name?: string;
    status?: string;
    model?: string | null;
    output?: string;
    iteration_count?: number;
    parent_run_id?: string | null;
    delegation_level?: number;
    created_at?: string;
  };
}

export interface Experiment {
  id: string;
  name: string;
  variants: { name: string; metadata: Record<string, unknown> }[];
  allocation: Record<string, number>;
  status: string;
  created_at: string;
}

export interface ExperimentReport {
  experiment_id: string;
  variant_stats: Record<string, Record<string, unknown>>;
  summary: string;
}

export interface AlertRule {
  id: string;
  name: string;
  signal_name: string;
  mode: string;
  config: Record<string, unknown>;
  notification_channel: Record<string, unknown>;
  enabled: boolean;
  created_at: string;
}

export interface AlertEvent {
  id: string;
  rule_id: string;
  triggered_at: string;
  matched_run_ids: string[];
  notification_status: string;
  data: Record<string, unknown>;
}

export interface Job {
  id: string;
  queue: string;
  handler: string;
  status: string;
  attempt: number;
  last_error: string | null;
  created_at: string;
  completed_at: string | null;
}

// Typed client for the FastAPI backend (api/main.py).

export interface Preset {
  label: string
  query: string
  ground_truth: string[] | null
}

export interface Options {
  retrieval_configs: string[]
  llm_configs: { name: string; label: string }[]
  tool_counts: number[]
  k_range: [number, number]
  presets: Preset[]
  defaults: RunRequest
}

export interface RunRequest {
  query?: string
  retrieval_config: string
  llm_config: string
  tool_count: number
  k: number
  run_baseline: boolean
}

export interface CallRecord {
  name: string
  tool_id: string | null
  arguments: Record<string, unknown>
  ok: boolean
  result: string
  args_valid: boolean | null
  meta: boolean
}

export interface Trace {
  query: string
  calls: CallRecord[]
  chosen_tools: string[]
  final_answer: string
  steps: number
  prompt_tokens: number
  completion_tokens: number
  max_prompt_tokens: number
  tool_context_tokens: number
  latency_ms_llm: number
  latency_ms_tools: number
  latency_ms_retrieval: number
  latency_ms_total: number
  retrieved_tools: string[]
  fallback_used: boolean
  error: string | null
}

export type SearchRow = { tool_id: string; score: number } & Record<string, number | string>

export interface SearchInfo {
  per_search: { query: string; confidence: number; results: SearchRow[] }[]
  reformulated: unknown[]
  subqueries: unknown[]
}

export type RunStatus = 'queued' | 'loading' | 'baseline' | 'dynamic' | 'done' | 'error'

export interface Run {
  id: string
  request: RunRequest & { query: string }
  status: RunStatus
  ground_truth: string[] | null
  baseline: Trace | null
  dynamic: Trace | null
  search: SearchInfo | null
  error: string | null
  elapsed_s: number
}

export type Row = Record<string, string | number | boolean>

export interface AgentPoint {
  tool_count: number
  n: number
  tool_accuracy: number | null
  args_valid: number | null
  prompt_tokens: number | null
  tool_context_tokens: number | null
  latency_ms_llm: number | null
  overflow_rate: number
  error_rate: number
}

export interface AgentResult {
  config_name: string
  mode: string
  run_id: string
  model: string | null
  points: AgentPoint[]
}

export interface Results {
  tables: Record<string, Row[]>
  agent: AgentResult[]
  report_md: string
  figures: string[]
}

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = res.statusText
    try {
      detail = (await res.json()).detail ?? detail
    } catch {
      /* not JSON */
    }
    throw new Error(`${res.status}: ${detail}`)
  }
  return res.json() as Promise<T>
}

export const api = {
  options: () => fetch('/api/options').then((r) => json<Options>(r)),
  results: () => fetch('/api/results').then((r) => json<Results>(r)),
  getRun: (id: string) => fetch(`/api/runs/${id}`).then((r) => json<Run>(r)),
  startRun: (body: RunRequest & { query: string }) =>
    fetch('/api/runs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }).then((r) => json<Run>(r)),
}

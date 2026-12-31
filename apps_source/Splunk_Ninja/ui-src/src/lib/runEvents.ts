// Types for the run event contract (agent-gateway/EVENTS.md).
// Keep this file in step with that document; nothing here has behaviour.

export type StageKey = 'builder' | 'optimizer' | 'tuner' | 'theme' | 'command' | 'validate' | 'save'

export type Outcome =
  | 'success'
  | 'success_with_warnings'
  | 'not_saved'
  | 'failed'
  | 'cancelled'
  | 'interrupted'

export interface StageInfo {
  key: StageKey
  label: string
  description: string
  /** Model alias; null means the stage uses no AI. */
  model: string | null
  effort: string | null
  state: 'pending' | 'skipped' | 'carried'
  skip_reason: string | null
}

export interface Target {
  project: string
  dashboard_name: string
  theme: string
  build_seq: number
  hash: string
  view_name: string
  json_path: string
  xml_path: string
}

export interface Usage {
  /** Exact id of the model that did most of the work. */
  model: string
  models: string[]
  /** Uncached input only; use total_input_tokens for "how much was read". */
  input_tokens: number
  cache_read_tokens: number
  cache_write_tokens: number
  output_tokens: number
  total_input_tokens: number
  cache_hit_rate: number
  cost_usd: number
  turns: number
}

/** Totals carried over from the run that this one resumes. */
export interface PriorTotals {
  usage: Usage | null
  duration_ms: number
}

export interface Question {
  question: string
  header: string
  multiSelect: boolean
  options: { label: string; description?: string }[]
}

export interface Validation {
  ok: boolean
  errors: string[]
  warnings: string[]
}

// ── Events ───────────────────────────────────────────────────────────────────

interface Envelope {
  v: number
  seq: number
  run_id: string
  /** Epoch seconds. */
  ts: number
}

interface StageEnvelope extends Envelope {
  stage: StageKey
}

export interface RunStartedEvent extends Envelope {
  type: 'run_started'
  command: string
  title: string
  prompt: string
  arguments: string
  user: string
  stages: StageInfo[]
  target: Target | null
  resumed_from: string | null
  prior: PriorTotals | null
  app_version: string
  sdk_version: string
}

export interface StageStartedEvent extends StageEnvelope {
  type: 'stage_started'
  model: string | null
  effort: string | null
  attempt: number
}

export interface ActivityEvent extends StageEnvelope {
  type: 'activity'
  activity_id: string
  kind: 'text' | 'tool'
  status: 'running' | 'ok' | 'error' | 'denied'
  tool: string | null
  message: string | null
  detail: string | null
  duration_ms: number | null
  rows: number | null
}

export interface MilestoneEvent extends StageEnvelope {
  type: 'milestone'
  key: string
  label: string
  state: 'ok' | 'warn' | 'error'
  detail: string | null
}

export interface QuestionEvent extends StageEnvelope {
  type: 'question'
  question_id: string
  questions: Question[]
}

export interface QuestionAnsweredEvent extends StageEnvelope {
  type: 'question_answered'
  question_id: string
  answers: Record<string, string>
}

export interface StageFinishedEvent extends StageEnvelope {
  type: 'stage_finished'
  status: 'complete' | 'failed' | 'cancelled'
  reason: string | null
  /** The stage failed, and the last valid version of the dashboard was kept. */
  kept_previous: boolean
  summary: string | null
  duration_ms: number | null
  usage: Usage | null
  validation: Validation | null
}

export interface ArtifactEvent extends Envelope {
  type: 'artifact'
  view_name: string
  app: string
  json_path: string
  xml_path: string
  panels: number | null
  data_sources: number | null
}

export interface SaveResultEvent extends Envelope {
  type: 'save_result'
  ok: boolean
  view_saved: boolean
  record_saved: boolean
  url: string | null
  error: string | null
}

export interface RunFinishedEvent extends Envelope {
  type: 'run_finished'
  outcome: Outcome
  reason: string | null
  warnings: string[]
  duration_ms: number | null
  usage: Usage | null
  can_resume: boolean
  resume_stage: StageKey | null
  result: string | null
}

export type RunEvent =
  | RunStartedEvent
  | StageStartedEvent
  | ActivityEvent
  | MilestoneEvent
  | QuestionEvent
  | QuestionAnsweredEvent
  | StageFinishedEvent
  | ArtifactEvent
  | SaveResultEvent
  | RunFinishedEvent

/** Every event type that changes state. Heartbeats are left out on purpose. */
export const RUN_EVENT_TYPES: readonly RunEvent['type'][] = [
  'run_started',
  'stage_started',
  'activity',
  'milestone',
  'question',
  'question_answered',
  'stage_finished',
  'artifact',
  'save_result',
  'run_finished',
]

// ── Responses ────────────────────────────────────────────────────────────────

export interface RunStartResponse {
  run_id: string
  session_id: string
  status: string
}

export interface RunSummary {
  run_id: string
  command: string
  title: string
  user: string
  status: 'running' | 'paused' | 'saving' | 'finished'
  outcome: Outcome | null
  reason: string | null
  started_at: number
  finished_at: number | null
  current_stage: StageKey | null
  last_seq: number
  can_resume: boolean
  resume_stage: StageKey | null
  target: Target | null
  usage: Usage | null
  saved: boolean
}

export interface ArtifactResponse {
  view_name: string
  app: string
  xml: string
  json: unknown
  target: Target
  /** Null when this run used no AI itself, as when only the save was left to do. */
  usage: Usage | null
  prior: PriorTotals | null
  prompt: string
  arguments: string
  duration_ms: number
}

export interface SaveReport {
  ok: boolean
  view_saved: boolean
  record_saved: boolean
  url: string | null
  error: string | null
}

export interface ReadyCheck {
  state: 'ok' | 'warn' | 'error'
  required: boolean
  message: string
  fix: string | null
  details?: Record<string, unknown>
}

export interface Ready {
  ready: boolean
  checks: Record<string, ReadyCheck>
  versions: { app: string; sdk: string; claude_code: string }
  uptime_s: number
}

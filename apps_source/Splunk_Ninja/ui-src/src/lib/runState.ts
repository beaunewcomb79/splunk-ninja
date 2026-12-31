// The state of one run, rebuilt from its event log.
//
// applyRunEvent is pure and is the only place that turns events into state, so a
// live build, a page reload and a second tab all show the same thing.

import type {
  ActivityEvent,
  ArtifactEvent,
  MilestoneEvent,
  Outcome,
  QuestionEvent,
  RunEvent,
  RunFinishedEvent,
  RunStartedEvent,
  SaveResultEvent,
  StageInfo,
  StageKey,
  Validation,
} from './runEvents.ts'

export type StageStatus = 'pending' | 'running' | 'done' | 'failed' | 'stopped' | 'skipped' | 'carried'

export interface Activity {
  id: string
  kind: ActivityEvent['kind']
  status: ActivityEvent['status']
  tool: string | null
  message: string
  detail: string | null
  durationMs: number | null
  rows: number | null
  /** When the activity started, epoch seconds. */
  ts: number
}

export interface Milestone {
  key: string
  label: string
  state: MilestoneEvent['state']
  detail: string | null
}

export interface StageState {
  key: StageKey
  label: string
  description: string
  /** Alias until the stage finishes, then the exact model id. Null = no AI. */
  model: string | null
  status: StageStatus
  skipReason: string | null
  attempt: number
  /** Start of the current attempt, epoch seconds. Null when not running. */
  startedAt: number | null
  /** Time and cost of the finished attempts, added up. */
  finishedMs: number | null
  costUsd: number | null
  reason: string | null
  keptPrevious: boolean
  summary: string | null
  validation: Validation | null
  milestones: Milestone[]
  activities: Activity[]
}

export interface RunState {
  lastSeq: number
  /** Timestamp of the last applied event, epoch seconds. */
  lastTs: number | null
  started: RunStartedEvent | null
  stages: StageState[]
  question: QuestionEvent | null
  artifact: ArtifactEvent | null
  saveResult: SaveResultEvent | null
  finished: RunFinishedEvent | null
}

export const initialRunState: RunState = {
  lastSeq: 0,
  lastTs: null,
  started: null,
  stages: [],
  question: null,
  artifact: null,
  saveResult: null,
  finished: null,
}

function stageFromInfo(info: StageInfo): StageState {
  return {
    key: info.key,
    label: info.label,
    description: info.description,
    model: info.model,
    status: info.state,
    skipReason: info.skip_reason,
    attempt: 0,
    startedAt: null,
    finishedMs: null,
    costUsd: null,
    reason: null,
    keptPrevious: false,
    summary: null,
    validation: null,
    milestones: [],
    activities: [],
  }
}

function updateStage(
  state: RunState,
  key: StageKey,
  change: (stage: StageState) => Partial<StageState>,
): RunState {
  return {
    ...state,
    stages: state.stages.map((s) => (s.key === key ? { ...s, ...change(s) } : s)),
  }
}

/** Replace the item that matches, or add it to the end. */
function upsert<T>(items: T[], matches: (item: T) => boolean, next: (previous?: T) => T): T[] {
  const at = items.findIndex(matches)
  if (at === -1) return [...items, next()]
  return items.map((item, i) => (i === at ? next(item) : item))
}

function addMaybe(total: number | null, more: number | null | undefined): number | null {
  if (more == null) return total
  return (total ?? 0) + more
}

/** An update may leave out what the first event already said. */
function mergeActivity(event: ActivityEvent, previous?: Activity): Activity {
  return {
    id: event.activity_id,
    kind: event.kind,
    status: event.status,
    tool: event.tool ?? previous?.tool ?? null,
    message: event.message ?? previous?.message ?? '',
    detail: event.detail ?? previous?.detail ?? null,
    durationMs: event.duration_ms ?? previous?.durationMs ?? null,
    rows: event.rows ?? previous?.rows ?? null,
    ts: previous?.ts ?? event.ts,
  }
}

/** A run that has ended has no running stage, even if the log never closed it. */
function closeOpenStages(state: RunState, event: RunFinishedEvent): StageState[] {
  // After an interruption the closing event is written when the gateway comes back,
  // so the last event before it says how long the stage really ran.
  const endTs = event.outcome === 'interrupted' ? (state.lastTs ?? event.ts) : event.ts
  return state.stages.map((s) => {
    if (s.status !== 'running') return s
    const ranMs = s.startedAt == null ? null : Math.max(0, (endTs - s.startedAt) * 1000)
    return {
      ...s,
      status: event.outcome === 'failed' ? 'failed' : 'stopped',
      finishedMs: addMaybe(s.finishedMs, ranMs),
      startedAt: null,
    }
  })
}

const FINISHED_STATUS = { complete: 'done', failed: 'failed', cancelled: 'stopped' } as const

function reduce(state: RunState, event: RunEvent): RunState {
  switch (event.type) {
    case 'run_started':
      return { ...state, started: event, stages: event.stages.map(stageFromInfo) }

    case 'stage_started':
      return updateStage(state, event.stage, (s) => ({
        status: 'running',
        model: event.model ?? s.model,
        attempt: event.attempt,
        startedAt: event.ts,
        reason: null,
        keptPrevious: false,
        summary: null,
        validation: null,
      }))

    case 'activity':
      return updateStage(state, event.stage, (s) => ({
        activities: upsert(s.activities, (a) => a.id === event.activity_id, (prev) => mergeActivity(event, prev)),
      }))

    case 'milestone':
      return updateStage(state, event.stage, (s) => ({
        milestones: upsert(s.milestones, (m) => m.key === event.key, () => ({
          key: event.key,
          label: event.label,
          state: event.state,
          detail: event.detail ?? null,
        })),
      }))

    case 'question':
      return { ...state, question: event }

    case 'question_answered':
      return state.question?.question_id === event.question_id ? { ...state, question: null } : state

    case 'stage_finished': {
      const next = updateStage(state, event.stage, (s) => ({
        status: FINISHED_STATUS[event.status],
        model: event.usage?.model || s.model,
        startedAt: null,
        finishedMs: addMaybe(s.finishedMs, event.duration_ms),
        costUsd: addMaybe(s.costUsd, event.usage?.cost_usd),
        reason: event.reason ?? null,
        keptPrevious: event.kept_previous ?? false,
        summary: event.summary ?? null,
        validation: event.validation ?? null,
      }))
      return next.question?.stage === event.stage ? { ...next, question: null } : next
    }

    case 'artifact':
      return { ...state, artifact: event }

    case 'save_result': {
      const next = { ...state, saveResult: event }
      // The gateway keeps the stage open after a failed save, so the user can try
      // again, but nothing is running. A retry has no stage events of its own.
      if (!event.ok) return updateStage(next, 'save', () => ({ status: 'failed', startedAt: null }))
      return updateStage(next, 'save', (s) => (s.status === 'running' ? {} : { status: 'done', reason: null }))
    }

    case 'run_finished':
      return { ...state, finished: event, question: null, stages: closeOpenStages(state, event) }

    default:
      // An event type from a newer gateway. The log stays in order without it.
      return state
  }
}

/** Apply one event. Events at or below the last applied `seq` change nothing. */
export function applyRunEvent(state: RunState, event: RunEvent): RunState {
  if (event.seq <= state.lastSeq) return state
  return { ...reduce(state, event), lastSeq: event.seq, lastTs: event.ts }
}

// ── Questions the views ask about a run ──────────────────────────────────────

export function runningStage(state: RunState): StageState | null {
  return state.stages.find((s) => s.status === 'running') ?? null
}

/** What the running stage is doing now: its open activity, or its latest one. */
export function currentActivity(state: RunState): Activity | null {
  const activities = runningStage(state)?.activities ?? []
  return [...activities].reverse().find((a) => a.status === 'running') ?? activities.at(-1) ?? null
}

export function stageLabel(state: RunState, key: StageKey | null | undefined): string | null {
  return state.stages.find((s) => s.key === key)?.label ?? null
}

/** Cost so far: the final figure once the run ended, else the finished stages. */
export function runCost(state: RunState): number | null {
  const final = state.finished?.usage?.cost_usd
  if (final != null) return final
  return state.stages.reduce<number | null>((sum, s) => addMaybe(sum, s.costUsd), null)
}

export function stageElapsedMs(stage: StageState, nowMs: number): number | null {
  if (stage.startedAt == null) return stage.finishedMs
  return (stage.finishedMs ?? 0) + Math.max(0, nowMs - stage.startedAt * 1000)
}

export function runElapsedMs(state: RunState, nowMs: number): number | null {
  if (state.finished?.duration_ms != null) return state.finished.duration_ms
  if (!state.started) return null
  const end = state.finished ? (state.lastTs ?? state.started.ts) * 1000 : nowMs
  return Math.max(0, end - state.started.ts * 1000)
}

const SAVED: readonly Outcome[] = ['success', 'success_with_warnings']

/** True only when the gateway says Splunk confirmed the dashboard. */
export function isDashboardComplete(state: RunState): boolean {
  return state.artifact != null && state.finished != null && SAVED.includes(state.finished.outcome)
}

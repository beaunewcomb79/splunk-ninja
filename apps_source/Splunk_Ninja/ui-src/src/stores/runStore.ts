import { create } from 'zustand'
// Relative with their extension, so the tests can load this file without a bundler.
import type { RunEvent, RunSummary } from '../lib/runEvents.ts'
import { applyRunEvent, initialRunState, type RunState } from '../lib/runState.ts'

/** open: events arrive. down: reconnecting. lost: the gateway does not have this run. */
export type StreamStatus = 'connecting' | 'open' | 'down' | 'lost'

export interface FollowedRun {
  runId: string
  run: RunState
  /** Events up to this seq happened before this tab looked, and trigger nothing here. */
  replayUntil: number
  /** False once the log has ended, true again while a late save is being confirmed. */
  streaming: boolean
  stream: StreamStatus
  /** Set when the user closed the "Dashboard Complete" window. */
  completeDismissed: boolean

  stopping: boolean
  stopError: string | null
  /** This tab's part in saving: writing to Splunk, or waiting for another tab. */
  saving: 'idle' | 'writing' | 'waiting'
  saveError: string | null
}

/** Why the last start or resume did not happen, and the run in the way, if any. */
export interface StartError {
  message: string
  blockedBy: RunSummary | null
}

interface AppState {
  starting: boolean
  startError: StartError | null
  /** How far this browser's clock is ahead of the gateway's. */
  clockOffsetMs: number
}

interface RunStore extends AppState {
  /** The run on the Dashboards page. */
  shownId: string | null
  /**
   * Every run this tab listens to: the one on screen, and any other that is still
   * going on. Looking at an old run must not cost a running build its save.
   */
  runs: Record<string, FollowedRun>

  /** Show a run. Pass its summary when it may already have history. */
  follow: (runId: string, summary?: RunSummary) => void
  /** Put a run away. Another run that is still followed takes its place on screen. */
  leave: (runId: string) => void
  applyEvents: (runId: string, events: RunEvent[]) => void
  patchRun: (runId: string, change: Partial<FollowedRun>) => void
  patch: (change: Partial<AppState>) => void
}

const newlyFollowed = (runId: string, summary?: RunSummary): FollowedRun => ({
  runId,
  run: initialRunState,
  replayUntil: summary?.last_seq ?? 0,
  streaming: true,
  stream: 'connecting',
  // Opening an old finished run must not announce it again.
  completeDismissed: summary?.status === 'finished',
  stopping: false,
  stopError: null,
  saving: 'idle',
  saveError: null,
})

const keep = (runs: Record<string, FollowedRun>, wanted: (r: FollowedRun) => boolean) =>
  Object.fromEntries(Object.entries(runs).filter(([, r]) => wanted(r)))

export const useRunStore = create<RunStore>((set) => ({
  shownId: null,
  runs: {},
  starting: false,
  startError: null,
  clockOffsetMs: 0,

  follow: (runId, summary) =>
    set((s) => ({
      shownId: runId,
      startError: null,
      runs: {
        ...keep(s.runs, (r) => isRunActive(r) || r.saving !== 'idle'),
        [runId]: s.runs[runId] ?? newlyFollowed(runId, summary),
      },
    })),

  leave: (runId) =>
    set((s) => {
      const runs = keep(s.runs, (r) => r.runId !== runId)
      return {
        runs,
        shownId: s.shownId === runId ? (Object.keys(runs)[0] ?? null) : s.shownId,
        startError: null,
      }
    }),

  applyEvents: (runId, events) =>
    set((s) => {
      const followed = s.runs[runId]
      if (!followed) return {}
      return { runs: { ...s.runs, [runId]: withEvents(followed, events) } }
    }),

  patchRun: (runId, change) =>
    set((s) => (s.runs[runId] ? { runs: { ...s.runs, [runId]: { ...s.runs[runId], ...change } } } : {})),

  patch: (change) => set(change),
}))

function withEvents(followed: FollowedRun, events: RunEvent[]): FollowedRun {
  const run = events.reduce(applyRunEvent, followed.run)
  const ended = run.finished != null && run.finished !== followed.run.finished
  if (!ended) return { ...followed, run }
  return {
    ...followed,
    run,
    // A log with a late save holds two endings, so read on to the last known event.
    streaming: run.lastSeq < followed.replayUntil,
    stopping: false,
    stopError: null,
    // An ending newer than the history is news, even on a run opened from history.
    completeDismissed: followed.completeDismissed && run.finished!.seq <= followed.replayUntil,
  }
}

/** Something is still going on in this run. */
export function isRunActive(r: FollowedRun): boolean {
  return r.run.finished == null && r.stream !== 'lost'
}

/** Claude is at work. The gateway takes no new build until this is over. */
export function isBuilding(r: FollowedRun): boolean {
  return isRunActive(r) && r.run.artifact == null
}

/** There is a dashboard that Splunk does not have, and nobody is saving it now. */
export function needsSave(r: FollowedRun): boolean {
  const { artifact, finished, saveResult } = r.run
  if (!artifact || r.saving !== 'idle') return false
  if (finished) return finished.outcome === 'not_saved'
  return r.saveError != null || saveResult?.ok === false
}

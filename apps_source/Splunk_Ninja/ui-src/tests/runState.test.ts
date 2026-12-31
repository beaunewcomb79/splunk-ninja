import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { RunEvent, StageInfo, StageKey, Usage } from '../src/lib/runEvents.ts'
import {
  applyRunEvent,
  currentActivity,
  initialRunState,
  isDashboardComplete,
  runCost,
  runElapsedMs,
  stageElapsedMs,
  type RunState,
} from '../src/lib/runState.ts'

const T0 = 1_798_726_800

function stage(key: StageKey, extra: Partial<StageInfo> = {}): StageInfo {
  return {
    key, label: key.toUpperCase(), description: '', model: 'sonnet', effort: null,
    state: 'pending', skip_reason: null, ...extra,
  }
}

const usage = (cost: number, model = 'claude-sonnet-x'): Usage => ({
  model, models: [model], input_tokens: 10, cache_read_tokens: 90, cache_write_tokens: 0,
  output_tokens: 5, total_input_tokens: 100, cache_hit_rate: 0.9, cost_usd: cost, turns: 1,
})

type Body = { [T in RunEvent as T['type']]: Partial<T> & { type: T['type'] } }[RunEvent['type']]

/** Number the events from 1, one second apart unless `ts` is given. */
function log(...bodies: Body[]): RunEvent[] {
  return bodies.map((body, i) => ({ v: 1, seq: i + 1, run_id: 'r1', ts: T0 + i, ...body }) as RunEvent)
}

const play = (events: RunEvent[], from: RunState = initialRunState) => events.reduce(applyRunEvent, from)

const started = (...stages: StageInfo[]): Body => ({ type: 'run_started', title: 'Test', stages })
const find = (state: RunState, key: StageKey) => state.stages.find((s) => s.key === key)!

test('stages come from run_started, in its order', () => {
  const state = play(log(started(stage('theme'), stage('builder'))))
  assert.deepEqual(state.stages.map((s) => s.key), ['theme', 'builder'])
  assert.equal(play(log({ type: 'stage_started', stage: 'builder', attempt: 1 })).stages.length, 0)
})

test('events already applied change nothing', () => {
  const events = log(
    started(stage('builder')),
    { type: 'stage_started', stage: 'builder', model: 'sonnet', attempt: 1 },
    { type: 'activity', stage: 'builder', activity_id: 'a1', kind: 'tool', status: 'running', message: 'Searching' },
    { type: 'stage_finished', stage: 'builder', status: 'complete', duration_ms: 5000, usage: usage(0.5) },
  )
  const once = play(events)
  assert.equal(play(events, once), once)
  assert.equal(play([...events, ...events]).stages[0].costUsd, 0.5)
})

test('activity with the same id updates in place and keeps what it already said', () => {
  const state = play(log(
    started(stage('builder')),
    { type: 'stage_started', stage: 'builder', attempt: 1 },
    { type: 'activity', stage: 'builder', activity_id: 'a1', kind: 'tool', status: 'running', tool: 'search', message: 'Counting events', detail: 'index=x' },
    { type: 'activity', stage: 'builder', activity_id: 'a2', kind: 'text', status: 'ok', message: 'Thinking' },
    { type: 'activity', stage: 'builder', activity_id: 'a1', kind: 'tool', status: 'ok', message: 'Counted events', duration_ms: 1200, rows: 7 },
  ))
  const [first, second] = find(state, 'builder').activities
  assert.deepEqual(first, {
    id: 'a1', kind: 'tool', status: 'ok', tool: 'search', message: 'Counted events',
    detail: 'index=x', durationMs: 1200, rows: 7, ts: T0 + 2,
  })
  assert.equal(second.id, 'a2')
})

test('the current activity is the open one, else the latest', () => {
  const events = log(
    started(stage('builder')),
    { type: 'stage_started', stage: 'builder', attempt: 1 },
    { type: 'activity', stage: 'builder', activity_id: 'a1', status: 'running', message: 'Long search' },
    { type: 'activity', stage: 'builder', activity_id: 'a2', status: 'ok', message: 'Note' },
    { type: 'activity', stage: 'builder', activity_id: 'a1', status: 'ok' },
  )
  assert.equal(currentActivity(play(events.slice(0, 4)))?.id, 'a1')
  assert.equal(currentActivity(play(events))?.id, 'a2')
})

test('a milestone replaces the earlier one with the same stage and key', () => {
  const state = play(log(
    started(stage('builder'), stage('optimizer')),
    { type: 'milestone', stage: 'builder', key: 'searches', label: 'Tested 3 searches', state: 'ok' },
    { type: 'milestone', stage: 'builder', key: 'valid', label: 'Validation passed', state: 'ok' },
    { type: 'milestone', stage: 'optimizer', key: 'searches', label: 'Tested 1 search', state: 'ok' },
    { type: 'milestone', stage: 'builder', key: 'searches', label: 'Tested 6 searches', state: 'ok' },
  ))
  assert.deepEqual(find(state, 'builder').milestones.map((m) => m.label), ['Tested 6 searches', 'Validation passed'])
  assert.deepEqual(find(state, 'optimizer').milestones.map((m) => m.label), ['Tested 1 search'])
})

test('a retry starts the stage again and adds up time and cost', () => {
  const events = log(
    started(stage('optimizer')),
    { type: 'stage_started', stage: 'optimizer', model: 'haiku', attempt: 1, ts: T0 },
    { type: 'stage_finished', stage: 'optimizer', status: 'failed', reason: 'Invalid JSON', duration_ms: 4000, usage: usage(0.1, 'claude-haiku-x') },
    { type: 'stage_started', stage: 'optimizer', model: 'haiku', attempt: 2, ts: T0 + 10 },
    { type: 'stage_finished', stage: 'optimizer', status: 'complete', duration_ms: 6000, usage: usage(0.2, 'claude-haiku-x'), validation: { ok: true, errors: [], warnings: [] } },
  )
  const retrying = find(play(events.slice(0, 4)), 'optimizer')
  assert.equal(retrying.status, 'running')
  assert.equal(retrying.attempt, 2)
  assert.equal(retrying.reason, null)
  assert.equal(stageElapsedMs(retrying, (T0 + 12) * 1000), 6000)

  const state = play(events)
  const done = find(state, 'optimizer')
  assert.equal(done.status, 'done')
  assert.equal(done.model, 'claude-haiku-x')
  assert.equal(done.finishedMs, 10_000)
  assert.equal(done.validation?.ok, true)
  assert.ok(Math.abs(runCost(state)! - 0.3) < 1e-9)
})

test('a failed stage can keep the previous version', () => {
  const s = find(play(log(
    started(stage('tuner')),
    { type: 'stage_started', stage: 'tuner', attempt: 1 },
    { type: 'stage_finished', stage: 'tuner', status: 'failed', reason: 'Timed out', kept_previous: true },
  )), 'tuner')
  assert.equal(s.status, 'failed')
  assert.equal(s.keptPrevious, true)
  assert.equal(s.reason, 'Timed out')
})

test('skipped and carried stages keep their state and reason', () => {
  const state = play(log(
    started(
      stage('builder', { state: 'carried' }),
      stage('theme', { state: 'skipped', skip_reason: 'No theme chosen' }),
      stage('save', { model: null }),
    ),
    { type: 'run_finished', outcome: 'success', warnings: [] },
  ))
  assert.equal(find(state, 'builder').status, 'carried')
  assert.equal(find(state, 'theme').status, 'skipped')
  assert.equal(find(state, 'theme').skipReason, 'No theme chosen')
  assert.equal(find(state, 'save').model, null)
  assert.equal(find(state, 'save').status, 'pending')
})

test('a question closes only when that question is answered', () => {
  const events = log(
    started(stage('builder')),
    { type: 'question', stage: 'builder', question_id: 'q1', questions: [] },
    { type: 'question_answered', stage: 'builder', question_id: 'q0', answers: {} },
    { type: 'question_answered', stage: 'builder', question_id: 'q1', answers: { a: 'b' } },
  )
  assert.equal(play(events.slice(0, 2)).question?.question_id, 'q1')
  assert.equal(play(events.slice(0, 3)).question?.question_id, 'q1')
  assert.equal(play(events).question, null)
})

test('ending the run closes an open question', () => {
  const state = play(log(
    started(stage('builder')),
    { type: 'stage_started', stage: 'builder', attempt: 1 },
    { type: 'question', stage: 'builder', question_id: 'q1', questions: [] },
    { type: 'run_finished', outcome: 'cancelled', warnings: [] },
  ))
  assert.equal(state.question, null)
  assert.equal(find(state, 'builder').status, 'stopped')
})

test('not_saved is not complete until a later save corrects it', () => {
  const events = log(
    started(stage('builder'), stage('save', { model: null })),
    { type: 'artifact', view_name: 'v', app: 'Splunk_Ninja' },
    { type: 'stage_started', stage: 'save', attempt: 1 },
    { type: 'save_result', ok: false, view_saved: false, record_saved: false, error: 'HTTP 503' },
    { type: 'stage_finished', stage: 'save', status: 'failed', reason: 'HTTP 503' },
    { type: 'run_finished', outcome: 'not_saved', warnings: [], usage: usage(1) },
    { type: 'save_result', ok: true, view_saved: true, record_saved: true, url: '/x' },
    { type: 'run_finished', outcome: 'success', warnings: [], usage: usage(1) },
  )
  assert.equal(find(play(events.slice(0, 3)), 'save').status, 'running')
  assert.equal(find(play(events.slice(0, 4)), 'save').status, 'failed')

  const notSaved = play(events.slice(0, 6))
  assert.equal(notSaved.finished?.outcome, 'not_saved')
  assert.equal(isDashboardComplete(notSaved), false)

  const saved = play(events)
  assert.equal(saved.finished?.outcome, 'success')
  assert.equal(saved.saveResult?.ok, true)
  assert.equal(find(saved, 'save').status, 'done')
  assert.equal(isDashboardComplete(saved), true)
})

test('a run without a dashboard is never a complete dashboard', () => {
  const state = play(log(
    started(stage('command')),
    { type: 'run_finished', outcome: 'success', warnings: [], result: 'All checks passed' },
  ))
  assert.equal(isDashboardComplete(state), false)
  assert.equal(state.finished?.result, 'All checks passed')
})

test('an interrupted stage stops at the last event, not when the gateway came back', () => {
  const state = play(log(
    started(stage('builder'), stage('optimizer')),
    { type: 'stage_started', stage: 'builder', attempt: 1, ts: T0 },
    { type: 'activity', stage: 'builder', activity_id: 'a1', status: 'running', message: 'x', ts: T0 + 30 },
    { type: 'run_finished', outcome: 'interrupted', warnings: [], can_resume: true, resume_stage: 'builder', duration_ms: 30_000, ts: T0 + 9000 },
  ))
  assert.equal(find(state, 'builder').status, 'stopped')
  assert.equal(find(state, 'builder').finishedMs, 30_000)
  assert.equal(find(state, 'optimizer').status, 'pending')
  assert.equal(runElapsedMs(state, Date.now()), 30_000)
})

test('an unknown event type moves the log on without changing the run', () => {
  const before = play(log(started(stage('builder'))))
  const after = applyRunEvent(before, { type: 'later_addition', seq: 2, ts: T0 } as unknown as RunEvent)
  assert.equal(after.lastSeq, 2)
  assert.equal(after.stages, before.stages)
})

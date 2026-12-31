import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'
import type { RunEvent, RunSummary } from '../src/lib/runEvents.ts'
import { isBuilding, isRunActive, needsSave, useRunStore } from '../src/stores/runStore.ts'

const store = () => useRunStore.getState()
const old = { run_id: 'old', status: 'finished', last_seq: 2 } as RunSummary

type Body = Partial<RunEvent> & Pick<RunEvent, 'type'>
const events = (...bodies: Body[]) =>
  bodies.map((body, i) => ({ v: 1, seq: i + 1, run_id: 'x', ts: 1000 + i, ...body }) as RunEvent)

const started: Body = { type: 'run_started', title: 'Test', stages: [] }
const artifact: Body = { type: 'artifact', view_name: 'v', app: 'a' }
const saveFailed: Body = { type: 'save_result', ok: false, error: 'HTTP 500' }
const finished = (outcome: string) => ({ type: 'run_finished', outcome, warnings: [] }) as unknown as Body

beforeEach(() => useRunStore.setState(useRunStore.getInitialState(), true))

test('a running build stays followed while an old run is on screen', () => {
  store().follow('live')
  store().applyEvents('live', events(started))
  store().follow('old', old)

  assert.equal(store().shownId, 'old')
  store().applyEvents('live', events(started, artifact))
  assert.notEqual(store().runs.live.run.artifact, null)

  store().leave('old')
  assert.equal(store().shownId, 'live')
  store().leave('live')
  assert.equal(store().shownId, null)
  assert.deepEqual(store().runs, {})
})

test('opening another run drops a finished one but not one that is being saved again', () => {
  store().follow('old', old)
  store().applyEvents('old', events(started, finished('not_saved')))
  store().follow('live')
  assert.deepEqual(Object.keys(store().runs), ['live'])

  store().applyEvents('live', events(started, artifact, finished('not_saved')))
  store().patchRun('live', { saving: 'writing' })
  store().follow('old', old)
  assert.deepEqual(Object.keys(store().runs).sort(), ['live', 'old'])
})

test('showing a followed run again keeps its state', () => {
  store().follow('live')
  store().applyEvents('live', events(started))
  const before = store().runs.live
  store().follow('old', old)
  store().follow('live')
  assert.equal(store().runs.live, before)
})

test('opening a run clears the start error', () => {
  store().patch({ startError: { message: 'Another one is running.', blockedBy: null } })
  store().follow('old', old)
  assert.equal(store().startError, null)
})

test('a run with a dashboard is no longer building, and says when it needs a save', () => {
  store().follow('live')
  store().applyEvents('live', events(started))
  assert.equal(isBuilding(store().runs.live), true)
  assert.equal(needsSave(store().runs.live), false)

  store().applyEvents('live', events(started, artifact))
  assert.equal(isBuilding(store().runs.live), false)
  assert.equal(needsSave(store().runs.live), false)

  store().applyEvents('live', events(started, artifact, saveFailed))
  assert.equal(isRunActive(store().runs.live), true)
  assert.equal(needsSave(store().runs.live), true)
  store().patchRun('live', { saving: 'writing' })
  assert.equal(needsSave(store().runs.live), false)
  store().patchRun('live', { saving: 'idle' })

  store().applyEvents('live', events(started, artifact, saveFailed, finished('not_saved')))
  assert.equal(needsSave(store().runs.live), true)
})

test('only an ending newer than the history is announced', () => {
  store().follow('old', old)
  store().applyEvents('old', events(started, finished('success')))
  assert.equal(store().runs.old.completeDismissed, true)

  store().applyEvents('old', events(started, finished('not_saved'), finished('success')))
  assert.equal(store().runs.old.completeDismissed, false)
})

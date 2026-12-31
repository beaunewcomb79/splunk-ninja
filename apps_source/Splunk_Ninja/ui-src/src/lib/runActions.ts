// What the user can do to a run: start, resume, stop, save.
// Progress is never set here. It comes back as events and lands in the run store.

import { sha256 } from 'js-sha256'
import {
  cancelRun,
  claimSave,
  describeError,
  GatewayError,
  getActiveRun,
  getArtifact,
  reportSave,
  resumeRun,
  startRun,
} from '@/lib/gateway'
import { saveToSplunk } from '@/lib/saveDashboard'
import type { RunStartResponse } from '@/lib/runEvents'
import { getSplunkUser } from '@/lib/splunk'
import { useReadinessStore } from '@/stores/readinessStore'
import { useRunStore, type FollowedRun } from '@/stores/runStore'

const store = useRunStore

// ── Start and resume ─────────────────────────────────────────────────────────

/** Start a run and follow it. Returns false, with the reason in the store, if it did not start. */
export const beginRun = (command: string, args: string) =>
  begin(async () => startRun(command, args, await getSplunkUser()))

export const beginResume = (runId: string) => begin(() => resumeRun(runId))

async function begin(send: () => Promise<RunStartResponse>): Promise<boolean> {
  if (store.getState().starting) return false
  store.getState().patch({ starting: true, startError: null })
  try {
    await useReadinessStore.getState().refresh()
    // The banner and the disabled buttons say why.
    if (useReadinessStore.getState().ready === false) return false
    store.getState().follow((await send()).run_id)
    return true
  } catch (err) {
    const checks = err instanceof GatewayError ? err.readyChecks : null
    if (checks) {
      useReadinessStore.getState().setNotReady(checks)
    } else if (err instanceof GatewayError && err.status === 409) {
      await explainRefusal(err)
    } else {
      store.getState().patch({ startError: { message: describeError(err), blockedBy: null } })
    }
    return false
  } finally {
    store.getState().patch({ starting: false })
  }
}

/** Another run is in the way. The user stays where they are, so nothing typed is lost. */
async function explainRefusal(refusal: GatewayError): Promise<void> {
  const blockedBy = await getActiveRun().catch(() => null)
  store.getState().patch({
    startError: {
      message: blockedBy ? 'Your build was not started because another one is running.' : refusal.message,
      blockedBy,
    },
  })
}

// ── Stop ─────────────────────────────────────────────────────────────────────

export async function stopRun(runId: string): Promise<void> {
  const { patchRun } = store.getState()
  patchRun(runId, { stopping: true, stopError: null })
  try {
    await cancelRun(runId)
  } catch (err) {
    if (store.getState().runs[runId]?.run.finished) return
    patchRun(runId, {
      stopping: false,
      stopError: `The build could not be stopped. ${describeError(err)} It may still be running.`,
    })
  }
}

// ── Save ─────────────────────────────────────────────────────────────────────

/** One id per tab, kept across reloads so a reloaded tab can renew its own claim. */
function tabId(): string {
  const key = 'ninja_client_id'
  const known = sessionStorage.getItem(key)
  if (known) return known
  // Splunk Web is often plain HTTP, where crypto.randomUUID does not exist.
  const id = sha256([...crypto.getRandomValues(new Uint32Array(4))].join('-')).slice(0, 16)
  sessionStorage.setItem(key, id)
  return id
}

const CLAIM_RETRY_MS = 15_000
const RESULT_WAIT_MS = 10_000

/**
 * Save the finished dashboard as the signed-in Splunk user and report the result.
 *
 * Only one tab may write. A refused tab waits for the other tab's result, and asks
 * again now and then because a claim lapses when the tab holding it is closed.
 */
export async function saveRun(runId: string): Promise<void> {
  const current = () => store.getState().runs[runId]
  const before = current()
  if (!before || before.saving !== 'idle') return
  const patch = (change: Partial<FollowedRun>) => store.getState().patchRun(runId, change)
  const settled = () => {
    const now = current()?.run
    return !now || now.saveResult !== before.run.saveResult || now.finished !== before.run.finished
  }
  patch({ saving: 'writing', saveError: null })

  let error: string | null = null
  let reported = false
  try {
    while (!(await claimSave(runId, tabId()))) {
      patch({ saving: 'waiting', streaming: true })
      await until(settled, CLAIM_RETRY_MS)
      if (settled()) return
    }
    patch({ saving: 'writing' })
    const report = await saveToSplunk(await getArtifact(runId))
    error = report.error
    try {
      await reportSave(runId, tabId(), report)
      reported = true
      const logged = () => {
        const result = current()?.run.saveResult
        return report.ok ? result?.ok === true : result !== before.run.saveResult
      }
      // The stream of an ended run is closed. Open it only now that there is something
      // to read: the gateway closes it at once otherwise, and the browser takes seconds
      // to try again.
      if (!logged()) {
        patch({ streaming: true })
        await until(logged, RESULT_WAIT_MS)
      }
    } catch (err) {
      if (report.ok) error = `The dashboard is in Splunk, but the gateway could not be told. ${describeError(err)}`
    }
  } catch (err) {
    error = describeError(err)
  } finally {
    patch({ saving: 'idle', saveError: error })
    // Nothing more comes for an ended run when the gateway never heard of this attempt.
    if (!reported && current()?.run.finished) patch({ streaming: false })
  }
}

/** Wait for `condition`, at most `ms`. */
function until(condition: () => boolean, ms: number): Promise<void> {
  return new Promise((resolve) => {
    const finish = () => {
      clearTimeout(timer)
      unsubscribe()
      resolve()
    }
    const timer = setTimeout(finish, ms)
    const unsubscribe = store.subscribe(() => {
      if (condition()) finish()
    })
  })
}

import { useEffect } from 'react'
import { saveRun } from '@/lib/runActions'
import { useRunStore } from '@/stores/runStore'

/**
 * Save the dashboard as soon as the run has one.
 *
 * Only the first attempt is automatic. Once a result is in the log, saving again
 * is the user's choice. So is saving a dashboard that was finished while the user
 * was stopping the build.
 */
export function useAutoSave(runId: string): void {
  const waitingForSave = useRunStore((s) => {
    const followed = s.runs[runId]
    if (!followed || followed.stopping) return false
    const { artifact, saveResult, finished, lastSeq } = followed.run
    return artifact != null && saveResult == null && finished == null && lastSeq >= followed.replayUntil
  })

  useEffect(() => {
    if (waitingForSave) void saveRun(runId)
  }, [runId, waitingForSave])
}

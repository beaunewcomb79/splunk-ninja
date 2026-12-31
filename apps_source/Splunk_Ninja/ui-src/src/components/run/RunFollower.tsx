import { useAutoSave } from '@/hooks/useAutoSave'
import { useRunStream } from '@/hooks/useRunStream'

/** Keeps one run up to date and saves its dashboard. Draws nothing. */
export function RunFollower({ runId }: { runId: string }) {
  useRunStream(runId)
  useAutoSave(runId)
  return null
}

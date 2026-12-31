import { useEffect, useState } from 'react'
import { listRuns } from '@/lib/gateway'
import type { RunSummary } from '@/lib/runEvents'
import { useRunStore } from '@/stores/runStore'

/** What is left to do about a run, or null when it is over and done with. */
function describe(run: RunSummary): { problem: string; action: string } | null {
  if (run.status === 'running') return { problem: 'is being built.', action: 'Show the build' }
  if (run.status === 'paused') return { problem: 'is waiting for your answer.', action: 'Show the build' }
  // A run whose save failed stays open for a while before it ends as not_saved.
  if (run.status === 'saving' || run.outcome === 'not_saved') {
    return { problem: 'was built but not saved to Splunk.', action: 'Open it to save' }
  }
  if (run.outcome === 'interrupted') {
    return { problem: 'was interrupted.', action: run.can_resume ? 'Open it to resume' : 'Open it' }
  }
  return null
}

/** The last run, when it still goes on or ended in a way the user should know about. */
export function UnfinishedRunNotice() {
  const follow = useRunStore((s) => s.follow)
  const [last, setLast] = useState<RunSummary | null>(null)

  useEffect(() => {
    listRuns(1).then((runs) => setLast(runs[0] ?? null)).catch(() => {
      // Only a convenience; the Logs page lists every run.
    })
  }, [])

  const notice = last && describe(last)
  if (!notice) return null

  return (
    <div className="surface rounded-md mt-[12px] px-[16px] py-[10px] flex items-center justify-between gap-[16px] text-[14px]">
      <p className="text-foreground min-w-0">{last.title} {notice.problem}</p>
      <button type="button" onClick={() => follow(last.run_id, last)} className="shrink-0 text-[var(--color-link-blue)] hover:underline">
        {notice.action}
      </button>
    </div>
  )
}

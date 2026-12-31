import { useLocation, useNavigate } from 'react-router-dom'
import { runningStage } from '@/lib/runState'
import { isRunActive, needsSave, useRunStore, type FollowedRun } from '@/stores/runStore'

/** For every followed run that is not on screen, a line that says how it goes and leads to it. */
export function RunningNotice() {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const { runs, shownId, follow } = useRunStore()
  const onScreen = pathname === '/dashboards' ? shownId : null

  return Object.values(runs)
    .filter((r) => r.runId !== onScreen && (isRunActive(r) || needsSave(r)))
    .map((r) => {
      const { text, detail, action } = describe(r)
      return (
        <div key={r.runId} className="surface rounded-md mb-[20px] px-[16px] py-[10px] flex items-center justify-between gap-[16px] text-[14px]">
          <p className="text-foreground min-w-0 truncate">
            {text}
            {detail && <span className="text-muted-foreground"> · {detail}</span>}
          </p>
          <button
            type="button"
            onClick={() => {
              follow(r.runId)
              navigate('/dashboards')
            }}
            className="shrink-0 text-[var(--color-link-blue)] hover:underline"
          >
            {action}
          </button>
        </div>
      )
    })
}

function describe(r: FollowedRun): { text: string; detail?: string; action: string } {
  const title = r.run.started?.title ?? 'a dashboard'
  if (needsSave(r)) {
    return { text: `${r.run.started?.title ?? 'A dashboard'} could not be saved to Splunk.`, action: 'Open it to save' }
  }
  if (r.run.artifact) return { text: `Saving ${title} to Splunk`, action: 'Show the build' }
  return {
    text: `Building ${title}`,
    detail: r.run.question ? 'It is waiting for your answer.' : runningStage(r.run)?.label,
    action: 'Show the build',
  }
}

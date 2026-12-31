import { ArrowLeft } from 'lucide-react'
import { LogPanel } from '@/components/dashboard/LogPanel'
import { PipelineStages } from '@/components/pipeline/PipelineStages'
import { QuestionDialog } from '@/components/run/QuestionDialog'
import { RunOutcome } from '@/components/run/RunOutcome'
import { StartErrorNote } from '@/components/run/StartErrorNote'
import { StopBuild } from '@/components/run/StopBuild'
import { useNow } from '@/hooks/useNow'
import { formatCost, formatElapsed } from '@/lib/format'
import { runCost, runElapsedMs } from '@/lib/runState'
import { useGatewayStore } from '@/stores/gatewayStore'
import { isRunActive, needsSave, useRunStore, type FollowedRun } from '@/stores/runStore'

/** One run, exactly as its event log tells it. */
export function RunView({ followed }: { followed: FollowedRun }) {
  const { runId, run, stream, stopping, stopError } = followed
  const leave = useRunStore((s) => s.leave)
  // Leaving this run goes to the other one this tab follows, if there is one.
  const other = useRunStore((s) => Object.values(s.runs).find((r) => r.runId !== runId))
  const clockOffsetMs = useRunStore((s) => s.clockOffsetMs)
  const tokenRefused = useGatewayStore((s) => s.tokenRefused)
  const active = isRunActive(followed)
  // A failed save keeps the run open on the gateway, but must not hold the user here.
  const canLeave = !active || needsSave(followed)
  const nowMs = useNow(active) - clockOffsetMs
  const cost = formatCost(runCost(run))
  const earlierCost = formatCost(run.started?.prior?.usage?.cost_usd)

  return (
    <div className="flex flex-col gap-[16px]">
      {canLeave && (
        <button
          type="button"
          onClick={() => leave(runId)}
          className="flex items-center gap-[5px] w-fit text-[14px] text-muted-foreground hover:text-foreground transition-colors"
        >
          <ArrowLeft size={16} aria-hidden="true" />
          {other ? `Back to ${other.run.started?.title ?? 'the other build'}` : 'Back to dashboards'}
        </button>
      )}

      <StartErrorNote />

      <header className="flex items-start justify-between gap-[32px]">
        <div className="min-w-0">
          <h1 className="!text-[22px] !font-semibold text-foreground leading-[1.25]">
            {run.started?.title ?? 'Opening the build'}
          </h1>
          {run.started?.prompt && (
            <p className="mt-[4px] text-[14px] text-muted-foreground line-clamp-2">{run.started.prompt}</p>
          )}
        </div>
        <div className="flex items-start gap-[28px] shrink-0">
          <dl className="flex gap-[28px]">
            <Figure label="Elapsed" value={formatElapsed(runElapsedMs(run, nowMs))} />
            {cost && <Figure label={run.finished ? 'Cost' : 'Cost so far'} value={cost} />}
            {earlierCost && <Figure label="Earlier run" value={earlierCost} />}
          </dl>
          {active && !run.artifact && <StopBuild runId={runId} stopping={stopping} />}
        </div>
      </header>

      {stream === 'down' && !tokenRefused && (
        <p role="status" className="text-[14px] text-amber-300">
          Reconnecting to the gateway. The build may be going on without this page.
        </p>
      )}
      {stream === 'lost' && (
        <p role="alert" className="text-[14px] text-red-300">The gateway does not have this build any more.</p>
      )}
      {stopError && <p role="alert" className="text-[14px] text-red-300">{stopError}</p>}

      {run.stages.length > 0 && <PipelineStages run={run} nowMs={nowMs} />}
      <RunOutcome followed={followed} />
      {run.stages.length > 0 && <LogPanel stages={run.stages} />}

      {run.question && <QuestionDialog key={run.question.question_id} event={run.question} followed={followed} />}
    </div>
  )
}

function Figure({ label, value }: { label: string; value: string | null }) {
  if (!value) return null
  return (
    <div className="text-right">
      <dt className="text-[13px] !font-normal text-muted-foreground">{label}</dt>
      <dd className="text-[20px] font-semibold text-foreground tabular-nums leading-[1.3]">{value}</dd>
    </div>
  )
}

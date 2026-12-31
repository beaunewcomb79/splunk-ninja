import { AlertTriangle, Check, CircleDashed, Loader2, Minus, Square, X } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { formatCost, formatElapsed } from '@/lib/format'
import { currentActivity, runningStage, stageElapsedMs } from '@/lib/runState'
import type { Milestone, RunState, StageState, StageStatus } from '@/lib/runState'

const STATUS: Record<StageStatus, { label: string; icon: LucideIcon; color: string }> = {
  pending: { label: 'Waiting', icon: CircleDashed, color: 'text-muted-foreground' },
  running: { label: 'Running', icon: Loader2, color: 'text-[var(--color-step-running)]' },
  done: { label: 'Done', icon: Check, color: 'text-[var(--color-step-complete)]' },
  failed: { label: 'Failed', icon: X, color: 'text-red-400' },
  stopped: { label: 'Stopped', icon: Square, color: 'text-muted-foreground' },
  skipped: { label: 'Skipped', icon: Minus, color: 'text-muted-foreground' },
  carried: { label: 'Done earlier', icon: Check, color: 'text-[var(--color-step-complete)]' },
}

const MILESTONE: Record<Milestone['state'], { icon: LucideIcon; color: string }> = {
  ok: { icon: Check, color: 'text-[var(--color-step-complete)]' },
  warn: { icon: AlertTriangle, color: 'text-amber-400' },
  error: { icon: X, color: 'text-red-400' },
}

interface PipelineStagesProps {
  run: RunState
  nowMs: number
}

/** One column per stage, in the order the gateway sent, and what is happening now. */
export function PipelineStages({ run, nowMs }: PipelineStagesProps) {
  return (
    <section aria-label="Build stages" className="surface rounded-lg overflow-hidden">
      <ol className="grid grid-cols-[repeat(auto-fit,minmax(190px,1fr))] divide-x divide-white/10">
        {run.stages.map((stage) => (
          <StageColumn key={stage.key} stage={stage} nowMs={nowMs} runEnded={run.finished != null} />
        ))}
      </ol>
      <NowLine run={run} />
    </section>
  )
}

function statusLabel(stage: StageState, runEnded: boolean): string {
  if (stage.status === 'pending' && runEnded) return 'Not run'
  if (stage.status === 'done' && stage.validation?.ok) return 'Validated'
  return STATUS[stage.status].label
}

function StageColumn({ stage, nowMs, runEnded }: { stage: StageState; nowMs: number; runEnded: boolean }) {
  const status = STATUS[stage.status]
  const label = statusLabel(stage, runEnded)
  const elapsed = formatElapsed(stageElapsedMs(stage, nowMs))
  const cost = formatCost(stage.costUsd)
  const idle = stage.status === 'pending' || stage.status === 'skipped'

  return (
    <li
      className={[
        'min-w-0 p-[16px] flex flex-col gap-[10px]',
        stage.status === 'running' ? 'bg-white/[0.04]' : '',
      ].join(' ')}
    >
      <div className="flex items-start justify-between gap-[8px]">
        <h3 className={`!text-[15px] !font-semibold ${idle ? 'text-muted-foreground' : 'text-foreground'}`}>
          {stage.label}
        </h3>
        <span className={`flex items-center gap-[5px] text-[13px] whitespace-nowrap ${status.color}`}>
          <status.icon size={14} className={stage.status === 'running' ? 'animate-spin' : ''} aria-hidden="true" />
          {label}
        </span>
      </div>

      {idle ? (
        <p className="text-[13px] text-muted-foreground">
          {stage.skipReason ?? stage.description}
        </p>
      ) : (
        <>
          <div className="flex flex-col gap-[2px] text-[13px] text-muted-foreground">
            <span className={stage.model ? 'font-mono text-[12px] truncate' : ''} title={stage.model ?? undefined}>
              {stage.model ?? 'No AI model'}
            </span>
            <span className="tabular-nums">
              {[elapsed, cost, stage.attempt > 1 ? `attempt ${stage.attempt}` : null].filter(Boolean).join(' · ')}
            </span>
          </div>

          {stage.milestones.length > 0 && (
            <ul className="flex flex-col gap-[6px]">
              {stage.milestones.map((m) => <MilestoneItem key={m.key} milestone={m} />)}
            </ul>
          )}

          <StageNotes stage={stage} />
        </>
      )}
    </li>
  )
}

function MilestoneItem({ milestone }: { milestone: Milestone }) {
  const { icon: Icon, color } = MILESTONE[milestone.state]
  return (
    <li className="flex items-start gap-[7px] text-[13px] text-foreground leading-[1.4]">
      <Icon size={14} className={`${color} shrink-0 mt-[2px]`} aria-hidden="true" />
      <span className="min-w-0 break-words">
        {milestone.label}
        {milestone.detail && <span className="block text-[12px] text-muted-foreground">{milestone.detail}</span>}
      </span>
    </li>
  )
}

function StageNotes({ stage }: { stage: StageState }) {
  const { validation } = stage
  const showReason = stage.reason && stage.status !== 'done'

  return (
    <>
      {validation && !validation.ok && (
        <div className="text-[13px] text-red-300">
          <p>Validation found {validation.errors.length} {validation.errors.length === 1 ? 'error' : 'errors'}</p>
          {validation.errors.slice(0, 3).map((e) => (
            <p key={e} className="text-[12px] text-muted-foreground break-words">{e}</p>
          ))}
        </div>
      )}
      {showReason && <p className="text-[13px] text-red-300 break-words">{stage.reason}</p>}
      {stage.keptPrevious && (
        <p className="text-[13px] text-amber-300">The last valid version was kept.</p>
      )}
    </>
  )
}

/** The running stage's current activity, on one line that stays in place. */
function NowLine({ run }: { run: RunState }) {
  const stage = runningStage(run)
  if (!stage || run.finished) return null
  const activity = currentActivity(run)

  return (
    <p className="border-t border-white/10 px-[16px] py-[10px] text-[14px] text-foreground truncate" aria-live="polite">
      <span className="text-muted-foreground">{stage.label}: </span>
      {run.question ? 'Waiting for your answer' : (activity?.message || stage.description)}
    </p>
  )
}

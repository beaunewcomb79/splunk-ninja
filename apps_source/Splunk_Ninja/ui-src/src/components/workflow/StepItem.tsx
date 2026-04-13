import { Badge } from '@/components/ui/badge'
import type { StepState, StepStatus } from '@/stores/workflowStore'

interface StepItemProps {
  step: StepState
}

const DOT_COLOR: Record<StepStatus, string> = {
  idle: 'bg-[var(--color-step-idle)]',
  running: 'bg-[var(--color-step-running)] animate-health-pulse',
  complete: 'bg-[var(--color-step-complete)]',
  error: 'bg-[var(--color-step-error)]',
}

const BADGE_CLASS: Record<StepStatus, string> = {
  idle: 'bg-secondary text-[var(--color-step-idle)] border-border',
  running: 'bg-[var(--color-step-running)]/10 text-[var(--color-step-running)] border-[var(--color-step-running)]/30',
  complete: 'bg-[var(--color-step-complete)]/10 text-[var(--color-step-complete)] border-[var(--color-step-complete)]/30',
  error: 'bg-destructive/10 text-destructive border-destructive/30',
}

const BADGE_LABEL: Record<StepStatus, string> = {
  idle: 'Idle',
  running: 'Running',
  complete: 'Complete',
  error: 'Error',
}

export function StepItem({ step }: StepItemProps) {
  return (
    <div className="flex flex-col gap-[2px]">
      <div
        role="listitem"
        aria-label={`${step.name}: ${step.status}`}
        className="flex items-center gap-[8px] min-h-[36px]"
      >
        {/* Status dot */}
        <span
          className={[
            'inline-block h-2 w-2 shrink-0 rounded-full',
            DOT_COLOR[step.status],
          ].join(' ')}
          aria-hidden="true"
        />

        {/* Step name */}
        <span
          className={[
            'flex-1 text-[14px] leading-[1.5]',
            step.status === 'idle' ? 'text-[var(--color-step-idle)]' : 'text-foreground',
          ].join(' ')}
        >
          {step.name}
        </span>

        {/* Status badge */}
        <Badge
          className={[
            BADGE_CLASS[step.status],
            'text-[12px] h-[24px] px-[8px] border',
          ].join(' ')}
        >
          {BADGE_LABEL[step.status]}
        </Badge>
      </div>

      {/* Inline error message (WF-11) */}
      {step.status === 'error' && step.error && (
        <p className="text-[12px] text-destructive pl-[16px] leading-[1.4]">
          {step.error}
        </p>
      )}
    </div>
  )
}

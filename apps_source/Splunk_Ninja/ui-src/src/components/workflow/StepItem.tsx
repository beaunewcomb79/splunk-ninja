import { Badge } from '@/components/ui/badge'
import type { StepState, StepStatus } from '@/stores/workflowStore'

interface StepItemProps {
  step: StepState
}

const DOT_COLOR: Record<StepStatus, string> = {
  idle: 'bg-[#4A5560]',
  running: 'bg-[#D4891A] animate-health-pulse',
  complete: 'bg-[#3DA97C]',
  error: 'bg-[#C0392B]',
}

const BADGE_CLASS: Record<StepStatus, string> = {
  idle: 'bg-[#272E34] text-[#4A5560] border-[#2E373E]',
  running: 'bg-[#2C2010] text-[#D4891A] border-[#3A2E18]',
  complete: 'bg-[#102C1E] text-[#3DA97C] border-[#183A28]',
  error: 'bg-[#2C1010] text-[#C0392B] border-[#3A1818]',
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
            step.status === 'idle' ? 'text-[#4A5560]' : 'text-[#E8EEF2]',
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
        <p className="text-[12px] text-[#C0392B] pl-[16px] leading-[1.4]">
          {step.error}
        </p>
      )}
    </div>
  )
}

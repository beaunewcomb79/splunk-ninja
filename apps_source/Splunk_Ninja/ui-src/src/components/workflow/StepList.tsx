import { useWorkflowStore } from '@/stores/workflowStore'
import { StepItem } from './StepItem'

export function StepList() {
  const steps = useWorkflowStore((s) => s.steps)

  return (
    <div className="flex flex-col">
      <h2 className="text-[14px] font-semibold text-foreground mb-[8px]">Pipeline Steps</h2>
      <div role="list" className="flex flex-col gap-[4px]">
        {steps.map((step) => (
          <StepItem key={step.name} step={step} />
        ))}
      </div>
    </div>
  )
}

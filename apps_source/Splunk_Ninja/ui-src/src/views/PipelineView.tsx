import { PipelineDAG } from '@/components/pipeline/PipelineDAG'
import { WorkflowRunner } from '@/components/workflow/WorkflowRunner'
import { useThemeList } from '@/hooks/useThemeList'

export function PipelineView() {
  // Pre-cache themes so carousel is ready if Theme Builder asks a question (Pitfall 5)
  useThemeList()

  return (
    <div className="flex flex-col gap-[24px]">
      <PipelineDAG />
      <WorkflowRunner />
    </div>
  )
}

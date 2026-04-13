import { ScrollArea } from '@/components/ui/scroll-area'
import { useWorkflowStore } from '@/stores/workflowStore'
import { RunHistoryItem } from './RunHistoryItem'

export function RunHistory() {
  const runHistory = useWorkflowStore((s) => s.runHistory)

  return (
    <div className="w-[280px] flex flex-col">
      <h2 className="text-[14px] font-semibold text-foreground mb-[8px]">
        Recent Runs
      </h2>
      <ScrollArea className="flex-1">
        {runHistory.length === 0 ? (
          <p className="text-[14px] text-muted-foreground">
            No runs yet. Select a command and run a workflow to get started.
          </p>
        ) : (
          <div>
            {runHistory.map((run) => (
              <RunHistoryItem
                key={run._key ?? run.session_id}
                run={run}
              />
            ))}
          </div>
        )}
      </ScrollArea>
    </div>
  )
}

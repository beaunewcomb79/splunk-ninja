import { useWorkflowStore } from '@/stores/workflowStore'
import { ScrollArea } from '@/components/ui/scroll-area'
import { CommandItem } from './CommandItem'

export function CommandPalette() {
  const commands = useWorkflowStore((s) => s.commands)
  const selectedCommand = useWorkflowStore((s) => s.selectedCommand)
  const phase = useWorkflowStore((s) => s.phase)
  const selectCommand = useWorkflowStore((s) => s.selectCommand)

  const isDisabled = phase === 'running' || phase === 'paused'

  // Group commands by namespace
  const grouped = commands.reduce<Record<string, typeof commands>>((acc, cmd) => {
    if (!acc[cmd.namespace]) {
      acc[cmd.namespace] = []
    }
    acc[cmd.namespace].push(cmd)
    return acc
  }, {})

  return (
    <div className="flex flex-col gap-[8px]">
      <h2 className="text-[14px] font-semibold text-foreground">Dashboard Commands</h2>

      {commands.length === 0 ? (
        <p className="text-[14px] text-muted-foreground">
          No commands available. Check that the gateway is connected.
        </p>
      ) : (
        <ScrollArea className="max-h-[320px]">
          <div className="flex flex-col gap-[4px] pr-[4px]">
            {Object.entries(grouped).map(([namespace, cmds]) => (
              <div key={namespace} className="flex flex-col gap-[4px]">
                {cmds.map((cmd) => (
                  <CommandItem
                    key={cmd.name}
                    command={cmd}
                    isSelected={selectedCommand?.name === cmd.name}
                    isDisabled={isDisabled}
                    onSelect={selectCommand}
                  />
                ))}
              </div>
            ))}
          </div>
        </ScrollArea>
      )}
    </div>
  )
}

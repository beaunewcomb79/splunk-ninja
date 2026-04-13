import { Loader2 } from 'lucide-react'
import { Input } from '@/components/ui/input'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { useWorkflowStore } from '@/stores/workflowStore'

interface ArgumentInputProps {
  onRun: (command: string, args: string) => void
}

export function ArgumentInput({ onRun }: ArgumentInputProps) {
  const phase = useWorkflowStore((s) => s.phase)
  const argumentInput = useWorkflowStore((s) => s.argumentInput)
  const selectedCommand = useWorkflowStore((s) => s.selectedCommand)
  const setArguments = useWorkflowStore((s) => s.setArguments)

  const isRunning = phase === 'running'
  const isDisabled = argumentInput.trim() === '' || phase !== 'argument-input'

  function handleRun() {
    if (!isDisabled && selectedCommand) {
      onRun(selectedCommand.name, argumentInput)
    }
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'Enter' && !isDisabled) {
      handleRun()
    }
  }

  return (
    <div className="flex flex-col gap-[8px]">
      <div className="flex flex-col gap-[4px]">
        <Label
          htmlFor="argument-input"
          className="text-[12px] text-muted-foreground"
        >
          Arguments
        </Label>
        <Input
          id="argument-input"
          type="text"
          value={argumentInput}
          onChange={(e) => setArguments(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="e.g. Splunk usage stats for the last 7 days"
          className="glass-input border-border text-foreground font-mono text-[13px] placeholder:text-muted-foreground focus-visible:ring-1 focus-visible:ring-ring"
          disabled={phase !== 'argument-input'}
          aria-describedby="argument-helper"
        />
        <p
          id="argument-helper"
          className="text-[12px] text-[var(--color-step-idle)]"
        >
          Describe what you want the agent to build.
        </p>
      </div>

      <Button
        type="button"
        onClick={handleRun}
        disabled={isDisabled}
        className={[
          'bg-primary text-primary-foreground hover:bg-primary/80',
          'text-[14px] font-semibold',
          'focus-visible:ring-1 focus-visible:ring-ring',
          'disabled:opacity-50 disabled:cursor-not-allowed',
        ].join(' ')}
      >
        {isRunning ? (
          <span className="flex items-center gap-[6px]">
            <Loader2 className="h-4 w-4 animate-spin" />
            Running...
          </span>
        ) : (
          'Run Workflow'
        )}
      </Button>
    </div>
  )
}

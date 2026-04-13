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
          className="text-[12px] text-[#8A9BA8]"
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
          className="bg-[#272E34] border-[#2E373E] text-[#E8EEF2] font-mono text-[13px] placeholder:text-[#4A5560] focus-visible:border-[#62929E]"
          disabled={phase !== 'argument-input'}
          aria-describedby="argument-helper"
        />
        <p
          id="argument-helper"
          className="text-[12px] text-[#4A5560]"
        >
          Describe what you want the agent to build.
        </p>
      </div>

      <Button
        type="button"
        onClick={handleRun}
        disabled={isDisabled}
        className={[
          'bg-[#62929E] text-[#141A1E] hover:bg-[#85B0BB]',
          'text-[14px] font-semibold',
          'focus-visible:outline-2 focus-visible:outline-[#62929E] focus-visible:outline-offset-2',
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

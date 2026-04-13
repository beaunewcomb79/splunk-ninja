import type { CommandMeta } from '@/stores/workflowStore'

interface CommandItemProps {
  command: CommandMeta
  isSelected: boolean
  isDisabled: boolean
  onSelect: (cmd: CommandMeta) => void
}

export function CommandItem({ command, isSelected, isDisabled, onSelect }: CommandItemProps) {
  function handleClick() {
    if (!isDisabled) {
      onSelect(command)
    }
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLButtonElement>) {
    if (!isDisabled && (e.key === 'Enter' || e.key === ' ')) {
      e.preventDefault()
      onSelect(command)
    }
  }

  return (
    <button
      type="button"
      onClick={handleClick}
      onKeyDown={handleKeyDown}
      disabled={isDisabled}
      aria-pressed={isSelected}
      aria-label={`${command.name}: ${command.description}`}
      className={[
        'w-full text-left px-[16px] py-[12px] min-h-[48px]',
        'flex items-start gap-[8px] rounded-md transition-colors',
        'border focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring',
        isSelected
          ? 'bg-sidebar-accent border-l-[3px] border-l-sidebar-primary border-t-border border-r-border border-b-border'
          : 'bg-sidebar-accent/30 border-border hover:bg-sidebar-accent',
        isDisabled ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer',
      ].join(' ')}
    >
      <div className="flex flex-col gap-[2px] min-w-0">
        <div className="flex items-baseline gap-[4px]">
          <span className="text-[12px] text-[var(--color-step-idle)] shrink-0">{command.namespace}:</span>
          <span className="text-[14px] font-semibold text-foreground truncate">{command.slug}</span>
        </div>
        <span className="text-[14px] text-muted-foreground leading-[1.4] text-left">{command.description}</span>
      </div>
    </button>
  )
}

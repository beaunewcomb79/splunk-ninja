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
        'border focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#62929E] focus-visible:outline-offset-2',
        isSelected
          ? 'bg-[#272E34] border-l-[3px] border-l-[#62929E] border-t-[#2E373E] border-r-[#2E373E] border-b-[#2E373E]'
          : 'bg-[#1E2428] border-[#2E373E] hover:bg-[#272E34]',
        isDisabled ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer',
      ].join(' ')}
    >
      <div className="flex flex-col gap-[2px] min-w-0">
        <div className="flex items-baseline gap-[4px]">
          <span className="text-[12px] text-[#4A5560] shrink-0">{command.namespace}:</span>
          <span className="text-[14px] font-semibold text-[#E8EEF2] truncate">{command.slug}</span>
        </div>
        <span className="text-[14px] text-[#8A9BA8] leading-[1.4] text-left">{command.description}</span>
      </div>
    </button>
  )
}

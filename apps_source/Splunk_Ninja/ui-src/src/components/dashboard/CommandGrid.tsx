import type { CommandMeta } from '@/stores/workflowStore'
import { CommandCard } from './CommandCard'

// ── Types ────────────────────────────────────────────────────────────────────

interface CommandGridProps {
  commands: CommandMeta[]
  onSelect: (cmd: CommandMeta) => void
  disabled?: boolean
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Responsive CSS Grid of CommandCard items.
 * Uses inline style for gridTemplateColumns because Tailwind v4 has no built-in
 * utility for repeat(auto-fill, minmax(180px, 1fr)) — per RESEARCH.md Pattern 2.
 *
 * Per UI-SPEC CommandGrid Layout:
 * - grid-template-columns: repeat(auto-fill, minmax(180px, 1fr))
 * - gap: 16px
 * - Full width within page content area (no max-width constraint)
 *
 * Empty state shows when commands.length === 0 per UI-SPEC Copywriting Contract.
 */
export function CommandGrid({ commands, onSelect, disabled = false }: CommandGridProps) {
  if (commands.length === 0) {
    return (
      <p className="text-[14px] text-muted-foreground">
        No commands available. Check the gateway connection in Settings.
      </p>
    )
  }

  return (
    <div
      className="grid gap-[16px]"
      style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))' }}
    >
      {commands.map((cmd) => (
        <CommandCard
          key={cmd.name}
          command={cmd}
          onClick={() => onSelect(cmd)}
          disabled={disabled}
        />
      ))}
    </div>
  )
}

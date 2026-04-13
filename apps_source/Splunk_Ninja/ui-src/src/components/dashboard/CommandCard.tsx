import { PlusCircle, RefreshCw, Rocket, ShieldCheck, Wrench, Palette, Download, Eye, Hammer, Search, Terminal } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { CommandMeta } from '@/stores/workflowStore'

// ── Types ────────────────────────────────────────────────────────────────────

interface CommandCardProps {
  command: CommandMeta
  onClick: () => void
  disabled?: boolean
}

// ── Icon Map (per UI-SPEC Command Icon Map) ──────────────────────────────────

const COMMAND_ICONS: Record<string, LucideIcon> = {
  create: PlusCircle,
  update: RefreshCw,
  deploy: Rocket,
  validate: ShieldCheck,
  optimize: Wrench,
  theme: Palette,
  pull: Download,
  review: Eye,
  fix: Hammer,
  browse: Search,
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Single command rendered as a glass card with Lucide icon, stripped slug label,
 * and description. Used inside CommandGrid.
 *
 * Per UI-SPEC CommandCard Visual Specification:
 * - Container: .glass-panel rounded-lg p-[16px]
 * - Icon: 20px, text-muted-foreground
 * - Label: command.slug (stripped — last segment after final ':'), 14px semibold
 * - Description: 14px muted, max 2 lines with line-clamp-2
 */
export function CommandCard({ command, onClick, disabled = false }: CommandCardProps) {
  const Icon: LucideIcon = COMMAND_ICONS[command.slug] ?? Terminal

  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className={[
        'glass-panel rounded-lg p-[16px] text-left w-full border border-border',
        'cursor-pointer hover:border-[var(--color-link-blue)] transition-colors duration-200',
        'focus-visible:ring-1 focus-visible:ring-ring',
        disabled ? 'opacity-50 cursor-not-allowed pointer-events-none' : '',
      ]
        .filter(Boolean)
        .join(' ')}
    >
      <div className="flex flex-col gap-[4px]">
        {/* Icon + slug label row */}
        <div className="flex items-center gap-[8px]">
          <Icon size={20} className="text-muted-foreground" aria-hidden="true" />
          <span className="text-[14px] font-semibold text-foreground">{command.slug}</span>
        </div>

        {/* Description */}
        <p className="text-[14px] text-muted-foreground line-clamp-2">{command.description}</p>
      </div>
    </button>
  )
}

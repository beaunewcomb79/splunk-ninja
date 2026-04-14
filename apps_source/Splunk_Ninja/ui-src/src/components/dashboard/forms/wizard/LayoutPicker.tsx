import { LayoutGrid, LayoutDashboard } from 'lucide-react'

// ── Types ────────────────────────────────────────────────────────────────────

interface LayoutPickerProps {
  value: 'grid' | 'absolute'
  onChange: (layout: 'grid' | 'absolute') => void
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Visual card selector for choosing dashboard layout type.
 * Renders Grid and Absolute as clickable radio cards with icons and descriptions.
 *
 * WIZ-09: Layout picker — Grid and Absolute options with visual previews.
 * Default value 'absolute' is set by the parent CreateWizard.
 */
export function LayoutPicker({ value, onChange }: LayoutPickerProps) {
  return (
    <div
      role="radiogroup"
      aria-label="Layout style"
      className="grid grid-cols-2 gap-[12px]"
    >
      {/* Grid card */}
      <button
        type="button"
        role="radio"
        aria-checked={value === 'grid'}
        onClick={() => onChange('grid')}
        className={[
          'glass-panel border border-border rounded-lg p-[16px]',
          'flex flex-col items-center gap-[8px] text-center',
          'cursor-pointer transition-all duration-200',
          'focus-visible:ring-1 focus-visible:ring-ring outline-none',
          value === 'grid'
            ? 'ring-2 ring-primary bg-primary/10 border-primary/40'
            : 'hover:border-primary/30 hover:bg-white/[0.02]',
        ].join(' ')}
      >
        <LayoutGrid
          size={28}
          aria-hidden="true"
          className={value === 'grid' ? 'text-primary' : 'text-muted-foreground'}
        />
        <span className="text-[14px] font-semibold text-foreground">Grid</span>
        <span className="text-[12px] text-muted-foreground">
          Responsive columns that reflow on different screen sizes
        </span>
      </button>

      {/* Absolute card */}
      <button
        type="button"
        role="radio"
        aria-checked={value === 'absolute'}
        onClick={() => onChange('absolute')}
        className={[
          'glass-panel border border-border rounded-lg p-[16px]',
          'flex flex-col items-center gap-[8px] text-center',
          'cursor-pointer transition-all duration-200',
          'focus-visible:ring-1 focus-visible:ring-ring outline-none',
          value === 'absolute'
            ? 'ring-2 ring-primary bg-primary/10 border-primary/40'
            : 'hover:border-primary/30 hover:bg-white/[0.02]',
        ].join(' ')}
      >
        <LayoutDashboard
          size={28}
          aria-hidden="true"
          className={value === 'absolute' ? 'text-primary' : 'text-muted-foreground'}
        />
        <span className="text-[14px] font-semibold text-foreground">Absolute</span>
        <span className="text-[12px] text-muted-foreground">
          Pixel-perfect positioning for executive dashboards
        </span>
      </button>
    </div>
  )
}

import { Ban } from 'lucide-react'
import { MiniDashPreview } from '@/components/themes/MiniDashPreview'
import type { ThemeData } from '@/stores/workflowStore'

// ── Types ────────────────────────────────────────────────────────────────────

interface ThemePickerProps {
  themes: ThemeData[]            // from workflowStore.themeList
  value: string | null           // selected theme name, null = None
  onChange: (themeName: string | null) => void
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * CSS Grid of selectable theme thumbnail cards for the wizard's Theme step.
 * First card is always "None" (null value). Remaining cards render actual theme
 * colors via MiniDashPreview (React.memo'd in Plan 01 to prevent re-render lag).
 *
 * WIZ-06: Grid of MiniDashPreview thumbnails showing actual theme colors.
 * WIZ-07: "None" card as the first selectable option.
 * WIZ-08: Accent ring-2 ring-primary on the selected card.
 */
export function ThemePicker({ themes, value, onChange }: ThemePickerProps) {
  return (
    <div className="flex flex-col gap-[8px]">
      <label className="text-[14px] font-semibold text-foreground">Choose a theme</label>
      <p className="text-[12px] text-muted-foreground">
        Select a color theme for your dashboard, or choose None for default styling.
      </p>

      {/* Scrollable container — prevents grid pushing nav buttons off-screen */}
      <div className="max-h-[400px] overflow-y-auto pr-[4px]">
        <div
          role="radiogroup"
          aria-label="Theme selection"
          className="grid grid-cols-2 sm:grid-cols-3 gap-[12px]"
        >
          {/* None card — always first */}
          <button
            type="button"
            role="radio"
            aria-checked={value === null}
            onClick={() => onChange(null)}
            className={[
              'glass-panel border border-border rounded-lg',
              'flex flex-col items-center justify-center gap-[4px]',
              'cursor-pointer transition-all duration-200',
              'focus-visible:ring-1 focus-visible:ring-ring outline-none',
              'min-h-[180px] p-[16px] text-center',
              value === null
                ? 'ring-2 ring-primary bg-primary/10 border-primary/40'
                : 'hover:border-primary/30 hover:bg-white/[0.02]',
            ].join(' ')}
          >
            <Ban
              size={28}
              aria-hidden="true"
              className={value === null ? 'text-primary' : 'text-muted-foreground'}
            />
            <span className="text-[13px] font-semibold text-foreground">None</span>
            <span className="text-[11px] text-muted-foreground">No theme applied</span>
          </button>

          {/* Theme cards */}
          {themes.map((theme) => {
            const isSelected = value === theme.name
            return (
              <button
                key={theme.name}
                type="button"
                role="radio"
                aria-checked={isSelected}
                onClick={() => onChange(theme.name)}
                className={[
                  'glass-panel border border-border rounded-lg p-[8px]',
                  'flex flex-col gap-[4px]',
                  'cursor-pointer transition-all duration-200',
                  'focus-visible:ring-1 focus-visible:ring-ring outline-none',
                  isSelected
                    ? 'ring-2 ring-primary bg-primary/10 border-primary/40'
                    : 'hover:border-primary/30 hover:bg-white/[0.02]',
                ].join(' ')}
              >
                {/* MiniDashPreview fills the card */}
                <MiniDashPreview theme={theme} />

                {/* Theme name below preview */}
                <span
                  className="px-[8px] pb-[8px] text-[12px] text-foreground overflow-hidden text-ellipsis whitespace-nowrap"
                >
                  {theme.name}
                </span>
              </button>
            )
          })}
        </div>
      </div>
    </div>
  )
}

import { useState, useMemo } from 'react'
import { Ban } from 'lucide-react'
import { ThemeScrollStrip } from '@/components/themes/ThemeScrollStrip'
import { ThemeMetaPanel } from '@/components/themes/ThemeMetaPanel'
import type { ThemeData } from '@/stores/workflowStore'

// ── Types ────────────────────────────────────────────────────────────────────

interface ThemePickerProps {
  themes: ThemeData[]
  value: string | null         // selected theme name, null = None
  onChange: (themeId: string | null) => void
}

// ── Fake "None" theme for the carousel ──────────────────────────────────────

const NONE_THEME: ThemeData = {
  id: 'none',
  name: 'None',
  description: 'No theme, default styling',
  seriesColors: ['#555555', '#666666', '#777777', '#888888'],
  status: {},
  backgrounds: { dashboard: '#1a1a1a' },
  text: { default: '#cccccc' },
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Theme step using the horizontal scroll carousel (ThemeScrollStrip).
 * "None" is the first item. Selected theme shows metadata below.
 *
 * WIZ-06: Carousel of theme previews showing actual colors.
 * WIZ-07: "None" as the first selectable option.
 * WIZ-08: Visual highlight on selected theme (handled by ThemeScrollStrip).
 */
export function ThemePicker({ themes, value, onChange }: ThemePickerProps) {
  // Prepend "None" to the theme list
  const allThemes = useMemo(() => [NONE_THEME, ...themes], [themes])

  // Find selected index — 0 = None, 1+ = real themes
  // Both `null` (legacy) and `'none'` (new sentinel — FORM-03) map to index 0 (NONE_THEME card)
  const selectedIndex = (value === null || value === 'none')
    ? 0
    : allThemes.findIndex((t) => t.id === value)

  const [viewIndex, setViewIndex] = useState(selectedIndex >= 0 ? selectedIndex : 0)

  function handleSelect(index: number) {
    setViewIndex(index)
    const theme = allThemes[index]
    // FORM-03: emit the string 'none' (not null) so CreateWizard.buildFinalArgs()
    // appends `--theme none` in CLI args — the agent treats 'none' as the
    // explicit "no theme" resolution and will NOT re-prompt mid-build.
    onChange(theme === NONE_THEME ? 'none' : theme.id)
  }

  const selectedTheme = allThemes[viewIndex] ?? NONE_THEME

  return (
    <div className="flex flex-col gap-[16px]">
      <div>
        <label className="text-[14px] font-semibold text-foreground">Choose a Theme</label>
        <p className="text-[12px] text-muted-foreground mt-[4px]">
          Scroll through themes and select one, or pick None for default styling.
        </p>
      </div>

      {/* Carousel */}
      <ThemeScrollStrip
        themes={allThemes}
        selectedIndex={viewIndex}
        onSelect={handleSelect}
      />

      {/* Metadata panel for the selected theme */}
      {selectedTheme !== NONE_THEME ? (
        <ThemeMetaPanel theme={selectedTheme} />
      ) : (
        <div className="glass-panel rounded-lg p-[16px] flex items-center gap-[8px]">
          <Ban size={16} className="text-muted-foreground" />
          <span className="text-[14px] text-muted-foreground">No theme will be applied. The dashboard uses Splunk's default styling.</span>
        </div>
      )}
    </div>
  )
}

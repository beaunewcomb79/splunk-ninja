import type { ThemeData } from '@/stores/workflowStore'
import { PaletteSwatch } from './PaletteSwatch'
import { MiniDashPreview } from './MiniDashPreview'

interface ThemeCardProps {
  theme: ThemeData
  isCenter: boolean
  isSelected: boolean
  onSelect: (name: string) => void
}

/**
 * Single theme card for the scroll strip (and legacy 3D carousel via CarouselInline).
 * Shows palette swatches (series + status colors), a mini dashboard preview,
 * and the theme name. Enlarged to 340x420 with glass-panel styling.
 * The "Select Theme" button has been removed — selection is handled by the
 * scroll strip (centering a card selects it).
 */
export function ThemeCard({ theme, isCenter: _isCenter, isSelected, onSelect: _onSelect }: ThemeCardProps) {
  return (
    <div
      role="option"
      aria-selected={isSelected}
      className="glass-panel"
      style={{
        width: 340,
        height: 420,
        borderRadius: 10,
        padding: 16,
        overflow: 'hidden',
        display: 'flex',
        flexDirection: 'column',
        gap: 10,
        boxSizing: 'border-box',
        flexShrink: 0,
        ...(isSelected ? { border: '2px solid var(--primary)' } : {}),
      }}
    >
      {/* Palette swatches — series[0:6] + status colors */}
      <PaletteSwatch
        seriesColors={theme.seriesColors}
        statusColors={theme.status}
      />

      {/* Mini dashboard preview — fills available space */}
      <div style={{ flex: 1, minHeight: 0 }}>
        <MiniDashPreview theme={theme} />
      </div>

      {/* Theme name */}
      <div
        className="text-foreground"
        style={{
          fontSize: 14,
          fontWeight: 400,
          whiteSpace: 'nowrap',
          overflow: 'hidden',
          textOverflow: 'ellipsis',
        }}
      >
        {theme.name}
      </div>
    </div>
  )
}

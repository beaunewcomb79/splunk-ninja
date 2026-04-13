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
 * Single theme card in the 3D carousel.
 * Shows palette swatches (series + status colors), a mini dashboard preview,
 * the theme name, and a "Select Theme" button (only visible when center card).
 */
export function ThemeCard({ theme, isCenter, isSelected, onSelect }: ThemeCardProps) {
  const borderColor = isSelected ? 'var(--primary)' : 'var(--border)'
  const borderWidth = isSelected ? 2 : 1
  const backgroundColor = isSelected ? 'var(--secondary)' : 'rgba(15, 26, 36, 0.65)'

  return (
    <div
      role="option"
      aria-selected={isSelected}
      style={{
        width: 220,
        height: 280,
        border: `${borderWidth}px solid ${borderColor}`,
        backgroundColor,
        borderRadius: 8,
        padding: 16,
        overflow: 'hidden',
        display: 'flex',
        flexDirection: 'column',
        gap: 10,
        boxSizing: 'border-box',
        flexShrink: 0,
        backdropFilter: 'blur(12px)',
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

      {/* Select Theme button — only visible on center card */}
      {isCenter && (
        <button
          onClick={() => onSelect(theme.name)}
          style={{
            backgroundColor: 'var(--primary)',
            color: 'var(--primary-foreground)',
            border: 'none',
            borderRadius: 4,
            padding: '6px 12px',
            fontSize: 12,
            fontWeight: 600,
            cursor: 'pointer',
            width: '100%',
          }}
          onMouseEnter={(e) => {
            e.currentTarget.style.opacity = '0.8'
          }}
          onMouseLeave={(e) => {
            e.currentTarget.style.opacity = '1'
          }}
        >
          Select Theme
        </button>
      )}
    </div>
  )
}

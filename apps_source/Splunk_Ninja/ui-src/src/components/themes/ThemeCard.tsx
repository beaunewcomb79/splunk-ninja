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
  const borderColor = isSelected ? '#62929E' : '#2E373E'
  const borderWidth = isSelected ? 2 : 1
  const backgroundColor = isSelected ? '#272E34' : '#1E2428'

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
        style={{
          fontSize: 14,
          color: '#E8EEF2',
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
            backgroundColor: '#62929E',
            color: '#141A1E',
            border: 'none',
            borderRadius: 4,
            padding: '6px 12px',
            fontSize: 12,
            fontWeight: 600,
            cursor: 'pointer',
            width: '100%',
          }}
          onMouseEnter={(e) => {
            e.currentTarget.style.backgroundColor = '#85B0BB'
          }}
          onMouseLeave={(e) => {
            e.currentTarget.style.backgroundColor = '#62929E'
          }}
        >
          Select Theme
        </button>
      )}
    </div>
  )
}

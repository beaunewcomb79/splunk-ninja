interface PaletteSwatchProps {
  seriesColors: string[]
  statusColors: Record<string, string>
}

/**
 * Renders colored circles for theme series colors and status indicator squares.
 * Used inside ThemeCard to give a quick visual preview of a theme's palette.
 */
export function PaletteSwatch({ seriesColors, statusColors }: PaletteSwatchProps) {
  const firstSix = seriesColors.slice(0, 6)
  const statusEntries = ['critical', 'warning', 'healthy']
    .map((key) => statusColors[key])
    .filter(Boolean)

  return (
    <div className="flex flex-col gap-[4px]">
      {/* Series color circles — 14px filled circles */}
      <div className="flex flex-row gap-[4px]">
        {firstSix.map((color, i) => (
          <div
            key={i}
            style={{ backgroundColor: color, width: 14, height: 14 }}
            className="rounded-full flex-shrink-0"
            aria-hidden="true"
            title={color}
          />
        ))}
      </div>

      {/* Status indicator squares — 8px squares */}
      <div className="flex flex-row gap-[4px]">
        {statusEntries.map((color, i) => (
          <div
            key={i}
            style={{ backgroundColor: color, width: 8, height: 8 }}
            className="flex-shrink-0 rounded-[1px]"
            aria-hidden="true"
            title={color}
          />
        ))}
      </div>
    </div>
  )
}

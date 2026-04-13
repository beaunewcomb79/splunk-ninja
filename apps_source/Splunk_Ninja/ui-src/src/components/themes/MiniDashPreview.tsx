import type { ThemeData } from '@/stores/workflowStore'

interface MiniDashPreviewProps {
  theme: ThemeData
}

// Bar heights as percentages for the mock sparkline chart
const BAR_HEIGHTS = [30, 55, 45, 70, 60, 80, 50, 90, 40, 65]

/**
 * Renders a miniature mock dashboard preview inside a theme card.
 * Shows KPI row, sparkline bar chart, and a table — all colored with the
 * theme's actual palette so users see exactly how the theme will look.
 */
export function MiniDashPreview({ theme }: MiniDashPreviewProps) {
  const { seriesColors, status, backgrounds, text } = theme

  const color0 = seriesColors[0] ?? '#62929E'
  const color1 = seriesColors[1] ?? '#4A90B8'
  const positiveColor = status.healthy ?? '#3DA97C'
  const negativeColor = status.critical ?? '#C0392B'
  const panelBg = backgrounds.panel ?? '#1E2428'
  const dashBg = backgrounds.dashboard ?? '#141A1E'
  const headerBg = backgrounds.header ?? '#0F1316'
  const primaryText = text.primary ?? '#E8EEF2'
  const secondaryText = text.secondary ?? '#8A9BA8'

  return (
    <div
      style={{ backgroundColor: dashBg, padding: 8, borderRadius: 4 }}
      className="flex flex-col gap-[4px] overflow-hidden"
    >
      {/* KPI Row — two side-by-side mock single values */}
      <div className="flex flex-row gap-[4px]">
        <div
          style={{ backgroundColor: panelBg, flex: 1, padding: '4px 6px', borderRadius: 3 }}
        >
          <div style={{ color: color0, fontSize: 11, fontWeight: 700, lineHeight: 1 }}>
            99.9%
          </div>
          <div style={{ color: positiveColor, fontSize: 8, marginTop: 1 }}>
            ↑ 2.1
          </div>
        </div>
        <div
          style={{ backgroundColor: panelBg, flex: 1, padding: '4px 6px', borderRadius: 3 }}
        >
          <div style={{ color: color1, fontSize: 11, fontWeight: 700, lineHeight: 1 }}>
            1,204
          </div>
          <div style={{ color: negativeColor, fontSize: 8, marginTop: 1 }}>
            ↓ 0.3
          </div>
        </div>
      </div>

      {/* Sparkline/Bar Chart — thin vertical bars of varying heights */}
      <div
        style={{ backgroundColor: panelBg, borderRadius: 3, padding: '4px 6px', height: 32 }}
        className="flex flex-row items-end gap-[2px]"
      >
        {BAR_HEIGHTS.map((height, i) => (
          <div
            key={i}
            style={{
              backgroundColor: color0,
              height: `${height}%`,
              flex: 1,
              borderRadius: 1,
              minHeight: 2,
            }}
          />
        ))}
      </div>

      {/* Table — 1 header row + 2 data rows */}
      <div style={{ borderRadius: 3, overflow: 'hidden' }}>
        {/* Header row */}
        <div
          style={{ backgroundColor: headerBg }}
          className="flex flex-row"
        >
          {['', '', ''].map((_, i) => (
            <div
              key={i}
              style={{
                flex: 1,
                height: 8,
                color: secondaryText,
                borderRight: i < 2 ? `1px solid ${dashBg}` : undefined,
              }}
            />
          ))}
        </div>
        {/* Data rows */}
        {[0, 1].map((rowIdx) => (
          <div
            key={rowIdx}
            style={{ backgroundColor: panelBg }}
            className="flex flex-row"
          >
            {['', '', ''].map((_, colIdx) => (
              <div
                key={colIdx}
                style={{
                  flex: 1,
                  height: 7,
                  color: primaryText,
                  borderRight: colIdx < 2 ? `1px solid ${dashBg}` : undefined,
                  borderTop: `1px solid ${dashBg}`,
                }}
              />
            ))}
          </div>
        ))}
      </div>
    </div>
  )
}

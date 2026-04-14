import { memo } from 'react'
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
 *
 * Fallback values use new-palette equivalents (not old hardcoded hex).
 */
export const MiniDashPreview = memo(function MiniDashPreview({ theme }: MiniDashPreviewProps) {
  const { seriesColors, status, backgrounds, text } = theme

  // New-palette fallbacks (updated from old hex per plan 06-04)
  const color0 = seriesColors[0] ?? 'oklch(0.55 0.15 230)'          // primary ocean blue
  const color1 = seriesColors[1] ?? 'oklch(0.62 0.16 235)'          // link blue
  const positiveColor = status.healthy ?? 'oklch(0.62 0.15 152)'    // step-complete green
  const negativeColor = status.critical ?? 'oklch(0.55 0.22 25)'    // step-error red
  const panelBg = backgrounds.panel ?? 'rgba(15, 26, 36, 0.65)'     // glass-panel bg
  const dashBg = backgrounds.dashboard ?? '#0F1A24'                  // top of gradient
  const headerBg = backgrounds.header ?? 'rgba(10, 10, 15, 0.85)'   // deeper dark
  const primaryText = text.primary ?? 'oklch(0.93 0.005 210)'       // foreground
  const secondaryText = text.secondary ?? 'oklch(0.52 0.01 215)'    // muted-foreground

  return (
    <div
      style={{ backgroundColor: dashBg, padding: 12, borderRadius: 4 }}
      className="flex flex-col gap-[4px] overflow-hidden"
    >
      {/* KPI Row — two side-by-side mock single values */}
      <div className="flex flex-row gap-[4px]">
        <div
          style={{ backgroundColor: panelBg, flex: 1, padding: '6px 8px', borderRadius: 3 }}
        >
          <div style={{ color: color0, fontSize: 14, fontWeight: 700, lineHeight: 1 }}>
            99.9%
          </div>
          <div style={{ color: positiveColor, fontSize: 10, marginTop: 1 }}>
            ↑ 2.1
          </div>
        </div>
        <div
          style={{ backgroundColor: panelBg, flex: 1, padding: '6px 8px', borderRadius: 3 }}
        >
          <div style={{ color: color1, fontSize: 14, fontWeight: 700, lineHeight: 1 }}>
            1,204
          </div>
          <div style={{ color: negativeColor, fontSize: 10, marginTop: 1 }}>
            ↓ 0.3
          </div>
        </div>
      </div>

      {/* Sparkline/Bar Chart — thin vertical bars of varying heights */}
      <div
        style={{ backgroundColor: panelBg, borderRadius: 3, padding: '6px 8px', height: 48 }}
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
                height: 12,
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
                  height: 10,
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
})

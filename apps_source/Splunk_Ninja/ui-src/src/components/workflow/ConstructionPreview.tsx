import { useMemo } from 'react'
import { ShieldCheck } from 'lucide-react'
import { useWorkflowStore } from '@/stores/workflowStore'
import { deriveConstructionPhase, extractBuildTheme, PHASE_STYLES } from '@/lib/constructionPhase'

// ── Constants ────────────────────────────────────────────────────────────────

const BAR_HEIGHTS = [30, 55, 45, 70, 60, 80, 50, 90, 40, 65]

const KPI_DATA = [
  { value: '99.9%', trendDir: '\u2191', trendVal: '2.1' },
  { value: '1,204', trendDir: '\u2193', trendVal: '0.3' },
  { value: '47ms', trendDir: '\u2191', trendVal: '5.2' },
] as const

const PLACEHOLDER_BAR = 'rgba(255, 255, 255, 0.15)'

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Render a skeleton dashboard preview that transitions through 5 visual
 * phases as agents complete. Uses CSS transitions only -- no Framer Motion.
 *
 * Layout: 3 KPI panels in a row, 1 bar chart, 1 table (5 panels total).
 */
export function ConstructionPreview() {
  // Store selectors -- individual selectors minimize re-renders
  const steps = useWorkflowStore((s) => s.steps)
  const workflowPhase = useWorkflowStore((s) => s.phase)
  const argumentInput = useWorkflowStore((s) => s.argumentInput)
  const themeList = useWorkflowStore((s) => s.themeList)

  // Derived state -- computed inline, not stored
  const constructionPhase = deriveConstructionPhase(steps, workflowPhase)
  const style = PHASE_STYLES[constructionPhase]
  const theme = useMemo(() => extractBuildTheme(argumentInput, themeList), [argumentInput, themeList])

  // Color extraction with fallbacks (matching MiniDashPreview pattern)
  const color0 = theme?.seriesColors[0] ?? 'oklch(0.55 0.15 230)'
  const color1 = theme?.seriesColors[1] ?? 'oklch(0.62 0.16 235)'
  const positiveColor = theme?.status.healthy ?? 'oklch(0.62 0.15 152)'
  const negativeColor = theme?.status.critical ?? 'oklch(0.55 0.22 25)'
  const panelBg = theme?.backgrounds.panel ?? 'rgba(15, 26, 36, 0.65)'
  const dashBg = theme?.backgrounds.dashboard ?? '#0F1A24'
  const headerBg = theme?.backgrounds.header ?? 'rgba(10, 10, 15, 0.85)'
  const primaryText = theme?.text.primary ?? 'oklch(0.93 0.005 210)'
  const secondaryText = theme?.text.secondary ?? 'oklch(0.52 0.01 215)'

  // Per-KPI accent colors
  const kpiColors = [color0, color1, positiveColor]
  const trendColors = [positiveColor, negativeColor, positiveColor]

  return (
    <div
      style={{ backgroundColor: dashBg, padding: 24, borderRadius: 8, position: 'relative' }}
      className="will-change-[opacity,background-color]"
    >
      {/* Validation badge (VALIDATED/COMPLETE states) */}
      {style.showBadge && (
        <div
          style={{
            position: 'absolute',
            top: 12,
            right: 12,
            opacity: 1,
            transition: 'opacity 0.6s ease-out',
          }}
        >
          <ShieldCheck
            size={28}
            style={{ color: positiveColor, filter: `drop-shadow(0 0 6px ${positiveColor})` }}
          />
        </div>
      )}

      <div className="flex flex-col gap-[12px]">
        {/* KPI Row -- 3 single-value panels */}
        <div className="flex flex-row gap-[12px]">
          {KPI_DATA.map((kpi, i) => (
            <div
              key={i}
              style={{
                opacity: style.panelOpacity,
                transition: 'all 0.6s ease-out',
                backgroundColor: panelBg,
                flex: 1,
                padding: '16px 20px',
                borderRadius: 8,
                height: 80,
                position: 'relative',
                overflow: 'hidden',
              }}
            >
              {/* KPI value */}
              {style.useThemeColors ? (
                <div style={{ color: kpiColors[i], fontSize: 24, fontWeight: 700, lineHeight: 1 }}>
                  {kpi.value}
                </div>
              ) : (
                <div style={{ backgroundColor: PLACEHOLDER_BAR, height: 20, width: '60%', borderRadius: 4 }} />
              )}

              {/* Trend indicator */}
              {style.useThemeColors ? (
                <div style={{ color: trendColors[i], fontSize: 13, marginTop: 8 }}>
                  {kpi.trendDir} {kpi.trendVal}
                </div>
              ) : (
                <div style={{ backgroundColor: PLACEHOLDER_BAR, height: 12, width: '35%', borderRadius: 3, marginTop: 10 }} />
              )}

              {/* Shimmer overlay */}
              {style.shimmer && (
                <div
                  className="skeleton-shimmer"
                  style={{ position: 'absolute', inset: 0, borderRadius: 'inherit', pointerEvents: 'none' }}
                />
              )}
            </div>
          ))}
        </div>

        {/* Bar Chart Panel */}
        <div
          style={{
            opacity: style.panelOpacity,
            transition: 'all 0.6s ease-out',
            backgroundColor: panelBg,
            borderRadius: 8,
            padding: '16px 20px',
            height: 140,
            position: 'relative',
            overflow: 'hidden',
          }}
          className="flex flex-row items-end gap-[4px]"
        >
          {BAR_HEIGHTS.map((height, i) => (
            <div
              key={i}
              style={{
                backgroundColor: style.useThemeColors ? color0 : PLACEHOLDER_BAR,
                height: `${height}%`,
                flex: 1,
                borderRadius: 2,
                minHeight: 4,
                transition: 'background-color 0.6s ease-out',
              }}
            />
          ))}

          {/* Shimmer overlay */}
          {style.shimmer && (
            <div
              className="skeleton-shimmer"
              style={{ position: 'absolute', inset: 0, borderRadius: 'inherit', pointerEvents: 'none' }}
            />
          )}
        </div>

        {/* Table Panel */}
        <div
          style={{
            opacity: style.panelOpacity,
            transition: 'all 0.6s ease-out',
            borderRadius: 8,
            height: 120,
            overflow: 'hidden',
            position: 'relative',
          }}
        >
          {/* Header row */}
          <div
            style={{ backgroundColor: headerBg }}
            className="flex flex-row"
          >
            {[0, 1, 2].map((colIdx) => (
              <div
                key={colIdx}
                style={{
                  flex: 1,
                  height: 28,
                  padding: '6px 12px',
                  borderRight: colIdx < 2 ? `1px solid ${dashBg}` : undefined,
                  display: 'flex',
                  alignItems: 'center',
                }}
              >
                {style.useThemeColors ? (
                  <div style={{ color: secondaryText, fontSize: 11, fontWeight: 600, textTransform: 'uppercase' as const, letterSpacing: 0.5 }}>
                    {['Host', 'Status', 'Count'][colIdx]}
                  </div>
                ) : (
                  <div style={{ backgroundColor: PLACEHOLDER_BAR, height: 10, width: '50%', borderRadius: 3 }} />
                )}
              </div>
            ))}
          </div>

          {/* Data rows */}
          {[0, 1, 2].map((rowIdx) => (
            <div
              key={rowIdx}
              style={{ backgroundColor: panelBg }}
              className="flex flex-row"
            >
              {[0, 1, 2].map((colIdx) => (
                <div
                  key={colIdx}
                  style={{
                    flex: 1,
                    height: 28,
                    padding: '6px 12px',
                    borderRight: colIdx < 2 ? `1px solid ${dashBg}` : undefined,
                    borderTop: `1px solid ${dashBg}`,
                    display: 'flex',
                    alignItems: 'center',
                  }}
                >
                  {style.useThemeColors ? (
                    <div style={{ color: colIdx === 0 ? primaryText : secondaryText, fontSize: 12 }}>
                      {[['srv-01', 'srv-02', 'srv-03'], ['healthy', 'warning', 'healthy'], ['1,204', '847', '2,091']][colIdx][rowIdx]}
                    </div>
                  ) : (
                    <div style={{
                      backgroundColor: PLACEHOLDER_BAR,
                      height: 10,
                      width: `${55 + (colIdx * 10) - (rowIdx * 5)}%`,
                      borderRadius: 3,
                    }} />
                  )}
                </div>
              ))}
            </div>
          ))}

          {/* Shimmer overlay */}
          {style.shimmer && (
            <div
              className="skeleton-shimmer"
              style={{ position: 'absolute', inset: 0, borderRadius: 'inherit', pointerEvents: 'none' }}
            />
          )}
        </div>
      </div>
    </div>
  )
}

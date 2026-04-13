import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import { Badge } from '@/components/ui/badge'
import type { ThemeData } from '@/stores/workflowStore'

// ── Types ─────────────────────────────────────────────────────────────────────

interface ThemeMetaPanelProps {
  theme: ThemeData
}

// ── Luminance helper ──────────────────────────────────────────────────────────

/**
 * Classify a hex color as Dark or Light using WCAG relative luminance.
 * Guards against invalid hex strings — defaults to 'Dark'.
 */
function getDarkLightLabel(hex: string): 'Dark' | 'Light' {
  // Guard: if not a valid 7-char hex, default to 'Dark'
  if (!hex || hex.length !== 7 || hex[0] !== '#') return 'Dark'
  const r = parseInt(hex.slice(1, 3), 16) / 255
  const g = parseInt(hex.slice(3, 5), 16) / 255
  const b = parseInt(hex.slice(5, 7), 16) / 255
  const toLinear = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)
  const L = 0.2126 * toLinear(r) + 0.7152 * toLinear(g) + 0.0722 * toLinear(b)
  return L < 0.2 ? 'Dark' : 'Light'
}

// ── Component ─────────────────────────────────────────────────────────────────

/**
 * Animated metadata panel for a selected theme.
 * Displays name, dark/light badge, description, series color swatches,
 * color count, and optional generation metadata (prompt, model, date).
 *
 * Uses AnimatePresence with mode="wait" and key={theme.name} so content
 * swaps with a parallax exit/enter animation on theme selection changes.
 *
 * All text values are rendered in React text nodes — no dangerouslySetInnerHTML.
 * The generation.prompt field may contain user-supplied text; React auto-escapes it.
 */
export function ThemeMetaPanel({ theme }: ThemeMetaPanelProps) {
  const shouldReduceMotion = useReducedMotion()

  const variants = shouldReduceMotion
    ? {
        initial: { opacity: 0 },
        animate: { opacity: 1, transition: { duration: 0.1 } },
        exit: { opacity: 0, transition: { duration: 0.1 } },
      }
    : {
        initial: { opacity: 0, y: 10 },
        animate: {
          opacity: 1,
          y: 0,
          transition: { type: 'spring' as const, stiffness: 400, damping: 28 },
        },
        exit: { opacity: 0, y: -8, transition: { duration: 0.15, ease: 'easeIn' as const } },
      }

  const darkLightLabel = getDarkLightLabel(theme.backgrounds?.dashboard ?? '')
  const swatchColors = theme.seriesColors.slice(0, 8)

  return (
    <AnimatePresence mode="wait">
      <motion.div
        key={theme.name}
        initial="initial"
        animate="animate"
        exit="exit"
        variants={variants}
        className="glass-panel rounded-lg p-[24px]"
      >
        {/* Row 1: Theme name + Dark/Light badge */}
        <div className="flex flex-row items-center justify-between gap-[8px]">
          <span className="text-[18px] font-semibold text-foreground">{theme.name}</span>
          {darkLightLabel === 'Dark' ? (
            <Badge className="rounded-full px-[8px] py-[2px] text-[12px] bg-secondary text-muted-foreground">
              {darkLightLabel}
            </Badge>
          ) : (
            <Badge className="rounded-full px-[8px] py-[2px] text-[12px] bg-primary/20 text-primary">
              {darkLightLabel}
            </Badge>
          )}
        </div>

        {/* Row 2: Description */}
        <p className="mt-[8px] text-[14px] text-muted-foreground line-clamp-2">
          {theme.description ?? 'No description available.'}
        </p>

        {/* Separator */}
        <div className="border-t border-border my-[16px]" />

        {/* Stats row: color swatches + count */}
        <div className="flex flex-row gap-[24px] flex-wrap items-center">
          {/* Series color swatches */}
          <div className="flex flex-row gap-[6px] items-center flex-wrap">
            {swatchColors.map((color, i) => (
              <div
                key={i}
                style={{
                  width: 12,
                  height: 12,
                  borderRadius: '50%',
                  flexShrink: 0,
                  backgroundColor: color,
                }}
                aria-label={color}
              />
            ))}
          </div>

          {/* Series color count label */}
          <div className="flex flex-col">
            <span className="text-[12px] text-muted-foreground">Series Colors</span>
            <span className="text-[14px] text-foreground font-medium">{theme.seriesColors.length}</span>
          </div>
        </div>

        {/* Generation metadata — only when present */}
        {theme.generation && (
          <div className="mt-[16px] flex flex-col gap-[8px]">
            {/* Created from prompt */}
            {theme.generation.prompt && (
              <div>
                <span className="text-[12px] text-muted-foreground">Created from</span>
                <p className="text-[14px] text-foreground mt-[2px]">"{theme.generation.prompt}"</p>
              </div>
            )}

            {/* Model and date on same line */}
            {(theme.generation.model ?? theme.generation.date) && (
              <p className="text-[12px] text-muted-foreground">
                {[theme.generation.model, theme.generation.date]
                  .filter(Boolean)
                  .join(' · ')}
              </p>
            )}
          </div>
        )}
      </motion.div>
    </AnimatePresence>
  )
}

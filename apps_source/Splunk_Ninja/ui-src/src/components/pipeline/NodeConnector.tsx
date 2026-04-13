import { motion } from 'framer-motion'

// ── Types ────────────────────────────────────────────────────────────────────

interface NodeConnectorProps {
  active: boolean
}

// ── Framer Motion Variants ───────────────────────────────────────────────────

// SVG pathLength animation: draws from left to right when source node completes
// NOTE: Framer Motion cannot interpolate CSS var() strings for animated props.
// Use concrete rgba/oklch values here (Pitfall 3 from RESEARCH.md).
const connectorVariants = {
  idle:   { pathLength: 0, opacity: 0.3, stroke: 'rgba(255, 255, 255, 0.08)' },
  active: { pathLength: 1, opacity: 1.0, stroke: 'rgba(46, 125, 168, 1)' },
}

const connectorTransition = { duration: 0.4, ease: 'easeOut' as const }

// ── Component ────────────────────────────────────────────────────────────────

/**
 * SVG connector line between two adjacent pipeline nodes.
 * Animates from idle (grey, hidden) to active (accent, full) when source
 * node transitions to complete status.
 *
 * Per UI-SPEC: width 48px (gap between nodes), height 2px (line thickness).
 */
export function NodeConnector({ active }: NodeConnectorProps) {
  return (
    <svg
      width={48}
      height={2}
      viewBox="0 0 48 2"
      aria-hidden="true"
      style={{ flexShrink: 0 }}
    >
      <motion.path
        d="M 0 1 L 48 1"
        fill="none"
        strokeWidth={2}
        pathLength={1}
        variants={connectorVariants}
        animate={active ? 'active' : 'idle'}
        transition={connectorTransition}
      />
    </svg>
  )
}

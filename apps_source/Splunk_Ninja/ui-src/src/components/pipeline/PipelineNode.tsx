import { motion, useReducedMotion } from 'framer-motion'
import type { LucideIcon } from 'lucide-react'
import type { StepState, StepStatus } from '@/stores/workflowStore'

// ── Types ────────────────────────────────────────────────────────────────────

interface PipelineNodeProps {
  step: StepState
  icon: LucideIcon
  children?: React.ReactNode
}

// ── Framer Motion Variants ───────────────────────────────────────────────────

// Full animation variants (scale + opacity) for standard motion preference
const nodeVariants = {
  idle:     { scale: 1.0, opacity: 0.5 },
  running:  { scale: 1.05, opacity: 1.0 },
  complete: { scale: 1.0, opacity: 1.0 },
  error:    { scale: 1.0, opacity: 1.0 },
}

// Static variants (no scale) for users who prefer reduced motion
const staticVariants = {
  idle:     { scale: 1.0, opacity: 0.5 },
  running:  { scale: 1.0, opacity: 1.0 },
  complete: { scale: 1.0, opacity: 1.0 },
  error:    { scale: 1.0, opacity: 1.0 },
}

// Transition configs per status transition (per UI-SPEC)
const TRANSITION_RUNNING = { type: 'spring' as const, stiffness: 300, damping: 20 }
const TRANSITION_COMPLETE = { type: 'spring' as const, stiffness: 400, damping: 25 }

function getTransition(status: StepStatus) {
  if (status === 'running') return TRANSITION_RUNNING
  if (status === 'complete' || status === 'error') return TRANSITION_COMPLETE
  return {}
}

// ── Status Visual Maps ───────────────────────────────────────────────────────

// Ring color per status — CSS var() valid in inline style props
const RING_COLOR: Record<StepStatus, string> = {
  idle:     'var(--color-step-idle)',
  running:  'var(--color-link-blue, #2E7DA8)',
  complete: 'var(--color-step-complete)',
  error:    'var(--color-step-error)',
}

// Background fill tint per status — concrete rgba (tints are derived values)
const FILL_TINT: Record<StepStatus, string> = {
  idle:     'rgba(15, 26, 36, 0.65)',   // glass-panel bg equivalent
  running:  'rgba(46, 125, 168, 0.20)', // ocean blue tint at 20%
  complete: 'rgba(61, 169, 124, 0.15)', // green tint at 15%
  error:    'rgba(192, 57, 43, 0.15)',  // red tint at 15%
}

// Icon color per status — CSS var() valid in inline style props
const ICON_COLOR: Record<StepStatus, string> = {
  idle:     'var(--color-step-idle)',
  running:  'var(--color-link-blue, #2E7DA8)',
  complete: 'var(--color-step-complete)',
  error:    'var(--color-step-error)',
}

// Glow filter per status (CSS filter) — rgba for drop-shadow (no CSS var in filter)
const GLOW_FILTER: Record<StepStatus, string> = {
  idle:     'none',
  running:  'drop-shadow(0 0 8px rgba(46, 125, 168, 0.6))',
  complete: 'drop-shadow(0 0 6px rgba(61, 169, 124, 0.5))',
  error:    'drop-shadow(0 0 6px rgba(192, 57, 43, 0.5))',
}

// Label text color per status — CSS var() valid in inline style props
const LABEL_COLOR: Record<StepStatus, string> = {
  idle:     'var(--muted-foreground)',
  running:  'var(--color-link-blue, #2E7DA8)',
  complete: 'var(--color-step-complete)',
  error:    'var(--color-step-error)',
}

// ── SVG Ring Constants ───────────────────────────────────────────────────────

const NODE_SIZE = 72       // px — total circle diameter
const RING_R = 32          // px — ring radius (inset 4px from 72px)
const RING_CX = 36         // px — center x
const RING_CY = 36         // px — center y
const CIRCUMFERENCE = 2 * Math.PI * RING_R  // ~201px

// ── Component ───────────────────────────────────────────────────────────────

export function PipelineNode({ step, icon: Icon, children }: PipelineNodeProps) {
  const reduceMotion = useReducedMotion()
  const variants = reduceMotion ? staticVariants : nodeVariants
  const { status } = step

  // Glow animation class for running (suppressed with reduced motion)
  const glowClass = status === 'running' && !reduceMotion ? 'animate-node-pulse' : ''

  // For running: show either spinning arc (full motion) or a static full ring (reduced motion)
  const isRunning = status === 'running'
  const isDashed = status === 'idle'

  return (
    <div className="relative flex flex-col items-center gap-[8px]" style={{ width: NODE_SIZE }}>
      {/* Node circle */}
      <motion.div
        role="img"
        aria-label={`${step.name}: ${step.status}`}
        className={`relative rounded-full flex items-center justify-center ${glowClass}`}
        style={{
          width: NODE_SIZE,
          height: NODE_SIZE,
          backgroundColor: FILL_TINT[status],
          filter: GLOW_FILTER[status],
        }}
        variants={variants}
        animate={status}
        transition={getTransition(status)}
      >
        {/* SVG ring layer */}
        <svg
          width={NODE_SIZE}
          height={NODE_SIZE}
          viewBox={`0 0 ${NODE_SIZE} ${NODE_SIZE}`}
          className="absolute inset-0"
          aria-hidden="true"
        >
          {/* Static background ring */}
          <circle
            cx={RING_CX}
            cy={RING_CY}
            r={RING_R}
            fill="none"
            style={{ stroke: RING_COLOR[status] }}
            strokeWidth={3}
            strokeDasharray={isDashed ? '4 4' : undefined}
          />

          {/* Running spin arc — 25% of circumference */}
          {isRunning && (
            <circle
              cx={RING_CX}
              cy={RING_CY}
              r={RING_R}
              fill="none"
              style={{ stroke: 'var(--color-link-blue, #2E7DA8)', transformOrigin: `${RING_CX}px ${RING_CY}px` }}
              strokeWidth={3}
              strokeDasharray={`${CIRCUMFERENCE * 0.25} ${CIRCUMFERENCE * 0.75}`}
              strokeLinecap="round"
              className={reduceMotion ? '' : 'animate-spin-ring'}
            />
          )}
        </svg>

        {/* Lucide icon centered */}
        <Icon
          size={24}
          color={ICON_COLOR[status]}
          aria-hidden="true"
          style={{ position: 'relative', zIndex: 1 }}
        />
      </motion.div>

      {/* Agent name label */}
      <span
        className="text-[12px] leading-[1.4] text-center"
        style={{ color: LABEL_COLOR[status] }}
      >
        {step.name}
      </span>

      {/* ChatBubble slot — positioned relative to the outer container, centered via left calc */}
      {children}
    </div>
  )
}

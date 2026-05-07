import { motion, useReducedMotion } from 'framer-motion'
import type { LucideIcon } from 'lucide-react'
import type { StepState, StepStatus } from '@/stores/workflowStore'

// ── Types ────────────────────────────────────────────────────────────────────

interface PipelineNodeProps {
  step: StepState
  icon: LucideIcon
  label?: string
  validated?: boolean
  children?: React.ReactNode
  /** Vertical offset for the chat bubble (px below the label). Used by PipelineDAG for staggering. */
  bubbleOffsetY?: number
}

// ── Framer Motion Variants ───────────────────────────────────────────────────

const nodeVariants = {
  idle:     { scale: 1.0, opacity: 0.5 },
  running:  { scale: 1.05, opacity: 1.0 },
  complete: { scale: 1.0, opacity: 1.0 },
  error:    { scale: 1.0, opacity: 1.0 },
}

const staticVariants = {
  idle:     { scale: 1.0, opacity: 0.5 },
  running:  { scale: 1.0, opacity: 1.0 },
  complete: { scale: 1.0, opacity: 1.0 },
  error:    { scale: 1.0, opacity: 1.0 },
}

const TRANSITION_RUNNING = { type: 'spring' as const, stiffness: 300, damping: 20 }
const TRANSITION_COMPLETE = { type: 'spring' as const, stiffness: 400, damping: 25 }

function getTransition(status: StepStatus) {
  if (status === 'running') return TRANSITION_RUNNING
  if (status === 'complete' || status === 'error') return TRANSITION_COMPLETE
  return {}
}

// ── Status Visual Maps ───────────────────────────────────────────────────────

const RING_COLOR: Record<StepStatus, string> = {
  idle:     'var(--color-step-idle)',
  running:  'var(--color-link-blue, #2E7DA8)',
  complete: 'var(--color-step-complete)',
  error:    'var(--color-step-error)',
}

const FILL_TINT: Record<StepStatus, string> = {
  idle:     'rgba(15, 26, 36, 0.65)',
  running:  'rgba(46, 125, 168, 0.20)',
  complete: 'rgba(61, 169, 124, 0.15)',
  error:    'rgba(192, 57, 43, 0.15)',
}

const ICON_COLOR: Record<StepStatus, string> = {
  idle:     'var(--color-step-idle)',
  running:  'var(--color-link-blue, #2E7DA8)',
  complete: 'var(--color-step-complete)',
  error:    'var(--color-step-error)',
}

const GLOW_FILTER: Record<StepStatus, string> = {
  idle:     'none',
  running:  'drop-shadow(0 0 8px rgba(46, 125, 168, 0.6))',
  complete: 'drop-shadow(0 0 6px rgba(61, 169, 124, 0.5))',
  error:    'drop-shadow(0 0 6px rgba(192, 57, 43, 0.5))',
}

const LABEL_COLOR: Record<StepStatus, string> = {
  idle:     'var(--muted-foreground)',
  running:  'var(--color-link-blue, #2E7DA8)',
  complete: 'var(--color-step-complete)',
  error:    'var(--color-step-error)',
}

// ── SVG Ring Constants ───────────────────────────────────────────────────────

const NODE_SIZE = 72
const RING_R = 32
const RING_CX = 36
const RING_CY = 36
const CIRCUMFERENCE = 2 * Math.PI * RING_R

// ── Component ───────────────────────────────────────────────────────────────

export function PipelineNode({ step, icon: Icon, label, validated, children, bubbleOffsetY = 0 }: PipelineNodeProps) {
  const reduceMotion = useReducedMotion()
  const variants = reduceMotion ? staticVariants : nodeVariants
  const { status } = step

  const glowClass = status === 'running' && !reduceMotion ? 'animate-node-pulse' : ''
  const isRunning = status === 'running'
  const isDashed = status === 'idle'

  return (
    <div className="relative flex flex-col items-center gap-[8px]" style={{ minWidth: NODE_SIZE }}>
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
          <circle
            cx={RING_CX}
            cy={RING_CY}
            r={RING_R}
            fill="none"
            style={{ stroke: RING_COLOR[status] }}
            strokeWidth={3}
            strokeDasharray={isDashed ? '4 4' : undefined}
          />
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

        <Icon
          size={24}
          color={ICON_COLOR[status]}
          aria-hidden="true"
          style={{ position: 'relative', zIndex: 1 }}
        />

        {/* Validation badge */}
        {validated && (
          <span
            className="absolute bottom-[2px] right-[2px] text-[14px] leading-none z-10"
            aria-label="Validated"
          >
            👍
          </span>
        )}
      </motion.div>

      {/* Agent name label */}
      <span
        className="text-[12px] leading-[1.4] text-center whitespace-nowrap"
        style={{ color: LABEL_COLOR[status] }}
      >
        {label ?? step.name}
      </span>

      {/* ChatBubble slot — centered under the icon via explicit left calc based on NODE_SIZE/2 */}
      {children && (
        <div
          className="absolute z-30"
          style={{
            top: `${NODE_SIZE + 24 + bubbleOffsetY}px`,
            left: '50%',
            transform: 'translateX(-50%)',
          }}
        >
          {children}
        </div>
      )}
    </div>
  )
}

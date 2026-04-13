import { motion } from 'framer-motion'
import { useElapsedTimer } from '@/hooks/useElapsedTimer'

// ── Types ────────────────────────────────────────────────────────────────────

interface InfoBubbleProps {
  actionText: string
  startedAt: number | null
}

// ── Framer Motion Variants ───────────────────────────────────────────────────

const bubbleVariants = {
  hidden:  { opacity: 0, y: 8, scale: 0.95 },
  visible: { opacity: 1, y: 0, scale: 1.0 },
  exit:    { opacity: 0, y: 4, scale: 0.97 },
}

const bubbleTransition = {
  visible: { type: 'spring' as const, stiffness: 500, damping: 30 },
  exit:    { duration: 0.15, ease: 'easeIn' as const },
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Tooltip bubble showing agent action text and elapsed time.
 * Positioned absolutely above its parent PipelineNode.
 * Must be wrapped in <AnimatePresence> by the parent to enable exit animation.
 *
 * Per UI-SPEC: positioned bottom: calc(100% + 12px), z-index 10.
 * Arrow: 8px downward triangle pointing to node below.
 */
export function InfoBubble({ actionText, startedAt }: InfoBubbleProps) {
  const seconds = useElapsedTimer(startedAt)

  return (
    <motion.div
      role="status"
      aria-live="polite"
      className="absolute left-1/2 z-10"
      style={{
        bottom: 'calc(100% + 12px)',
        transform: 'translateX(-50%)',
        maxWidth: '240px',
        width: 'max-content',
      }}
      variants={bubbleVariants}
      initial="hidden"
      animate="visible"
      exit="exit"
      transition={bubbleTransition.visible}
    >
      {/* Bubble body */}
      <div
        className="rounded px-[8px] py-[6px] flex items-center gap-[8px]"
        style={{
          backgroundColor: '#1E2428',
          border: '1px solid #62929E',
        }}
      >
        {/* Action text — truncated to single line */}
        <span
          className="text-[14px] leading-[1.4] truncate"
          style={{ color: '#E8EEF2', maxWidth: '180px' }}
        >
          {actionText}
        </span>

        {/* Elapsed time */}
        <span
          className="text-[12px] leading-[1.4] shrink-0"
          style={{ color: '#8A9BA8' }}
        >
          ({seconds}s)
        </span>
      </div>

      {/* Arrow — downward triangle pointing toward the node */}
      <div
        aria-hidden="true"
        className="absolute left-1/2"
        style={{
          transform: 'translateX(-50%)',
          top: '100%',
          width: 0,
          height: 0,
          borderLeft: '6px solid transparent',
          borderRight: '6px solid transparent',
          borderTop: '8px solid #62929E',
        }}
      />
      {/* Arrow inner fill (covers the border color with fill color) */}
      <div
        aria-hidden="true"
        className="absolute left-1/2"
        style={{
          transform: 'translateX(-50%)',
          top: 'calc(100% - 1px)',
          width: 0,
          height: 0,
          borderLeft: '5px solid transparent',
          borderRight: '5px solid transparent',
          borderTop: '7px solid #1E2428',
        }}
      />
    </motion.div>
  )
}

import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { FileText, Terminal, Search, Globe } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

// ── Types ────────────────────────────────────────────────────────────────────

interface ChatBubbleProps {
  agentName: string
  message: string
  ttl?: number  // auto-dismiss after N ms (default 30000)
}

// ── Tool icon picker ─────────────────────────────────────────────────────────

function getToolIcon(message: string): LucideIcon | null {
  if (message.startsWith('Read:') || message.startsWith('Write:') || message.startsWith('Edit:')) return FileText
  if (message.startsWith('Running:') || message.startsWith('Bash:')) return Terminal
  if (message.startsWith('Search:') || message.startsWith('Grep:') || message.startsWith('Glob:')) return Search
  if (message.startsWith('Splunk:')) return Globe
  return null
}

// ── Framer Motion Variants ───────────────────────────────────────────────────

const bubbleVariants = {
  hidden:  { opacity: 0, y: -8, scale: 0.95 },
  visible: { opacity: 1, y: 0, scale: 1.0 },
  exit:    { opacity: 0, y: -4, scale: 0.97 },
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Chat bubble showing agent name and latest parsed SSE message.
 * Positioned absolutely below its parent PipelineNode (top: calc(100% + 8px)).
 * Must be wrapped in <AnimatePresence> by the parent to enable exit animation.
 *
 * Per UI-SPEC Chat Bubble Specification:
 * - Positioned below node via top: calc(100% + 8px), z-index 10
 * - Triangle pointer at TOP pointing UP toward node above
 * - Agent name header in var(--color-link-blue)
 * - Message body: single line, truncated
 */
export function ChatBubble({ agentName, message, ttl = 30000 }: ChatBubbleProps) {
  const [visible, setVisible] = useState(true)

  useEffect(() => {
    setVisible(true)
    const timer = setTimeout(() => setVisible(false), ttl)
    return () => clearTimeout(timer)
  }, [message, ttl])

  if (!visible) return null

  return (
    <motion.div
      role="status"
      aria-live="polite"
      className="absolute z-30"
      style={{
        top: 'calc(100% + 4px)',
        left: '50%',
        transform: 'translateX(-50%)',
        maxWidth: '300px',
        width: 'max-content',
      }}
      variants={bubbleVariants}
      initial="hidden"
      animate="visible"
      exit="exit"
      transition={{ type: 'spring', stiffness: 500, damping: 30 }}
    >
      <div
        className="glass-tooltip rounded px-[8px] py-[4px]"
        style={{ border: '1px solid var(--color-link-blue)' }}
      >
        {/* Upward triangle pointer at TOP pointing toward node above */}
        <div
          aria-hidden="true"
          className="absolute left-1/2"
          style={{
            transform: 'translateX(-50%)',
            bottom: '100%',
            width: 0,
            height: 0,
            borderLeft: '6px solid transparent',
            borderRight: '6px solid transparent',
            borderBottom: '8px solid var(--color-link-blue)',
          }}
        />

        {/* Agent name header */}
        <span
          className="text-[12px] font-semibold block"
          style={{ color: 'var(--color-link-blue)' }}
        >
          {agentName}
        </span>

        {/* Message body */}
        <span className="text-[14px] text-foreground block whitespace-pre-wrap">
          {(() => {
            const ToolIcon = getToolIcon(message)
            return ToolIcon ? <ToolIcon size={12} className="inline mr-[4px] text-muted-foreground" /> : null
          })()}
          {message}
        </span>
      </div>
    </motion.div>
  )
}

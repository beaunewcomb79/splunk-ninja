import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { FileText, Terminal, Search, Globe, Activity } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

// ── Types ────────────────────────────────────────────────────────────────────

interface ChatBubbleProps {
  agentName: string
  message: string
  ttl?: number  // auto-dismiss after N ms (default 30000)
  variant?: 'primary' | 'subagent'  // Visual style (default: 'primary')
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
 * - Message body: width-bounded (maxWidth 220-280px) AND height-bounded
 *   (line-clamp-3) — prevents collision with adjacent pipeline node bubbles
 *   when SSE delivers unusually long actionText (UI-02). PipelineDAG's
 *   BUBBLE_HEIGHT=48 offset stagger handles the remaining vertical
 *   collision case when two adjacent nodes both have bubbles active.
 */
export function ChatBubble({ agentName, message, ttl = 30000, variant = 'primary' }: ChatBubbleProps) {
  const [visible, setVisible] = useState(true)

  useEffect(() => {
    setVisible(true)
    const timer = setTimeout(() => setVisible(false), ttl)
    return () => clearTimeout(timer)
  }, [message, ttl])

  if (!visible) return null

  // Variant-conditional styles: subagent = muted, smaller, italic
  const isSubagent = variant === 'subagent'
  const borderColor = isSubagent ? 'var(--color-muted-foreground)' : 'var(--color-link-blue)'
  const nameColor = isSubagent ? 'var(--color-muted-foreground)' : 'var(--color-link-blue)'
  const nameSize = isSubagent ? '11px' : '12px'
  const msgSize = isSubagent ? '12px' : '14px'
  const msgStyle = isSubagent ? 'italic' : 'normal'
  const msgColor = isSubagent ? 'var(--color-muted-foreground)' : undefined
  const maxW = isSubagent ? '220px' : '280px'

  return (
    <motion.div
      role="status"
      aria-live="polite"
      style={{
        maxWidth: maxW,
        width: 'max-content',
        opacity: isSubagent ? 0.85 : 1,
      }}
      variants={bubbleVariants}
      initial="hidden"
      animate="visible"
      exit="exit"
      transition={{ type: 'spring', stiffness: 500, damping: 30 }}
    >
      <div
        className="glass-tooltip rounded px-[8px] py-[4px]"
        style={{ border: `1px solid ${borderColor}` }}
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
            borderBottom: `8px solid ${borderColor}`,
          }}
        />

        {/* Agent name header */}
        <span
          className="font-semibold block"
          style={{ color: nameColor, fontSize: nameSize }}
        >
          {agentName}
        </span>

        {/* Message body
            UI-02: line-clamp-3 caps the message body at 3 lines — combined with
            the parent motion.div's maxWidth (220/280px), this prevents a
            pathologically long agent message from stretching the bubble tall
            enough to visually collide with the adjacent pipeline node's bubble.
            PipelineDAG's BUBBLE_HEIGHT=48 offset stagger (PipelineDAG.tsx:59-70)
            handles the remaining vertical collision case. The `title={message}`
            attribute surfaces the full message on hover for truncated text.
            `aria-live="polite"` on the parent motion.div (line 70) continues to
            announce the full message for screen readers — line-clamp is purely
            visual. */}
        <span
          className="block whitespace-pre-wrap line-clamp-3"
          style={{
            fontSize: msgSize,
            fontStyle: msgStyle,
            ...(msgColor ? { color: msgColor } : {}),
          }}
          title={message}
        >
          {(() => {
            const ToolIcon = getToolIcon(message)
            if (ToolIcon) return <ToolIcon size={12} className="inline mr-[4px] text-muted-foreground" />
            // Sub-agent variant: show Activity icon as fallback when no tool icon matched
            if (isSubagent) return <Activity size={10} className="inline mr-[4px] text-muted-foreground" />
            return null
          })()}
          {message}
        </span>
      </div>
    </motion.div>
  )
}

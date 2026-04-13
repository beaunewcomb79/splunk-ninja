import { useState } from 'react'
import { ChevronUp, ChevronDown } from 'lucide-react'
import { LogTerminal } from '@/components/workflow/LogTerminal'

// ── Types ────────────────────────────────────────────────────────────────────

interface LogPanelProps {
  dimmed?: boolean
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Collapsible wrapper around LogTerminal with "Agent Log" section heading.
 * Per UI-SPEC Log Panel Specification (DB-09).
 */
export function LogPanel({ dimmed = false }: LogPanelProps) {
  const [expanded, setExpanded] = useState(true)

  return (
    <div className="glass-panel rounded-lg p-[24px]">
      <div className="flex items-center justify-between mb-[16px]">
        <h2 className="text-[18px] font-semibold text-foreground">Agent Log</h2>
        <button
          type="button"
          onClick={() => setExpanded((e) => !e)}
          className="flex items-center gap-[4px] text-[14px] text-muted-foreground hover:text-foreground transition-colors duration-200 focus-visible:ring-1 focus-visible:ring-ring"
        >
          {expanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          {expanded ? 'Collapse' : 'Expand'}
        </button>
      </div>
      {expanded && <LogTerminal dimmed={dimmed} />}
    </div>
  )
}

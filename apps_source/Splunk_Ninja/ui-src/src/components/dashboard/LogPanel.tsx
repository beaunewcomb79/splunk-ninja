import { useState } from 'react'
import { ChevronUp, ChevronDown } from 'lucide-react'
import { LogTerminal } from '@/components/workflow/LogTerminal'
import { AuditLog } from '@/components/workflow/AuditLog'

// ── Types ────────────────────────────────────────────────────────────────────

interface LogPanelProps {
  dimmed?: boolean
}

// ── Component ────────────────────────────────────────────────────────────────

/**
 * Collapsible wrapper around AuditLog (default) and LogTerminal (raw fallback).
 * An Audit/Raw pill toggle in the header switches between views.
 * Per UI-SPEC Log Panel Specification (DB-09).
 */
export function LogPanel({ dimmed = false }: LogPanelProps) {
  const [expanded, setExpanded] = useState(true)
  const [viewMode, setViewMode] = useState<'audit' | 'raw'>('audit')

  return (
    <div className="glass-panel rounded-lg p-[24px]">
      <div className="flex items-center justify-between mb-[16px]">
        <h2 className="text-[18px] font-semibold text-foreground">Agent Log</h2>
        <div className="flex items-center gap-[8px]">
          {/* View mode toggle — Audit (structured) vs Raw (chronological) */}
          <div className="flex items-center rounded-md border border-border overflow-hidden">
            <button
              type="button"
              onClick={() => setViewMode('audit')}
              className={[
                'px-[10px] py-[4px] text-[12px] font-medium transition-colors duration-150',
                viewMode === 'audit'
                  ? 'bg-secondary text-foreground'
                  : 'text-muted-foreground hover:text-foreground',
              ].join(' ')}
            >
              Audit
            </button>
            <button
              type="button"
              onClick={() => setViewMode('raw')}
              className={[
                'px-[10px] py-[4px] text-[12px] font-medium transition-colors duration-150',
                viewMode === 'raw'
                  ? 'bg-secondary text-foreground'
                  : 'text-muted-foreground hover:text-foreground',
              ].join(' ')}
            >
              Raw
            </button>
          </div>

          {/* Expand / collapse button */}
          <button
            type="button"
            onClick={() => setExpanded((e) => !e)}
            className="flex items-center gap-[4px] text-[14px] text-muted-foreground hover:text-foreground transition-colors duration-200 focus-visible:ring-1 focus-visible:ring-ring"
          >
            {expanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
            {expanded ? 'Collapse' : 'Expand'}
          </button>
        </div>
      </div>

      {expanded && (
        viewMode === 'audit'
          ? <AuditLog dimmed={dimmed} />
          : <LogTerminal dimmed={dimmed} />
      )}
    </div>
  )
}

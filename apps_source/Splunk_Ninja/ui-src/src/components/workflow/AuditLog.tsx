import { useState } from 'react'
import {
  ChevronRight,
  ChevronDown,
  Hammer,
  Wrench,
  SlidersHorizontal,
  Palette,
  ShieldCheck,
  Rocket,
  CheckCircle2,
  Loader2,
  AlertCircle,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useWorkflowStore } from '@/stores/workflowStore'
import type { AgentLogEntry, StepStatus } from '@/stores/workflowStore'
import { Badge } from '@/components/ui/badge'

// ── Constants ────────────────────────────────────────────────────────────────

// Duplicate of PipelineDAG's AGENT_ICONS to avoid circular dependency
const AGENT_ICONS: Record<string, LucideIcon> = {
  'Builder':       Hammer,
  'Optimizer':     Wrench,
  'Viz Tuner':     SlidersHorizontal,
  'Theme Builder': Palette,
  'Validator':     ShieldCheck,
  'Deploy':        Rocket,
}

const PIPELINE_ORDER = ['Builder', 'Optimizer', 'Viz Tuner', 'Theme Builder', 'Validator', 'Deploy']

const AGENT_COLORS: Record<string, string> = {
  'Builder':       'text-blue-400',
  'Optimizer':     'text-amber-400',
  'Theme Builder': 'text-purple-400',
  'Validator':     'text-emerald-400',
  'Deploy':        'text-cyan-400',
  'Viz Tuner':     'text-orange-400',
}

// ── Helpers ──────────────────────────────────────────────────────────────────

function formatTime(ts: number): string {
  return new Date(ts).toLocaleTimeString('en-US', { hour12: false })
}

// ── Sub-components ───────────────────────────────────────────────────────────

interface AgentSectionProps {
  agentName: string
  entries: AgentLogEntry[]
  status: StepStatus
  defaultOpen?: boolean
}

function AgentSection({ agentName, entries, status, defaultOpen = false }: AgentSectionProps) {
  const [isOpen, setIsOpen] = useState<boolean>(defaultOpen)
  const Icon = AGENT_ICONS[agentName] ?? Hammer
  const nameColor = AGENT_COLORS[agentName] ?? 'text-foreground'

  return (
    <div>
      {/* Section header — clickable toggle */}
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center gap-[8px] w-full py-[8px] px-[12px] rounded-md hover:bg-secondary/50 transition-colors duration-150 cursor-pointer"
        aria-expanded={isOpen}
      >
        {/* Agent icon */}
        <Icon size={16} className={`${nameColor} shrink-0`} />

        {/* Agent name */}
        <span className={`text-[14px] font-semibold ${nameColor}`}>{agentName}</span>

        {/* Status indicator */}
        {status === 'running' && (
          <Loader2 size={14} className="animate-spin text-muted-foreground" />
        )}
        {status === 'complete' && (
          <CheckCircle2 size={14} className="text-[var(--color-step-complete)]" />
        )}
        {status === 'error' && (
          <AlertCircle size={14} className="text-destructive" />
        )}

        {/* Entry count badge */}
        <Badge variant="secondary" className="ml-[2px]">
          {entries.length} {entries.length === 1 ? 'entry' : 'entries'}
        </Badge>

        {/* Expand/collapse chevron — pushed to far right */}
        <span className="ml-auto">
          {isOpen
            ? <ChevronDown size={14} className="text-muted-foreground" />
            : <ChevronRight size={14} className="text-muted-foreground" />
          }
        </span>
      </button>

      {/* Entry list — visible when open */}
      {isOpen && (
        <div className="pl-[36px] pr-[12px] pb-[8px]">
          {entries.map((entry, idx) => {
            const isDetail = entry.type === 'detail'
            return (
              <div
                key={idx}
                className={[
                  'flex items-start gap-[8px] py-[2px]',
                  isDetail ? 'pl-[16px] opacity-50' : '',
                ].join(' ')}
              >
                {/* Timestamp */}
                <span className="text-[12px] text-muted-foreground font-mono w-[72px] shrink-0">
                  {formatTime(entry.ts)}
                </span>

                {/* Type badge */}
                {(entry.type === 'tool_use' || entry.type === 'tool_start') && (
                  <Badge variant="outline" className="shrink-0 text-[11px]">
                    tool
                  </Badge>
                )}
                {entry.type === 'tool_end' && (
                  <Badge variant="outline" className="shrink-0 text-[11px]">
                    result
                  </Badge>
                )}
                {isDetail && (
                  <Badge variant="outline" className="shrink-0 text-[11px] opacity-70">
                    ···
                  </Badge>
                )}

                {/* Message */}
                <span className={[
                  'break-words min-w-0',
                  isDetail ? 'text-[11px] text-muted-foreground' : 'text-[13px] text-foreground',
                ].join(' ')}>
                  {entry.message.includes('|') && entry.message.includes('---') ? (
                    <pre className="text-[12px] font-mono bg-secondary/30 rounded px-[8px] py-[4px] mt-[2px] overflow-x-auto whitespace-pre">
                      {entry.message}
                    </pre>
                  ) : /(?:pass(?:ed)?|success|complete|done)\b/i.test(entry.message) ? (
                    <span className="text-[var(--color-step-complete)]">{entry.message}</span>
                  ) : /(?:fail(?:ed)?|error|blocked)\b/i.test(entry.message) ? (
                    <span className="text-destructive">{entry.message}</span>
                  ) : (
                    entry.message
                  )}
                </span>

                {/* Duration badge */}
                {entry.duration_ms != null && (
                  <Badge variant="outline" className="shrink-0 text-[11px] text-muted-foreground ml-auto">
                    {entry.duration_ms < 1000
                      ? `${entry.duration_ms}ms`
                      : `${(entry.duration_ms / 1000).toFixed(1)}s`}
                  </Badge>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

// ── Main Component ───────────────────────────────────────────────────────────

interface AuditLogProps {
  dimmed?: boolean
}

/**
 * Per-agent accordion audit log.
 *
 * Reads agentLogs and steps from workflowStore. Renders one collapsible section
 * per agent that has log entries. Agents without entries are omitted. Agents are
 * ordered by pipeline order; unknown agents appended at the end. The last agent
 * with entries is open by default.
 */
export function AuditLog({ dimmed = false }: AuditLogProps) {
  const agentLogs = useWorkflowStore((s) => s.agentLogs)
  const steps = useWorkflowStore((s) => s.steps)

  // Compute ordered list of agents that have entries
  const knownAgentsWithEntries = PIPELINE_ORDER.filter(
    (name) => agentLogs[name] && agentLogs[name].length > 0
  )

  // Also include any agent names not in PIPELINE_ORDER (future agents)
  const unknownAgentsWithEntries = Object.keys(agentLogs).filter(
    (name) => !PIPELINE_ORDER.includes(name) && agentLogs[name].length > 0
  )

  const activeAgents = [...knownAgentsWithEntries, ...unknownAgentsWithEntries]

  return (
    <div className={dimmed ? 'opacity-40 pointer-events-none' : ''}>
      <div className="flex flex-col gap-[4px]">
        {activeAgents.length === 0 ? (
          <p className="text-[13px] text-muted-foreground">No agent activity recorded yet.</p>
        ) : (
          activeAgents.map((agentName) => {
            const stepMatch = steps.find((s) => s.name === agentName)
            const status: StepStatus = stepMatch?.status ?? 'idle'

            return (
              <AgentSection
                key={agentName}
                agentName={agentName}
                entries={agentLogs[agentName]}
                status={status}
                defaultOpen={true}
              />
            )
          })
        )}
      </div>
    </div>
  )
}

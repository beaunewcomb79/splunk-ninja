import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { Hammer, Wrench, Palette, CheckCircle2 } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useWorkflowStore } from '@/stores/workflowStore'
import type { StepState, StepStatus, AgentLogEntry } from '@/stores/workflowStore'

// ── Config ──────────────────────────────────────────────────────────────────

const STAGE_CONFIG: { name: string; label: string; icon: LucideIcon; color: string }[] = [
  { name: 'Builder',       label: 'BUILD',    icon: Hammer,      color: '#3DA97C' },
  { name: 'Optimizer',     label: 'OPTIMIZE', icon: Wrench,      color: '#2E7DA8' },
  { name: 'Theme Builder', label: 'THEME',    icon: Palette,     color: '#A855F7' },
]

// ── Donut Progress Ring ─────────────────────────────────────────────────────

function DonutRing({ percent, color, size = 96 }: { percent: number; color: string; size?: number }) {
  const strokeWidth = 6
  const r = (size - strokeWidth) / 2
  const circumference = 2 * Math.PI * r
  const offset = circumference * (1 - percent / 100)

  return (
    <div className="relative flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="absolute inset-0 -rotate-90">
        <circle
          cx={size / 2} cy={size / 2} r={r}
          fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth={strokeWidth}
        />
        <motion.circle
          cx={size / 2} cy={size / 2} r={r}
          fill="none" stroke={color} strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circumference}
          initial={{ strokeDashoffset: circumference }}
          animate={{ strokeDashoffset: offset }}
          transition={{ duration: 0.8, ease: 'easeOut' }}
        />
      </svg>
      <span className="text-[20px] font-bold text-foreground">{percent}%</span>
    </div>
  )
}

// ── Elapsed Timer ───────────────────────────────────────────────────────────

function ElapsedTimer({ startedAt, endedAt }: { startedAt?: number; endedAt?: number }) {
  const [now, setNow] = useState(Date.now())

  useEffect(() => {
    if (!startedAt || endedAt) return
    const id = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(id)
  }, [startedAt, endedAt])

  if (!startedAt) return <span className="text-muted-foreground">—</span>

  const elapsed = (endedAt ?? now) - startedAt
  const secs = Math.floor(elapsed / 1000)
  const mins = Math.floor(secs / 60)
  const display = mins > 0 ? `${mins}m ${secs % 60}s` : `${secs}s`

  return <span className="font-mono">{display}</span>
}

// ── Stage Card ──────────────────────────────────────────────────────────────

interface StageCardProps {
  config: typeof STAGE_CONFIG[number]
  step: StepState
  stageIndex: number
  logs: AgentLogEntry[]
  isActive: boolean
}

function computeStageProgress(step: StepState, logs: AgentLogEntry[]): number {
  if (step.status === 'complete') return 100
  if (step.status === 'idle') return 0
  if (step.status === 'error') return 0
  // Running: estimate from log entries (tool_start/tool_end pairs)
  const toolStarts = logs.filter((e) => e.type === 'tool_start' || e.type === 'tool_use').length
  const toolEnds = logs.filter((e) => e.type === 'tool_end').length
  if (toolStarts === 0) return 5 // just started
  // Cap at 95% until complete
  return Math.min(95, Math.round((toolEnds / Math.max(toolStarts, toolEnds + 2)) * 100))
}

function StageCard({ config, step, stageIndex, logs, isActive }: StageCardProps) {
  const percent = computeStageProgress(step, logs)
  const totalTokens = logs.reduce((sum, e) => sum + (e.duration_ms ?? 0), 0)
  const endedAt = step.status === 'complete' || step.status === 'error'
    ? (logs.length > 0 ? logs[logs.length - 1].ts : undefined)
    : undefined

  return (
    <motion.div
      className={[
        'rounded-lg border p-[16px] flex flex-col gap-[12px] min-w-[200px] flex-1',
        isActive ? 'border-[color:var(--color-link-blue)]' : 'border-border/40',
        step.status === 'idle' ? 'opacity-40' : '',
      ].join(' ')}
      style={{
        background: isActive
          ? 'rgba(46, 125, 168, 0.05)'
          : 'rgba(15, 26, 36, 0.6)',
        borderStyle: isActive ? 'dashed' : 'solid',
      }}
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: step.status === 'idle' ? 0.4 : 1, y: 0 }}
      transition={{ delay: stageIndex * 0.1 }}
    >
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <span className="text-[11px] text-muted-foreground font-mono">
            STAGE_{String(stageIndex + 1).padStart(2, '0')}
          </span>
          <h3 className="text-[16px] font-bold text-foreground leading-tight">
            {config.label}
          </h3>
        </div>
        {step.status === 'complete' && (
          <span className="flex items-center gap-[4px] text-[11px] font-semibold px-[8px] py-[2px] rounded-full"
            style={{ background: 'rgba(61, 169, 124, 0.15)', color: '#3DA97C' }}
          >
            <CheckCircle2 size={12} /> VALIDATED
          </span>
        )}
      </div>

      {/* Donut + Stats row */}
      <div className="flex items-center gap-[16px]">
        <DonutRing percent={percent} color={config.color} />
        <div className="flex flex-col gap-[6px] text-[12px]">
          <div className="flex justify-between gap-[16px]">
            <span className="text-muted-foreground">Duration</span>
            <ElapsedTimer startedAt={step.runningStartedAt} endedAt={endedAt} />
          </div>
          <div className="flex justify-between gap-[16px]">
            <span className="text-muted-foreground">Tools</span>
            <span className="font-mono">{logs.filter((e) => e.type === 'tool_end').length}</span>
          </div>
          {totalTokens > 0 && (
            <div className="flex justify-between gap-[16px]">
              <span className="text-muted-foreground">Time in tools</span>
              <span className="font-mono">{(totalTokens / 1000).toFixed(1)}s</span>
            </div>
          )}
        </div>
      </div>

      {/* Status line */}
      {step.actionText && step.status === 'running' && (
        <p className="text-[11px] text-muted-foreground truncate flex items-center gap-[6px]">
          <span className="inline-block w-[6px] h-[6px] rounded-full animate-pulse" style={{ background: config.color }} />
          {step.actionText}
        </p>
      )}
    </motion.div>
  )
}

// ── Checklist Panel ─────────────────────────────────────────────────────────

function StageChecklist({ logs, stepName, color }: { logs: AgentLogEntry[]; stepName: string; color: string }) {
  const toolEvents = logs.filter((e) => e.type === 'tool_end' || e.type === 'tool_start' || e.type === 'tool_use')
  if (toolEvents.length === 0) return null

  // Group by unique tool names (dedupe consecutive same-name)
  const seen = new Set<string>()
  const items: { name: string; done: boolean }[] = []
  for (const e of logs) {
    if (e.type === 'tool_start' || e.type === 'tool_use') {
      const name = e.message.split(':')[0].trim()
      if (!seen.has(name)) {
        seen.add(name)
        items.push({ name, done: false })
      }
    }
    if (e.type === 'tool_end') {
      const name = e.message.split(' ')[0].trim()
      const item = items.find((i) => i.name === name && !i.done)
      if (item) item.done = true
    }
  }

  return (
    <div className="flex flex-col gap-[2px]">
      <span className="text-[11px] font-semibold mb-[4px]" style={{ color }}>{stepName}</span>
      {items.slice(-6).map((item, i) => (
        <div key={i} className="flex items-center gap-[6px] text-[11px]">
          {item.done
            ? <CheckCircle2 size={11} className="text-[#3DA97C] shrink-0" />
            : <span className="w-[11px] h-[11px] rounded-full border border-border/60 shrink-0" />
          }
          <span className={item.done ? 'text-muted-foreground' : 'text-foreground'}>{item.name}</span>
        </div>
      ))}
    </div>
  )
}

// ── Main Component ──────────────────────────────────────────────────────────

export function PipelineStages() {
  const steps = useWorkflowStore((s) => s.steps)
  const agentLogs = useWorkflowStore((s) => s.agentLogs)
  const phase = useWorkflowStore((s) => s.phase)
  const buildUsage = useWorkflowStore((s) => s.buildUsage)

  const visibleSteps = steps.filter((s) => STAGE_CONFIG.some((c) => c.name === s.name))
  const activeStep = visibleSteps.find((s) => s.status === 'running')

  // Overall progress: completed stages / total visible stages
  const completedCount = visibleSteps.filter((s) => s.status === 'complete').length
  const overallPercent = Math.round((completedCount / visibleSteps.length) * 100)

  return (
    <section role="region" aria-label="Dashboard build pipeline" className="w-full">
      <div className="glass-panel w-full rounded-lg p-[20px]">
        {/* Header */}
        <div className="flex items-center justify-between mb-[16px]">
          <h2 className="text-[18px] font-semibold text-foreground">Pipeline</h2>
          {phase === 'running' && (
            <span className="text-[12px] text-muted-foreground font-mono">
              Overall: {overallPercent}%
            </span>
          )}
          {buildUsage && phase === 'complete' && (
            <span className="text-[12px] text-muted-foreground font-mono">
              {buildUsage.input_tokens?.toLocaleString() ?? 0} in / {buildUsage.output_tokens?.toLocaleString() ?? 0} out tokens
            </span>
          )}
        </div>

        {/* Stage cards row */}
        <div className="flex flex-row gap-[12px]">
          {/* Stage cards (left/center) */}
          <div className="flex flex-row gap-[12px] flex-1 min-w-0">
            {STAGE_CONFIG.map((config, i) => {
              const step = visibleSteps.find((s) => s.name === config.name) ?? { name: config.name, status: 'idle' as StepStatus }
              const logs = agentLogs[config.name] ?? []
              return (
                <StageCard
                  key={config.name}
                  config={config}
                  step={step}
                  stageIndex={i}
                  logs={logs}
                  isActive={activeStep?.name === config.name}
                />
              )
            })}
          </div>

          {/* Checklist panel (right) */}
          {phase !== 'idle' && (
            <div className="w-[180px] shrink-0 rounded-lg border border-border/40 p-[12px] flex flex-col gap-[10px]"
              style={{ background: 'rgba(15, 26, 36, 0.6)' }}
            >
              <span className="text-[11px] font-semibold text-muted-foreground uppercase tracking-wider">Steps</span>
              {STAGE_CONFIG.map((config) => {
                const logs = agentLogs[config.name] ?? []
                if (logs.length === 0) return null
                return (
                  <StageChecklist
                    key={config.name}
                    logs={logs}
                    stepName={config.label}
                    color={config.color}
                  />
                )
              })}
            </div>
          )}
        </div>

        {/* Idle state */}
        {phase === 'idle' && (
          <p className="text-[14px] leading-[1.5] text-center mt-[12px] text-muted-foreground">
            Select a command and run a workflow to see the pipeline activate.
          </p>
        )}
      </div>
    </section>
  )
}

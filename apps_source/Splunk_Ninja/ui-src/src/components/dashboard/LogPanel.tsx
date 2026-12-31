import { memo, useEffect, useRef, useState } from 'react'
import { ChevronDown, ChevronRight } from 'lucide-react'
import { formatClock, formatDuration } from '@/lib/format'
import type { Activity, StageState } from '@/lib/runState'

const STATUS_TEXT: Record<Activity['status'], { label: string; color: string }> = {
  running: { label: 'running', color: 'text-[var(--color-step-running)]' },
  ok: { label: 'ok', color: 'text-[var(--color-step-complete)]' },
  error: { label: 'error', color: 'text-red-400' },
  denied: { label: 'denied', color: 'text-amber-400' },
}

/** What each stage did, step by step. Memoized: the run view redraws every second. */
export const LogPanel = memo(function LogPanel({ stages }: { stages: StageState[] }) {
  const [opened, setOpened] = useState<Record<string, boolean>>({})
  const scrollRef = useRef<HTMLDivElement>(null)
  const followTail = useRef(true)

  const active = stages.filter((s) => s.activities.length > 0)
  // The latest stage is open unless the user decided otherwise.
  const latest = active.at(-1)?.key

  useEffect(() => {
    const el = scrollRef.current
    if (el && followTail.current) el.scrollTop = el.scrollHeight
  }, [stages])

  return (
    <section aria-label="Activity log" className="surface rounded-lg">
      <h2 className="px-[16px] py-[12px] !text-[15px] !font-semibold text-foreground border-b border-white/10">
        Activity
      </h2>
      <div
        ref={scrollRef}
        onScroll={(e) => {
          const el = e.currentTarget
          followTail.current = el.scrollHeight - el.scrollTop - el.clientHeight < 24
        }}
        className="max-h-[380px] overflow-y-auto py-[6px]"
      >
        {active.length === 0 && (
          <p className="px-[16px] py-[8px] text-[13px] text-muted-foreground">Nothing has happened yet.</p>
        )}
        {active.map((stage) => {
          const isOpen = opened[stage.key] ?? stage.key === latest
          const Chevron = isOpen ? ChevronDown : ChevronRight
          return (
            <div key={stage.key}>
              <button
                type="button"
                aria-expanded={isOpen}
                onClick={() => setOpened((prev) => ({ ...prev, [stage.key]: !isOpen }))}
                className="flex items-center gap-[8px] w-full px-[16px] py-[7px] text-left hover:bg-white/[0.04] transition-colors"
              >
                <Chevron size={14} className="text-muted-foreground shrink-0" aria-hidden="true" />
                <span className="text-[14px] font-medium text-foreground">{stage.label}</span>
                <span className="text-[13px] text-muted-foreground">
                  {stage.activities.length} {stage.activities.length === 1 ? 'step' : 'steps'}
                </span>
              </button>
              {isOpen && (
                <ul className="pb-[8px]">
                  {stage.activities.map((a) => (
                    <ActivityRow key={a.id} activity={a} stageRunning={stage.status === 'running'} />
                  ))}
                </ul>
              )}
            </div>
          )
        })}
      </div>
    </section>
  )
})

function ActivityRow({ activity, stageRunning }: { activity: Activity; stageRunning: boolean }) {
  const [expanded, setExpanded] = useState(false)
  // A step still open when its stage ended never reported a result.
  const unfinished = activity.status === 'running' && !stageRunning
  const status = STATUS_TEXT[activity.status]

  return (
    <li className="grid grid-cols-[68px_1fr_auto] gap-x-[12px] pl-[38px] pr-[16px] py-[3px] text-[13px] leading-[1.45]">
      <span className="font-mono text-[12px] leading-[19px] text-muted-foreground">{formatClock(activity.ts)}</span>
      <div className="min-w-0">
        <p className={`break-words ${activity.kind === 'text' ? 'text-muted-foreground' : 'text-foreground'}`}>
          {activity.message}
        </p>
        {activity.detail && (
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            aria-expanded={expanded}
            className={[
              'block w-full text-left font-mono !text-[12px] text-muted-foreground hover:text-foreground',
              expanded ? 'whitespace-pre-wrap break-words' : 'truncate',
            ].join(' ')}
          >
            {activity.detail}
          </button>
        )}
      </div>
      <span className="text-muted-foreground tabular-nums whitespace-nowrap">
        {[
          activity.rows == null ? null : `${activity.rows.toLocaleString()} ${activity.rows === 1 ? 'row' : 'rows'}`,
          formatDuration(activity.durationMs),
        ].filter(Boolean).join(' · ')}
        {activity.kind === 'tool' && (
          <span className={`inline-block w-[64px] text-right ${unfinished ? 'text-muted-foreground' : status.color}`}>
            {unfinished ? 'no result' : status.label}
          </span>
        )}
      </span>
    </li>
  )
}

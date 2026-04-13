import { Badge } from '@/components/ui/badge'
import type { RunHistoryItem as RunHistoryItemType } from '@/stores/workflowStore'

interface RunHistoryItemProps {
  run: RunHistoryItemType
}

function formatRelativeTime(isoString: string): string {
  const now = Date.now()
  const then = new Date(isoString).getTime()
  if (isNaN(then)) return isoString

  const diffMs = now - then
  const diffSec = Math.floor(diffMs / 1000)
  const diffMin = Math.floor(diffSec / 60)
  const diffHr = Math.floor(diffMin / 60)
  const diffDay = Math.floor(diffHr / 24)

  if (diffSec < 60) return 'just now'
  if (diffMin < 60) return `${diffMin} min ago`
  if (diffHr < 24) return `${diffHr}h ago`
  return `${diffDay}d ago`
}

function formatDuration(ms: number | null): string {
  if (ms === null) return ''
  const totalSec = Math.floor(ms / 1000)
  const minutes = Math.floor(totalSec / 60)
  const seconds = totalSec % 60
  if (minutes > 0) return `${minutes}m ${seconds}s`
  return `${totalSec}s`
}

function getCommandSlug(command: string): string {
  // e.g. "dash:studio:create" -> "create"
  const parts = command.split(':')
  return parts[parts.length - 1] ?? command
}

const STATUS_STYLES: Record<
  RunHistoryItemType['status'],
  { badge: string; label: string }
> = {
  complete: {
    badge: 'bg-[var(--color-step-complete)]/10 text-[var(--color-step-complete)] border border-[var(--color-step-complete)]/30',
    label: 'Complete',
  },
  error: {
    badge: 'bg-destructive/10 text-destructive border border-destructive/30',
    label: 'Failed',
  },
  cancelled: {
    badge: 'bg-secondary text-muted-foreground border border-border',
    label: 'Aborted',
  },
  running: {
    badge: 'bg-[var(--color-step-running)]/10 text-[var(--color-step-running)] border border-[var(--color-step-running)]/30',
    label: 'Running',
  },
}

export function RunHistoryItem({ run }: RunHistoryItemProps) {
  const statusStyle = STATUS_STYLES[run.status]
  const slug = getCommandSlug(run.command)
  const relativeTime = formatRelativeTime(run.started_at)
  const duration = formatDuration(run.duration_ms)

  return (
    <div className="flex items-center gap-[8px] py-[8px] border-b border-border">
      <Badge className={`text-[12px] ${statusStyle.badge}`}>
        {statusStyle.label}
      </Badge>
      <span className="text-[14px] text-foreground flex-1 truncate">
        {slug}
      </span>
      <div className="flex flex-col items-end gap-[2px] flex-shrink-0">
        <span className="text-[12px] text-muted-foreground">{relativeTime}</span>
        {duration && (
          <span className="text-[12px] text-muted-foreground">{duration}</span>
        )}
      </div>
    </div>
  )
}

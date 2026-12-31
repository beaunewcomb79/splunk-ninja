import { useGatewayStore } from '@/stores/gatewayStore'

interface HealthDotProps {
  collapsed: boolean
}

function formatTime(date: Date): string {
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

export function HealthDot({ collapsed }: HealthDotProps) {
  const { status, latencyMs, lastChecked, errorMessage, tokenRefused } = useGatewayStore()
  const refused = status === 'connected' && tokenRefused

  const dotColor = refused
    ? 'bg-destructive'
    : status === 'connected'
      ? 'bg-[var(--color-status-connected)]'
      : status === 'connecting'
        ? 'bg-[var(--color-status-connecting)]'
        : 'bg-destructive'

  const badgeText = refused
    ? 'Token refused'
    : status === 'connected'
      ? 'Connected'
      : status === 'connecting'
        ? 'Connecting...'
        : 'Unreachable'

  const detailText = refused
    ? 'Check Settings'
    : status === 'connected'
      ? `${latencyMs ?? '?'}ms · ${lastChecked ? formatTime(lastChecked) : '—'}`
      : status === 'connecting'
        ? 'Checking...'
        : errorMessage || 'Check Settings'

  return (
    <div
      role="status"
      aria-live="polite"
      aria-label={badgeText}
      className={collapsed ? 'flex justify-center items-center cursor-default min-h-[36px] w-full' : 'flex items-center gap-2 cursor-default min-h-[36px] px-[2px]'}
    >
      <span
        className={['inline-block h-2 w-2 shrink-0 rounded-full', dotColor].join(' ')}
      />
      {!collapsed && (
        <div className="flex flex-col">
          <span className="text-[12px] text-muted-foreground leading-[1.3]">
            {badgeText}
          </span>
          <span className="text-[10px] text-muted-foreground/60 leading-[1.2]">
            {detailText}
          </span>
        </div>
      )}
    </div>
  )
}

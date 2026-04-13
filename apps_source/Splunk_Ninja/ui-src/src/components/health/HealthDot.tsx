import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'
import { useGatewayStore } from '@/stores/gatewayStore'

interface HealthDotProps {
  collapsed: boolean
}

function formatTime(date: Date): string {
  return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
}

export function HealthDot({ collapsed }: HealthDotProps) {
  const { status, latencyMs, lastChecked, errorMessage } = useGatewayStore()

  const dotColor =
    status === 'connected'
      ? 'bg-[#3DA97C]'
      : status === 'connecting'
        ? 'bg-[#D4891A] animate-health-pulse'
        : 'bg-[#C0392B]'

  const badgeText =
    status === 'connected'
      ? 'Connected'
      : status === 'connecting'
        ? 'Connecting...'
        : 'Unreachable'

  const tooltipContent =
    status === 'connected'
      ? `Gateway reachable · ${latencyMs ?? '?'}ms · Last checked ${lastChecked ? formatTime(lastChecked) : '—'}`
      : status === 'connecting'
        ? 'Checking gateway connection...'
        : 'Cannot reach gateway. Check the URL and auth token in Settings.'

  return (
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger asChild>
          <div
            role="status"
            aria-live="polite"
            aria-label={badgeText}
            className="flex items-center gap-2 cursor-default min-h-[36px]"
          >
            <span
              className={['inline-block h-2 w-2 shrink-0 rounded-full', dotColor].join(' ')}
            />
            {!collapsed && (
              <span className="text-[12px] text-[#8A9BA8] leading-[1.3]">
                {badgeText}
              </span>
            )}
          </div>
        </TooltipTrigger>
        <TooltipContent side="right">
          {tooltipContent}
          {errorMessage && status === 'error' && (
            <span className="block text-[#C0392B] text-xs mt-1">{errorMessage}</span>
          )}
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  )
}

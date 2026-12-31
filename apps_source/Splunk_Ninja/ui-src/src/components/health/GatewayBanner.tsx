import { AlertCircle } from 'lucide-react'
import { Alert, AlertTitle, AlertDescription } from '@/components/ui/alert'
import { useGatewayStore } from '@/stores/gatewayStore'

export function GatewayBanner() {
  const status = useGatewayStore((s) => s.status)

  const tokenRefused = useGatewayStore((s) => s.tokenRefused)
  const unreachable = status === 'error'

  if (!unreachable && !tokenRefused) return null

  return (
    <Alert
      className="mb-6 bg-destructive/10 border-destructive/40 text-foreground"
    >
      <AlertCircle className="h-4 w-4 text-destructive" />
      <AlertTitle className="text-foreground">{unreachable ? 'Gateway Unreachable' : 'Auth token refused'}</AlertTitle>
      <AlertDescription className="text-foreground/80">
        {unreachable
          ? 'The gateway cannot be reached. Update the gateway URL or auth token in Settings.'
          : 'The gateway refused the auth token. Update it in Settings.'}
      </AlertDescription>
    </Alert>
  )
}

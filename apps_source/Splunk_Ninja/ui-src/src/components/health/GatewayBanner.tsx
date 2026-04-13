import { AlertCircle } from 'lucide-react'
import { Alert, AlertTitle, AlertDescription } from '@/components/ui/alert'
import { useGatewayStore } from '@/stores/gatewayStore'

export function GatewayBanner() {
  const status = useGatewayStore((s) => s.status)

  if (status !== 'error') return null

  return (
    <Alert
      className="mb-6 bg-destructive/10 border-destructive/40 text-foreground"
    >
      <AlertCircle className="h-4 w-4 text-destructive" />
      <AlertTitle className="text-foreground">Gateway Unreachable</AlertTitle>
      <AlertDescription className="text-foreground/80">
        The gateway cannot be reached. Update the gateway URL or auth token in Settings.
      </AlertDescription>
    </Alert>
  )
}

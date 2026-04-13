import { AlertCircle } from 'lucide-react'
import { Alert, AlertTitle, AlertDescription } from '@/components/ui/alert'
import { useGatewayStore } from '@/stores/gatewayStore'

export function GatewayBanner() {
  const status = useGatewayStore((s) => s.status)

  if (status !== 'error') return null

  return (
    <Alert
      className="mb-6 bg-[#3A1810] border-[#C0392B]/40 text-[#E8EEF2]"
    >
      <AlertCircle className="h-4 w-4 text-[#C0392B]" />
      <AlertTitle className="text-[#E8EEF2]">Gateway Unreachable</AlertTitle>
      <AlertDescription className="text-[#E8EEF2]/80">
        The gateway cannot be reached. Update the gateway URL or auth token in Settings.
      </AlertDescription>
    </Alert>
  )
}

import { useEffect } from 'react'
import { useGatewayStore } from '@/stores/gatewayStore'
import { blockingChecks, useReadinessStore } from '@/stores/readinessStore'
import { isBuilding, useRunStore } from '@/stores/runStore'

const POLL_MS = 30_000

/** Keep the readiness checks current while the gateway is connected. */
export function useReadinessPolling(): void {
  const connected = useGatewayStore((s) => s.status === 'connected')
  const authToken = useGatewayStore((s) => s.authToken)
  const refresh = useReadinessStore((s) => s.refresh)

  useEffect(() => {
    if (!connected) return
    void refresh()
    const timer = setInterval(() => { void refresh() }, POLL_MS)
    return () => clearInterval(timer)
  }, [connected, authToken, refresh])
}

/** Why a build cannot start right now, or null when it can. */
export function useStartBlock(): string | null {
  const gatewayStatus = useGatewayStore((s) => s.status)
  const tokenRefused = useGatewayStore((s) => s.tokenRefused)
  const ready = useReadinessStore((s) => s.ready)
  const checks = useReadinessStore((s) => s.checks)
  const building = useRunStore((s) => Object.values(s.runs).some(isBuilding))

  if (gatewayStatus === 'error') return 'Builds cannot start because the gateway cannot be reached.'
  if (tokenRefused) return 'Builds cannot start because the gateway refused the auth token.'
  if (ready === false) return blockingChecks(checks).map((c) => c.message).join(' ') || 'The gateway is not ready to build.'
  if (building) return 'Another build is running.'
  return null
}

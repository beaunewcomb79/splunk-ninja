import { useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { getActiveRun } from '@/lib/gateway'
import { useGatewayStore } from '@/stores/gatewayStore'
import { useRunStore } from '@/stores/runStore'

/** On connecting to the gateway, open the build that is already going on, if any. */
export function useReattach(): void {
  const usable = useGatewayStore((s) => s.status === 'connected' && !s.tokenRefused)
  const gatewayUrl = useGatewayStore((s) => s.gatewayUrl)
  const authToken = useGatewayStore((s) => s.authToken)
  const navigate = useNavigate()

  useEffect(() => {
    if (!usable || useRunStore.getState().shownId) return
    getActiveRun()
      .then((active) => {
        if (!active || useRunStore.getState().shownId) return
        useRunStore.getState().follow(active.run_id, active)
        navigate('/dashboards')
      })
      .catch(() => {
        // The next successful connection asks again.
      })
  }, [usable, gatewayUrl, authToken, navigate])
}

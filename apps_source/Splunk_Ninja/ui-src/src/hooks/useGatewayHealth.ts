import { useEffect, useRef } from 'react'
import { useGatewayStore } from '@/stores/gatewayStore'

const POLL_INTERVAL_CONNECTED = 30000  // 30s when healthy
const POLL_INTERVAL_ERROR = 10000      // 10s when in error (faster retry)

export function useGatewayHealth() {
  const { gatewayUrl, status, setStatus } = useGatewayStore()
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null)

  useEffect(() => {
    if (!gatewayUrl) {
      setStatus('error', undefined, 'No gateway URL configured')
      return
    }

    const checkHealth = async () => {
      const start = performance.now()
      try {
        const res = await fetch(`${gatewayUrl}/ui/health`, {
          signal: AbortSignal.timeout(5000),
        })
        if (res.ok) {
          const elapsed = Math.round(performance.now() - start)
          setStatus('connected', elapsed)
        } else {
          setStatus('error', undefined, `Gateway returned ${res.status}`)
        }
      } catch (err) {
        const message = err instanceof Error ? err.message : 'Network error'
        setStatus('error', undefined, message)
      }
    }

    // Initial check
    setStatus('connecting')
    void checkHealth()

    // Polling — use error interval when in error state for faster retry
    const interval = status === 'error' ? POLL_INTERVAL_ERROR : POLL_INTERVAL_CONNECTED
    intervalRef.current = setInterval(() => { void checkHealth() }, interval)

    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current)
    }
  }, [gatewayUrl, status === 'error', setStatus])

  return null
}

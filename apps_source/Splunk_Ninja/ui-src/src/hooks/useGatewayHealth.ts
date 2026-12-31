import { useEffect } from 'react'
import { useGatewayStore } from '@/stores/gatewayStore'

const POLL_MS = 30_000
const RETRY_MS = 10_000

/** Check the gateway now and then, more often while it does not answer. */
export function useGatewayHealth(): void {
  const gatewayUrl = useGatewayStore((s) => s.gatewayUrl)
  const setStatus = useGatewayStore((s) => s.setStatus)

  // This must not depend on `status`, which it sets itself: that would start a new
  // check on every change, without any pause.
  useEffect(() => {
    if (!gatewayUrl) {
      setStatus('error', undefined, 'No gateway URL configured')
      return
    }

    let stopped = false
    let timer: ReturnType<typeof setTimeout> | undefined

    const check = async () => {
      const start = performance.now()
      let failure: string | null = null
      try {
        const res = await fetch(`${gatewayUrl}/ui/health`, { signal: AbortSignal.timeout(5000) })
        if (!res.ok) failure = `Gateway returned ${res.status}`
      } catch (err) {
        failure = err instanceof Error ? err.message : 'Network error'
      }
      if (stopped) return
      if (failure) setStatus('error', undefined, failure)
      else setStatus('connected', Math.round(performance.now() - start))
      timer = setTimeout(() => { void check() }, failure ? RETRY_MS : POLL_MS)
    }

    setStatus('connecting')
    void check()
    return () => {
      stopped = true
      clearTimeout(timer)
    }
  }, [gatewayUrl, setStatus])
}

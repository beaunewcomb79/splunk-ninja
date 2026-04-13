import { useState, useEffect } from 'react'

/**
 * Count elapsed seconds from a start timestamp.
 * Returns 0 when startedAt is null (step not running).
 * Used by InfoBubble to display "(12s)" next to action text.
 */
export function useElapsedTimer(startedAt: number | null): number {
  const [seconds, setSeconds] = useState(0)

  useEffect(() => {
    if (startedAt === null) {
      setSeconds(0)
      return
    }

    // Set initial value immediately
    setSeconds(Math.floor((Date.now() - startedAt) / 1000))

    const id = setInterval(() => {
      setSeconds(Math.floor((Date.now() - startedAt) / 1000))
    }, 1000)

    return () => clearInterval(id)
  }, [startedAt])

  return seconds
}

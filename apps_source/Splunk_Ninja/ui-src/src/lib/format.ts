// Display formatting shared by the run view and the build list.
// Missing values return null so each caller chooses what to show; zero is a real
// value (a free or fully cached call) and must not be confused with missing.

/** `$1.23`; three decimals below ten cents, where two would round to noise. */
export function formatCost(usd: number | null | undefined): string | null {
  if (usd == null) return null
  return `$${usd.toFixed(usd > 0 && usd < 0.1 ? 3 : 2)}`
}

/** `8s`, `3m 05s`, `1h 02m`. */
export function formatElapsed(ms: number | null | undefined): string | null {
  if (ms == null) return null
  const seconds = Math.floor(ms / 1000)
  if (seconds < 60) return `${seconds}s`
  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) return `${minutes}m ${pad(seconds % 60)}s`
  return `${Math.floor(minutes / 60)}h ${pad(minutes % 60)}m`
}

/** Tool durations: `340ms`, `1.2s`, then as formatElapsed. */
export function formatDuration(ms: number | null | undefined): string | null {
  if (ms == null) return null
  if (ms < 1000) return `${Math.round(ms)}ms`
  if (ms < 60_000) return `${(ms / 1000).toFixed(1)}s`
  return formatElapsed(ms)
}

export function formatTokens(n: number | null | undefined): string | null {
  if (n == null) return null
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}k`
  return String(n)
}

/** Clock time of an event, from epoch seconds. */
export function formatClock(ts: number): string {
  return new Date(ts * 1000).toLocaleTimeString('en-US', { hour12: false })
}

function pad(n: number): string {
  return String(n).padStart(2, '0')
}

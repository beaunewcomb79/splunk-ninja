// Shared display-formatting helpers for build records and pipeline UI.
// Keep each helper pure and null-aware so callers can compose them into
// JSX ternary expressions without fearing runtime crashes.

/**
 * Format a USD amount as a currency string.
 *
 * Returns `null` for nullish input so the caller can choose its own display
 * sentinel (e.g. `—` in a table cell, hidden field in a popup). NEVER returns
 * `"$0.00"` for nullish input — `0` is a distinct meaningful value (cache hit,
 * free model) and must NOT be conflated with missing data. See
 * `.planning/research/PITFALLS.md` §Pitfall 6 for the full rationale.
 *
 * @param usd dollar amount, or nullish
 * @returns `"$N.NN"` for numeric input, `null` for nullish input
 */
export function formatCost(usd: number | null | undefined): string | null {
  if (usd == null) return null
  return `$${usd.toFixed(2)}`
}

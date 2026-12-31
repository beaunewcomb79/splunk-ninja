// Totals for the Usage page. A figure that was never recorded is counted as
// missing, not as zero, so the page never shows a total that is quietly too low.

import { recordedInputTokens, type BuildRecord } from './buildRecord.ts'

export interface RecordedTotal {
  /** Null when no build recorded this figure. */
  total: number | null
  /** Builds that did not record it. */
  missing: number
}

export interface ModelUsage {
  model: string
  builds: number
  cost: RecordedTotal
}

export interface UsageStats {
  builds: number
  input: RecordedTotal
  output: RecordedTotal
  cost: RecordedTotal
  averageDurationMs: number | null
  models: ModelUsage[]
}

function sum(values: (number | null | undefined)[]): RecordedTotal {
  const recorded = values.filter((v): v is number => v != null)
  return {
    total: recorded.length === 0 ? null : recorded.reduce((a, b) => a + b, 0),
    missing: values.length - recorded.length,
  }
}

export function computeUsageStats(builds: BuildRecord[]): UsageStats {
  const durations = builds.flatMap((b) => (b.duration_ms ? [b.duration_ms] : []))

  const byModel = new Map<string, BuildRecord[]>()
  for (const build of builds) {
    const model = build.model || 'unknown'
    byModel.set(model, [...(byModel.get(model) ?? []), build])
  }

  return {
    builds: builds.length,
    input: sum(builds.map(recordedInputTokens)),
    output: sum(builds.map((b) => b.output_tokens)),
    cost: sum(builds.map((b) => b.cost_usd)),
    averageDurationMs: durations.length === 0 ? null : durations.reduce((a, b) => a + b, 0) / durations.length,
    models: [...byModel]
      .map(([model, rows]) => ({ model, builds: rows.length, cost: sum(rows.map((b) => b.cost_usd)) }))
      .sort((a, b) => (b.cost.total ?? 0) - (a.cost.total ?? 0)),
  }
}

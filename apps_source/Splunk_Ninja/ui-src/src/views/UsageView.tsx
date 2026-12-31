import { useEffect, useState } from 'react'
import { formatCost, formatElapsed, formatTokens } from '@/lib/format'
import { getBuildRecords } from '@/lib/splunk'
import { computeUsageStats, type RecordedTotal, type UsageStats } from '@/lib/usageStats'

export function UsageView() {
  const [stats, setStats] = useState<UsageStats | null>(null)
  const [error, setError] = useState<string | null>(null)

  // Read from KV Store so totals show without a gateway connection. Deleted
  // builds are included because their tokens were still spent.
  useEffect(() => {
    getBuildRecords({ includeDeleted: true })
      .then((builds) => setStats(computeUsageStats(builds)))
      .catch((err: unknown) => setError(err instanceof Error ? err.message : String(err)))
  }, [])

  return (
    <div className="flex flex-col gap-[24px] pt-[8px]">
      <div>
        <h1 className="!text-[20px] !font-semibold text-foreground">Usage</h1>
        <p className="text-[14px] text-muted-foreground mt-[4px]">
          What every saved build used, deleted ones included.
        </p>
      </div>

      {error && <p role="alert" className="text-[14px] text-red-300">Usage could not be loaded. {error}</p>}

      {stats && (
        <>
          <dl className="surface rounded-lg grid grid-cols-2 lg:grid-cols-5 lg:divide-x divide-white/10">
            <Total label="Builds" value={String(stats.builds)} />
            <Total label="Input tokens, cached included" value={formatTokens(stats.input.total)} note={missingNote(stats.input)} />
            <Total label="Output tokens" value={formatTokens(stats.output.total)} note={missingNote(stats.output)} />
            <Total label="Cost" value={formatCost(stats.cost.total)} note={missingNote(stats.cost)} />
            <Total label="Average build time" value={formatElapsed(stats.averageDurationMs)} />
          </dl>

          {stats.models.length > 0 && (
            <div>
              <h2 className="!text-[16px] !font-semibold text-foreground">By model</h2>
              <p className="text-[13px] text-muted-foreground mt-[2px] mb-[10px]">
                Each build counts under the model that did most of its work.
              </p>
              <div className="surface rounded-lg overflow-hidden">
                <table className="w-full text-[14px]">
                  <thead>
                    <tr className="border-b border-white/10 text-left text-[13px] text-muted-foreground">
                      <th className="px-[16px] py-[8px] font-medium">Model</th>
                      <th className="px-[16px] py-[8px] font-medium text-right">Builds</th>
                      <th className="px-[16px] py-[8px] font-medium text-right">Cost</th>
                    </tr>
                  </thead>
                  <tbody>
                    {stats.models.map((m) => (
                      <tr key={m.model} className="border-b border-white/5 last:border-b-0 text-foreground tabular-nums">
                        <td className="px-[16px] py-[9px] font-mono text-[13px]">{m.model}</td>
                        <td className="px-[16px] py-[9px] text-right">{m.builds}</td>
                        <td className="px-[16px] py-[9px] text-right">{formatCost(m.cost.total) ?? 'not recorded'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}

function missingNote({ total, missing }: RecordedTotal): string | null {
  if (total == null || missing === 0) return null
  return `Not recorded for ${missing} ${missing === 1 ? 'build' : 'builds'}`
}

function Total({ label, value, note }: { label: string; value: string | null; note?: string | null }) {
  return (
    <div className="px-[16px] py-[14px]">
      <dt className="text-[13px] !font-normal text-muted-foreground">{label}</dt>
      <dd className={`font-semibold tabular-nums mt-[2px] ${value ? 'text-[24px] text-foreground' : 'text-[16px] leading-[36px] text-muted-foreground'}`}>
        {value ?? 'Not recorded'}
      </dd>
      {note && <dd className="text-[12px] text-muted-foreground">{note}</dd>}
    </div>
  )
}

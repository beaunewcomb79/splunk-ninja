import { useEffect, useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import type { BuildRecord } from '@/lib/splunk'
import { useGatewayStore } from '@/stores/gatewayStore'

interface UsageStats {
  totalBuilds: number
  totalInputTokens: number
  totalOutputTokens: number
  totalCostUsd: number
  avgDurationS: string
  modelBreakdown: Record<string, { count: number; cost: number }>
}

function computeUsageStats(builds: BuildRecord[]): UsageStats {
  const totalBuilds = builds.length
  const totalInputTokens = builds.reduce((sum, b) => sum + (b.input_tokens ?? 0), 0)
  const totalOutputTokens = builds.reduce((sum, b) => sum + (b.output_tokens ?? 0), 0)
  const totalCostUsd = builds.reduce((sum, b) => sum + (b.cost_usd ?? 0), 0)
  const durations = builds.filter((b) => b.duration_ms).map((b) => b.duration_ms!)
  const avgDurationS = durations.length > 0
    ? (durations.reduce((a, b) => a + b, 0) / durations.length / 1000).toFixed(1)
    : '--'

  const modelBreakdown: Record<string, { count: number; cost: number }> = {}
  for (const b of builds) {
    const model = b.model || 'unknown'
    if (!modelBreakdown[model]) modelBreakdown[model] = { count: 0, cost: 0 }
    modelBreakdown[model].count++
    modelBreakdown[model].cost += b.cost_usd ?? 0
  }

  return { totalBuilds, totalInputTokens, totalOutputTokens, totalCostUsd, avgDurationS, modelBreakdown }
}

function formatTokens(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}k`
  return String(n)
}

export function UsageView() {
  const { gatewayUrl, authToken, status: gwStatus } = useGatewayStore()
  const [stats, setStats] = useState<UsageStats>({
    totalBuilds: 0,
    totalInputTokens: 0,
    totalOutputTokens: 0,
    totalCostUsd: 0,
    avgDurationS: '--',
    modelBreakdown: {},
  })

  useEffect(() => {
    if (!gatewayUrl || gwStatus !== 'connected') return
    fetch(`${gatewayUrl}/ui/builds`, {
      headers: authToken ? { Authorization: `Bearer ${authToken}` } : {},
    })
      .then((res) => res.ok ? res.json() : [])
      .then((builds: BuildRecord[]) => setStats(computeUsageStats(builds)))
      .catch(() => {})
  }, [gatewayUrl, authToken, gwStatus])

  const models = Object.entries(stats.modelBreakdown).sort((a, b) => b[1].cost - a[1].cost)

  return (
    <div className="flex flex-col gap-[24px] pt-[8px]">
      {/* Header */}
      <div>
        <h1 className="text-[18px] font-semibold text-foreground">Token Usage</h1>
        <p className="text-[14px] text-muted-foreground mt-[4px]">
          Cumulative token consumption and cost across all dashboard builds.
        </p>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-[12px]">
        <Card className="glass-panel border-border">
          <CardHeader className="pb-[4px]">
            <CardTitle className="text-[11px] font-medium text-muted-foreground uppercase tracking-wide">
              Builds
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-[24px] font-semibold text-foreground">{stats.totalBuilds}</p>
          </CardContent>
        </Card>
        <Card className="glass-panel border-border">
          <CardHeader className="pb-[4px]">
            <CardTitle className="text-[11px] font-medium text-muted-foreground uppercase tracking-wide">
              Input Tokens
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-[24px] font-semibold text-foreground">
              {formatTokens(stats.totalInputTokens)}
            </p>
          </CardContent>
        </Card>
        <Card className="glass-panel border-border">
          <CardHeader className="pb-[4px]">
            <CardTitle className="text-[11px] font-medium text-muted-foreground uppercase tracking-wide">
              Output Tokens
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-[24px] font-semibold text-foreground">
              {formatTokens(stats.totalOutputTokens)}
            </p>
          </CardContent>
        </Card>
        <Card className="glass-panel border-border">
          <CardHeader className="pb-[4px]">
            <CardTitle className="text-[11px] font-medium text-muted-foreground uppercase tracking-wide">
              Total Cost
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-[24px] font-semibold text-foreground">
              ${stats.totalCostUsd.toFixed(2)}
            </p>
          </CardContent>
        </Card>
        <Card className="glass-panel border-border">
          <CardHeader className="pb-[4px]">
            <CardTitle className="text-[11px] font-medium text-muted-foreground uppercase tracking-wide">
              Avg Duration
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-[24px] font-semibold text-foreground">
              {stats.avgDurationS === '--' ? '--' : `${stats.avgDurationS}s`}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Model Breakdown */}
      {models.length > 0 && (
        <div>
          <h2 className="text-[14px] font-semibold text-foreground mb-[8px]">By Model</h2>
          <div className="glass-panel rounded-lg overflow-hidden">
            <table className="w-full text-[13px]">
              <thead>
                <tr className="border-b border-white/8">
                  <th className="text-left px-[12px] py-[8px] text-[11px] font-medium text-muted-foreground uppercase tracking-wider">Model</th>
                  <th className="text-left px-[12px] py-[8px] text-[11px] font-medium text-muted-foreground uppercase tracking-wider">Builds</th>
                  <th className="text-left px-[12px] py-[8px] text-[11px] font-medium text-muted-foreground uppercase tracking-wider">Cost</th>
                </tr>
              </thead>
              <tbody>
                {models.map(([model, data]) => (
                  <tr key={model} className="border-b border-white/5 last:border-b-0">
                    <td className="px-[12px] py-[10px] text-foreground font-mono text-[12px]">{model}</td>
                    <td className="px-[12px] py-[10px] text-foreground">{data.count}</td>
                    <td className="px-[12px] py-[10px] text-foreground">${data.cost.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}

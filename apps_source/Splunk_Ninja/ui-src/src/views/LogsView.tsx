import { useEffect, useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { getRunHistory } from '@/lib/splunk'
import type { RunHistoryRecord, BuildRecord } from '@/lib/splunk'
import { LogPanel } from '@/components/dashboard/LogPanel'
import { useWorkflowStore } from '@/stores/workflowStore'
import { useGatewayStore } from '@/stores/gatewayStore'

interface DaySummary {
  totalRuns: number
  errorRate: string
  avgDurationS: string
}

function computeSummary(records: RunHistoryRecord[]): DaySummary {
  const today = new Date().toISOString().slice(0, 10)
  const todayRecords = records.filter((r) => r.started_at?.startsWith(today))
  const total = todayRecords.length
  if (total === 0) return { totalRuns: 0, errorRate: '0.0', avgDurationS: '--' }

  const errors = todayRecords.filter((r) => r.status === 'error').length
  const errorRate = ((errors / total) * 100).toFixed(1)

  const durations = todayRecords
    .filter((r) => r.duration_ms != null && r.duration_ms > 0)
    .map((r) => r.duration_ms!)
  const avgDurationS =
    durations.length > 0
      ? (durations.reduce((a, b) => a + b, 0) / durations.length / 1000).toFixed(1)
      : '--'

  return { totalRuns: total, errorRate, avgDurationS }
}

interface UsageStats {
  totalBuilds: number
  totalInputTokens: number
  totalOutputTokens: number
  totalCostUsd: number
  avgDurationS: string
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
  return { totalBuilds, totalInputTokens, totalOutputTokens, totalCostUsd, avgDurationS }
}

export function LogsView() {
  const phase = useWorkflowStore((s) => s.phase)
  const hasAgentLogs = useWorkflowStore((s) => Object.keys(s.agentLogs).length > 0)
  const hasLogLines = useWorkflowStore((s) => s.logLines.length > 0)
  const hasLogs = hasAgentLogs || hasLogLines
  const { gatewayUrl, authToken, status: gwStatus } = useGatewayStore()

  const [summary, setSummary] = useState<DaySummary>({
    totalRuns: 0,
    errorRate: '0.0',
    avgDurationS: '--',
  })

  const [usageStats, setUsageStats] = useState<UsageStats>({
    totalBuilds: 0,
    totalInputTokens: 0,
    totalOutputTokens: 0,
    totalCostUsd: 0,
    avgDurationS: '--',
  })

  useEffect(() => {
    getRunHistory()
      .then((records) => setSummary(computeSummary(records)))
      .catch(() => {})
  }, [])

  useEffect(() => {
    const interval = setInterval(() => {
      getRunHistory()
        .then((records) => setSummary(computeSummary(records)))
        .catch(() => {})
    }, 30000)
    return () => clearInterval(interval)
  }, [])

  // Fetch build records for token usage stats
  useEffect(() => {
    if (!gatewayUrl || gwStatus !== 'connected') return
    fetch(`${gatewayUrl}/ui/builds`, {
      headers: authToken ? { Authorization: `Bearer ${authToken}` } : {},
    })
      .then((res) => res.ok ? res.json() : [])
      .then((builds: BuildRecord[]) => setUsageStats(computeUsageStats(builds)))
      .catch(() => {})
  }, [gatewayUrl, authToken, gwStatus])

  const dashboardUrl = '/app/Splunk_Ninja/ninja-activity--modern-slate--v1'

  return (
    <div className="flex flex-col gap-[24px] pt-[8px]">
      {/* Header */}
      <div>
        <h1 className="text-[18px] font-semibold text-foreground">Activity & Logs</h1>
        <p className="text-[14px] text-muted-foreground mt-[4px]">
          Agent activity log and workflow execution summary.
        </p>
      </div>

      {/* Agent Log — from current/last workflow */}
      {hasLogs && (
        <div>
          <h2 className="text-[14px] font-semibold text-foreground mb-[8px]">Agent Log</h2>
          <LogPanel dimmed={phase === 'paused'} />
        </div>
      )}

      {/* Your Token Usage */}
      {usageStats.totalBuilds > 0 && (
        <div>
          <h2 className="text-[14px] font-semibold text-foreground mb-[8px]">Your Token Usage</h2>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-[12px]">
            <Card className="glass-panel border-border">
              <CardHeader className="pb-[4px]">
                <CardTitle className="text-[11px] font-medium text-muted-foreground uppercase tracking-wide">
                  Builds
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-[24px] font-semibold text-foreground">{usageStats.totalBuilds}</p>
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
                  {usageStats.totalInputTokens > 1000 ? `${(usageStats.totalInputTokens / 1000).toFixed(1)}k` : usageStats.totalInputTokens}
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
                  {usageStats.totalOutputTokens > 1000 ? `${(usageStats.totalOutputTokens / 1000).toFixed(1)}k` : usageStats.totalOutputTokens}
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
                  ${usageStats.totalCostUsd.toFixed(2)}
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
                  {usageStats.avgDurationS === '--' ? '--' : `${usageStats.avgDurationS}s`}
                </p>
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {/* Summary Cards */}
      <div>
        <h2 className="text-[14px] font-semibold text-foreground mb-[8px]">Today's Summary</h2>
        <div className="grid grid-cols-3 gap-[16px]">
          <Card className="glass-panel border-border">
            <CardHeader className="pb-[8px]">
              <CardTitle className="text-[12px] font-medium text-muted-foreground uppercase tracking-wide">
                Total Runs
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-[28px] font-semibold text-foreground">
                {summary.totalRuns}
              </p>
            </CardContent>
          </Card>

          <Card className="glass-panel border-border">
            <CardHeader className="pb-[8px]">
              <CardTitle className="text-[12px] font-medium text-muted-foreground uppercase tracking-wide">
                Error Rate
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-[28px] font-semibold text-foreground">
                {summary.errorRate}%
              </p>
            </CardContent>
          </Card>

          <Card className="glass-panel border-border">
            <CardHeader className="pb-[8px]">
              <CardTitle className="text-[12px] font-medium text-muted-foreground uppercase tracking-wide">
                Avg Duration
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-[28px] font-semibold text-foreground">
                {summary.avgDurationS === '--' ? '--' : `${summary.avgDurationS}s`}
              </p>
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Dashboard Link */}
      <a
        href={dashboardUrl}
        target="_blank"
        rel="noopener noreferrer"
        className="flex items-center gap-[12px] glass-panel border border-border rounded-md p-[20px] hover:border-[var(--color-link-blue)] transition-colors"
      >
        <div className="flex-1">
          <p className="text-[14px] font-medium text-foreground">
            Activity Dashboard
          </p>
          <p className="text-[12px] text-muted-foreground mt-[4px]">
            Full Dashboard Studio view with run counts, error rates, duration
            trends, and LLM token usage over time.
          </p>
        </div>
        <span className="text-[var(--color-link-blue)] text-[14px]">Open in Splunk</span>
      </a>
    </div>
  )
}

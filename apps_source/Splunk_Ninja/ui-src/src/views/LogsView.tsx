import { useEffect, useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { getRunHistory } from '@/lib/splunk'
import type { RunHistoryRecord } from '@/lib/splunk'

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

export function LogsView() {
  const [summary, setSummary] = useState<DaySummary>({
    totalRuns: 0,
    errorRate: '0.0',
    avgDurationS: '--',
  })

  useEffect(() => {
    getRunHistory()
      .then((records) => setSummary(computeSummary(records)))
      .catch(() => {})
  }, [])

  // Refresh every 30 seconds
  useEffect(() => {
    const interval = setInterval(() => {
      getRunHistory()
        .then((records) => setSummary(computeSummary(records)))
        .catch(() => {})
    }, 30000)
    return () => clearInterval(interval)
  }, [])

  const dashboardUrl = '/app/Splunk_Ninja/ninja-activity--default--v1'

  return (
    <div className="flex flex-col gap-[24px] pt-[8px]">
      {/* Header */}
      <div>
        <h1 className="text-[18px] font-semibold text-[#E8EEF2]">Activity</h1>
        <p className="text-[14px] text-[#8A9BA8] mt-[4px]">
          Today's workflow execution summary.
        </p>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-3 gap-[16px]">
        <Card className="bg-[#1E2428] border-[#2E373E]">
          <CardHeader className="pb-[8px]">
            <CardTitle className="text-[12px] font-medium text-[#8A9BA8] uppercase tracking-wide">
              Total Runs
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-[28px] font-semibold text-[#E8EEF2]">
              {summary.totalRuns}
            </p>
          </CardContent>
        </Card>

        <Card className="bg-[#1E2428] border-[#2E373E]">
          <CardHeader className="pb-[8px]">
            <CardTitle className="text-[12px] font-medium text-[#8A9BA8] uppercase tracking-wide">
              Error Rate
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-[28px] font-semibold text-[#E8EEF2]">
              {summary.errorRate}%
            </p>
          </CardContent>
        </Card>

        <Card className="bg-[#1E2428] border-[#2E373E]">
          <CardHeader className="pb-[8px]">
            <CardTitle className="text-[12px] font-medium text-[#8A9BA8] uppercase tracking-wide">
              Avg Duration
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-[28px] font-semibold text-[#E8EEF2]">
              {summary.avgDurationS === '--' ? '--' : `${summary.avgDurationS}s`}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Dashboard Link */}
      <a
        href={dashboardUrl}
        target="_blank"
        rel="noopener noreferrer"
        className="flex items-center gap-[12px] bg-[#1E2428] border border-[#2E373E] rounded-md p-[20px] hover:border-[#4A9BD9] transition-colors"
      >
        <div className="flex-1">
          <p className="text-[14px] font-medium text-[#E8EEF2]">
            Activity Dashboard
          </p>
          <p className="text-[12px] text-[#8A9BA8] mt-[4px]">
            Full Dashboard Studio view with run counts, error rates, duration
            trends, and LLM token usage over time.
          </p>
        </div>
        <span className="text-[#4A9BD9] text-[14px]">Open in Splunk</span>
      </a>
    </div>
  )
}

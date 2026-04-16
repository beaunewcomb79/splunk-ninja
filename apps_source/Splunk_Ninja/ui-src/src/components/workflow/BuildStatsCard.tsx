import { ExternalLink, Clock, Coins, Cpu, Zap } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { useWorkflowStore } from '@/stores/workflowStore'
import { parseDashboardPath } from '@/lib/splunk'

function formatDuration(ms?: number): string | null {
  if (ms == null) return null
  const minutes = Math.floor(ms / 60000)
  const seconds = Math.floor((ms % 60000) / 1000).toString().padStart(2, '0')
  return `${minutes}m ${seconds}s`
}

function formatTokens(n?: number): string | null {
  if (n == null) return null
  return n > 999 ? `${(n / 1000).toFixed(1)}K` : String(n)
}

function formatCost(usd?: number): string | null {
  if (usd == null) return null
  return `$${usd.toFixed(2)}`
}

export function BuildStatsCard() {
  const buildUsage = useWorkflowStore((s) => s.buildUsage)
  const deployUrl = useWorkflowStore((s) => s.deployUrl)
  const outputFiles = useWorkflowStore((s) => s.outputFiles)

  // Extract dashboard name from JSON output file
  const jsonFile = outputFiles.find((f) => f.endsWith('.json'))
  const parsed = jsonFile ? parseDashboardPath(jsonFile) : null
  const dashName = parsed?.dashboardName ?? 'Dashboard'
  const themeName = parsed?.theme ?? null

  const durationStr = formatDuration(buildUsage?.duration_ms)
  const inputTokens = formatTokens(buildUsage?.input_tokens)
  const outputTokens = formatTokens(buildUsage?.output_tokens)
  const costStr = formatCost(buildUsage?.cost_usd)
  const modelStr = buildUsage?.model ?? null

  return (
    <Card className="glass-panel">
      <CardHeader className="pb-[8px]">
        <CardTitle className="text-[14px] font-semibold text-foreground">
          Build Complete
        </CardTitle>
      </CardHeader>
      <CardContent>
        {/* Dashboard name + theme badge */}
        <div className="mb-[16px]">
          <p className="text-[16px] font-semibold text-foreground">{dashName}</p>
          {themeName && (
            <span className="text-[12px] text-muted-foreground">{themeName}</span>
          )}
        </div>

        {/* Stats grid */}
        <div className="grid grid-cols-2 gap-[12px] mb-[16px]">
          {durationStr && (
            <div className="flex items-center gap-[8px]">
              <Clock className="h-[14px] w-[14px] text-muted-foreground flex-shrink-0" />
              <div>
                <p className="text-[11px] text-muted-foreground uppercase tracking-wider">Duration</p>
                <p className="text-[14px] font-medium text-foreground">{durationStr}</p>
              </div>
            </div>
          )}

          {(inputTokens || outputTokens) && (
            <div className="flex items-center gap-[8px]">
              <Zap className="h-[14px] w-[14px] text-muted-foreground flex-shrink-0" />
              <div>
                <p className="text-[11px] text-muted-foreground uppercase tracking-wider">Tokens</p>
                <p className="text-[14px] font-medium text-foreground">
                  {inputTokens ?? '\u2014'} / {outputTokens ?? '\u2014'}
                </p>
              </div>
            </div>
          )}

          {costStr && (
            <div className="flex items-center gap-[8px]">
              <Coins className="h-[14px] w-[14px] text-muted-foreground flex-shrink-0" />
              <div>
                <p className="text-[11px] text-muted-foreground uppercase tracking-wider">Cost</p>
                <p className="text-[14px] font-medium text-foreground">{costStr}</p>
              </div>
            </div>
          )}

          {modelStr && (
            <div className="flex items-center gap-[8px]">
              <Cpu className="h-[14px] w-[14px] text-muted-foreground flex-shrink-0" />
              <div>
                <p className="text-[11px] text-muted-foreground uppercase tracking-wider">Model</p>
                <p className="text-[14px] font-medium text-foreground">{modelStr}</p>
              </div>
            </div>
          )}
        </div>

        {/* View in Splunk link -- uses gateway-returned deployUrl (UX-02, UX-03) */}
        {deployUrl && (
          <a
            href={deployUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-[6px] px-[16px] py-[8px] rounded-md bg-accent text-accent-foreground text-[13px] font-medium hover:opacity-90 transition-opacity"
          >
            <ExternalLink className="h-[14px] w-[14px]" />
            View in Splunk
          </a>
        )}
      </CardContent>
    </Card>
  )
}

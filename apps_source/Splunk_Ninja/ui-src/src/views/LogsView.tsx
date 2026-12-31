import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { LogPanel } from '@/components/dashboard/LogPanel'
import { formatCost, formatElapsed } from '@/lib/format'
import { describeError, listRuns } from '@/lib/gateway'
import type { RunSummary } from '@/lib/runEvents'
import { useGatewayStore } from '@/stores/gatewayStore'
import { useRunStore } from '@/stores/runStore'

const ACTIVITY_DASHBOARD = '/en-US/app/Splunk_Ninja/gateway_activity'
const REFRESH_MS = 30_000

const OUTCOME: Record<NonNullable<RunSummary['outcome']>, { label: string; color: string }> = {
  success: { label: 'Finished', color: 'text-[var(--color-step-complete)]' },
  success_with_warnings: { label: 'Finished with warnings', color: 'text-amber-300' },
  not_saved: { label: 'Not saved', color: 'text-red-300' },
  failed: { label: 'Failed', color: 'text-red-300' },
  cancelled: { label: 'Stopped', color: 'text-muted-foreground' },
  interrupted: { label: 'Interrupted', color: 'text-red-300' },
}

const OPEN: Record<RunSummary['status'], string> = {
  running: 'Running',
  paused: 'Waiting for an answer',
  saving: 'Not saved yet',
  finished: 'Finished',
}

export function LogsView() {
  const stages = useRunStore((s) => (s.shownId ? s.runs[s.shownId].run.stages : null))
  const connected = useGatewayStore((s) => s.status === 'connected')
  const follow = useRunStore((s) => s.follow)
  const navigate = useNavigate()
  const [runs, setRuns] = useState<RunSummary[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!connected) return
    const load = () => {
      listRuns(20)
        .then((list) => { setRuns(list); setError(null) })
        .catch((err: unknown) => setError(describeError(err)))
    }
    load()
    const timer = setInterval(load, REFRESH_MS)
    return () => clearInterval(timer)
  }, [connected])

  function open(run: RunSummary) {
    follow(run.run_id, run)
    navigate('/dashboards')
  }

  return (
    <div className="flex flex-col gap-[24px] pt-[8px]">
      <div className="flex items-end justify-between gap-[24px]">
        <div>
          <h1 className="!text-[20px] !font-semibold text-foreground">Runs and activity</h1>
          <p className="text-[14px] text-muted-foreground mt-[4px]">
            The latest runs on this gateway. Open one to see every step it took.
          </p>
        </div>
        <a href={ACTIVITY_DASHBOARD} target="_blank" rel="noopener noreferrer" className="shrink-0 text-[14px] !text-[var(--color-link-blue)] hover:!underline">
          Activity dashboard in Splunk
        </a>
      </div>

      {error && <p role="alert" className="text-[14px] text-red-300">The runs could not be loaded. {error}</p>}
      {runs?.length === 0 && <p className="text-[14px] text-muted-foreground">No runs yet.</p>}
      {runs != null && runs.length > 0 && (
        <div className="surface rounded-lg overflow-hidden">
          <table className="w-full text-[14px]">
            <thead>
              <tr className="border-b border-white/10 text-left text-[13px] text-muted-foreground">
                <th className="px-[16px] py-[8px] font-medium">Run</th>
                <th className="px-[16px] py-[8px] font-medium">Result</th>
                <th className="px-[16px] py-[8px] font-medium">Started</th>
                <th className="px-[16px] py-[8px] font-medium text-right">Time</th>
                <th className="px-[16px] py-[8px] font-medium text-right">Cost</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((run) => {
                const result = run.outcome ? OUTCOME[run.outcome] : { label: OPEN[run.status], color: 'text-[var(--color-step-running)]' }
                return (
                  <tr key={run.run_id} className="border-b border-white/5 last:border-b-0 text-foreground tabular-nums">
                    <td className="px-[16px] py-[9px]">
                      <button type="button" onClick={() => open(run)} className="text-left hover:underline">
                        {run.title || run.command}
                      </button>
                      <span className="block font-mono text-[12px] text-muted-foreground">{run.command}</span>
                    </td>
                    <td className={`px-[16px] py-[9px] ${result.color}`}>{result.label}</td>
                    <td className="px-[16px] py-[9px] whitespace-nowrap">
                      {new Date(run.started_at * 1000).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })}
                    </td>
                    <td className="px-[16px] py-[9px] text-right">
                      {/* An interrupted run is closed when the gateway comes back, so its end says nothing about its length. */}
                      {run.finished_at == null || run.outcome === 'interrupted' ? '' : formatElapsed((run.finished_at - run.started_at) * 1000)}
                    </td>
                    <td className="px-[16px] py-[9px] text-right">{formatCost(run.usage?.cost_usd) ?? ''}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      {stages != null && stages.length > 0 && <LogPanel stages={stages} />}
    </div>
  )
}

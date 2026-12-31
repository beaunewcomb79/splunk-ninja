import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ExternalLink, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { formatCost, formatElapsed } from '@/lib/format'
import { isDashboardComplete, runCost, runElapsedMs } from '@/lib/runState'
import { captureSelfie, fetchScreenshotBlobUrl } from '@/lib/screenshots'
import { useRunStore, type FollowedRun } from '@/stores/runStore'

/**
 * Shown once the gateway reports that Splunk has the dashboard and its build
 * record, and never before. Closing it leaves the finished run on screen.
 */
export function DashboardCompleteModal() {
  const complete = useRunStore((s) => Object.values(s.runs).find((r) => !r.completeDismissed && isDashboardComplete(r.run)))
  return complete ? <CompleteWindow key={complete.runId} followed={complete} /> : null
}

function CompleteWindow({ followed: { runId, run } }: { followed: FollowedRun }) {
  const { patchRun, leave } = useRunStore()
  const navigate = useNavigate()
  const target = run.started?.target

  const viewName = run.artifact!.view_name
  const url = run.saveResult?.url ?? `/en-US/app/${run.artifact!.app}/${viewName}`
  const { warnings } = run.finished!
  const facts = [
    formatElapsed(runElapsedMs(run, 0)),
    formatCost(runCost(run)),
    run.artifact!.panels == null ? null : `${run.artifact!.panels} ${run.artifact!.panels === 1 ? "panel" : "panels"}`,
  ].filter(Boolean)

  const close = () => patchRun(runId, { completeDismissed: true })

  return (
    <div
      className="fixed inset-0 z-50 grid place-items-center overflow-y-auto bg-black/70 p-[24px]"
      role="dialog"
      aria-modal="true"
      aria-label="Dashboard Complete"
      onClick={(e) => { if (e.target === e.currentTarget) close() }}
    >
      <div className="surface relative w-full max-w-[760px] rounded-lg overflow-hidden">
        <div className="flex items-start justify-between gap-[16px] px-[24px] py-[18px]">
          <div className="min-w-0">
            <h2 className="!text-[20px] !font-semibold text-foreground">Dashboard Complete</h2>
            <p className="text-[14px] text-muted-foreground truncate">
              {run.started?.title ?? viewName}
              {facts.length > 0 && ` · ${facts.join(' · ')}`}
            </p>
          </div>
          <button type="button" onClick={close} aria-label="Close" className="text-muted-foreground hover:text-foreground p-[4px]">
            <X size={18} />
          </button>
        </div>

        {warnings.length > 0 && (
          <div className="px-[24px] pb-[16px] text-[14px]">
            <p className="text-amber-300">Finished with warnings</p>
            <ul className="list-disc pl-[18px] text-foreground">
              {warnings.map((w) => <li key={w}>{w}</li>)}
            </ul>
          </div>
        )}

        {target && <Selfie key={viewName} hashId={`${target.hash}-b${target.build_seq}`} url={url} />}

        <div className="px-[24px] py-[18px] flex justify-end gap-[10px]">
          <Button type="button" variant="outline" size="lg" className="px-[16px]" onClick={() => { leave(runId); navigate('/dashboards') }}>
            Back to dashboards
          </Button>
          <a
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-[6px] h-9 px-[16px] rounded-lg bg-primary !text-primary-foreground text-[14px] font-medium hover:bg-primary/80 transition-colors"
          >
            Open dashboard
            <ExternalLink size={14} aria-hidden="true" />
          </a>
        </div>
      </div>
    </div>
  )
}

/** A picture of the saved dashboard, taken in this browser. */
function Selfie({ hashId, url }: { hashId: string; url: string }) {
  const [image, setImage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    let blobUrl: string | null = null

    captureSelfie(hashId, url)
      .then(() => fetchScreenshotBlobUrl(hashId, 'selfie'))
      .then((loaded) => {
        blobUrl = loaded
        if (cancelled) {
          if (loaded) URL.revokeObjectURL(loaded)
        } else if (loaded) {
          setImage(loaded)
        } else {
          setError('The picture was taken but could not be loaded.')
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : String(err))
      })

    return () => {
      cancelled = true
      if (blobUrl) URL.revokeObjectURL(blobUrl)
    }
  }, [hashId, url])

  if (image) {
    return <img src={image} alt="The saved dashboard" className="w-full max-h-[440px] object-cover object-top bg-black" />
  }
  return (
    <p className="px-[24px] py-[56px] text-center text-[14px] text-muted-foreground bg-black/30">
      {error ? `No picture of the dashboard. ${error}` : 'Taking a picture of the dashboard...'}
    </p>
  )
}

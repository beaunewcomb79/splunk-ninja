import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { CheckCircle2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { captureSelfie } from '@/lib/screenshots'
import { fetchScreenshotBlobUrl } from '@/lib/screenshots'
import { useWorkflowStore } from '@/stores/workflowStore'

/**
 * Renders a "Dashboard Complete" modal whenever the workflow store sets
 * `completionScreenshot`. Fires a selfie capture as soon as it mounts, then
 * fetches the resulting blob and displays it. OK button dismisses.
 */
export function DashboardCompleteModal() {
  const completion = useWorkflowStore((s) => s.completionScreenshot)
  const setCompletionScreenshot = useWorkflowStore((s) => s.setCompletionScreenshot)
  const [imgUrl, setImgUrl] = useState<string | null>(null)
  const [status, setStatus] = useState<'capturing' | 'loaded' | 'error'>('capturing')
  const [errMsg, setErrMsg] = useState<string | null>(null)

  useEffect(() => {
    if (!completion) return
    let cancelled = false

    async function run() {
      try {
        await captureSelfie(completion!.hashId, completion!.splunkUrl)
        if (cancelled) return
        const blobUrl = await fetchScreenshotBlobUrl(completion!.hashId, 'selfie')
        if (cancelled) return
        if (blobUrl) {
          setImgUrl(blobUrl)
          setStatus('loaded')
        } else {
          setStatus('error')
          setErrMsg('Screenshot saved but could not be loaded back.')
        }
      } catch (err) {
        if (cancelled) return
        setStatus('error')
        setErrMsg(err instanceof Error ? err.message : String(err))
      }
    }

    setImgUrl(null)
    setStatus('capturing')
    setErrMsg(null)
    run()

    return () => {
      cancelled = true
      if (imgUrl) URL.revokeObjectURL(imgUrl)
    }
    // imgUrl intentionally omitted — only run when completion changes
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [completion?.hashId])

  if (!completion) return null

  function close() {
    if (imgUrl) URL.revokeObjectURL(imgUrl)
    setCompletionScreenshot(null)
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto"
      role="dialog"
      aria-modal="true"
      aria-label="Dashboard Complete"
    >
      <div className="absolute inset-0 bg-black/70" onClick={close} aria-hidden="true" />
      <motion.div
        initial={{ opacity: 0, y: 24, scale: 0.96 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ duration: 0.25, ease: 'easeOut' }}
        className="relative z-10 w-full max-w-[760px] mx-[24px] my-[32px] glass-modal rounded-xl overflow-hidden"
      >
        <div className="flex items-center gap-[10px] px-[24px] py-[18px] border-b border-white/8">
          <CheckCircle2 size={22} className="text-emerald-400" />
          <h2 className="text-[18px] font-semibold text-foreground">
            Dashboard Complete
          </h2>
          <span className="ml-auto text-[12px] text-muted-foreground truncate max-w-[280px]">
            {completion.dashboardName}
          </span>
        </div>

        <div className="px-[24px] py-[20px] flex flex-col items-center gap-[16px] min-h-[300px] justify-center">
          {status === 'capturing' && (
            <div className="flex flex-col items-center gap-[10px] text-muted-foreground text-[13px]">
              <div className="h-[36px] w-[36px] rounded-full border-2 border-accent border-t-transparent animate-spin" aria-hidden="true" />
              Capturing screenshot of the deployed dashboard…
            </div>
          )}
          {status === 'loaded' && imgUrl && (
            <img
              src={imgUrl}
              alt={`Screenshot of ${completion.dashboardName}`}
              className="w-full max-h-[460px] object-contain rounded-md border border-white/10 bg-white"
            />
          )}
          {status === 'error' && (
            <div className="flex flex-col items-center gap-[8px] text-[13px]">
              <p className="text-amber-300">Couldn't capture a selfie.</p>
              {errMsg && <p className="text-muted-foreground text-[12px] max-w-[480px] text-center">{errMsg}</p>}
            </div>
          )}
        </div>

        <div className="px-[24px] pb-[20px] flex justify-center">
          <Button
            type="button"
            onClick={close}
            className="bg-primary text-primary-foreground hover:bg-primary/80 text-[14px] font-semibold px-[32px]"
          >
            OK
          </Button>
        </div>
      </motion.div>
    </div>
  )
}

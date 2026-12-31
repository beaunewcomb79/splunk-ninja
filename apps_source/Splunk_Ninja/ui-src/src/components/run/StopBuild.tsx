import { useState } from 'react'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { stopRun } from '@/lib/runActions'

/** Stop button with a confirmation. "Stopping..." stays until the run really ended. */
export function StopBuild({ runId, stopping }: { runId: string; stopping: boolean }) {
  const [asking, setAsking] = useState(false)

  return (
    <>
      <Button
        type="button"
        variant="outline"
        size="lg"
        disabled={stopping}
        onClick={() => setAsking(true)}
        className="px-[14px]"
      >
        {stopping ? 'Stopping...' : 'Stop build'}
      </Button>

      <Dialog open={asking} onOpenChange={setAsking}>
        <DialogContent className="!max-w-[400px]" showCloseButton={false}>
          <DialogHeader>
            <DialogTitle className="text-[17px] font-semibold text-foreground">Stop this build?</DialogTitle>
            <DialogDescription className="text-[14px] text-muted-foreground">
              Claude stops working and nothing is saved to Splunk.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button type="button" variant="secondary" onClick={() => setAsking(false)}>
              Keep building
            </Button>
            <Button
              type="button"
              variant="destructive"
              className="!text-red-300"
              onClick={() => {
                setAsking(false)
                void stopRun(runId)
              }}
            >
              Stop build
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  )
}

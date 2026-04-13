import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'

interface AbortDialogProps {
  open: boolean
  onConfirm: () => void
  onCancel: () => void
}

export function AbortDialog({ open, onConfirm, onCancel }: AbortDialogProps) {
  return (
    <Dialog open={open} onOpenChange={(isOpen) => { if (!isOpen) onCancel() }}>
      <DialogContent
        className="glass-modal !max-w-[400px] !w-[400px]"
        showCloseButton={false}
      >
        <DialogHeader>
          <DialogTitle className="text-[18px] font-semibold text-foreground">
            Abort Workflow?
          </DialogTitle>
          <DialogDescription
            aria-describedby="abort-dialog-description"
            className="text-[14px] text-muted-foreground"
          >
            The current workflow will be cancelled. This cannot be undone. Any partial output will not be saved.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter className="border-t border-border">
          <Button
            type="button"
            onClick={onCancel}
            className="bg-secondary text-foreground hover:bg-secondary/80"
          >
            Keep Running
          </Button>
          <Button
            type="button"
            onClick={onConfirm}
            className="bg-destructive hover:bg-destructive/90 text-destructive-foreground"
          >
            Abort Workflow
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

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
        className="bg-[#1E2428] border-[#2E373E] !max-w-[400px] !w-[400px]"
        showCloseButton={false}
      >
        <DialogHeader>
          <DialogTitle className="text-[18px] font-semibold text-[#E8EEF2]">
            Abort Workflow?
          </DialogTitle>
          <DialogDescription
            aria-describedby="abort-dialog-description"
            className="text-[14px] text-[#8A9BA8]"
          >
            The current workflow will be cancelled. This cannot be undone. Any partial output will not be saved.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter className="border-t-[#2E373E]">
          <Button
            type="button"
            onClick={onCancel}
            className="bg-[#272E34] text-[#E8EEF2] hover:bg-[#2E373E]"
          >
            Keep Running
          </Button>
          <Button
            type="button"
            onClick={onConfirm}
            className="bg-[#C0392B] hover:bg-[#A93226] text-[#E8EEF2]"
          >
            Abort Workflow
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

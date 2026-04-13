import { Button } from '@/components/ui/button'

interface AbortButtonProps {
  onClick: () => void
}

export function AbortButton({ onClick }: AbortButtonProps) {
  return (
    <Button
      type="button"
      onClick={onClick}
      className="bg-transparent border border-destructive text-destructive hover:bg-destructive/10 text-[14px]"
    >
      Abort Workflow
    </Button>
  )
}

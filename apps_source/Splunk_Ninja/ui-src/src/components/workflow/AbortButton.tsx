import { Button } from '@/components/ui/button'

interface AbortButtonProps {
  onClick: () => void
}

export function AbortButton({ onClick }: AbortButtonProps) {
  return (
    <Button
      type="button"
      onClick={onClick}
      className="bg-transparent border border-[#C0392B] text-[#C0392B] hover:bg-[#2C1010] text-[14px]"
    >
      Abort Workflow
    </Button>
  )
}

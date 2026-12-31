import type { ReactNode } from 'react'
import { Button } from '@/components/ui/button'
import { useStartBlock } from '@/hooks/useReadiness'
import { useRunStore } from '@/stores/runStore'

interface RunButtonProps {
  onClick: () => void
  /** The form is not filled in yet. */
  disabled?: boolean
  children: ReactNode
}

/** The button that starts a run. Disabled, with the reason below, while none can start. */
export function RunButton({ onClick, disabled = false, children }: RunButtonProps) {
  const block = useStartBlock()
  const starting = useRunStore((s) => s.starting)

  return (
    <div className="flex flex-col gap-[6px]">
      <Button
        type="button"
        size="lg"
        onClick={onClick}
        disabled={disabled || starting || block != null}
        className="w-full text-[14px] font-semibold"
      >
        {starting ? 'Starting...' : children}
      </Button>
      {block && <p className="text-[13px] text-amber-300">{block}</p>}
    </div>
  )
}

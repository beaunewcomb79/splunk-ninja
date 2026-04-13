import { useRef, useEffect, useState } from 'react'
import { ArrowDown } from 'lucide-react'
import { ScrollArea } from '@/components/ui/scroll-area'
import { useWorkflowStore } from '@/stores/workflowStore'

interface LogTerminalProps {
  dimmed?: boolean
}

export function LogTerminal({ dimmed = false }: LogTerminalProps) {
  const logLines = useWorkflowStore((s) => s.logLines)
  const scrollRef = useRef<HTMLDivElement>(null)
  const [isUserScrolledUp, setIsUserScrolledUp] = useState(false)

  // Auto-scroll to bottom when new lines arrive, unless user scrolled up
  useEffect(() => {
    if (!isUserScrolledUp && scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [logLines, isUserScrolledUp])

  function handleScroll() {
    const el = scrollRef.current
    if (!el) return
    const atBottom = el.scrollTop + el.clientHeight >= el.scrollHeight - 10
    setIsUserScrolledUp(!atBottom)
  }

  function jumpToLatest() {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
      setIsUserScrolledUp(false)
    }
  }

  return (
    <div className="flex flex-col">
      <h2 className="text-[14px] font-semibold text-[#E8EEF2] mb-[8px]">Agent Output</h2>

      <div
        className={[
          'relative h-[200px] bg-[#141A1E] border border-[#2E373E] rounded-md overflow-hidden',
          dimmed ? 'opacity-40 pointer-events-none' : '',
        ].join(' ')}
        role="log"
        aria-live="polite"
        aria-label="Agent output"
      >
        {/* Scrollable log area */}
        <div
          ref={scrollRef}
          onScroll={handleScroll}
          className="h-full overflow-y-auto"
        >
          {logLines.length === 0 ? (
            <p className="text-[13px] text-[#4A5560] font-mono px-[16px] pt-[16px]">
              Waiting for agent output...
            </p>
          ) : (
            <div className="py-[8px]">
              {logLines.map((line, idx) => (
                <div
                  key={idx}
                  className={[
                    'font-mono text-[13px] leading-[20px] px-[16px]',
                    line.startsWith('[tool]') ? 'text-[#8A9BA8]' : 'text-[#E8EEF2]',
                  ].join(' ')}
                >
                  {line}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Jump to latest pill */}
        {isUserScrolledUp && logLines.length > 0 && (
          <button
            type="button"
            onClick={jumpToLatest}
            className="absolute bottom-[8px] right-[8px] bg-[#272E34] text-[#8A9BA8] text-[12px] px-[8px] py-[4px] rounded-full cursor-pointer hover:bg-[#2E373E] flex items-center gap-[4px] transition-colors"
            aria-label="Jump to latest log output"
          >
            <ArrowDown className="h-3 w-3" />
            Jump to latest
          </button>
        )}
      </div>
    </div>
  )
}

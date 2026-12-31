import { useState } from 'react'
import { AlertTriangle, OctagonX } from 'lucide-react'
import { copyText } from '@/lib/clipboard'
import type { ReadyCheck } from '@/lib/runEvents'
import { useReadinessStore } from '@/stores/readinessStore'

/** Every check that is not ok, with what to do about it. */
export function ReadinessBanner() {
  const ready = useReadinessStore((s) => s.ready)
  const checks = useReadinessStore((s) => s.checks)
  const problems = Object.entries(checks)
    .filter(([, c]) => c.state !== 'ok')
    .sort(([, a], [, b]) => Number(b.state === 'error') - Number(a.state === 'error'))

  if (problems.length === 0) return null

  return (
    <section role="alert" className="surface rounded-lg mb-[20px] px-[16px] py-[12px] flex flex-col gap-[12px]">
      {ready === false && (
        <h2 className="!text-[15px] !font-semibold text-foreground">New builds are off until this is fixed</h2>
      )}
      {problems.map(([name, check]) => <Problem key={name} check={check} />)}
    </section>
  )
}

function Problem({ check }: { check: ReadyCheck }) {
  const [copied, setCopied] = useState(false)
  const isError = check.state === 'error'
  const Icon = isError ? OctagonX : AlertTriangle

  async function copy(fix: string) {
    if (!(await copyText(fix))) return
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  return (
    <div className="flex items-start gap-[10px]">
      <Icon size={17} className={`shrink-0 mt-[2px] ${isError ? 'text-red-400' : 'text-amber-400'}`} aria-hidden="true" />
      <div className="min-w-0 flex-1 flex flex-col gap-[6px] text-[14px] text-foreground">
        <p>{check.message}</p>
        {check.fix && (
          <div className="flex items-center gap-[10px]">
            <code className="min-w-0 flex-1 rounded bg-black/40 px-[10px] py-[6px] font-mono text-[13px] break-words">
              {check.fix}
            </code>
            <button
              type="button"
              onClick={() => { void copy(check.fix!) }}
              className="shrink-0 text-[13px] text-[var(--color-link-blue)] hover:underline"
            >
              {copied ? 'Copied' : 'Copy'}
            </button>
          </div>
        )}
      </div>
    </div>
  )
}

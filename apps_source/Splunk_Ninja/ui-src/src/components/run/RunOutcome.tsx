import { ExternalLink } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useStartBlock } from '@/hooks/useReadiness'
import { beginResume, saveRun } from '@/lib/runActions'
import type { Outcome } from '@/lib/runEvents'
import { stageLabel } from '@/lib/runState'
import { needsSave, useRunStore, type FollowedRun } from '@/stores/runStore'

const HEADLINE: Record<Outcome, string> = {
  success: 'Finished',
  success_with_warnings: 'Finished with warnings',
  not_saved: 'Built, but not saved to Splunk',
  failed: 'The build failed',
  cancelled: 'You stopped this build',
  interrupted: 'The build was interrupted',
}

/** How the run ended, or how saving is going, with the one thing to do next. */
export function RunOutcome({ followed }: { followed: FollowedRun }) {
  const { runId, run, saving, saveError, stopping } = followed
  const { artifact, finished, saveResult } = run

  if (!finished && !artifact) return null

  if (!finished) {
    if (stopping) return <OutcomePanel tone="plain" title="Stopping" />
    if (needsSave(followed)) {
      return (
        <OutcomePanel tone="bad" title="Saving to Splunk failed">
          <p>{saveError ?? saveResult?.error ?? 'Splunk did not confirm the save.'}</p>
          <SaveAgain runId={runId} saving={saving} />
        </OutcomePanel>
      )
    }
    return (
      <OutcomePanel tone="plain" title={saving === 'waiting' ? 'Another tab is saving this dashboard' : 'Saving to Splunk'}>
        <p>{artifact!.view_name}</p>
      </OutcomePanel>
    )
  }

  const { outcome } = finished
  const succeeded = outcome === 'success' || outcome === 'success_with_warnings'
  const notSaved = outcome === 'not_saved'

  return (
    <OutcomePanel
      tone={outcome === 'success' ? 'good' : outcome === 'success_with_warnings' ? 'warn' : 'bad'}
      title={succeeded && artifact ? 'Saved to Splunk' : HEADLINE[outcome]}
    >
      {finished.reason && <p>{finished.reason}</p>}
      {notSaved && saveError && saveError !== finished.reason && <p>{saveError}</p>}
      {finished.warnings.length > 0 && (
        <ul className="list-disc pl-[18px]">
          {finished.warnings.map((w) => <li key={w}>{w}</li>)}
        </ul>
      )}
      {finished.result && (
        <pre className="whitespace-pre-wrap break-words font-sans text-[14px] text-foreground max-h-[420px] overflow-y-auto">
          {finished.result}
        </pre>
      )}
      {succeeded && artifact && saveResult?.url && (
        <a
          href={saveResult.url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-[6px] w-fit !text-[var(--color-link-blue)] hover:!underline"
        >
          Open {artifact.view_name}
          <ExternalLink size={14} aria-hidden="true" />
        </a>
      )}
      {notSaved && <SaveAgain runId={runId} saving={saving} />}
      {finished.can_resume && !notSaved && (
        <Resume runId={runId} label={stageLabel(run, finished.resume_stage)} />
      )}
    </OutcomePanel>
  )
}

const TONE = { good: 'text-[var(--color-step-complete)]', warn: 'text-amber-300', bad: 'text-red-300', plain: 'text-foreground' }

function OutcomePanel({ tone, title, children }: { tone: keyof typeof TONE; title: string; children?: React.ReactNode }) {
  return (
    <section aria-live="polite" className="surface rounded-lg px-[16px] py-[14px] flex flex-col gap-[8px] text-[14px] text-muted-foreground">
      <h2 className={`!text-[16px] !font-semibold ${TONE[tone]}`}>{title}</h2>
      {children}
    </section>
  )
}

function SaveAgain({ runId, saving }: Pick<FollowedRun, 'runId' | 'saving'>) {
  return (
    <Button type="button" size="lg" className="w-fit px-[16px]" disabled={saving !== 'idle'} onClick={() => { void saveRun(runId) }}>
      {saving === 'idle' ? 'Try saving again' : 'Saving...'}
    </Button>
  )
}

function Resume({ runId, label }: { runId: string; label: string | null }) {
  const block = useStartBlock()
  const starting = useRunStore((s) => s.starting)
  return (
    <div className="flex items-center gap-[12px]">
      <Button
        type="button"
        size="lg"
        className="w-fit px-[16px]"
        disabled={block != null || starting}
        onClick={() => { void beginResume(runId) }}
      >
        {starting ? 'Starting...' : label ? `Resume from ${label}` : 'Resume'}
      </Button>
      {block && <p className="text-[13px]">{block}</p>}
    </div>
  )
}

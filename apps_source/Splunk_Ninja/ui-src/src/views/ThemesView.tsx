import { useState, useEffect } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ArrowLeft } from 'lucide-react'
import { useGatewayStore } from '@/stores/gatewayStore'
import { useWorkflowStore } from '@/stores/workflowStore'
import { useThemeList } from '@/hooks/useThemeList'
import { useWorkflowSSE } from '@/hooks/useWorkflowSSE'
import { getSplunkUser, saveRunHistory } from '@/lib/splunk'
import { ThemeScrollStrip } from '@/components/themes/ThemeScrollStrip'
import { ThemeMetaPanel } from '@/components/themes/ThemeMetaPanel'
import { LogPanel } from '@/components/dashboard/LogPanel'
import { PipelineDAG } from '@/components/pipeline/PipelineDAG'
import { QuestionForm } from '@/components/workflow/QuestionForm'
import { AbortButton } from '@/components/workflow/AbortButton'
import { AbortDialog } from '@/components/workflow/AbortDialog'
import { OutputCard } from '@/components/workflow/OutputCard'
import { Button } from '@/components/ui/button'
import { ThemeCreateForm } from '@/components/themes/ThemeCreateForm'

// ── Animation variants (per UI-SPEC Fly-Out Animation Contract) ───────────────

const gridVariants = {
  initial: { opacity: 0, scale: 0.92 },
  animate: { opacity: 1, scale: 1, transition: { type: 'spring' as const, stiffness: 350, damping: 25, duration: 0.22 } },
  exit: { opacity: 0, scale: 0.85, y: -12, transition: { duration: 0.2, ease: 'easeIn' as const } },
}

const runningVariants = {
  initial: { opacity: 0, y: 20 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.28, ease: 'easeOut' as const } },
  exit: { opacity: 0, y: -8, transition: { duration: 0.15, ease: 'easeIn' as const } },
}

// ── Component ─────────────────────────────────────────────────────────────────

/**
 * Theme browser view — 2-state machine (browse/running) with browseTab sub-state.
 *
 * browse: pill toggle between Browse (carousel + metadata) and Create (ThemeCreateForm)
 * running: full workflow experience (DAG, log, Q&A, abort, output)
 */
export function ThemesView() {
  // Page state machine: 'browse' | 'running'
  type ThemePageState = 'browse' | 'running'
  const [pageState, setPageState] = useState<ThemePageState>('browse')

  // Browse sub-state: which tab is active (THM-01)
  const [browseTab, setBrowseTab] = useState<'browse' | 'create'>('browse')

  // Currently selected theme in the carousel
  const [selectedThemeIndex, setSelectedThemeIndex] = useState(0)

  // Abort dialog state
  const [abortDialogOpen, setAbortDialogOpen] = useState(false)

  // Pre-cache themes so carousel is ready (Pitfall 5)
  useThemeList()

  // ── Store access ───────────────────────────────────────────────────────────
  const { gatewayUrl, authToken, status: gwStatus } = useGatewayStore()

  const {
    themeList,
    phase,
    sessionId,
    currentQuestion,
    outputFiles,
    errorMessage,
    sessionStartedAt,
    argumentInput,
    setProjectList,
    setIndexList,
    startSession,
    failSession,
    setQuestion,
    cancelSession,
    setArguments,
    updateStep,
    reset,
  } = useWorkflowStore()

  // ── Load context (app names, index names) from gateway on mount ─────────
  useEffect(() => {
    if (!gatewayUrl || gwStatus !== 'connected') return

    fetch(`${gatewayUrl}/ui/context`, {
      headers: { Authorization: `Bearer ${authToken}` },
      signal: AbortSignal.timeout(10000),
    })
      .then((res) => {
        if (!res.ok) return
        return res.json()
      })
      .then((data: { projects?: string[]; indexes?: string[] } | undefined) => {
        if (data?.projects) setProjectList(data.projects)
        if (data?.indexes) setIndexList(data.indexes)
      })
      .catch(() => {
        // Gateway unreachable or endpoint missing — dropdowns omitted gracefully
      })
  }, [gatewayUrl, gwStatus, authToken, setProjectList, setIndexList])

  // ── Connect SSE stream ────────────────────────────────────────────────────
  // selectedCommand is null — theme runs don't require a CommandMeta reference
  useWorkflowSSE(gatewayUrl, sessionId, authToken, null)

  // ── Run handler — calls gateway /ui/run and transitions to running state ───
  const handleRun = async (commandName: string, args: string) => {
    try {
      setArguments(args)
      const splunkUser = await getSplunkUser()
      const res = await fetch(`${gatewayUrl}/ui/run`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${authToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ command: commandName, arguments: args, splunk_user: splunkUser }),
      })
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Failed to start workflow' }))
        failSession((err as { detail?: string }).detail ?? 'Failed to start workflow')
        return
      }
      const data = (await res.json()) as { session_id: string }
      startSession(data.session_id)
      // Immediately light up the first pipeline node for instant feedback
      updateStep('Theme Builder', 'running', undefined, 'Sending request to agent...')
      setPageState('running')
    } catch (err) {
      failSession(err instanceof Error ? err.message : 'Network error')
    }
  }

  // ── Q&A answer handler ────────────────────────────────────────────────────
  const handleAnswer = async (toolUseId: string, answers: Record<string, string>) => {
    try {
      const answer = Object.values(answers).join('; ')
      await fetch(`${gatewayUrl}/ui/answer/${sessionId}`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${authToken}`, 'Content-Type': 'application/json' },
        body: JSON.stringify({ tool_use_id: toolUseId, answer }),
      })
      setQuestion(null)
    } catch {
      // Keep question form visible on failure
    }
  }

  // ── Abort handler ─────────────────────────────────────────────────────────
  const handleAbort = () => {
    // UI tears down immediately — backend cancel is fire-and-forget so a hung
    // or unreachable gateway never leaves the overlay in a frozen state.
    setAbortDialogOpen(false)
    const sid = sessionId
    const started = sessionStartedAt
    const args = argumentInput
    cancelSession()
    saveRunHistory({
      session_id: sid ?? '',
      command: 'dash:studio:theme',
      arguments: args,
      status: 'cancelled',
      started_at: new Date().toISOString(),
      duration_ms: started ? Date.now() - started : null,
      output_files: [],
    }).catch(() => {})
    if (sid) {
      fetch(`${gatewayUrl}/ui/cancel/${sid}`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${authToken}` },
      }).catch(() => {})
    }
  }

  // ── Render ─────────────────────────────────────────────────────────────────
  return (
    <div className="flex flex-col gap-[24px]">
      <AnimatePresence mode="wait">
        {pageState === 'browse' && (
          <motion.div
            key="browse"
            variants={gridVariants}
            initial="initial"
            animate="animate"
            exit="exit"
          >
            {/* Header */}
            <div>
              <h1 className="text-[18px] font-semibold text-foreground">Themes</h1>
              <p className="text-[14px] text-muted-foreground mt-[4px]">
                Browse existing themes or create a new one.
              </p>
            </div>

            {/* Browse / Create tab pills (per THM-01) */}
            <div className="flex gap-[4px] mt-[16px]">
              <button
                type="button"
                onClick={() => setBrowseTab('browse')}
                className={[
                  'px-[16px] py-[6px] rounded-full text-[13px] font-medium transition-colors duration-150',
                  browseTab === 'browse'
                    ? 'bg-primary text-primary-foreground'
                    : 'bg-transparent text-muted-foreground hover:text-foreground',
                ].join(' ')}
              >
                Browse
              </button>
              <button
                type="button"
                onClick={() => setBrowseTab('create')}
                className={[
                  'px-[16px] py-[6px] rounded-full text-[13px] font-medium transition-colors duration-150',
                  browseTab === 'create'
                    ? 'bg-primary text-primary-foreground'
                    : 'bg-transparent text-muted-foreground hover:text-foreground',
                ].join(' ')}
              >
                Create
              </button>
            </div>

            {/* Browse tab content — details card + carousel combined into one unified card */}
            {browseTab === 'browse' && (
              <>
                <div className="mt-[24px] rounded-[12px] border border-border bg-white/[0.02] p-[20px] flex flex-col gap-[20px]">
                  {/* Metadata Panel (TH-06) — moved ABOVE the carousel per user request.
                      Renders only when themes exist and one is selected; placeholder keeps
                      the combined card height stable during empty-state. */}
                  {themeList.length > 0 && themeList[selectedThemeIndex] ? (
                    <ThemeMetaPanel theme={themeList[selectedThemeIndex]} />
                  ) : (
                    <div className="text-[13px] text-muted-foreground">
                      Select a theme to see details.
                    </div>
                  )}

                  {/* Thin divider between the two sub-sections of the combined card */}
                  <div className="h-px bg-border/60" />

                  {/* Scroll Strip Carousel (TH-05) */}
                  <ThemeScrollStrip
                    themes={themeList}
                    selectedIndex={selectedThemeIndex}
                    onSelect={setSelectedThemeIndex}
                  />
                </div>

                {/* Apply to Dashboard button */}
                <Button
                  type="button"
                  onClick={() => {
                    if (themeList[selectedThemeIndex]) {
                      void handleRun('dash:studio:theme', themeList[selectedThemeIndex].name)
                    }
                  }}
                  disabled={themeList.length === 0}
                  className="bg-primary text-primary-foreground hover:bg-primary/80 text-[14px] font-semibold focus-visible:ring-1 focus-visible:ring-ring disabled:opacity-50 disabled:cursor-not-allowed mt-[16px]"
                >
                  Apply {themeList[selectedThemeIndex]?.name ?? 'Theme'} to a Dashboard
                </Button>
              </>
            )}

            {/* Create tab content */}
            {browseTab === 'create' && (
              <ThemeCreateForm onRun={handleRun} />
            )}
          </motion.div>
        )}

        {pageState === 'running' && (
          <motion.div
            key="running"
            variants={runningVariants}
            initial="initial"
            animate="animate"
            exit="exit"
          >
            <div className="flex flex-col gap-[24px]">
              {/* Back button — only when workflow is no longer actively running */}
              {(phase === 'complete' || phase === 'error' || phase === 'idle') && (
                <button
                  type="button"
                  onClick={() => { reset(); setPageState('browse') }}
                  className="flex items-center gap-[4px] text-[14px] text-muted-foreground hover:text-foreground transition-colors duration-200 focus-visible:ring-1 focus-visible:ring-ring w-fit"
                >
                  <ArrowLeft size={16} />
                  Back
                </button>
              )}

              {/* Pipeline DAG */}
              <PipelineDAG />

              {/* Q&A overlay — above log, only when question is pending */}
              {currentQuestion && (
                <QuestionForm question={currentQuestion} onAnswer={handleAnswer} />
              )}

              {/* Agent Log panel */}
              <LogPanel dimmed={phase === 'paused'} />

              {/* Abort button — only during active run */}
              {(phase === 'running' || phase === 'paused') && (
                <div className="flex justify-end">
                  <AbortButton onClick={() => setAbortDialogOpen(true)} />
                </div>
              )}

              {/* Output Card — after completion with files */}
              {phase === 'complete' && outputFiles.length > 0 && (
                <OutputCard files={outputFiles} />
              )}

              {/* Error display */}
              {phase === 'error' && errorMessage && (
                <div className="bg-destructive/10 border border-destructive/40 rounded-md p-[16px]">
                  <p className="text-[14px] text-destructive">{errorMessage}</p>
                </div>
              )}
            </div>

            {/* Abort confirmation dialog */}
            <AbortDialog
              open={abortDialogOpen}
              onConfirm={handleAbort}
              onCancel={() => setAbortDialogOpen(false)}
            />
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

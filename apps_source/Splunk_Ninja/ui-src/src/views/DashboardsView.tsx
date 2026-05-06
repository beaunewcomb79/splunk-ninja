import { useState, useEffect, useRef, useCallback } from 'react'
import { createPortal } from 'react-dom'
import { AnimatePresence, motion } from 'framer-motion'
import { ArrowLeft, PlusCircle, Download, Zap, Upload } from 'lucide-react'
import { useGatewayStore } from '@/stores/gatewayStore'
import { useWorkflowStore } from '@/stores/workflowStore'
import { useInterviewStore } from '@/stores/interviewStore'
import { useThemeList } from '@/hooks/useThemeList'
import { useWorkflowSSE } from '@/hooks/useWorkflowSSE'
import { getSplunkUser, saveRunHistory } from '@/lib/splunk'
import { BuildsSection } from '@/components/dashboard/BuildsSection'
import { ImportDashboardModal } from '@/components/dashboard/ImportDashboardModal'
import { ImportSourceModal } from '@/components/dashboard/ImportSourceModal'
import { DashboardCompleteModal } from '@/components/dashboard/DashboardCompleteModal'
import { getCommandForm } from '@/components/dashboard/forms'
import { LogPanel } from '@/components/dashboard/LogPanel'
import { PipelineStages } from '@/components/pipeline/PipelineStages'
import { QuestionForm } from '@/components/workflow/QuestionForm'
import { AbortButton } from '@/components/workflow/AbortButton'
import { AbortDialog } from '@/components/workflow/AbortDialog'
import { ConstructionPreview } from '@/components/workflow/ConstructionPreview'
import { NinjaInterviewOverlay } from '@/components/interview/NinjaInterviewOverlay'
import type { CommandMeta } from '@/stores/workflowStore'

// ── Animation variants (per UI-SPEC Fly-Out Animation Contract) ───────────────

const gridVariants = {
  initial: { opacity: 0, scale: 0.92 },
  animate: { opacity: 1, scale: 1, transition: { type: 'spring' as const, stiffness: 350, damping: 25, duration: 0.22 } },
  exit: { opacity: 0, scale: 0.85, y: -12, transition: { duration: 0.2, ease: 'easeIn' as const } },
}

const formVariants = {
  initial: { opacity: 0, y: 24 },
  animate: { opacity: 1, y: 0, transition: { type: 'spring' as const, stiffness: 400, damping: 28, duration: 0.25 } },
  exit: { opacity: 0, y: 16, transition: { duration: 0.18, ease: 'easeIn' as const } },
}

// ── Component ─────────────────────────────────────────────────────────────────

export function DashboardsView() {
  // Page state machine: 'grid' | 'form' | 'interviewing' | 'running'
  const [pageState, setPageState] = useState<'grid' | 'form' | 'interviewing' | 'running'>('grid')

  // Selected command managed in LOCAL state (per RESEARCH.md Pitfall 3 — do NOT use workflowStore.selectCommand)
  const [selectedCommand, setSelectedCommand] = useState<CommandMeta | null>(null)

  // Abort dialog state
  const [abortDialogOpen, setAbortDialogOpen] = useState(false)

  // Import Dashboard modal state (quick task 260423 — Import from Splunk App)
  const [showImportModal, setShowImportModal] = useState(false)
  const [importSourceFormat, setImportSourceFormat] = useState<'json' | 'xml' | null>(null)
  const [importMenuOpen, setImportMenuOpen] = useState(false)

  // AbortController ref for in-flight interview fetch (INT-10)
  const abortControllerRef = useRef<AbortController | null>(null)

  // Pre-cache themes so carousel is ready if Theme Builder asks a question
  useThemeList()

  // ── Store access ───────────────────────────────────────────────────────────
  const { gatewayUrl, authToken, status: gwStatus } = useGatewayStore()
  const interviewStore = useInterviewStore()

  const {
    commands,
    commandsLoaded,
    phase,
    sessionId,
    currentQuestion,
    errorMessage,
    sessionStartedAt,
    argumentInput,
    projectList,
    setCommands,
    setProjectList,
    setIndexList,
    setDashboardList,
    startSession,
    failSession,
    setQuestion,
    cancelSession,
    setArguments,
    updateStep,
    reset,
  } = useWorkflowStore()

  // ── Load commands from gateway on mount ────────────────────────────────────
  useEffect(() => {
    if (!gatewayUrl || gwStatus !== 'connected' || commandsLoaded) return

    fetch(`${gatewayUrl}/ui/commands`, {
      headers: { Authorization: `Bearer ${authToken}` },
      signal: AbortSignal.timeout(10000),
    })
      .then((res) => {
        if (!res.ok) return
        return res.json()
      })
      .then((data: CommandMeta[] | undefined) => {
        if (data) setCommands(data)
      })
      .catch(() => {
        // Gateway unreachable — command grid shows empty state
      })
  }, [gatewayUrl, gwStatus, commandsLoaded, authToken, setCommands])

  // ── Load context (app names, dashboards) from gateway ───────────────────────
  //
  // PROJ-03: /ui/context refetch is factored into `refetchContext` so the create
  // form can refresh the project list after a successful POST /ui/projects AND
  // on every form-entry mount (projects created in another tab / by CLI show up
  // without a hard refresh). The initial-load useEffect below retains the
  // FRM-20 retry-on-failure loop.
  const refetchContext = useCallback(async (): Promise<void> => {
    if (!gatewayUrl || gwStatus !== 'connected') return
    try {
      const res = await fetch(`${gatewayUrl}/ui/context`, {
        headers: { Authorization: `Bearer ${authToken}` },
        signal: AbortSignal.timeout(10000),
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data = (await res.json()) as
        | { projects?: string[]; indexes?: string[]; dashboards?: string[] }
        | undefined
      if (data?.projects) setProjectList(data.projects)
      if (data?.indexes) setIndexList(data.indexes)
      if (data?.dashboards) setDashboardList(data.dashboards)
    } catch {
      // Caller (e.g. AppCombobox onProjectCreated) can decide how to handle a
      // refetch failure; the initial-load useEffect below retries separately
      // via its setTimeout loop.
    }
  }, [gatewayUrl, gwStatus, authToken, setProjectList, setIndexList, setDashboardList])

  // Initial mount + retry-on-failure loop (FRM-20 semantics preserved)
  useEffect(() => {
    if (!gatewayUrl || gwStatus !== 'connected') return
    let cancelled = false
    let retryTimer: ReturnType<typeof setTimeout> | undefined

    const load = () => {
      refetchContext().finally(() => {
        // Retry once after 3s only if the store still has no projects — the
        // heuristic mirrors the pre-refactor behavior where catch scheduled a
        // single retry on fetch failure. useCallback swallows errors, so the
        // post-run projectList check is our only retry signal.
        if (!cancelled && !retryTimer && useWorkflowStore.getState().projectList.length === 0) {
          retryTimer = setTimeout(load, 3000)
        }
      })
    }
    load()

    return () => {
      cancelled = true
      if (retryTimer) clearTimeout(retryTimer)
    }
  }, [gatewayUrl, gwStatus, authToken, refetchContext])

  // PROJ-03: refetch on every transition INTO the form state so projects
  // created in another tab / by CLI appear without a hard refresh.
  useEffect(() => {
    if (pageState === 'form') {
      void refetchContext()
    }
  }, [pageState, refetchContext])

  // Builds list now sourced from GET /ui/builds which merges Splunk view registry
  // with KV Store metadata — no separate sync/backfill call needed on page load

  // ── Connect SSE stream ────────────────────────────────────────────────────
  useWorkflowSSE(gatewayUrl, sessionId, authToken, selectedCommand)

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
      updateStep('Builder', 'running', undefined, 'Sending prompt to Builder...')
      setPageState('running')
    } catch (err) {
      failSession(err instanceof Error ? err.message : 'Network error')
    }
  }

  // ── Q&A answer handler ────────────────────────────────────────────────────
  const handleAnswer = async (toolUseId: string, answers: Record<string, string>) => {
    try {
      // Gateway expects { answer: string } — join dict values into single answer string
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
    // Close dialog + tear down UI state immediately — don't wait for gateway.
    // Backend POST is fire-and-forget: if the server hangs or the network
    // drops, the UI still returns to the form instead of appearing frozen.
    setAbortDialogOpen(false)
    const sid = sessionId
    const started = sessionStartedAt
    const cmdName = selectedCommand?.name ?? ''
    const args = argumentInput
    cancelSession()
    setPageState('form')
    saveRunHistory({
      session_id: sid ?? '',
      command: cmdName,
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

  // ── Interview start handler — calls POST /ui/interview and transitions state ─
  const handleInterviewStart = async (prompt: string, args: string) => {
    interviewStore.startInterview(prompt, args)
    setPageState('interviewing')
    window.scrollTo({ top: 0, behavior: 'smooth' })

    const controller = new AbortController()
    abortControllerRef.current = controller

    // Parse structured fields from the assembled args string
    const projectMatch = args.match(/--project\s+(\S+)/)
    const themeMatch = args.match(/--theme\s+(\S+)/)
    const layoutMatch = args.match(/--layout\s+(\S+)/)

    try {
      const res = await fetch(`${gatewayUrl}/ui/interview`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${authToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          prompt,
          app: projectMatch?.[1] ?? null,
          theme: themeMatch?.[1] ?? null,
          layout: layoutMatch?.[1] ?? null,
        }),
        signal: controller.signal,
      })
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Interview request failed' }))
        interviewStore.setError((err as { detail?: string }).detail ?? 'Interview request failed')
        return
      }
      const data = (await res.json()) as { understanding: Parameters<typeof interviewStore.setResponse>[0]; questions: Parameters<typeof interviewStore.setResponse>[1] }
      interviewStore.setResponse(data.understanding, data.questions)
    } catch (err) {
      if (err instanceof Error && err.name === 'AbortError') return
      interviewStore.setError(err instanceof Error ? err.message : 'Network error')
    } finally {
      abortControllerRef.current = null
    }
  }

  // ── Build from interview — fires refined prompt into the build pipeline ─────
  const handleBuildFromInterview = (refinedPrompt: string) => {
    const { originalArgs } = useInterviewStore.getState()
    const flagMatch = originalArgs.match(/(--\w+\s+\S+)/g)
    const flags = flagMatch ? ' ' + flagMatch.join(' ') : ''
    const refinedArgs = refinedPrompt + flags
    interviewStore.reset()
    // Dismiss interview overlay immediately — handleRun will set 'running' after fetch
    setPageState('form')
    void handleRun('dash:studio:create', refinedArgs)
  }

  // ── Skip interview — aborts fetch + resets store + runs original args ───────
  const handleSkipInterview = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort()
      abortControllerRef.current = null
    }
    const originalArgs = interviewStore.originalArgs
    interviewStore.reset()
    void handleRun('dash:studio:create', originalArgs)
  }

  // ── Cleanup: abort any in-flight interview fetch on unmount (INT-10) ────────
  useEffect(() => {
    return () => {
      if (abortControllerRef.current) {
        abortControllerRef.current.abort()
        abortControllerRef.current = null
      }
    }
  }, [])

  // ── Auto-return to grid on successful completion (QT-4hx-01) ─────────────
  // When a workflow finishes successfully, tear down the running overlay and
  // drop the user on the builds list. BuildsSection already re-fetches
  // /ui/builds whenever buildListVersion bumps (which completeSession does),
  // so the new build appears at the top automatically.
  //
  // IMPORTANT: only fire on the 'complete' phase — 'error' must stay on the
  // running overlay so the user sees the error message, and 'idle' must not
  // trigger a transition (it's the initial and post-reset state).
  useEffect(() => {
    if (phase === 'complete') {
      reset()
      setSelectedCommand(null)
      setPageState('grid')
    }
  }, [phase, reset])

  // ── Body scroll lock while mid-build QuestionForm modal is open (UI-03) ────
  // Mirrors BuildDetailPopup.tsx:70-74. Locks body overflow so the
  // portal-rendered question modal is the only scrollable context; restores
  // the prior overflow value on unmount or when `currentQuestion` clears.
  useEffect(() => {
    if (!currentQuestion) return
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = prev
    }
  }, [currentQuestion])

  // ── Render ─────────────────────────────────────────────────────────────────
  return (
    <div className="relative flex flex-col gap-[12px]">
      <AnimatePresence mode="wait">
        {pageState === 'grid' && (
          <motion.div
            key="grid"
            variants={gridVariants}
            initial="initial"
            animate="animate"
            exit="exit"
          >
            <div className="flex items-center gap-[8px]">
              <button
                type="button"
                onClick={() => {
                  const createCmd = commands.find((c) => c.name === 'dash:studio:create')
                  if (createCmd) {
                    setSelectedCommand(createCmd)
                    setPageState('form')
                  }
                }}
                className="inline-flex items-center gap-[8px] px-[20px] py-[10px] rounded-lg bg-accent text-accent-foreground text-[14px] font-semibold hover:opacity-90 transition-opacity"
              >
                <PlusCircle size={18} />
                Create Dashboard
              </button>
              <button
                type="button"
                onClick={() => setShowImportModal(true)}
                className="inline-flex items-center gap-[8px] px-[20px] py-[10px] rounded-lg border border-border bg-transparent text-foreground text-[14px] font-semibold hover:bg-white/[0.06] transition-colors"
              >
                <Download size={18} />
                Import Dashboard from Splunk App
              </button>
              <div className="relative">
                <button
                  type="button"
                  onClick={() => setImportMenuOpen((o) => !o)}
                  className="inline-flex items-center gap-[8px] px-[20px] py-[10px] rounded-lg border border-border bg-transparent text-foreground text-[14px] font-semibold hover:bg-white/[0.06] transition-colors"
                >
                  <Upload size={18} />
                  Import Source
                </button>
                {importMenuOpen && (
                  <>
                    <div
                      className="fixed inset-0 z-30"
                      onClick={() => setImportMenuOpen(false)}
                      aria-hidden="true"
                    />
                    <div className="absolute z-40 top-[calc(100%+4px)] left-0 min-w-[140px] rounded-md border border-border bg-[#0B1520] shadow-lg overflow-hidden">
                      {(['json', 'xml'] as const).map((fmt) => (
                        <button
                          key={fmt}
                          type="button"
                          onClick={() => { setImportMenuOpen(false); setImportSourceFormat(fmt) }}
                          className="block w-full text-left px-[14px] py-[8px] text-[13px] text-foreground hover:bg-white/[0.08] transition-colors"
                        >
                          {fmt.toUpperCase()}
                        </button>
                      ))}
                    </div>
                  </>
                )}
              </div>
              <button
                type="button"
                onClick={() => {
                  const createCmd = commands.find((c) => c.name === 'dash:studio:create')
                  if (!createCmd) return
                  const n = parseInt(localStorage.getItem('ninja_test_counter') || '0', 10) + 1
                  localStorage.setItem('ninja_test_counter', String(n))
                  setSelectedCommand(createCmd)
                  handleRun('dash:studio:create', `A single value panel of the count of events in _internal using tstats for the last 1 min. No theme. No optimization. Just validate. --project test --name test${n} --skip-planning`)
                }}
                className="ml-auto inline-flex items-center gap-[8px] px-[20px] py-[10px] rounded-lg border border-yellow-600/40 bg-yellow-900/20 text-yellow-400 text-[14px] font-semibold hover:bg-yellow-900/40 transition-colors"
              >
                <Zap size={18} />
                Quick Test
              </button>
            </div>
          </motion.div>
        )}

        {showImportModal && (
          <ImportDashboardModal
            projects={projectList.map((name) => ({ name }))}
            onClose={() => setShowImportModal(false)}
          />
        )}

        {importSourceFormat && (
          <ImportSourceModal
            format={importSourceFormat}
            projects={projectList}
            onClose={() => setImportSourceFormat(null)}
          />
        )}

        <DashboardCompleteModal />

        {(pageState === 'form' || pageState === 'interviewing' || pageState === 'running') && selectedCommand && (() => {
          const FormComponent = getCommandForm(selectedCommand.name)
          return (
            <motion.div
              key="form"
              variants={formVariants}
              initial="initial"
              animate="animate"
              exit="exit"
              className={pageState === 'running' ? 'relative flex flex-col gap-[24px] min-h-[calc(100vh-96px)]' : undefined}
            >
              {/* Form/interviewing branches: render the form (blurred when interviewing) */}
              {pageState !== 'running' && (
                <div className={pageState === 'interviewing' ? 'blur-sm brightness-50 pointer-events-none select-none' : ''}>
                  <FormComponent
                    key={selectedCommand.name}
                    command={selectedCommand}
                    onBack={() => {
                      setSelectedCommand(null)
                      setPageState('grid')
                    }}
                    onRun={handleRun}
                    {...(selectedCommand.name === 'dash:studio:create' ? {
                      onInterview: handleInterviewStart,
                      // PROJ-02/03/04 — supply gateway info + refetchContext so
                      // AppCombobox's POST /ui/projects flow can refresh the
                      // project list and auto-select the new entry.
                      gatewayUrl,
                      authToken,
                      refetchContext,
                    } : {})}
                  />
                </div>
              )}

              {/* Interview overlay — floats on top of the blurred form */}
              {pageState === 'interviewing' && (
                <motion.div
                  key="interview-overlay"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ duration: 0.2 }}
                  className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto"
                >
                  {/* Backdrop */}
                  <div className="absolute inset-0 bg-black/60" />

                  {/* Interview panel */}
                  <motion.div
                    initial={{ opacity: 0, y: 30, scale: 0.97 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    transition={{ duration: 0.3, ease: 'easeOut' as const }}
                    className="relative z-10 w-full max-w-[620px] mx-[24px] my-[24px] glass-modal rounded-xl p-[24px]"
                  >
                    <NinjaInterviewOverlay
                      onBuild={handleBuildFromInterview}
                      onSkip={handleSkipInterview}
                    />
                  </motion.div>
                </motion.div>
              )}

              {/* Running branch: pipeline + question on top (normal flow), blurred ConstructionPreview below */}
              {pageState === 'running' && (
                <>
                  <motion.div
                    key="running-content"
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.28, ease: 'easeOut' as const }}
                    className="flex flex-col gap-[24px]"
                  >
                    {/* Close/Back — only when workflow finished */}
                    {(phase === 'complete' || phase === 'error' || phase === 'idle') && (
                      <button
                        type="button"
                        onClick={() => { reset(); setPageState('form') }}
                        className="flex items-center gap-[4px] text-[14px] text-muted-foreground hover:text-foreground transition-colors duration-200 w-fit"
                      >
                        <ArrowLeft size={16} />
                        Back to form
                      </button>
                    )}

                    {/* Pipeline Stages */}
                    <PipelineStages />

                    {/* Agent Log — detailed per-agent activity under pipeline */}
                    <LogPanel dimmed={phase === 'paused'} />

                    {/* Abort button */}
                    {(phase === 'running' || phase === 'paused') && (
                      <div className="flex justify-end">
                        <AbortButton onClick={() => setAbortDialogOpen(true)} />
                      </div>
                    )}

                    {/* Error display */}
                    {phase === 'error' && errorMessage && (
                      <div className="bg-destructive/10 border border-destructive/40 rounded-md p-[16px]">
                        <p className="text-[14px] text-destructive">{errorMessage}</p>
                      </div>
                    )}
                  </motion.div>

                  {/* Decorative blurred skeleton — lives BELOW the pipeline+question in document flow */}
                  <div className="blur-sm brightness-50 pointer-events-none select-none mt-[24px]">
                    <ConstructionPreview />
                  </div>

                  {/* Abort dialog */}
                  <AbortDialog
                    open={abortDialogOpen}
                    onConfirm={handleAbort}
                    onCancel={() => setAbortDialogOpen(false)}
                  />

                  {/* UI-03 / PITFALLS.md §Pitfall 10: mid-build QuestionForm rendered
                      via portal so it's viewport-centered, top-z-index, backdrop-blurred,
                      and NEVER clipped by ancestor overflow-hidden or by motion.div's
                      transform-created containing block. Portal target is #ninja-root so
                      Splunk Ninja theme CSS vars (--color-*, --radius-*, glass-*) cascade
                      into the portal subtree. Fallback to document.body is defensive —
                      #ninja-root always exists in the deployed Splunk Web host shell.

                      Escape is intentionally NOT wired as a dismiss — the agent owns the
                      question lifecycle. The backdrop click is also a no-op for the same
                      reason. Users answer via the form (or Abort the whole session via
                      the AbortButton that remains visible behind the backdrop). */}
                  {currentQuestion && createPortal(
                    <div
                      className="fixed inset-0 z-[100] flex items-center justify-center overflow-y-auto"
                      role="dialog"
                      aria-modal="true"
                      aria-label="Agent question"
                    >
                      {/* Backdrop — no click-to-dismiss */}
                      <div
                        className="absolute inset-0 bg-black/60"
                        aria-hidden="true"
                      />

                      {/* Panel */}
                      <motion.div
                        initial={{ opacity: 0, y: 24, scale: 0.97 }}
                        animate={{ opacity: 1, y: 0, scale: 1 }}
                        transition={{ duration: 0.28, ease: 'easeOut' as const }}
                        className="relative z-10 w-full max-w-[640px] mx-[24px] my-[24px] glass-modal rounded-xl p-[24px] overflow-hidden"
                      >
                        <QuestionForm question={currentQuestion} onAnswer={handleAnswer} />
                      </motion.div>
                    </div>,
                    document.getElementById('ninja-root') ?? document.body
                  )}
                </>
              )}
            </motion.div>
          )
        })()}
      </AnimatePresence>

      {/* Builds section — visible only in grid state (BLD-07) */}
      {pageState === 'grid' && gwStatus === 'connected' && gatewayUrl && (
        <BuildsSection
          onAction={(commandName, dashboardPath) => {
            const cmd = commands.find((c) => c.name === commandName)
            if (cmd) {
              setSelectedCommand(cmd)
              setArguments(dashboardPath)
              setPageState('form')
            }
          }}
          onDirectRun={(commandName, args) => {
            const cmd = commands.find((c) => c.name === commandName)
            if (cmd) {
              setSelectedCommand(cmd)
              void handleRun(commandName, args)
            }
          }}
        />
      )}
    </div>
  )
}

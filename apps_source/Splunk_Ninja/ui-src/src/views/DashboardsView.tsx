import { useState, useEffect, useRef } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ArrowLeft } from 'lucide-react'
import { useGatewayStore } from '@/stores/gatewayStore'
import { useWorkflowStore } from '@/stores/workflowStore'
import { useInterviewStore } from '@/stores/interviewStore'
import { useThemeList } from '@/hooks/useThemeList'
import { useWorkflowSSE } from '@/hooks/useWorkflowSSE'
import { getSplunkUser, saveRunHistory } from '@/lib/splunk'
import { CommandGrid } from '@/components/dashboard/CommandGrid'
import { BuildsSection } from '@/components/dashboard/BuildsSection'
import { getCommandForm } from '@/components/dashboard/forms'
// LogPanel moved to LogsView — agent log is on the Logs page now
import { PipelineDAG } from '@/components/pipeline/PipelineDAG'
import { QuestionForm } from '@/components/workflow/QuestionForm'
import { AbortButton } from '@/components/workflow/AbortButton'
import { AbortDialog } from '@/components/workflow/AbortDialog'
import { ConstructionPreview } from '@/components/workflow/ConstructionPreview'
import { BuildStatsCard } from '@/components/workflow/BuildStatsCard'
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
    outputFiles,
    errorMessage,
    sessionStartedAt,
    argumentInput,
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

  // ── Load context (app names, dashboards) from gateway on mount ─────────
  useEffect(() => {
    if (!gatewayUrl || gwStatus !== 'connected') return

    let cancelled = false
    let retryTimer: ReturnType<typeof setTimeout> | undefined

    const fetchContext = () => {
      fetch(`${gatewayUrl}/ui/context`, {
        headers: { Authorization: `Bearer ${authToken}` },
        signal: AbortSignal.timeout(10000),
      })
        .then((res) => {
          if (!res.ok) throw new Error(`HTTP ${res.status}`)
          return res.json()
        })
        .then((data: { projects?: string[]; indexes?: string[]; dashboards?: string[] } | undefined) => {
          if (cancelled) return
          if (data?.projects) setProjectList(data.projects)
          if (data?.indexes) setIndexList(data.indexes)
          if (data?.dashboards) setDashboardList(data.dashboards)
        })
        .catch(() => {
          // Retry once after 3s on failure (FRM-20)
          if (!cancelled && !retryTimer) {
            retryTimer = setTimeout(fetchContext, 3000)
          }
        })
    }

    fetchContext()

    return () => {
      cancelled = true
      if (retryTimer) clearTimeout(retryTimer)
    }
  }, [gatewayUrl, gwStatus, authToken, setProjectList, setIndexList, setDashboardList])

  // ── SYNC-01: Sync built dashboards to Splunk on page load ────────────────
  useEffect(() => {
    if (!gatewayUrl || gwStatus !== 'connected') return

    let cancelled = false

    // Fetch build records, then sync each to Splunk
    fetch(`${gatewayUrl}/ui/builds`, {
      headers: { Authorization: `Bearer ${authToken}` },
      signal: AbortSignal.timeout(10000),
    })
      .then((res) => (res.ok ? res.json() : []))
      .then((builds: Array<{ file_path?: string }>) => {
        if (cancelled || !Array.isArray(builds) || builds.length === 0) return

        const dashboards = builds
          .filter((b) => b.file_path && b.file_path.endsWith('.json'))
          .map((b) => ({ json_file: b.file_path! }))

        if (dashboards.length === 0) return

        // Fire-and-forget sync -- errors are non-fatal
        fetch(`${gatewayUrl}/ui/sync`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${authToken}`,
          },
          body: JSON.stringify({ dashboards }),
        }).catch(() => {})
      })
      .catch(() => {})

    return () => { cancelled = true }
  }, [gatewayUrl, gwStatus, authToken])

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
      updateStep('Builder', 'running', undefined, 'Sending request to agent...')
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
  const handleAbort = async () => {
    setAbortDialogOpen(false)
    try {
      await fetch(`${gatewayUrl}/ui/cancel/${sessionId}`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${authToken}` },
      })
      cancelSession()
      saveRunHistory({
        session_id: sessionId ?? '',
        command: selectedCommand?.name ?? '',
        arguments: argumentInput,
        status: 'cancelled',
        started_at: new Date().toISOString(),
        duration_ms: sessionStartedAt ? Date.now() - sessionStartedAt : null,
        output_files: [],
      }).catch(() => {})
    } catch {
      // Cancel request failed — leave session active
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

  // ── Render ─────────────────────────────────────────────────────────────────
  return (
    <div className="relative flex flex-col gap-[24px]">
      <AnimatePresence mode="wait">
        {pageState === 'grid' && (
          <motion.div
            key="grid"
            variants={gridVariants}
            initial="initial"
            animate="animate"
            exit="exit"
          >
            <CommandGrid
              commands={commands}
              onSelect={(cmd) => {
                setSelectedCommand(cmd)
                setPageState('form')
              }}
              disabled={false}
            />
          </motion.div>
        )}

        {(pageState === 'form' || pageState === 'interviewing' || pageState === 'running') && selectedCommand && (() => {
          const FormComponent = getCommandForm(selectedCommand.name)
          return (
            <motion.div
              key="form"
              variants={formVariants}
              initial="initial"
              animate="animate"
              exit="exit"
            >
              {/* Background layer -- form (normal), construction preview (running), or blurred form (interviewing) */}
              <div className={pageState === 'running' || pageState === 'interviewing' ? 'blur-sm brightness-50 pointer-events-none select-none' : ''}>
                {pageState === 'running' ? (
                  <ConstructionPreview />
                ) : (
                  <FormComponent
                    key={selectedCommand.name}
                    command={selectedCommand}
                    onBack={() => {
                      setSelectedCommand(null)
                      setPageState('grid')
                    }}
                    onRun={handleRun}
                    {...(selectedCommand.name === 'dash:studio:create' ? { onInterview: handleInterviewStart } : {})}
                  />
                )}
              </div>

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

              {/* Running overlay — floats on top of the blurred form */}
              {pageState === 'running' && (
                <motion.div
                  key="running-overlay"
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.28, ease: 'easeOut' as const }}
                  className="absolute inset-0 z-20 flex flex-col gap-[24px] pt-[24px] overflow-y-auto"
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

                  {/* Pipeline DAG */}
                  <PipelineDAG />

                  {/* Q&A overlay */}
                  {currentQuestion && (
                    <QuestionForm question={currentQuestion} onAnswer={handleAnswer} />
                  )}

                  {/* Abort button */}
                  {(phase === 'running' || phase === 'paused') && (
                    <div className="flex justify-end">
                      <AbortButton onClick={() => setAbortDialogOpen(true)} />
                    </div>
                  )}

                  {/* Build Stats Card (replaces OutputCard — UX-01, UX-03) */}
                  {phase === 'complete' && outputFiles.length > 0 && (
                    <BuildStatsCard />
                  )}

                  {/* Error display */}
                  {phase === 'error' && errorMessage && (
                    <div className="bg-destructive/10 border border-destructive/40 rounded-md p-[16px]">
                      <p className="text-[14px] text-destructive">{errorMessage}</p>
                    </div>
                  )}

                  {/* Abort dialog */}
                  <AbortDialog
                    open={abortDialogOpen}
                    onConfirm={() => { void handleAbort() }}
                    onCancel={() => setAbortDialogOpen(false)}
                  />
                </motion.div>
              )}
            </motion.div>
          )
        })()}
      </AnimatePresence>

      {/* Builds section — visible only in grid state (BLD-07) */}
      {pageState === 'grid' && gwStatus === 'connected' && gatewayUrl && (
        <BuildsSection gatewayUrl={gatewayUrl} authToken={authToken} />
      )}
    </div>
  )
}

import { useState, useEffect, useRef, useCallback } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { PlusCircle, Download, Zap, Upload } from 'lucide-react'
import { useGatewayStore } from '@/stores/gatewayStore'
import { useWorkflowStore } from '@/stores/workflowStore'
import { useRunStore } from '@/stores/runStore'
import { useInterviewStore } from '@/stores/interviewStore'
import { useThemeList } from '@/hooks/useThemeList'
import { useStartBlock } from '@/hooks/useReadiness'
import { beginRun } from '@/lib/runActions'
import { BuildsSection } from '@/components/dashboard/BuildsSection'
import { ImportDashboardModal } from '@/components/dashboard/ImportDashboardModal'
import { ImportSourceModal } from '@/components/dashboard/ImportSourceModal'
import { getCommandForm } from '@/components/dashboard/forms'
import { RunView } from '@/components/run/RunView'
import { StartErrorNote } from '@/components/run/StartErrorNote'
import { UnfinishedRunNotice } from '@/components/run/UnfinishedRunNotice'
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
  // What the page shows while no run is open. An open run hides all of it.
  const [pageState, setPageState] = useState<'grid' | 'form' | 'interviewing'>('grid')

  const [selectedCommand, setSelectedCommand] = useState<CommandMeta | null>(null)

  // Import Dashboard modal state (quick task 260423 — Import from Splunk App)
  const [showImportModal, setShowImportModal] = useState(false)
  const [importSourceFormat, setImportSourceFormat] = useState<'json' | 'xml' | null>(null)
  const [importMenuOpen, setImportMenuOpen] = useState(false)

  // AbortController ref for in-flight interview fetch (INT-10)
  const abortControllerRef = useRef<AbortController | null>(null)

  // Load themes early: the create form and theme questions both show their colors
  useThemeList()

  // ── Store access ───────────────────────────────────────────────────────────
  const { gatewayUrl, authToken, status: gwStatus } = useGatewayStore()
  const interviewStore = useInterviewStore()

  const shown = useRunStore((s) => (s.shownId ? s.runs[s.shownId] : null))
  const starting = useRunStore((s) => s.starting)
  const startBlock = useStartBlock()
  const createCmd = useWorkflowStore((s) => s.commands.find((c) => c.name === 'dash:studio:create'))

  const {
    commands,
    commandsLoaded,
    projectList,
    setCommands,
    setProjectList,
    setIndexList,
    setDashboardList,
    setSelectedDashboard,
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

  // The form stays as it is when a run does not start, and while the user looks at
  // the run that was in the way, so nothing typed is lost.
  const handleRun = async (commandName: string, args: string) => {
    if (!(await beginRun(commandName, args))) return
    setSelectedCommand(null)
    setPageState('grid')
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
    // Only the user's words change; the form's choices after them stay as they are.
    const { originalPrompt, originalArgs } = useInterviewStore.getState()
    const refinedArgs = refinedPrompt + originalArgs.slice(originalPrompt.length)
    interviewStore.reset()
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
    setPageState('form')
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

  // Numbered names keep one test from replacing another.
  const handleQuickTest = () => {
    const n = parseInt(localStorage.getItem('ninja_test_counter') || '0', 10) + 1
    localStorage.setItem('ninja_test_counter', String(n))
    void handleRun(
      'dash:studio:create',
      `A single value panel of the count of events in _internal using tstats for the last 1 min. --project test --name test${n} --skip-planning --quick`,
    )
  }

  // ── Render ─────────────────────────────────────────────────────────────────
  return (
    <>
      {shown && <RunView key={shown.runId} followed={shown} />}
      <div className={shown ? 'hidden' : 'relative flex flex-col gap-[12px]'}>
        {!shown && <StartErrorNote />}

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
                  disabled={!createCmd || startBlock != null}
                  onClick={() => {
                    setSelectedCommand(createCmd!)
                    setPageState('form')
                  }}
                  className="inline-flex items-center gap-[8px] px-[20px] py-[10px] rounded-lg bg-accent text-accent-foreground text-[14px] font-semibold hover:opacity-90 transition-opacity disabled:opacity-40 disabled:cursor-not-allowed"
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
                disabled={startBlock != null || starting}
                onClick={handleQuickTest}
                className="ml-auto inline-flex items-center gap-[8px] px-[20px] py-[10px] rounded-lg border border-yellow-600/40 bg-yellow-900/20 text-yellow-400 text-[14px] font-semibold hover:bg-yellow-900/40 transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
              >
                <Zap size={18} />
                {starting ? 'Starting...' : 'Quick Test'}
              </button>
            </div>
            {startBlock && <p className="mt-[8px] text-[14px] text-amber-300">{startBlock}</p>}
            {!shown && gwStatus === 'connected' && <UnfinishedRunNotice />}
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

        {(pageState === 'form' || pageState === 'interviewing') && selectedCommand && (() => {
          const FormComponent = getCommandForm(selectedCommand.name)
          return (
            <motion.div
              key="form"
              variants={formVariants}
              initial="initial"
              animate="animate"
              exit="exit"
            >
              <div className={pageState === 'interviewing' ? 'blur-sm brightness-50 pointer-events-none select-none' : ''}>
                <FormComponent
                  key={selectedCommand.name}
                  command={selectedCommand}
                  onBack={() => {
                    useRunStore.getState().patch({ startError: null })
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

              {/* Interview overlay — floats on top of the blurred form */}
              {pageState === 'interviewing' && (
                <motion.div
                  key="interview-overlay"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ duration: 0.2 }}
                  className="fixed inset-0 z-50 flex justify-center overflow-y-auto py-[24px]"
                >
                  {/* Backdrop */}
                  <div className="fixed inset-0 bg-black/60" />

                  {/* Auto margins center it, and keep its top reachable when it is taller than the page */}
                  <motion.div
                    initial={{ opacity: 0, y: 30, scale: 0.97 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    transition={{ duration: 0.3, ease: 'easeOut' as const }}
                    className="relative z-10 w-full max-w-[620px] mx-[24px] my-auto glass-modal rounded-xl p-[24px]"
                  >
                    <NinjaInterviewOverlay
                      onBuild={handleBuildFromInterview}
                      onSkip={handleSkipInterview}
                    />
                  </motion.div>
                </motion.div>
              )}
            </motion.div>
          )
        })()}
      </AnimatePresence>

      {/* Mounted again after a run, so a new build is in the list. */}
      {!shown && pageState === 'grid' && gwStatus === 'connected' && gatewayUrl && (
        <BuildsSection
          onAction={(commandName, dashboardPath) => {
            const cmd = commands.find((c) => c.name === commandName)
            if (cmd) {
              setSelectedCommand(cmd)
              setSelectedDashboard(dashboardPath)
              setPageState('form')
            }
          }}
          onDirectRun={(commandName, args) => { void handleRun(commandName, args) }}
        />
      )}
    </div>
    </>
  )
}

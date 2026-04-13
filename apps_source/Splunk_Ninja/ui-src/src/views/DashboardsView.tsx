import { useState, useEffect, useCallback } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ArrowLeft } from 'lucide-react'
import { useGatewayStore } from '@/stores/gatewayStore'
import { useWorkflowStore } from '@/stores/workflowStore'
import { useThemeList } from '@/hooks/useThemeList'
import { useSSEStream, type SSEEvent } from '@/hooks/useSSEStream'
import { getSplunkUser, saveRunHistory } from '@/lib/splunk'
import { CommandGrid } from '@/components/dashboard/CommandGrid'
import { CommandForm } from '@/components/dashboard/CommandForm'
import { LogPanel } from '@/components/dashboard/LogPanel'
import { PipelineDAG } from '@/components/pipeline/PipelineDAG'
import { QuestionForm } from '@/components/workflow/QuestionForm'
import { AbortButton } from '@/components/workflow/AbortButton'
import { AbortDialog } from '@/components/workflow/AbortDialog'
import { OutputCard } from '@/components/workflow/OutputCard'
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

const runningVariants = {
  initial: { opacity: 0, y: 20 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.28, ease: 'easeOut' as const } },
  exit: { opacity: 0, y: -8, transition: { duration: 0.15, ease: 'easeIn' as const } },
}

// ── SSE message parsers ───────────────────────────────────────────────────────

/**
 * Parse an SSE event into a short chat bubble message string.
 * Returns null for event types that should not appear in bubbles.
 */
function parseBubbleMessage(event: SSEEvent): string | null {
  if (event.type === 'progress' && event.message) {
    return event.message.replace(/^\[tool\]\s*/, '')
  }
  if (event.type === 'tool_use' && event.tool) {
    const input = event.input ?? ''
    return `${event.tool}: ${input}`.slice(0, 60)
  }
  return null
}

/**
 * Format an SSE event as a timestamped log line.
 * Returns null for event types that produce no log output.
 */
function formatLogLine(event: SSEEvent): string | null {
  const time = new Date().toLocaleTimeString('en-US', { hour12: false })
  const agent = event.step ?? 'system'
  if (event.type === 'progress' && event.message) {
    return `[${time}] [${agent}] ${event.message}`
  }
  if (event.type === 'tool_use' && event.tool) {
    return `[${time}] [${agent}] [tool] ${event.tool}: ${event.input ?? ''}`
  }
  return null
}

// ── Component ─────────────────────────────────────────────────────────────────

export function DashboardsView() {
  // Page state machine: 'grid' | 'form' | 'running'
  const [pageState, setPageState] = useState<'grid' | 'form' | 'running'>('grid')

  // Selected command managed in LOCAL state (per RESEARCH.md Pitfall 3 — do NOT use workflowStore.selectCommand)
  const [selectedCommand, setSelectedCommand] = useState<CommandMeta | null>(null)

  // Abort dialog state
  const [abortDialogOpen, setAbortDialogOpen] = useState(false)

  // Pre-cache themes so carousel is ready if Theme Builder asks a question
  useThemeList()

  // ── Store access ───────────────────────────────────────────────────────────
  const { gatewayUrl, authToken, status: gwStatus } = useGatewayStore()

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
    setAppList,
    setIndexList,
    startSession,
    failSession,
    appendLogLine,
    updateStep,
    setQuestion,
    completeSession,
    cancelSession,
    setArguments,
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
      .then((data: { apps?: string[]; indexes?: string[] } | undefined) => {
        if (data?.apps) setAppList(data.apps)
        if (data?.indexes) setIndexList(data.indexes)
      })
      .catch(() => {
        // Gateway unreachable or endpoint missing — dropdowns omitted gracefully
      })
  }, [gatewayUrl, gwStatus, authToken, setAppList, setIndexList])

  // ── SSE event handler ─────────────────────────────────────────────────────
  const handleSSEEvent = useCallback(
    (event: SSEEvent) => {
      switch (event.type) {
        case 'progress': {
          const logLine = formatLogLine(event)
          if (logLine) appendLogLine(logLine)
          if (event.step) updateStep(event.step, 'running', undefined, parseBubbleMessage(event) ?? event.message)
          break
        }

        case 'question':
          if (event.questions && event.tool_use_id) {
            setQuestion({ tool_use_id: event.tool_use_id, questions: event.questions })
          }
          break

        case 'tool_use': {
          const logLine = formatLogLine(event)
          if (logLine) appendLogLine(logLine)
          if (event.step) updateStep(event.step, 'running', undefined, parseBubbleMessage(event) ?? undefined)
          break
        }

        case 'heartbeat':
          // Keeps connection alive — no visible UI change
          break

        case 'complete':
          completeSession(event.output_files ?? [])
          if (event.step) updateStep(event.step, 'complete')
          saveRunHistory({
            session_id: sessionId ?? '',
            command: selectedCommand?.name ?? '',
            arguments: argumentInput,
            status: 'complete',
            started_at: new Date().toISOString(),
            duration_ms: sessionStartedAt ? Date.now() - sessionStartedAt : null,
            output_files: event.output_files ?? [],
          }).catch(() => {})
          break

        case 'error':
          failSession(event.message ?? 'Unknown error')
          if (event.step) updateStep(event.step, 'error', event.message)
          saveRunHistory({
            session_id: sessionId ?? '',
            command: selectedCommand?.name ?? '',
            arguments: argumentInput,
            status: 'error',
            started_at: new Date().toISOString(),
            duration_ms: sessionStartedAt ? Date.now() - sessionStartedAt : null,
            output_files: [],
            error_message: event.message,
          }).catch(() => {})
          break
      }
    },
    [
      appendLogLine,
      updateStep,
      setQuestion,
      completeSession,
      failSession,
      sessionId,
      selectedCommand,
      argumentInput,
      sessionStartedAt,
    ],
  )

  // ── Connect SSE stream ────────────────────────────────────────────────────
  useSSEStream(gatewayUrl, sessionId, authToken, handleSSEEvent)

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
      setPageState('running')
    } catch (err) {
      failSession(err instanceof Error ? err.message : 'Network error')
    }
  }

  // ── Q&A answer handler ────────────────────────────────────────────────────
  const handleAnswer = async (toolUseId: string, answer: string) => {
    try {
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

  // ── Render ─────────────────────────────────────────────────────────────────
  return (
    <div className="flex flex-col gap-[24px]">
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

        {pageState === 'form' && selectedCommand && (
          <motion.div
            key="form"
            variants={formVariants}
            initial="initial"
            animate="animate"
            exit="exit"
          >
            <CommandForm
              command={selectedCommand}
              onBack={() => {
                setSelectedCommand(null)
                setPageState('grid')
              }}
              onRun={handleRun}
            />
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
                  onClick={() => { reset(); setPageState('grid'); setSelectedCommand(null) }}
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
              onConfirm={() => { void handleAbort() }}
              onCancel={() => setAbortDialogOpen(false)}
            />
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

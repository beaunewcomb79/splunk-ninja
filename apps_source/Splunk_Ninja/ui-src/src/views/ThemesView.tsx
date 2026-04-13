import { useState, useEffect, useCallback } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ArrowLeft } from 'lucide-react'
import { useGatewayStore } from '@/stores/gatewayStore'
import { useWorkflowStore } from '@/stores/workflowStore'
import { useThemeList } from '@/hooks/useThemeList'
import { useSSEStream, type SSEEvent } from '@/hooks/useSSEStream'
import { getSplunkUser, saveRunHistory } from '@/lib/splunk'
import { ThemeScrollStrip } from '@/components/themes/ThemeScrollStrip'
import { ThemeMetaPanel } from '@/components/themes/ThemeMetaPanel'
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

// ── Synthetic theme commands (TH-07) ──────────────────────────────────────────
// /ui/commands only serves dash:studio namespace — theme commands are defined
// here as synthetic CommandMeta objects and mapped to dash:studio:theme in handleRun.

const THEME_COMMANDS: CommandMeta[] = [
  {
    name: 'theme:create',
    namespace: 'theme',
    slug: 'create',
    description: 'Create a new dashboard theme from a color palette or description.',
  },
  {
    name: 'theme:browse',
    namespace: 'theme',
    slug: 'browse',
    description: 'Browse and preview available dashboard themes.',
  },
]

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

/**
 * Theme browser view — 3-state machine (browse/form/running).
 *
 * browse: scroll strip carousel (TH-05) + metadata panel (TH-06) + command section (TH-07)
 * form:   CommandForm with agent description helper text (TH-08)
 * running: full workflow experience (DAG, log, Q&A, abort, output)
 */
export function ThemesView() {
  // Page state machine: 'browse' | 'form' | 'running'
  type ThemePageState = 'browse' | 'form' | 'running'
  const [pageState, setPageState] = useState<ThemePageState>('browse')

  // Selected command managed in local state (not workflowStore.selectCommand — Pitfall 3)
  const [selectedCommand, setSelectedCommand] = useState<CommandMeta | null>(null)

  // Currently selected theme in the carousel
  const [selectedThemeIndex, setSelectedThemeIndex] = useState(0)

  // Abort dialog state
  const [abortDialogOpen, setAbortDialogOpen] = useState(false)

  // Agent description from /ui/agents (TH-08)
  const [agentDescription, setAgentDescription] = useState<string | null>(null)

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

  // ── Agent introspection (TH-08) — fetch /ui/agents on mount ──────────────
  // Finds the Theme Builder agent and stores its description for the form.
  // T-08-07: agentDescription rendered as React text node — auto-escaped, no XSS.
  // T-08-10: AbortSignal.timeout(10000) prevents hanging; graceful fallback.
  useEffect(() => {
    if (!gatewayUrl || gwStatus !== 'connected') return
    fetch(`${gatewayUrl}/ui/agents`, {
      headers: { Authorization: `Bearer ${authToken}` },
      signal: AbortSignal.timeout(10000),
    })
      .then((res) => (res.ok ? res.json() : null))
      .then((data: Array<{ name: string; description: string }> | null) => {
        if (!Array.isArray(data)) return
        const themeAgent = data.find((a) =>
          a.name.toLowerCase().includes('theme builder')
        )
        if (themeAgent) setAgentDescription(themeAgent.description)
      })
      .catch(() => {})
  }, [gatewayUrl, gwStatus, authToken])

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

  // ── Run handler — maps theme commands to gateway command, calls /ui/run ───
  // T-08-08: command name mapped to hardcoded allowlist — arbitrary injection impossible.
  const handleRun = async (commandName: string, args: string) => {
    // Map synthetic theme commands to the real gateway command
    const gatewayCommand =
      commandName === 'theme:create'
        ? 'dash:studio:theme'
        : commandName === 'theme:browse'
          ? 'dash:studio:theme'
          : commandName

    try {
      setArguments(args)
      const splunkUser = await getSplunkUser()
      const res = await fetch(`${gatewayUrl}/ui/run`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${authToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ command: gatewayCommand, arguments: args, splunk_user: splunkUser }),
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
              <h1 className="text-[18px] font-semibold text-foreground">Theme Browser</h1>
              <p className="text-[14px] text-muted-foreground mt-[4px]">
                Browse and preview dashboard themes.
              </p>
            </div>

            {/* Scroll Strip Carousel (TH-05) */}
            <div className="mt-[24px]">
              <ThemeScrollStrip
                themes={themeList}
                selectedIndex={selectedThemeIndex}
                onSelect={setSelectedThemeIndex}
              />
            </div>

            {/* Metadata Panel (TH-06) — only when themes exist and one is selected */}
            {themeList.length > 0 && themeList[selectedThemeIndex] && (
              <div className="mt-[24px]">
                <ThemeMetaPanel theme={themeList[selectedThemeIndex]} />
              </div>
            )}

            {/* Command Section (TH-07) — below metadata, separated by divider */}
            <div className="mt-[32px] border-t border-border pt-[24px]">
              <h2 className="text-[12px] font-semibold text-muted-foreground uppercase tracking-wide mb-[16px]">
                Commands
              </h2>
              <CommandGrid
                commands={THEME_COMMANDS}
                onSelect={(cmd) => {
                  setSelectedCommand(cmd)
                  setPageState('form')
                }}
                disabled={false}
              />
            </div>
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
                setPageState('browse')
              }}
              onRun={handleRun}
            />
            {/* TH-08: Agent description from /ui/agents as supplementary helper text.
                T-08-07: Rendered as React text node — auto-escaped, no dangerouslySetInnerHTML. */}
            {agentDescription && (
              <p className="text-[12px] text-muted-foreground mt-[8px] px-[4px]">
                Agent: {agentDescription}
              </p>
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
                  onClick={() => { reset(); setPageState('browse'); setSelectedCommand(null) }}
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

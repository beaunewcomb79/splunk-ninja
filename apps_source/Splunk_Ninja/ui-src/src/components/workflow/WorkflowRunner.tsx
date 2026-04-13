import { useEffect, useCallback, useState } from 'react'
import { useGatewayStore } from '@/stores/gatewayStore'
import { useWorkflowStore } from '@/stores/workflowStore'
import { useSSEStream, type SSEEvent } from '@/hooks/useSSEStream'
import { getRunHistory, saveRunHistory, getSplunkUser } from '@/lib/splunk'
import type { CommandMeta, RunHistoryItem } from '@/stores/workflowStore'
import { CommandPalette } from './CommandPalette'
import { ArgumentInput } from './ArgumentInput'
import { StepList } from './StepList'
import { LogTerminal } from './LogTerminal'
import { QuestionForm } from './QuestionForm'
import { AbortButton } from './AbortButton'
import { AbortDialog } from './AbortDialog'
import { OutputCard } from './OutputCard'
import { RunHistory } from './RunHistory'
import { Separator } from '@/components/ui/separator'

export function WorkflowRunner() {
  // ── Store access ──────────────────────────────────────────────────────────
  const { gatewayUrl, authToken, status: gwStatus } = useGatewayStore()

  const {
    phase,
    sessionId,
    selectedCommand,
    argumentInput,
    currentQuestion,
    outputFiles,
    errorMessage,
    commandsLoaded,
    sessionStartedAt,
    setCommands,
    startSession,
    appendLogLine,
    updateStep,
    setQuestion,
    completeSession,
    failSession,
    cancelSession,
    setRunHistory,
  } = useWorkflowStore()

  // ── Local state ───────────────────────────────────────────────────────────
  const [abortDialogOpen, setAbortDialogOpen] = useState(false)
  const [isStarting, setIsStarting] = useState(false)

  // ── Load commands on mount ────────────────────────────────────────────────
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
        // Gateway unreachable — CommandPalette shows empty state
      })
  }, [gatewayUrl, gwStatus, commandsLoaded, authToken, setCommands])

  // ── Load / refresh run history ────────────────────────────────────────────
  useEffect(() => {
    getRunHistory()
      .then((items) => setRunHistory(items as RunHistoryItem[]))
      .catch(() => {})
  }, [phase, setRunHistory])

  // ── SSE event handler ─────────────────────────────────────────────────────
  const handleSSEEvent = useCallback(
    (event: SSEEvent) => {
      switch (event.type) {
        case 'progress':
          if (event.message) appendLogLine(event.message)
          if (event.step) updateStep(event.step, 'running', undefined, event.message)
          break

        case 'question':
          if (event.questions && event.tool_use_id) {
            setQuestion({ tool_use_id: event.tool_use_id, questions: event.questions })
          }
          break

        case 'tool_use':
          if (event.tool) {
            appendLogLine(`[tool] ${event.tool}: ${event.input ?? ''}`)
          }
          break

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

  // ── Handler: start run ────────────────────────────────────────────────────
  const handleRun = async (command: string, args: string) => {
    setIsStarting(true)
    try {
      const splunkUser = await getSplunkUser()
      const res = await fetch(`${gatewayUrl}/ui/run`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${authToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ command, arguments: args, splunk_user: splunkUser }),
      })
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Failed to start workflow' }))
        failSession((err as { detail?: string }).detail ?? 'Failed to start workflow')
        return
      }
      const data = (await res.json()) as { session_id: string }
      startSession(data.session_id)
    } catch (err) {
      failSession(err instanceof Error ? err.message : 'Network error')
    } finally {
      setIsStarting(false)
    }
  }

  // ── Handler: submit Q&A answer ────────────────────────────────────────────
  const handleAnswer = async (toolUseId: string, answer: string) => {
    try {
      await fetch(`${gatewayUrl}/ui/answer/${sessionId}`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${authToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ tool_use_id: toolUseId, answer }),
      })
      setQuestion(null) // Clears question, undims LogTerminal
    } catch {
      // Answer injection failed — keep question form visible
    }
  }

  // ── Handler: abort ────────────────────────────────────────────────────────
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

  // Suppress unused warning for isStarting (used in future loading state)
  void isStarting

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <div className="flex flex-col gap-[24px]">
      {/* Header */}
      <div>
        <h1 className="text-[18px] font-semibold text-[#E8EEF2]">Workflow Runner</h1>
        <p className="text-[14px] text-[#8A9BA8] mt-[4px]">Select a command to start a workflow.</p>
      </div>

      <Separator className="bg-[#2E373E]" />

      {/* Top split: Command Palette (flex-1) + Run History (w-280px) */}
      <div className="flex gap-[24px]">
        <div className="flex-1">
          <CommandPalette />
        </div>
        <RunHistory />
      </div>

      {/* Argument Input — visible when a command is selected */}
      {(phase === 'argument-input' || phase === 'running' || phase === 'paused') &&
        selectedCommand && <ArgumentInput onRun={handleRun} />}

      {/* Active Run Panel — visible during running/paused/complete/error */}
      {(phase === 'running' ||
        phase === 'paused' ||
        phase === 'complete' ||
        phase === 'error') && (
        <div className="flex flex-col gap-[16px] bg-[#1E2428] border border-[#2E373E] rounded-md p-[24px]">
          <StepList />

          <div className="relative">
            <LogTerminal dimmed={phase === 'paused'} />

            {/* Q&A overlay — appears above dimmed log terminal */}
            {currentQuestion && (
              <div className="mt-[16px]">
                <QuestionForm question={currentQuestion} onAnswer={handleAnswer} />
              </div>
            )}
          </div>

          {/* Abort button — only during active run */}
          {(phase === 'running' || phase === 'paused') && (
            <div className="flex justify-end">
              <AbortButton onClick={() => setAbortDialogOpen(true)} />
            </div>
          )}
        </div>
      )}

      {/* Output Card — visible after completion with files */}
      {phase === 'complete' && outputFiles.length > 0 && (
        <OutputCard files={outputFiles} />
      )}

      {/* Error display — visible on error */}
      {phase === 'error' && errorMessage && (
        <div className="bg-[#2C1010] border border-[#C0392B] rounded-md p-[16px]">
          <p className="text-[14px] text-[#C0392B]">{errorMessage}</p>
        </div>
      )}

      {/* Abort confirmation dialog */}
      <AbortDialog
        open={abortDialogOpen}
        onConfirm={() => { void handleAbort() }}
        onCancel={() => setAbortDialogOpen(false)}
      />
    </div>
  )
}

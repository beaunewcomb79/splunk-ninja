import { useCallback } from 'react'
import { useWorkflowStore } from '@/stores/workflowStore'
import { useSSEStream, type SSEEvent } from '@/hooks/useSSEStream'
import { saveRunHistory } from '@/lib/splunk'
import type { CommandMeta, AgentLogEntry } from '@/stores/workflowStore'

// ── SSE message parsers ───────────────────────────────────────────────────────

/**
 * Parse an SSE event into a short chat bubble message string.
 * Returns null for event types that should not appear in bubbles.
 */
export function parseBubbleMessage(event: SSEEvent): string | null {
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
export function formatLogLine(event: SSEEvent): string | null {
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

// ── Hook ──────────────────────────────────────────────────────────────────────

/**
 * Shared SSE event handler hook for workflow views.
 *
 * Subscribes to the SSE stream for the given session and dispatches events
 * into workflowStore. Includes step-transition auto-complete logic: when a
 * new step starts, the previously running step is automatically marked complete.
 *
 * @param gatewayUrl  - Base URL of the gateway API
 * @param sessionId   - Active session ID (null = no stream)
 * @param authToken   - Bearer token for gateway authentication
 * @param selectedCommand - Command currently selected (local state from view, not store)
 */
export function useWorkflowSSE(
  gatewayUrl: string,
  sessionId: string | null,
  authToken: string,
  selectedCommand: CommandMeta | null,
): void {
  const {
    steps,
    sessionId: storeSessionId,
    argumentInput,
    sessionStartedAt,
    appendLogLine,
    appendAgentLog,
    updateStep,
    setQuestion,
    completeSession,
    failSession,
  } = useWorkflowStore()

  const handleSSEEvent = useCallback(
    (event: SSEEvent) => {
      switch (event.type) {
        case 'progress': {
          const logLine = formatLogLine(event)
          if (logLine) appendLogLine(logLine)
          if (event.step) {
            // Step-transition auto-complete (PIP-03): mark previous running step complete
            const currentRunning = steps.find((s) => s.status === 'running')
            if (currentRunning && currentRunning.name !== event.step) {
              updateStep(currentRunning.name, 'complete')
            }
            updateStep(event.step, 'running', undefined, parseBubbleMessage(event) ?? event.message)
            // Populate per-agent audit log
            appendAgentLog(event.step, {
              ts: Date.now(),
              type: 'progress',
              message: event.message ?? '',
            } satisfies AgentLogEntry)
          }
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
          if (event.step) {
            // Step-transition auto-complete (PIP-03): mark previous running step complete
            const currentRunning = steps.find((s) => s.status === 'running')
            if (currentRunning && currentRunning.name !== event.step) {
              updateStep(currentRunning.name, 'complete')
            }
            updateStep(event.step, 'running', undefined, parseBubbleMessage(event) ?? undefined)
            // Populate per-agent audit log
            appendAgentLog(event.step, {
              ts: Date.now(),
              type: 'tool_use',
              message: `${event.tool ?? 'unknown'}: ${(event.input ?? '').slice(0, 120)}`,
            } satisfies AgentLogEntry)
          }
          break
        }

        case 'heartbeat':
          // Keeps connection alive — no visible UI change
          break

        case 'complete':
          completeSession(event.output_files ?? [])
          if (event.step) updateStep(event.step, 'complete')
          saveRunHistory({
            session_id: storeSessionId ?? '',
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
            session_id: storeSessionId ?? '',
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
      steps,
      appendLogLine,
      appendAgentLog,
      updateStep,
      setQuestion,
      completeSession,
      failSession,
      storeSessionId,
      selectedCommand,
      argumentInput,
      sessionStartedAt,
    ],
  )

  useSSEStream(gatewayUrl, sessionId, authToken, handleSSEEvent)
}

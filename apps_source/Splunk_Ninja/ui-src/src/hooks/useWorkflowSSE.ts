import { useCallback, useEffect, useRef } from 'react'
import { useWorkflowStore } from '@/stores/workflowStore'
import { useSSEStream, type SSEEvent } from '@/hooks/useSSEStream'
import { saveRunHistory, saveBuildRecordWithGuard, parseDashboardPath, deployDashboardXML } from '@/lib/splunk'
import type { CommandMeta, AgentLogEntry, UsageStats } from '@/stores/workflowStore'

// ── Tool bubble formatter ─────────────────────────────────────────────────────

/**
 * Format a tool_start event into a human-readable ChatBubble message.
 * Extracts the most meaningful part of the tool input for display.
 */
export function formatToolBubble(tool: string, input: string): string {
  switch (tool) {
    case 'Read':
    case 'Write':
    case 'Edit':
      // Show the last two path segments (filename + parent dir)
      return `${tool}: ${input.split('/').slice(-2).join('/')}`.slice(0, 120)
    case 'Bash':
      return `Running: ${input}`.slice(0, 120)
    case 'Grep':
    case 'Glob':
      return `Search: ${input}`.slice(0, 120)
    default:
      if (tool.startsWith('mcp__splunk')) {
        return `Splunk: ${input}`.slice(0, 80)
      }
      return `${tool}: ${input}`.slice(0, 120)
  }
}

// ── Sub-agent activity formatter ──────────────────────────────────────────────

/**
 * Format a subagent_progress event into a human-readable activity string.
 * Prefers the description if present; falls back to tool name label.
 */
export function formatSubagentActivity(toolName: string, description: string): string {
  if (description) return description.slice(0, 100)
  // Fallback: format tool name into human-readable activity
  const toolLabels: Record<string, string> = {
    'Read': 'reading file...',
    'Write': 'writing file...',
    'Edit': 'editing file...',
    'Bash': 'running command...',
    'Grep': 'searching...',
    'Glob': 'finding files...',
  }
  return toolLabels[toolName] ?? `using ${toolName}...`
}

// ── SSE message parsers ───────────────────────────────────────────────────────

/**
 * Parse an SSE event into a chat bubble message string.
 * Extracts key milestones (validation results, deploy status, etc.)
 * and presents them as readable summaries. Returns null for events
 * that should not appear in bubbles.
 */
export function parseBubbleMessage(event: SSEEvent): string | null {
  if (event.type === 'progress' && event.message) {
    const msg = event.message
    // Key milestone detection — show meaningful status in bubbles
    if (/validat(ion|or)\s+(pass|succeed|complete)/i.test(msg)) return 'Validation Passed'
    if (/validat(ion|or)\s+(fail|error)/i.test(msg)) return 'Validation Failed'
    if (/deploy(ed|ing|ment)?\s+(complete|success|done)/i.test(msg)) return 'Deploy Complete'
    if (/optimiz(ed|ing|ation)?\s+(complete|done)/i.test(msg)) return 'Optimization Complete'
    if (/theme\s+(applied|complete|done)/i.test(msg)) return 'Theme Applied'
    if (/build(er|ing)?\s+(complete|done|finished)/i.test(msg)) return 'Build Complete'
    if (/launching|spawning|starting/i.test(msg)) return msg.replace(/^\[tool\]\s*/, '').slice(0, 120)
    // Default: strip [tool] prefix, allow longer messages
    return msg.replace(/^\[tool\]\s*/, '').slice(0, 120)
  }
  if (event.type === 'tool_use' && event.tool) {
    const input = event.input ?? ''
    return `${event.tool}: ${input}`.slice(0, 120)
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
    bumpBuildListVersion,
    setCompletionScreenshot,
  } = useWorkflowStore()

  // Capture file_path from build_output events as fallback for the complete
  // handler. The agent's ResultMessage.result text may not always contain the
  // .json path that the complete handler needs to save a build record.
  const lastBuildOutputPathRef = useRef<string | null>(null)

  // Clear stale path when a new session starts
  useEffect(() => { lastBuildOutputPathRef.current = null }, [sessionId])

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
            // Use server-side level classification: "action" = bubble-worthy, "detail" = nested only
            const isAction = (event.level ?? 'detail') === 'action'
            if (isAction) {
              const bubbleMsg = event.message ?? parseBubbleMessage(event) ?? undefined
              updateStep(event.step, 'running', undefined, bubbleMsg)
            } else {
              // Detail-level: mark step running but don't update bubble text
              updateStep(event.step, 'running')
            }
            // Always populate per-agent audit log — detail items get a "detail" type for nesting
            appendAgentLog(event.step, {
              ts: Date.now(),
              type: isAction ? 'tool_use' : 'detail',
              message: event.message ?? `${event.tool ?? 'unknown'}: ${(event.input ?? '').slice(0, 120)}`,
            } satisfies AgentLogEntry)
          }
          break
        }

        case 'agent_start': {
          // agent_start: transition step to running and populate audit log
          if (event.step) {
            // Step-transition auto-complete: mark previous running step complete
            const currentRunning = steps.find((s) => s.status === 'running')
            if (currentRunning && currentRunning.name !== event.step) {
              updateStep(currentRunning.name, 'complete')
            }
            updateStep(event.step, 'running', undefined, `${event.agent ?? event.step} started`)
            appendAgentLog(event.step, {
              ts: Date.now(),
              type: 'progress',
              message: `Agent started: ${event.agent ?? event.step}`,
            } satisfies AgentLogEntry)
          }
          break
        }

        case 'agent_complete': {
          if (event.step) {
            const status = event.is_error ? 'error' : 'complete'
            updateStep(event.step, status)
            appendAgentLog(event.step, {
              ts: Date.now(),
              type: 'progress',
              message: `Agent ${event.is_error ? 'failed' : 'completed'}: ${event.agent ?? event.step}`,
            } satisfies AgentLogEntry)
          }
          break
        }

        case 'tool_start': {
          const toolLogLine = `[${new Date().toLocaleTimeString('en-US', { hour12: false })}] [${event.step ?? 'system'}] [tool] ${event.tool ?? 'unknown'}: ${event.input ?? ''}`
          appendLogLine(toolLogLine)
          if (event.step) {
            const bubbleMsg = formatToolBubble(event.tool ?? '', event.input ?? '')
            updateStep(event.step, 'running', undefined, bubbleMsg)
            appendAgentLog(event.step, {
              ts: Date.now(),
              type: 'tool_start',
              message: `${event.tool ?? 'unknown'}: ${(event.input ?? '').slice(0, 120)}`,
            } satisfies AgentLogEntry)
          }
          break
        }

        case 'tool_end': {
          if (event.step) {
            appendAgentLog(event.step, {
              ts: Date.now(),
              type: 'tool_end',
              message: `${event.tool ?? 'unknown'} ${event.is_error ? 'failed' : 'completed'}`,
              duration_ms: event.duration_ms ?? undefined,
            } satisfies AgentLogEntry)
          }
          break
        }

        case 'subagent_progress': {
          // Sub-agent heartbeat: update subagentText without overwriting primary actionText
          if (event.step) {
            const activityText = formatSubagentActivity(
              event.last_tool_name ?? 'working',
              event.description ?? '',
            )
            updateStep(event.step, 'running', undefined, undefined, activityText)
            appendAgentLog(event.step, {
              ts: Date.now(),
              type: 'detail',
              message: activityText,
            } satisfies AgentLogEntry)
          }
          break
        }

        case 'heartbeat':
          // Keeps connection alive — no visible UI change
          break

        case 'build_output': {
          // D-04: Gateway emits XML content via SSE; React deploys to Splunk
          const buildEvent = event as unknown as Record<string, unknown>
          const xmlContent = buildEvent.content as string | undefined
          const viewNameFromEvent = buildEvent.view_name as string | undefined
          const appFromEvent = (buildEvent.app as string) || 'Splunk_Ninja'

          // Capture file_path for fallback in complete handler (BLD-08)
          if (buildEvent.file_path) {
            lastBuildOutputPathRef.current = buildEvent.file_path as string
          }

          if (xmlContent && viewNameFromEvent) {
            const time = new Date().toLocaleTimeString('en-US', { hour12: false })
            appendLogLine(`[${time}] [Deploy] Deploying ${viewNameFromEvent} to Splunk...`)

            deployDashboardXML(viewNameFromEvent, xmlContent, appFromEvent)
              .then((success) => {
                const t = new Date().toLocaleTimeString('en-US', { hour12: false })
                if (success) {
                  appendLogLine(`[${t}] [Deploy] Dashboard deployed: ${viewNameFromEvent}`)
                  // Bump build list so BuildsSection refetches
                  bumpBuildListVersion()
                } else {
                  appendLogLine(`[${t}] [Deploy] FAILED to deploy: ${viewNameFromEvent}`)
                }
              })
              .catch(() => {
                const t = new Date().toLocaleTimeString('en-US', { hour12: false })
                appendLogLine(`[${t}] [Deploy] Deploy error for ${viewNameFromEvent}`)
              })
          }
          break
        }

        case 'complete': {
          // Terminal cleanup: mark any still-running steps as complete (COM-02)
          // Required because SubagentStop may not fire on abnormal exit
          steps.forEach((s) => {
            if (s.status === 'running') {
              updateStep(s.name, 'complete')
            }
          })

          const usage = (event as unknown as Record<string, unknown>).usage as UsageStats | undefined
          const outputFiles = event.output_files ?? []
          // BLD-08: Fall back to deriving .json from .xml, or from build_output event
          const jsonFile = outputFiles.find((f) => f.endsWith('.json'))
            ?? outputFiles.find((f) => f.endsWith('.xml'))?.replace(/\.xml$/, '.json')
            ?? lastBuildOutputPathRef.current?.replace(/\.xml$/, '.json')
            ?? null

          const deployUrl = jsonFile
            ? `/en-US/app/Splunk_Ninja/${parseDashboardPath(jsonFile).viewName}`
            : null
          if (event.step) updateStep(event.step, 'complete')
          saveRunHistory({
            session_id: storeSessionId ?? '',
            command: selectedCommand?.name ?? '',
            arguments: argumentInput,
            status: 'complete',
            started_at: new Date().toISOString(),
            duration_ms: sessionStartedAt ? Date.now() - sessionStartedAt : null,
            output_files: outputFiles,
          }).catch(() => {})
          // BLD-06: Save build record to KV Store BEFORE completing the session.
          // completeSession sets phase='complete' which triggers the grid transition
          // and BuildsSection fetch — the record must exist in KV Store by then.
          {
            const afterSave = () => {
              completeSession(outputFiles, usage ?? null, argumentInput, deployUrl)
              bumpBuildListVersion()
              // Trigger the "Dashboard Complete" selfie modal. We always use
              // Splunk_Ninja for ninja-built dashboards; deployUrl is the most
              // accurate viewer URL when we have one, otherwise fall back to
              // the conventional /en-US/app/Splunk_Ninja/<viewName>.
              if (jsonFile) {
                const parsed = parseDashboardPath(jsonFile)
                const identityHash = parsed.hash || parsed.viewName.slice(0, 8)
                const keyVersionPart = parsed.buildSeq != null ? `b${parsed.buildSeq}` : `v${parsed.version}`
                const splunkUrl = deployUrl || `/en-US/app/Splunk_Ninja/${parsed.viewName}`
                setCompletionScreenshot({
                  hashId: `${identityHash}-${keyVersionPart}`,
                  splunkUrl,
                  dashboardName: parsed.dashboardName,
                })
              }
            }
            if (jsonFile) {
              const parsed = parseDashboardPath(jsonFile)
              const nowIso = new Date().toISOString()
              // Lineage v2 metadata. Prefer the `--b<seq>` parsed from the
              // filename (the agent's source of truth); fall back to the
              // `--build-seq` arg the popup sent. Same for parent_seq and
              // display_label (passed as --parent-seq / --target-label).
              const argMatch = (re: RegExp): string | null => {
                const m = (argumentInput || '').match(re)
                return m?.[1] ?? null
              }
              const buildSeq = parsed.buildSeq
                ?? (argMatch(/--build-seq\s+(\d+)/) ? parseInt(argMatch(/--build-seq\s+(\d+)/)!, 10) : null)
              const parentSeqRaw = argMatch(/--parent-seq\s+(\d+)/)
              const parentSeq = parentSeqRaw == null ? null : parseInt(parentSeqRaw, 10)
              const displayLabel =
                argMatch(/--target-label\s+(\S+)/) ||
                (buildSeq != null ? `v${buildSeq}` : `v${parsed.version}`)
              const identityHash = parsed.hash || parsed.viewName.slice(0, 8)
              // Per-version KV row: `_key = <hash>-b<seq>` when seq known,
              // else legacy `<hash>-v<version>` for back-compat.
              const keyVersionPart = buildSeq != null ? `b${buildSeq}` : `v${parsed.version}`
              saveBuildRecordWithGuard({
                hash_id: `${identityHash}-${keyVersionPart}`,
                dashboard_name: parsed.dashboardName,
                version: parsed.version,
                build_seq: buildSeq ?? undefined,
                parent_seq: parentSeq,
                identity_hash: identityHash,
                display_label: displayLabel,
                theme: parsed.theme,
                timestamp: nowIso,
                created_at: nowIso,
                updated_at: nowIso,
                project: parsed.project,
                prompt_summary: argumentInput.slice(0, 200),
                final_prompt: argumentInput,
                file_path: jsonFile,
                splunk_app_target: parsed.project || 'Splunk_Ninja',
                view_name: parsed.viewName,
                input_tokens: (usage?.input_tokens as number) ?? undefined,
                output_tokens: (usage?.output_tokens as number) ?? undefined,
                cost_usd: (usage?.cost_usd as number) ?? undefined,
                duration_ms: (usage?.duration_ms as number) ?? undefined,
                model: (usage?.model as string) ?? undefined,
              })
                .catch((err) => {
                  if (err instanceof Error && err.message.includes('collision')) {
                    console.error('Build record save: hash collision detected', err.message)
                  }
                })
                .finally(afterSave)
            } else {
              afterSave()
            }
          }
          break
        }

        case 'error': {
          // Terminal cleanup: mark any still-running steps as error (COM-02)
          steps.forEach((s) => {
            if (s.status === 'running') {
              updateStep(s.name, 'error')
            }
          })

          // SYNC-02 Pitfall 7: partial XML was produced and deployed — refresh the
          // builds list even though the overall session errored.
          const errorOutputs = (event as unknown as Record<string, unknown>).output_files as string[] | undefined
          if (errorOutputs && errorOutputs.length > 0) {
            bumpBuildListVersion()
          }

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
      bumpBuildListVersion,
      storeSessionId,
      selectedCommand,
      argumentInput,
      sessionStartedAt,
      gatewayUrl,
      authToken,
    ],
  )

  useSSEStream(gatewayUrl, sessionId, authToken, handleSSEEvent)
}

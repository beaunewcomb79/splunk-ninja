import { useEffect, useRef } from 'react'

export interface SSEEvent {
  id: number
  type: 'progress' | 'question' | 'tool_use' | 'heartbeat' | 'complete' | 'error'
      | 'agent_start' | 'agent_complete' | 'tool_start' | 'tool_end'
      | 'subagent_progress' | 'deploy_complete' | 'build_output'
  session_id: string
  ts: number
  // Type-specific fields
  step?: string
  message?: string
  tool?: string
  input?: string
  tool_use_id?: string
  questions?: Array<{
    question: string
    header: string
    multiSelect: boolean
    options: Array<{ label: string; description?: string }>
  }>
  output_files?: string[]
  // New fields for structured lifecycle events
  agent?: string          // Agent display name (agent_start, agent_complete)
  duration_ms?: number    // Tool execution time in ms (tool_end)
  is_error?: boolean      // Error flag (agent_complete, tool_end)
  level?: 'action' | 'detail'  // Tool importance: action = bubble-worthy, detail = nested only
  // Sub-agent progress fields (subagent_progress events)
  last_tool_name?: string   // Sub-agent's current tool
  description?: string      // Sub-agent task description
  task_id?: string          // Sub-agent task ID
}

const SSE_EVENT_TYPES = [
  'progress', 'question', 'tool_use', 'heartbeat', 'complete', 'error',
  'agent_start', 'agent_complete', 'tool_start', 'tool_end',
  'subagent_progress', 'deploy_complete', 'build_output',
] as const

export function useSSEStream(
  gatewayUrl: string,
  sessionId: string | null,
  authToken: string,
  onEvent: (event: SSEEvent) => void,
) {
  const lastEventIdRef = useRef<string | null>(null)
  const onEventRef = useRef(onEvent)
  onEventRef.current = onEvent

  useEffect(() => {
    if (!sessionId || !gatewayUrl) return

    // Native EventSource does not support Authorization header (Pitfall 2)
    // Pass token as query parameter instead
    const url = `${gatewayUrl}/ui/stream/${sessionId}?token=${encodeURIComponent(authToken)}`
    const es = new EventSource(url)

    const handleEvent = (e: MessageEvent) => {
      lastEventIdRef.current = e.lastEventId
      try {
        const data = JSON.parse(e.data) as SSEEvent
        onEventRef.current(data)
      } catch {
        // Malformed JSON — skip
      }
    }

    SSE_EVENT_TYPES.forEach((type) => {
      es.addEventListener(type, handleEvent as EventListener)
    })

    es.onerror = () => {
      // EventSource auto-reconnects; browser handles retry
      // Last-Event-ID is automatically sent by the browser on reconnect
    }

    return () => {
      es.close()
    }
  }, [sessionId, gatewayUrl, authToken])
}

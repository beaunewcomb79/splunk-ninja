import { useEffect, useRef } from 'react'

export interface SSEEvent {
  id: number
  type: 'progress' | 'question' | 'tool_use' | 'heartbeat' | 'complete' | 'error'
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
}

const SSE_EVENT_TYPES = ['progress', 'question', 'tool_use', 'heartbeat', 'complete', 'error'] as const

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

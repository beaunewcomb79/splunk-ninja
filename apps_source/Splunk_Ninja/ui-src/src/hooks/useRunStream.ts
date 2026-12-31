import { useEffect } from 'react'
import { getRun, GatewayError, streamUrl } from '@/lib/gateway'
import { RUN_EVENT_TYPES, type RunEvent } from '@/lib/runEvents'
import { useGatewayStore } from '@/stores/gatewayStore'
import { useRunStore } from '@/stores/runStore'

// Events are applied in small batches so replaying a long log draws once, not
// once per event.
const BATCH_MS = 50
const SHOW_DOWN_AFTER_MS = 4_000
const RECONNECT_MS = 3_000
// The gateway sends a heartbeat every 15 s, so this much silence means a dead line.
const SILENCE_MS = 45_000
// History comes in one go right after connecting. What arrives later was just sent.
const HISTORY_MS = 1_000
const CLOCK_TOLERANCE_MS = 500

/**
 * Feed a followed run's event stream into the run store.
 *
 * The browser reconnects a dropped EventSource by itself and re-sends
 * Last-Event-ID. It gives up when the gateway answers with an error or when the
 * line dies without closing, so those two cases are handled here. Overlaps are
 * harmless: the reducer skips events it has already applied. A refused token would
 * be refused again every time, so the stream waits until the token is accepted.
 */
export function useRunStream(runId: string): void {
  const gatewayUrl = useGatewayStore((s) => s.gatewayUrl)
  const authToken = useGatewayStore((s) => s.authToken)
  const tokenRefused = useGatewayStore((s) => s.tokenRefused)
  const streaming = useRunStore((s) => s.runs[runId]?.streaming ?? false)

  useEffect(() => {
    if (!gatewayUrl || tokenRefused || !streaming) return

    const { applyEvents, patch, patchRun } = useRunStore.getState()
    const followed = () => useRunStore.getState().runs[runId]
    let source: EventSource
    let pending: RunEvent[] = []
    let lastFrameAt = Date.now()
    let openedAt = Infinity
    let flushTimer: ReturnType<typeof setTimeout> | undefined
    let downTimer: ReturnType<typeof setTimeout> | undefined
    let reconnectTimer: ReturnType<typeof setTimeout> | undefined

    const flush = () => {
      flushTimer = undefined
      const batch = pending
      pending = []
      applyEvents(runId, batch)
    }

    const markUp = () => {
      lastFrameAt = Date.now()
      clearTimeout(downTimer)
      downTimer = undefined
      openedAt = lastFrameAt
      patchRun(runId, { stream: 'open' })
    }

    const markDown = () => {
      downTimer ??= setTimeout(() => patchRun(runId, { stream: 'down' }), SHOW_DOWN_AFTER_MS)
    }

    /** Compare clocks, so elapsed times are right when the gateway runs on another machine. */
    const readClock = (sentAt: number) => {
      const now = Date.now()
      if (now - openedAt < HISTORY_MS) return
      const offset = now - sentAt * 1000
      const known = useRunStore.getState().clockOffsetMs
      if (Math.abs(offset - known) > CLOCK_TOLERANCE_MS) patch({ clockOffsetMs: offset })
    }

    const connect = () => {
      reconnectTimer = undefined
      lastFrameAt = Date.now()
      openedAt = Infinity
      source = new EventSource(streamUrl(runId, followed()?.run.lastSeq ?? 0))
      source.onopen = markUp
      source.addEventListener('heartbeat', (e: MessageEvent<string>) => {
        lastFrameAt = Date.now()
        readClock((JSON.parse(e.data) as { ts: number }).ts)
      })
      for (const type of RUN_EVENT_TYPES) {
        source.addEventListener(type, (e: MessageEvent<string>) => {
          lastFrameAt = Date.now()
          const event = JSON.parse(e.data) as RunEvent
          readClock(event.ts)
          pending.push(event)
          flushTimer ??= setTimeout(flush, BATCH_MS)
        })
      }
      source.onerror = () => {
        markDown()
        if (source.readyState === EventSource.CLOSED) void reconnectUnlessLost()
      }
    }

    const reconnectUnlessLost = async () => {
      try {
        await getRun(runId)
      } catch (err) {
        if (err instanceof GatewayError && err.status === 404) {
          patchRun(runId, { stream: 'lost', streaming: false })
          return
        }
      }
      if (!stopped) reconnectTimer ??= setTimeout(connect, RECONNECT_MS)
    }

    let stopped = false
    connect()
    const watchdog = setInterval(() => {
      if (source.readyState !== EventSource.OPEN || Date.now() - lastFrameAt < SILENCE_MS) return
      source.close()
      markDown()
      connect()
    }, 5_000)

    return () => {
      stopped = true
      source.close()
      clearInterval(watchdog)
      clearTimeout(flushTimer)
      clearTimeout(downTimer)
      clearTimeout(reconnectTimer)
    }
  }, [gatewayUrl, authToken, tokenRefused, runId, streaming])
}

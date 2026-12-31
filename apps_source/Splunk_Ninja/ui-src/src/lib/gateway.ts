// Calls to the gateway's run endpoints (agent-gateway/EVENTS.md).

import { useGatewayStore } from '@/stores/gatewayStore'
import type {
  ArtifactResponse,
  Ready,
  ReadyCheck,
  RunStartResponse,
  RunSummary,
  SaveReport,
} from '@/lib/runEvents'

export class GatewayError extends Error {
  readonly status: number
  readonly detail: unknown

  constructor(status: number, detail: unknown) {
    super(typeof detail === 'string' && detail ? detail : `The gateway answered with an error (HTTP ${status}).`)
    this.status = status
    this.detail = detail
  }

  get tokenRefused(): boolean {
    return this.status === 401 || this.status === 403
  }

  /** The checks sent with a 503 when the gateway is not ready to build. */
  get readyChecks(): Record<string, ReadyCheck> | null {
    const detail = this.detail as { error?: string; checks?: Record<string, ReadyCheck> } | null
    return detail?.error === 'not_ready' ? (detail.checks ?? {}) : null
  }
}

/** A plain sentence for the user. */
export function describeError(err: unknown): string {
  if (err instanceof GatewayError) {
    return err.tokenRefused ? 'The gateway refused the auth token. Update it in Settings.' : err.message
  }
  if (err instanceof DOMException && err.name === 'TimeoutError') return 'The gateway took too long to answer.'
  if (err instanceof TypeError) return 'The gateway did not answer.'
  return err instanceof Error ? err.message : String(err)
}

async function request<T>(path: string, options: { body?: unknown; method?: 'GET' | 'POST'; timeoutMs?: number } = {}): Promise<T> {
  const { gatewayUrl, authToken, noteToken } = useGatewayStore.getState()
  const res = await fetch(`${gatewayUrl}${path}`, {
    method: options.method ?? 'GET',
    headers: {
      Authorization: `Bearer ${authToken}`,
      ...(options.body === undefined ? {} : { 'Content-Type': 'application/json' }),
    },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
    signal: AbortSignal.timeout(options.timeoutMs ?? 15_000),
  })
  if (!res.ok) {
    const payload = (await res.json().catch(() => null)) as { detail?: unknown } | null
    const error = new GatewayError(res.status, payload?.detail)
    noteToken(authToken, error.tokenRefused)
    throw error
  }
  noteToken(authToken, false)
  return (await res.json()) as T
}

const post = <T>(path: string, body?: unknown, timeoutMs?: number) => request<T>(path, { method: 'POST', body, timeoutMs })

/** EventSource cannot send headers, so the token goes in the query string. */
export function streamUrl(runId: string, after: number): string {
  const { gatewayUrl, authToken } = useGatewayStore.getState()
  return `${gatewayUrl}/ui/stream/${runId}?after=${after}&token=${encodeURIComponent(authToken)}`
}

// Checking Splunk and the Claude sign-in can take the gateway several seconds.
export const getReady = () => request<Ready>('/ui/ready', { timeoutMs: 25_000 })

export const startRun = (command: string, args: string, splunkUser: string) =>
  post<RunStartResponse>('/ui/run', { command, arguments: args, splunk_user: splunkUser }, 30_000)

export const resumeRun = (runId: string) => post<RunStartResponse>(`/ui/runs/${runId}/resume`, undefined, 30_000)

/** Returns once Claude has stopped, which can take a while. */
export const cancelRun = (runId: string) => post<{ status: string }>(`/ui/cancel/${runId}`, undefined, 60_000)

export const answerQuestion = (runId: string, questionId: string, answers: Record<string, string>) =>
  post<{ status: string }>(`/ui/answer/${runId}`, { question_id: questionId, answers })

export const getActiveRun = () => request<{ run: RunSummary | null }>('/ui/runs/active').then((r) => r.run)

export const listRuns = (limit = 20) => request<{ runs: RunSummary[] }>(`/ui/runs?limit=${limit}`).then((r) => r.runs)

export const getRun = (runId: string) => request<RunSummary>(`/ui/runs/${runId}`)

export const getArtifact = (runId: string) => request<ArtifactResponse>(`/ui/runs/${runId}/artifact`, { timeoutMs: 30_000 })

export const claimSave = (runId: string, clientId: string) =>
  post<{ granted: boolean }>(`/ui/runs/${runId}/save-claim`, { client_id: clientId }).then((r) => r.granted)

export const reportSave = (runId: string, clientId: string, report: SaveReport) =>
  post<{ status: string }>(`/ui/runs/${runId}/save-result`, { client_id: clientId, ...report })

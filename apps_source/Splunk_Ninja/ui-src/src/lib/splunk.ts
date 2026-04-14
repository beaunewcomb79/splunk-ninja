export interface GatewayConfig {
  _key?: string
  name?: string
  gateway_url: string
  auth_token: string
  is_default?: boolean
  splunk_user?: string
}

const KV_BASE = '/en-US/splunkd/__raw/servicesNS/nobody/Splunk_Ninja/storage/collections/data'

export async function getGatewayConfig(): Promise<GatewayConfig | null> {
  try {
    // Try per-user query first
    const user = await getSplunkUser()
    const query = encodeURIComponent(JSON.stringify({ splunk_user: user }))
    const res = await fetch(
      `${KV_BASE}/ninja_gateway_connections?output_mode=json&query=${query}`,
      { credentials: 'include' }
    )
    if (res.ok) {
      const text = await res.text()
      if (text && text[0] === '[') {
        const records: GatewayConfig[] = JSON.parse(text)
        if (records.length > 0) return records[0]
      }
    }
    // Fallback: load any saved config (handles user mismatch or missing splunk_user field)
    const fallbackRes = await fetch(
      `${KV_BASE}/ninja_gateway_connections?output_mode=json&count=1`,
      { credentials: 'include' }
    )
    if (!fallbackRes.ok) return null
    const fallbackText = await fallbackRes.text()
    if (!fallbackText || fallbackText[0] !== '[') return null
    const fallbackRecords: GatewayConfig[] = JSON.parse(fallbackText)
    return fallbackRecords[0] ?? null
  } catch {
    return null
  }
}

export async function saveGatewayConfig(config: GatewayConfig): Promise<void> {
  const user = await getSplunkUser()
  const existing = await getGatewayConfig()
  const url = existing?._key
    ? `${KV_BASE}/ninja_gateway_connections/${existing._key}`
    : `${KV_BASE}/ninja_gateway_connections`
  await fetch(url, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      ...config,
      name: config.name || 'default',
      is_default: true,
      splunk_user: user,
    }),
  })
}

// ── Run History (KV Store: ninja_workflow_runs) ──

export interface RunHistoryRecord {
  _key?: string
  session_id: string
  command: string
  arguments?: string
  status: string
  started_at: string
  finished_at?: string
  duration_ms: number | null
  output_files: string[]
  error_message?: string
}

export async function getRunHistory(): Promise<RunHistoryRecord[]> {
  try {
    const res = await fetch(
      `${KV_BASE}/ninja_workflow_runs?output_mode=json&sort=started_at&sort_dir=desc&count=50`,
      { credentials: 'include' }
    )
    if (!res.ok) return []
    const text = await res.text()
    if (!text || text[0] !== '[') return []
    return JSON.parse(text) as RunHistoryRecord[]
  } catch {
    return []
  }
}

export async function saveRunHistory(record: RunHistoryRecord): Promise<void> {
  await fetch(`${KV_BASE}/ninja_workflow_runs`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(record),
  })
}

// ── Splunk User Identity (D-36) ──

/**
 * Derive a sensible default gateway URL from the browser's current hostname.
 * The gateway typically runs on the same server as Splunk Web, on port 8443.
 */
export function getDefaultGatewayUrl(): string {
  const hostname = window.location.hostname || 'localhost'
  return `http://${hostname}:8443`
}

/**
 * Extract the current Splunk username from the browser session.
 * Uses the Splunk REST API authentication/current-context endpoint.
 * Returns "unknown" if extraction fails (e.g., not running inside Splunk Web).
 */
export async function getSplunkUser(): Promise<string> {
  try {
    const res = await fetch(
      '/en-US/splunkd/__raw/services/authentication/current-context?output_mode=json',
      { credentials: 'include' }
    )
    if (!res.ok) return 'unknown'
    const data = await res.json()
    // Splunk REST response format: { entry: [{ content: { username: "admin" } }] }
    const username = data?.entry?.[0]?.content?.username
    return username || 'unknown'
  } catch {
    return 'unknown'
  }
}

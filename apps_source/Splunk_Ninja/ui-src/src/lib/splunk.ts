export interface GatewayConfig {
  _key?: string
  name?: string
  gateway_url: string
  auth_token: string
  is_default?: boolean
}

const KV_BASE = '/en-US/splunkd/__raw/servicesNS/nobody/Splunk_Ninja/storage/collections/data'

export async function getGatewayConfig(): Promise<GatewayConfig | null> {
  try {
    const res = await fetch(
      `${KV_BASE}/ninja_gateway_connections?output_mode=json`,
      { credentials: 'include' }
    )
    if (!res.ok) return null
    const text = await res.text()
    if (!text || text[0] !== '[') return null
    const records: GatewayConfig[] = JSON.parse(text)
    return records.find((r) => r.is_default) ?? records[0] ?? null
  } catch {
    return null
  }
}

export async function saveGatewayConfig(config: GatewayConfig): Promise<void> {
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

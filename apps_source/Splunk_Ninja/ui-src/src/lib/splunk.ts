export interface GatewayConfig {
  _key?: string
  name?: string
  gateway_url: string
  auth_token: string
  is_default?: boolean
  splunk_user?: string
}

const KV_BASE = '/en-US/splunkd/__raw/servicesNS/nobody/Splunk_Ninja/storage/collections/data'
const LS_KEY = 'splunk_ninja_gateway'

// ── localStorage (primary — instant, synchronous, always works) ──

function getLocalConfig(): GatewayConfig | null {
  try {
    const raw = localStorage.getItem(LS_KEY)
    if (!raw) return null
    return JSON.parse(raw) as GatewayConfig
  } catch {
    return null
  }
}

function saveLocalConfig(config: GatewayConfig): void {
  try {
    localStorage.setItem(LS_KEY, JSON.stringify(config))
  } catch { /* quota exceeded or private browsing — non-fatal */ }
}

// ── Public API ──

export async function getGatewayConfig(): Promise<GatewayConfig | null> {
  // 1. localStorage first — instant, no async, no Splunk dependency
  const local = getLocalConfig()
  if (local?.gateway_url) return local

  // 2. KV Store fallback — handles first load on a new browser
  try {
    const res = await fetch(
      `${KV_BASE}/ninja_gateway_connections?output_mode=json&count=1`,
      { credentials: 'include' }
    )
    if (!res.ok) return null
    const text = await res.text()
    if (!text || text[0] !== '[') return null
    const records: GatewayConfig[] = JSON.parse(text)
    const record = records[0] ?? null
    // Cache to localStorage for next load
    if (record?.gateway_url) saveLocalConfig(record)
    return record
  } catch {
    return null
  }
}

export async function saveGatewayConfig(config: GatewayConfig): Promise<void> {
  // Always write to localStorage (instant)
  saveLocalConfig(config)

  // Also write to KV Store (async, best-effort)
  try {
    const user = await getSplunkUser()
    const existing = getLocalConfig()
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
  } catch { /* KV Store write failed — localStorage already has it */ }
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

// ── Dashboard Build Records (BLD-05, BLD-06) ──

export interface BuildRecord {
  hash_id: string
  dashboard_name: string
  view_name?: string        // Splunk view name (may differ from dashboard_name)
  version: string
  theme: string
  timestamp: string
  created_at?: string       // ISO-8601 — first-seen; preserved across rebuild upserts by gateway (LIFE-01)
  updated_at?: string       // ISO-8601 — last modified; bumped on every upsert (LIFE-02)
  source?: 'kv' | 'filesystem' | 'registry'   // LIFE-03 — populated by gateway get_builds (Plan 49-01)
  project: string
  prompt_summary: string
  final_prompt?: string    // full user prompt text (not truncated)
  file_path: string
  splunk_app_target: string
  splunk_url?: string      // direct link: /en-US/app/Splunk_Ninja/<view_name>
  needs_deploy?: boolean   // true if on filesystem but not yet deployed to Splunk
  input_tokens?: number
  output_tokens?: number
  cost_usd?: number
  duration_ms?: number
  model?: string
}

/**
 * Parse a dashboard file path into structured metadata.
 * Handles format: projects/{project}/dashboards/{name}--{theme}--v{N}[--{hash}].json
 * Also supports legacy format: apps/{app}/dashboards/... for existing KV Store records.
 *
 * Returns:
 *   project       — segment after "projects/" or "apps/" (e.g., "Ninja_Lab"); the Ninja
 *                   project context, NOT the Splunk deployment app
 *   dashboardName — base name portion (e.g., "splunk-usage-stats")
 *   theme         — theme part (e.g., "ocean-glass") or "" if missing
 *   version       — version number without "v" prefix (e.g., "1") or "1" if missing
 *   hash          — 8-char hash suffix if present (e.g., "a3f8b2c1") or ""
 *   viewName      — full filename stem used as Splunk view name
 */
export function parseDashboardPath(filePath: string): {
  project: string
  dashboardName: string
  theme: string
  version: string
  hash: string
  viewName: string
} {
  const normalized = filePath.replace(/\\/g, '/')
  const parts = normalized.split('/')

  // Extract project: segment after "projects/" (current) or "apps/" (legacy KV Store records)
  let prefixIdx = parts.indexOf('projects')
  if (prefixIdx === -1) prefixIdx = parts.indexOf('apps')
  const project = prefixIdx !== -1 && parts[prefixIdx + 1] ? (parts[prefixIdx + 1] ?? '') : ''

  // Extract filename stem (strip directory and extension)
  const filename = parts[parts.length - 1] ?? ''
  const viewName = filename.replace(/\.(json|xml)$/, '')

  // Split stem on "--" to extract name, theme, version, hash
  const segments = viewName.split('--')
  const dashboardName = segments[0] ?? viewName
  const theme = segments[1] ?? ''
  const rawVersion = segments[2] ?? ''
  const version = rawVersion ? rawVersion.replace(/^v/i, '') : '1'
  const hash = segments[3] ?? ''

  return { project, dashboardName, theme, version, hash, viewName }
}

/**
 * POST a BuildRecord to the gateway /ui/builds endpoint.
 * Fire-and-forget — errors are swallowed so callers don't need to handle failures.
 *
 * @param record     - The build metadata to persist
 * @param gatewayUrl - Base URL of the gateway API (e.g., "http://hostname:8443")
 * @param authToken  - Bearer token for gateway authentication
 */
export async function saveBuildRecord(
  record: BuildRecord,
  gatewayUrl: string,
  authToken: string,
): Promise<void> {
  try {
    await fetch(`${gatewayUrl}/ui/builds`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
      },
      body: JSON.stringify(record),
    })
  } catch { /* fire-and-forget — save failure is non-fatal */ }
}

/**
 * DELETE a build (soft-delete) via the gateway.
 *
 * Removes the Splunk view + project JSON/XML sources. KV Store record is
 * preserved with `deleted_at` set so historical cost/usage data survives
 * for stats aggregations. Rebuilding the same identity triple automatically
 * undeletes (save_build POSTs a record without `deleted_at`).
 *
 * @returns true if the gateway returned 200 (deleted or already_deleted);
 *          false on any failure.
 */
export async function deleteBuildRecord(
  hashId: string,
  gatewayUrl: string,
  authToken: string,
): Promise<boolean> {
  try {
    const resp = await fetch(`${gatewayUrl}/ui/builds/${encodeURIComponent(hashId)}`, {
      method: 'DELETE',
      headers: {
        ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
      },
    })
    return resp.ok
  } catch {
    return false
  }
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

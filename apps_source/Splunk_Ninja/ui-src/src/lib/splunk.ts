import { sha256 } from 'js-sha256'
import { useGatewayStore } from '@/stores/gatewayStore'

export interface GatewayConfig {
  _key?: string
  name?: string
  gateway_url: string
  auth_token: string
  is_default?: boolean
  splunk_user?: string
}

const KV_BASE = '/en-US/splunkd/__raw/servicesNS/nobody/Splunk_Ninja/storage/collections/data'
const VIEWS_BASE = '/en-US/splunkd/__raw/servicesNS/nobody'
const LS_KEY = 'splunk_ninja_gateway'

/** Headers required for all mutating requests through Splunk Web's __raw proxy. */
function splunkMutateHeaders(): Record<string, string> {
  const match = document.cookie.match(/splunkweb_csrf_token_\d+=([^;]+)/)
  return {
    'X-Splunk-Form-Key': match?.[1] ?? '',
    'X-Requested-With': 'XMLHttpRequest',
  }
}

/**
 * Send a write (POST/DELETE) to Splunk Web's __raw proxy.
 *
 * Uses XMLHttpRequest on purpose. Since Splunk 10.6 the Splunk nav bar replaces
 * window.fetch and overwrites X-Splunk-Form-Key on every same-origin write. On this
 * page its value is null, so Splunk answers 401 "CSRF validation failed" and nothing
 * is saved. XMLHttpRequest is left alone, so our own key gets through.
 */
function splunkWrite(
  url: string,
  init: { method: 'POST' | 'DELETE'; headers: Record<string, string>; body?: string | URLSearchParams },
): Promise<Response> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open(init.method, url)
    xhr.withCredentials = true
    for (const [name, value] of Object.entries(init.headers)) xhr.setRequestHeader(name, value)
    xhr.onload = () => {
      const bodyless = xhr.status === 204 || xhr.status === 205 || xhr.status === 304
      resolve(new Response(bodyless ? null : xhr.responseText, { status: xhr.status, statusText: xhr.statusText }))
    }
    xhr.onerror = () => reject(new TypeError('Splunk request failed'))
    xhr.send(init.body)
  })
}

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
    await splunkWrite(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...splunkMutateHeaders() },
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
  await splunkWrite(`${KV_BASE}/ninja_workflow_runs`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...splunkMutateHeaders() },
    body: JSON.stringify(record),
  })
}

// ── Dashboard Build Records (BLD-05, BLD-06) ──

export interface BuildRecord {
  hash_id: string
  dashboard_name: string
  view_name?: string        // Splunk view name (may differ from dashboard_name)
  // Lineage v2 (build-seq model). All three are optional for backward
  // compatibility with legacy rows that predate the lineage refactor; the
  // backfill script populates them. New writes always set them.
  build_seq?: number        // monotonic per identity_hash; never reused
  parent_seq?: number | null // build_seq of the build this was forked from; null on root
  identity_hash?: string    // 8-char dashboard-identity hash (groups all versions of one dashboard)
  display_label?: string    // human-friendly label derived from lineage tree (e.g., "v3", "v1.1")
  version: string           // legacy display string; mirrors display_label going forward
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
  buildSeq: number | null   // present when filename uses lineage-v2 `--b<seq>--`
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

  // Split stem on "--" to extract name, theme, version|seq, hash
  // Two formats are supported:
  //   legacy:  <name>--<theme>--v<N>[--<hash>]    (N is a dot-separated label, e.g. "1", "1.1", "2")
  //   v2:      <name>--<theme>--b<seq>[--<hash>]  (seq is a monotonic integer)
  const segments = viewName.split('--')
  const dashboardName = segments[0] ?? viewName
  const theme = segments[1] ?? ''
  const versionToken = segments[2] ?? ''
  let version = '1'
  let buildSeq: number | null = null
  if (versionToken) {
    if (/^b\d+$/i.test(versionToken)) {
      buildSeq = parseInt(versionToken.slice(1), 10)
      version = String(buildSeq) // synthetic; UI should prefer display_label from KV
    } else {
      version = versionToken.replace(/^v/i, '')
    }
  }
  const hash = segments[3] ?? ''

  return { project, dashboardName, theme, version, buildSeq, hash, viewName }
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

// ── Direct Splunk REST Operations (Phase 53) ──

/**
 * Deploy a Dashboard Studio XML to Splunk via direct REST API upsert (D-04, D-08).
 * Uses session auth (credentials: 'include') — no gateway proxy needed.
 * Upsert pattern: update-first, create-on-404 (matches former _auto_deploy_to_splunk).
 *
 * @param viewName   - Splunk view name (e.g., "my-dash--theme--v1--abc12345")
 * @param xmlContent - Full XML string to deploy
 * @param app        - Splunk app name (default: "Splunk_Ninja")
 * @returns true on successful deploy, false on failure
 */
export async function deployDashboardXML(
  viewName: string,
  xmlContent: string,
  app: string = 'Splunk_Ninja',
): Promise<boolean> {
  const base = `${VIEWS_BASE}/${app}/data/ui/views`

  try {
    // Upsert: try update first (POST to named resource)
    const updateUrl = `${base}/${encodeURIComponent(viewName)}`
    const csrfHeaders = { ...splunkMutateHeaders() }
    let resp = await splunkWrite(updateUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded', ...csrfHeaders },
      body: new URLSearchParams({ 'eai:data': xmlContent }),
    })

    if (resp.ok) {
      await splunkWrite(`${base}/_reload`, { method: 'POST', headers: csrfHeaders }).catch(() => {})
      return true
    }

    // Fallback: create on 404
    if (resp.status === 404) {
      resp = await splunkWrite(base, {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded', ...csrfHeaders },
        body: new URLSearchParams({
          name: viewName,
          'eai:data': xmlContent,
        }),
      })
      if (resp.ok) {
        await splunkWrite(`${base}/_reload`, { method: 'POST', headers: csrfHeaders }).catch(() => {})
        return true
      }
    }

    return false
  } catch {
    return false
  }
}

/**
 * Fetch ninja-owned build records from KV Store directly (D-08).
 * Replaces gateway GET /ui/builds. Returns only non-deleted records
 * sorted by created_at descending. Backfills created_at from timestamp
 * for legacy records (LIFE-01 in-memory backfill).
 */
export async function getBuildRecords(): Promise<BuildRecord[]> {
  const url = `${KV_BASE}/ninja_dashboard_builds?output_mode=json&count=500`
  try {
    const resp = await fetch(url, { credentials: 'include' })
    if (!resp.ok) return []
    const text = await resp.text()
    if (!text || text[0] !== '[') return []
    const records: BuildRecord[] = JSON.parse(text)

    // Filter out soft-deleted rows and backfill legacy created_at
    return records
      .filter((r) => !(r as unknown as Record<string, unknown>).deleted_at)
      .map((r) => ({
        ...r,
        created_at: r.created_at || r.timestamp || '',
        updated_at: r.updated_at || r.timestamp || '',
        source: 'kv' as const,
        splunk_url: r.view_name ? `/en-US/app/Splunk_Ninja/${r.view_name}` : r.splunk_url,
      }))
      .sort((a, b) => (b.created_at || b.timestamp || '').localeCompare(a.created_at || a.timestamp || ''))
  } catch {
    return []
  }
}

/**
 * Save a build record to KV Store with read-modify-write guard (D-10, D-11).
 * Preserves created_at from existing record on rebuild (Phase 47 LIFE-01 guard).
 * Rejects hash collisions where identity triple differs (Phase 48 LIFE-05 guard).
 *
 * @throws Error with "Hash collision" message on identity mismatch (D-11)
 */
export async function saveBuildRecordWithGuard(record: BuildRecord): Promise<void> {
  const base = `${KV_BASE}/ninja_dashboard_builds`
  const recordUrl = `${base}/${encodeURIComponent(record.hash_id)}`

  // Step 1: Pre-write GET to discover existing record (D-10)
  let existing: Record<string, unknown> | null = null
  let pathHint: 'insert' | 'update' = 'insert'
  try {
    const getResp = await fetch(`${recordUrl}?output_mode=json`, { credentials: 'include' })
    if (getResp.ok) {
      const parsed = await getResp.json()
      existing = typeof parsed === 'object' && parsed && !Array.isArray(parsed) ? parsed : null
      if (existing) pathHint = 'update'
    }
  } catch { /* network error — proceed with fresh record */ }

  // Step 2: Identity collision check (D-11 / LIFE-05)
  if (existing && pathHint === 'update') {
    const existingTriple = [
      ((existing.dashboard_name as string) ?? '').trim(),
      ((existing.theme as string) ?? '').trim(),
      ((existing.project as string) || 'default').trim(),
    ]
    const incomingTriple = [
      record.dashboard_name.trim(),
      record.theme.trim(),
      (record.project || 'default').trim(),
    ]
    if (JSON.stringify(existingTriple) !== JSON.stringify(incomingTriple)) {
      throw new Error(
        `Hash ${record.hash_id} already exists with different identity ` +
        `(${existingTriple.join(', ')} vs ${incomingTriple.join(', ')}). ` +
        `This is an 8-char SHA256 collision -- rename the dashboard.`
      )
    }
  }

  // Step 3: created_at preservation (D-10 / LIFE-01)
  const now = new Date().toISOString()
  const existingCreated = (existing?.created_at as string) || (existing?.timestamp as string) || ''
  const createdAt = existingCreated || record.created_at || record.timestamp || now
  const updatedAt = record.updated_at || record.timestamp || now

  // Step 4: Upsert
  const merged = {
    _key: record.hash_id,
    ...record,
    created_at: createdAt,
    updated_at: updatedAt,
  }

  const writeUrl = pathHint === 'update' ? recordUrl : base
  const resp = await splunkWrite(writeUrl, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...splunkMutateHeaders() },
    body: JSON.stringify(merged),
  })
  if (!resp.ok) {
    console.error(`KV Store write failed (${resp.status}): ${writeUrl}`)
  }
}

/**
 * Soft-delete a build: mark KV record with deleted_at, remove Splunk view (D-08).
 * Replaces gateway DELETE /ui/builds/{hash_id}. Does NOT remove filesystem files
 * (gateway filesystem is not accessible from browser per D-01).
 *
 * @returns true if KV Store write succeeded, false on failure
 */
export async function deleteBuildDirect(hashId: string): Promise<boolean> {
  const base = `${KV_BASE}/ninja_dashboard_builds`
  const recordUrl = `${base}/${encodeURIComponent(hashId)}`

  try {
    // Step 1: Load existing record
    const getResp = await fetch(`${recordUrl}?output_mode=json`, { credentials: 'include' })
    if (!getResp.ok) return false
    const existing = await getResp.json()
    if (!existing || typeof existing !== 'object') return false

    // Already deleted — idempotent
    if ((existing as Record<string, unknown>).deleted_at) return true

    // Step 2: Delete Splunk view (best-effort)
    const filePath = (existing as Record<string, unknown>).file_path as string || ''
    const viewName = filePath ? filePath.split('/').pop()?.replace(/\.(json|xml)$/, '') ?? '' : ''
    const splunkApp = (existing as Record<string, unknown>).splunk_app_target as string || 'Splunk_Ninja'
    if (viewName) {
      try {
        const csrfHeaders = { ...splunkMutateHeaders() }
        await splunkWrite(
          `${VIEWS_BASE}/${splunkApp}/data/ui/views/${encodeURIComponent(viewName)}`,
          { method: 'DELETE', headers: csrfHeaders },
        )
        await splunkWrite(
          `${VIEWS_BASE}/${splunkApp}/data/ui/views/_reload`,
          { method: 'POST', headers: csrfHeaders },
        ).catch(() => {})
      } catch { /* best-effort — view may already be gone */ }
    }

    // Step 3: Mark KV record as soft-deleted
    const merged = { ...existing, deleted_at: new Date().toISOString() }
    const writeResp = await splunkWrite(recordUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...splunkMutateHeaders() },
      body: JSON.stringify(merged),
    })
    return writeResp.ok
  } catch {
    return false
  }
}

/**
 * List visible Splunk apps with dashboard counts for the import modal (D-08).
 * Replaces gateway GET /ui/apps. Uses session auth.
 */
export async function listSplunkApps(): Promise<Array<{ name: string; label: string; dashboard_count: number }>> {
  const APPS_URL = '/en-US/splunkd/__raw/services/apps/local'
  try {
    const resp = await fetch(`${APPS_URL}?output_mode=json&count=200`, { credentials: 'include' })
    if (!resp.ok) return []
    const data = await resp.json()
    const entries = data?.entry ?? []

    const SKIP_APPS = new Set(['Splunk_Ninja'])
    const apps: Array<{ name: string; label: string; dashboard_count: number }> = []

    for (const entry of entries) {
      const name = entry?.name ?? ''
      const content = entry?.content ?? {}
      if (!name || SKIP_APPS.has(name)) continue
      if (content.disabled || !content.visible) continue
      apps.push({ name, label: content.label ?? name, dashboard_count: 0 })
    }

    // Count dashboards per app (sequential to avoid overwhelming Splunk)
    const BUILTIN_VIEWS = new Set([
      '_admin', 'alert', 'alerts', 'analysis_workspace', 'analytics_workspace',
      'charting', 'configuration', 'dashboard', 'dashboards',
      'data_model_editor', 'data_model_explorer', 'data_model_manager',
      'data_models', 'dataset', 'datasets', 'dm-home', 'field_extractor',
      'flashtimeline', 'inputs', 'job_management', 'job_manager', 'mod_setup',
      'pivot', 'report', 'reports', 'search', 'show_source', 'status',
      'triggered_alerts',
    ])

    for (const app of apps) {
      try {
        const vr = await fetch(
          `${VIEWS_BASE}/${app.name}/data/ui/views?output_mode=json&count=500&search=${encodeURIComponent('isDashboard=1 AND isVisible=1')}`,
          { credentials: 'include' },
        )
        if (vr.ok) {
          const vd = await vr.json()
          let count = 0
          for (const e of vd?.entry ?? []) {
            const vn = e?.name ?? ''
            const vc = e?.content ?? {}
            if (vc.rootNode === 'dashboard' && !BUILTIN_VIEWS.has(vn)) count++
          }
          app.dashboard_count = count
        }
      } catch { /* skip app on error */ }
    }

    return apps.filter((a) => a.dashboard_count > 0).sort((a, b) => a.label.toLowerCase().localeCompare(b.label.toLowerCase()))
  } catch {
    return []
  }
}

/**
 * List importable dashboards in a given Splunk app (D-08).
 * Replaces gateway GET /ui/apps/{app_name}/views. Uses session auth.
 */
export async function listSplunkAppViews(appName: string): Promise<Array<{ name: string; label: string }>> {
  const BUILTIN_VIEWS = new Set([
    '_admin', 'alert', 'alerts', 'analysis_workspace', 'analytics_workspace',
    'charting', 'configuration', 'dashboard', 'dashboards',
    'data_model_editor', 'data_model_explorer', 'data_model_manager',
    'data_models', 'dataset', 'datasets', 'dm-home', 'field_extractor',
    'flashtimeline', 'inputs', 'job_management', 'job_manager', 'mod_setup',
    'pivot', 'report', 'reports', 'search', 'show_source', 'status',
    'triggered_alerts',
  ])

  try {
    const resp = await fetch(
      `${VIEWS_BASE}/${encodeURIComponent(appName)}/data/ui/views?output_mode=json&count=500&search=${encodeURIComponent('isDashboard=1 AND isVisible=1')}`,
      { credentials: 'include' },
    )
    if (!resp.ok) return []
    const data = await resp.json()
    const views: Array<{ name: string; label: string }> = []
    for (const entry of data?.entry ?? []) {
      const name = entry?.name ?? ''
      const content = entry?.content ?? {}
      if (!name || BUILTIN_VIEWS.has(name)) continue
      if (content.rootNode !== 'dashboard') continue
      views.push({ name, label: content.label ?? name })
    }
    return views.sort((a, b) => a.label.toLowerCase().localeCompare(b.label.toLowerCase()))
  } catch {
    return []
  }
}

/**
 * Import a dashboard from another Splunk app into a ninja project (D-08).
 * Replaces gateway POST /ui/import-dashboard.
 *
 * Steps:
 * 1. Fetch source view XML from Splunk REST
 * 2. Deploy to Splunk_Ninja app under hashed view name
 * 3. Save KV Store record via saveBuildRecordWithGuard
 *
 * Note: Does NOT write to gateway filesystem (glob pattern: projects/STAR/dashboards/) because
 * the gateway may be on a different machine (D-01). The import exists only in
 * Splunk (deployed view + KV Store record).
 *
 * @returns Object with import result or throws on failure
 */
export async function importDashboardDirect(
  sourceApp: string,
  viewName: string,
  project: string,
): Promise<{ hash_id: string; view_stem: string; deploy_ok: boolean }> {
  // Step 1: Compute content-addressed hash (matches session._generate_build_hash shape)
  const hashInput = `${viewName}|${sourceApp}|${project}`
  const encoder = new TextEncoder()
  const hashBuffer = await crypto.subtle.digest('SHA-256', encoder.encode(hashInput))
  const hashArray = Array.from(new Uint8Array(hashBuffer))
  const hashHex = hashArray.map((b) => b.toString(16).padStart(2, '0')).join('')
  const hashId = hashHex.slice(0, 8)
  const viewStem = `${viewName}--imported--v1--${hashId}`

  // Step 2: Fetch source view XML
  const viewUrl = `${VIEWS_BASE}/${encodeURIComponent(sourceApp)}/data/ui/views/${encodeURIComponent(viewName)}?output_mode=json`
  const viewResp = await fetch(viewUrl, { credentials: 'include' })
  if (!viewResp.ok) {
    throw new Error(`Source view not found: ${sourceApp}/${viewName} (HTTP ${viewResp.status})`)
  }
  const viewData = await viewResp.json()
  const eaiData = viewData?.entry?.[0]?.content?.['eai:data'] ?? ''
  if (!eaiData) {
    throw new Error(`Empty XML for view ${sourceApp}/${viewName}`)
  }

  // Step 3: Deploy to Splunk_Ninja app
  const deployOk = await deployDashboardXML(viewStem, eaiData, 'Splunk_Ninja')

  // Step 4: Save KV Store record
  const now = new Date().toISOString()
  await saveBuildRecordWithGuard({
    hash_id: hashId,
    dashboard_name: viewName,
    version: '1',
    theme: 'imported',
    timestamp: now,
    created_at: now,
    updated_at: now,
    project,
    prompt_summary: `Imported from Splunk app: ${sourceApp}`,
    file_path: `projects/${project}/dashboards/${viewStem}.json`,
    splunk_app_target: 'Splunk_Ninja',
  })

  return { hash_id: hashId, view_stem: viewStem, deploy_ok: deployOk }
}

/**
 * Import a raw Dashboard Studio source (XML wrapper or bare JSON definition)
 * into a project. Generates a fresh identity, deploys to Splunk, and inserts
 * a new KV record. Mirrors the "fork" flow but the source comes from text
 * the user pasted/dropped, not from a deployed view.
 *
 * Accepts either:
 *   - Full XML envelope: <dashboard ...><label>...</label><definition><![CDATA[...]]></definition></dashboard>
 *   - Bare JSON definition: { "title": "...", "dataSources": ..., "visualizations": ... }
 *
 * If the XML has no <label>, or if a JSON title is missing, a default is
 * derived from the supplied dashboard name.
 */
export async function importDashboardSource(opts: {
  source: string
  name: string         // user-supplied slug or label; will be slugified
  project: string
  theme?: string
  splunkApp?: string
}): Promise<BuildRecord> {
  const cleanName = opts.name.trim().toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/-+/g, '-').replace(/^-|-$/g, '')
  if (!cleanName) throw new Error('Name must contain at least one alphanumeric character')
  const project = opts.project || 'default'
  const theme = (opts.theme || 'imported').trim() || 'imported'
  const splunkApp = opts.splunkApp || 'Splunk_Ninja'

  // Detect source format. Heuristic: leading whitespace then `{` ⇒ JSON,
  // leading `<` ⇒ XML. Anything else is rejected.
  const trimmed = opts.source.trim()
  if (!trimmed) throw new Error('Source is empty')

  let xml: string
  if (trimmed.startsWith('{')) {
    let parsed: Record<string, unknown>
    try { parsed = JSON.parse(trimmed) } catch (err) { throw new Error(`JSON parse failed: ${err instanceof Error ? err.message : String(err)}`) }
    const title = (parsed.title as string) || titleCase(cleanName)
    parsed.title = title
    xml = `<dashboard version="2" theme="dark"><label>${escapeXmlText(title)}</label><definition><![CDATA[${JSON.stringify(parsed)}]]></definition></dashboard>`
  } else if (trimmed.startsWith('<')) {
    // Re-title the XML so the imported dashboard has the user-supplied name
    xml = renameDashboardInXml(trimmed, titleCase(cleanName))
  } else {
    throw new Error('Source must start with `{` (JSON) or `<` (XML)')
  }

  // Compute identity hash + view stem
  const hashInput = `${cleanName}|${theme}|${project}`
  const newHash = sha256(hashInput).slice(0, 8)
  const viewStem = `${cleanName}--${theme}--b1--${newHash}`

  // Collision check
  const existing = await getBuildRecords()
  if (existing.some((b) => b.hash_id === newHash)) {
    throw new Error(`A dashboard with name "${cleanName}", theme "${theme}", project "${project}" already exists. Pick a different name.`)
  }

  const deployOk = await deployDashboardXML(viewStem, xml, splunkApp)
  if (!deployOk) throw new Error(`Deploy to Splunk app "${splunkApp}" failed`)

  const now = new Date().toISOString()
  const record: BuildRecord = {
    hash_id: newHash,
    dashboard_name: cleanName,
    view_name: viewStem,
    build_seq: 1,
    parent_seq: null,
    identity_hash: newHash,
    display_label: 'v1',
    version: '1',
    theme,
    timestamp: now,
    created_at: now,
    updated_at: now,
    project,
    prompt_summary: `Imported from raw ${trimmed.startsWith('{') ? 'JSON' : 'XML'} source`,
    file_path: `projects/${project}/dashboards/${viewStem}.json`,
    splunk_app_target: splunkApp,
    splunk_url: `/en-US/app/${splunkApp}/${viewStem}`,
  }
  await saveBuildRecordWithGuard(record)

  // Persist source files on the gateway disk so Update/Fix and similar
  // server-side flows have something to read. Best-effort.
  const jsonText = (() => {
    const m = xml.match(/<definition>\s*<!\[CDATA\[([\s\S]*?)\]\]>\s*<\/definition>/)
    if (!m || !m[1]) return ''
    try { return JSON.stringify(JSON.parse(m[1]), null, 2) } catch { return m[1] }
  })()
  await materializeBuildOnDisk({ project, viewStem, json: jsonText, xml })

  return record
}

function titleCase(slug: string): string {
  return slug.split('-').filter(Boolean).map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(' ')
}

/**
 * Ask the gateway to write a build's JSON/XML to disk under
 * projects/<project>/dashboards/. Best-effort — failure logs but does not
 * throw, since the deployed Splunk view is the actual source of truth.
 */
async function materializeBuildOnDisk(args: {
  project: string
  viewStem: string
  json?: string
  xml?: string
}): Promise<void> {
  try {
    const { gatewayUrl, authToken } = useGatewayStore.getState()
    if (!gatewayUrl) return
    await fetch(`${gatewayUrl}/ui/builds/materialize`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
      },
      body: JSON.stringify({
        project: args.project,
        view_stem: args.viewStem,
        json: args.json ?? '',
        xml: args.xml ?? '',
      }),
    })
  } catch (err) {
    // eslint-disable-next-line no-console
    console.warn('[materialize] write failed:', err)
  }
}

/**
 * Fetch the deployed XML for a build and extract the embedded JSON definition.
 *
 * Reuses the same multi-app fallback as forkBuildDirect: tries the recorded
 * splunk_app_target, then Splunk_Ninja, then a wildcard "-" search. Returns
 * both representations so callers can copy whichever the user wants.
 */
export async function fetchDashboardSource(
  build: BuildRecord,
): Promise<{ xml: string; json: string }> {
  const sourceView = build.view_name || parseDashboardPath(build.file_path).viewName
  const candidates = Array.from(new Set([
    build.splunk_app_target,
    'Splunk_Ninja',
    '-',
  ].filter(Boolean) as string[]))

  let xml = ''
  let lastStatus = 0
  for (const candidate of candidates) {
    const url = `${VIEWS_BASE}/${encodeURIComponent(candidate)}/data/ui/views/${encodeURIComponent(sourceView)}?output_mode=json`
    const r = await fetch(url, { credentials: 'include' })
    if (r.ok) {
      const data = await r.json()
      xml = data?.entry?.[0]?.content?.['eai:data'] ?? ''
      if (xml) break
    }
    lastStatus = r.status
  }
  if (!xml) {
    throw new Error(`Source view not found: ${sourceView} (HTTP ${lastStatus}). Has it been deployed?`)
  }

  // Extract JSON from <definition><![CDATA[...]]></definition>; pretty-print
  // for human-friendly copy.
  let json = ''
  const m = xml.match(/<definition>\s*<!\[CDATA\[([\s\S]*?)\]\]>\s*<\/definition>/)
  if (m && m[1]) {
    try {
      json = JSON.stringify(JSON.parse(m[1]), null, 2)
    } catch {
      json = m[1]
    }
  }

  return { xml, json }
}

/**
 * Rewrite the human-visible title inside a Dashboard Studio XML payload.
 *
 * Touches three places, each best-effort:
 *   1. <label>...</label>   — Splunk Web nav/breadcrumb label
 *   2. <description>...</description> — left intentionally alone (often
 *      contains a meaningful summary the user wrote)
 *   3. The "title" field of the JSON dashboard definition embedded in
 *      <definition><![CDATA[...]]></definition> — the big H1 the user
 *      sees at the top of the dashboard.
 *
 * If any of these can't be located the function returns the input
 * unchanged for that piece — never throws.
 */
export function renameDashboardInXml(xml: string, newTitle: string): string {
  let out = xml

  // Replace <label>...</label> (first occurrence, non-greedy)
  out = out.replace(/<label>[\s\S]*?<\/label>/, `<label>${escapeXmlText(newTitle)}</label>`)

  // Replace the embedded JSON definition's "title" field. The definition
  // lives inside <definition><![CDATA[ ... ]]></definition>. We parse JSON,
  // mutate, and re-stringify so we don't accidentally match a "title" in a
  // panel.
  out = out.replace(
    /<definition>\s*<!\[CDATA\[([\s\S]*?)\]\]>\s*<\/definition>/,
    (_match, jsonText: string) => {
      try {
        const parsed = JSON.parse(jsonText)
        if (parsed && typeof parsed === 'object') {
          parsed.title = newTitle
        }
        return `<definition><![CDATA[${JSON.stringify(parsed)}]]></definition>`
      } catch {
        return _match  // unparseable — leave as-is
      }
    },
  )

  return out
}

function escapeXmlText(s: string): string {
  return s
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
}

/**
 * Fork a build into a new dashboard identity with a fresh v1 lineage root.
 *
 * Non-destructive: the source build is untouched. We fetch the deployed
 * Splunk view XML, deploy it under a new view name derived from the new
 * dashboard name, and insert a fresh KV record. The new identity gets its
 * own hash so the lineage tree starts clean (build_seq=1, parent_seq=null).
 *
 * file_path on the new record points at the canonical fork filename even
 * though no JSON file exists on the gateway disk yet — Update/Fix on the
 * fork will materialize it on first run, same shape as legacy imports.
 *
 * @param source   The source BuildRecord (any version in the lineage works)
 * @param newName  New dashboard name (slug-style: lowercase, hyphens)
 * @param project  Optional project override; defaults to source.project
 * @returns The new build record on success
 * @throws if the new identity collides with an existing build, the source
 *         view can't be fetched, or deploy fails
 */
export async function forkBuildDirect(
  source: BuildRecord,
  newName: string,
  project?: string,
): Promise<BuildRecord> {
  const cleanName = newName.trim().toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/-+/g, '-').replace(/^-|-$/g, '')
  if (!cleanName) throw new Error('New name must contain at least one alphanumeric character')

  const targetProject = project || source.project || 'default'
  const theme = source.theme || 'default'

  // Compute new identity hash — matches session._generate_build_hash shape.
  // Use the pure-JS sha256 (crypto.subtle is unavailable on non-HTTPS origins
  // and Splunk Web is often plain HTTP).
  const hashInput = `${cleanName}|${theme}|${targetProject}`
  const newHash = sha256(hashInput).slice(0, 8)

  // Collision check — existing record with same identity blocks fork
  const existing = await getBuildRecords()
  if (existing.some((b) => b.hash_id === newHash)) {
    throw new Error(`A dashboard with this name + theme + project already exists (hash ${newHash}). Pick a different name.`)
  }

  // Fetch source view XML from Splunk. splunk_app_target is unreliable on
  // legacy records (sometimes holds the ninja project, not the Splunk app),
  // so try the recorded value first then fall back to Splunk_Ninja, which
  // is where every ninja-built dashboard is actually deployed.
  const sourceView = source.view_name || parseDashboardPath(source.file_path).viewName
  const candidates = Array.from(new Set([
    source.splunk_app_target,
    'Splunk_Ninja',
    '-',  // last-ditch: search across all apps
  ].filter(Boolean) as string[]))

  let sourceApp = ''
  let viewData: { entry?: Array<{ content?: { 'eai:data'?: string } }> } | null = null
  let lastStatus = 0
  for (const candidate of candidates) {
    const viewUrl = `${VIEWS_BASE}/${encodeURIComponent(candidate)}/data/ui/views/${encodeURIComponent(sourceView)}?output_mode=json`
    const viewResp = await fetch(viewUrl, { credentials: 'include' })
    if (viewResp.ok) {
      viewData = await viewResp.json()
      sourceApp = candidate === '-'
        ? (viewData?.entry?.[0] as { acl?: { app?: string } } | undefined)?.acl?.app ?? 'Splunk_Ninja'
        : candidate
      break
    }
    lastStatus = viewResp.status
  }
  if (!viewData) {
    throw new Error(`Source view not found: ${sourceView} (HTTP ${lastStatus}). Has it been deployed?`)
  }
  const eaiData = viewData?.entry?.[0]?.content?.['eai:data'] ?? ''
  if (!eaiData) throw new Error(`Empty XML for source view ${sourceView}`)

  // Build new view stem: <name>--<theme>--b1--<hash> (lineage v2 naming)
  const newViewStem = `${cleanName}--${theme}--b1--${newHash}`

  // Title-case the new name for the dashboard label/title shown to users
  // (e.g., "monthly-sales-overview" → "Monthly Sales Overview").
  const newTitle = cleanName
    .split('-')
    .filter(Boolean)
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ')

  const renamedXml = renameDashboardInXml(eaiData, newTitle)
  const deployOk = await deployDashboardXML(newViewStem, renamedXml, sourceApp)
  if (!deployOk) throw new Error(`Failed to deploy forked dashboard to Splunk app "${sourceApp}"`)

  const now = new Date().toISOString()
  const newRecord: BuildRecord = {
    hash_id: newHash,
    dashboard_name: cleanName,
    view_name: newViewStem,
    build_seq: 1,
    parent_seq: null,
    identity_hash: newHash,
    display_label: 'v1',
    version: '1',
    theme,
    timestamp: now,
    created_at: now,
    updated_at: now,
    project: targetProject,
    prompt_summary: `Forked from ${source.dashboard_name} (${source.display_label || `v${source.version}`})`,
    final_prompt: source.final_prompt,
    file_path: `projects/${targetProject}/dashboards/${newViewStem}.json`,
    splunk_app_target: sourceApp,
    splunk_url: `/en-US/app/${sourceApp}/${newViewStem}`,
    model: source.model,
  }
  await saveBuildRecordWithGuard(newRecord)

  // Materialize the fork's source files on disk for Update/Fix to find.
  const forkJson = (() => {
    const m = renamedXml.match(/<definition>\s*<!\[CDATA\[([\s\S]*?)\]\]>\s*<\/definition>/)
    if (!m || !m[1]) return ''
    try { return JSON.stringify(JSON.parse(m[1]), null, 2) } catch { return m[1] }
  })()
  await materializeBuildOnDisk({ project: targetProject, viewStem: newViewStem, json: forkJson, xml: renamedXml })

  return newRecord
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

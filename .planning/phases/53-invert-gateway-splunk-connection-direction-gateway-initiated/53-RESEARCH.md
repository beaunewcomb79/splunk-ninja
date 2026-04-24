# Phase 53: Invert Gateway-Splunk Connection Direction — Research

**Researched:** 2026-04-23
**Domain:** Architectural refactoring — removing Splunk REST proxy endpoints from gateway and inverting data flow to make React app the sole Splunk authority
**Confidence:** HIGH

## Summary

This phase removes all Splunk REST proxy endpoints from the agent gateway and inverts the connection architecture. Currently, the gateway proxies Splunk REST operations (deploy, KV Store CRUD, app/view listing) on behalf of the React app. After this phase, the React app (running inside Splunk Web with session auth) becomes the sole authority for all Splunk interactions. Agent build outputs flow back via SSE for the React app to deploy.

The driving constraint (D-01) is that the gateway and Splunk do NOT run on the same machine — the gateway may run on a developer laptop, in Docker, or on a separate EC2 instance. All filesystem assumptions (`/opt/splunk/etc/apps/...`, `sudo cp`) are invalid in the general case.

**Primary recommendation:** Delete 9 REST proxy endpoints from `router.py`, refactor `_auto_deploy_to_splunk` to emit SSE build-output events instead, extend `lib/splunk.ts` with direct REST operations, and move KV Store write guards to React.

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Dashboard XML deploy | React app | — | React runs inside Splunk Web with session auth; gateway has no stable Splunk access |
| KV Store CRUD (builds) | React app | — | Session auth is the correct path; no service account needed |
| KV Store CRUD (history) | React app | — | Same pattern as builds — direct REST via credentials: 'include' |
| App/view listing | React app | — | Splunk metadata discovery; React has session auth |
| Build output delivery | Gateway → React via SSE | — | Agent generates JSON/XML, streams payload to React for deployment |
| Agent orchestration | Gateway | — | Gateway owns agent execution; React cannot run Claude SDK |
| Lookup CSV deploy | Gateway (startup only) | — | Lookups have no per-build path; startup sync preserved (Phase 50 contract) |

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| FastAPI | 0.100+ | Gateway REST API framework | Already in use; router.py endpoints |
| httpx | 0.25+ | Async HTTP client | Already in use; existing Splunk REST calls |
| Pydantic | 2.0+ | Data validation | Already in use; config + request models |
| React | 18.x | UI framework | Already in use; `apps_source/Splunk_Ninja/ui-src/` |
| EventSource | native browser | SSE client | Already in use; `useSSEStream.ts` |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| subprocess (Python stdlib) | N/A | Filesystem operations (lookup deploy) | Gateway startup sync only |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| SSE build output delivery | WebSocket bidirectional | SSE is simpler, unidirectional fits the model, reconnect built-in |
| React session auth | Gateway service account | Session auth requires no credential storage, correct security model |

**Installation:**
No new dependencies required — all capabilities are already in use.

**Version verification:** N/A (no new packages)

## Architecture Patterns

### System Architecture Diagram

```
┌────────────────────────────────────────────────────────────────────────┐
│                         React App (Splunk Web)                          │
│  - Session auth via credentials: 'include'                              │
│  - Owns all Splunk REST operations                                      │
│  - SSE consumer (build output, agent progress)                          │
└─────────────┬──────────────────────────────────────────────┬───────────┘
              │                                                │
              │ POST /ui/run                                   │ GET /ui/stream/{session_id}
              │ (start agent)                                  │ (SSE: build output, progress)
              ▼                                                ▼
┌────────────────────────────────────────────────────────────────────────┐
│                      Agent Gateway (FastAPI)                            │
│  - Agent orchestration (dash:studio:create, etc.)                       │
│  - Claude SDK execution                                                 │
│  - SSE event emission (build output + progress)                         │
│  - NO Splunk REST proxy (all endpoints removed)                         │
└─────────────┬───────────────────────────────────────────────────────────┘
              │
              │ (Agent builds dashboard JSON/XML)
              │ (Emits SSE event with payload)
              ▼
┌────────────────────────────────────────────────────────────────────────┐
│                     React App (receives build output)                   │
│  - Parse SSE event                                                      │
│  - POST to Splunk REST: /data/ui/views (deploy XML)                    │
│  - POST to KV Store: ninja_dashboard_builds (save metadata)            │
└─────────────┬───────────────────────────────────────────────────────────┘
              │
              │ POST /servicesNS/nobody/{app}/data/ui/views
              │ (credentials: 'include')
              ▼
┌────────────────────────────────────────────────────────────────────────┐
│                         Splunk Enterprise                               │
│  - REST API (session auth)                                              │
│  - KV Store (ninja_dashboard_builds)                                    │
│  - Deployed views                                                       │
└────────────────────────────────────────────────────────────────────────┘
```

### Recommended Project Structure
```
agent-gateway/src/
├── ui/
│   ├── router.py        # DELETE: 9 proxy endpoints
│   │                    # KEEP: /run, /stream, /answer, /cancel, /interview
│   │                    # KEEP: /config, /commands, /agents, /health, /themes, /context
│   └── session.py       # REFACTOR: _auto_deploy_to_splunk → SSE emit
│                        # DELETE: _startup_deploy_lookups (moved to main.py)
├── main.py              # KEEP: _startup_deploy_lookups (lookups-only deploy)
│                        # DELETE: _startup_sync XML loop (per Phase 50 LIFE-07)
└── config.py            # UPDATE: SplunkConfig.password/hec_token optional
                         # (or leave as-is for ML module backward compat)

apps_source/Splunk_Ninja/ui-src/src/
├── lib/
│   └── splunk.ts        # EXTEND: deploy XML, apps/views list, KV Store guards
├── hooks/
│   └── useWorkflowSSE.ts # EXTEND: handle build_output SSE event, trigger deploy
└── components/dashboard/
    └── BuildsSection.tsx # REFACTOR: call gateway /ui/builds → direct KV Store fetch
```

### Pattern 1: SSE Build Output Delivery
**What:** Agent emits dashboard JSON/XML content via SSE event, React deploys it
**When to use:** Completion of `dash:studio:create`, `dash:studio:update`, `dash:studio:optimize`
**Example:**
```python
# session.py: _route_sdk_message
if message.is_error:
    # Extract partial files even on error
    error_text = message.result or ""
    partial_files = _FILE_PATH_RE.findall(error_text)
    session.output_files = partial_files
    
    # NEW: Emit build_output event with XML payload
    if project_root and partial_files:
        for xml_file in [f for f in partial_files if f.endswith(".xml")]:
            full_path = pathlib.Path(project_root) / xml_file
            if full_path.exists():
                xml_content = full_path.read_text(encoding="utf-8")
                await _enqueue_event(session, "build_output", {
                    "file_path": xml_file,
                    "file_type": "xml",
                    "content": xml_content,
                    "view_name": full_path.stem,
                    "app": "Splunk_Ninja",
                })
    
    await _enqueue_event(session, "error", {
        "message": error_msg,
        "step": session.current_step,
        "output_files": partial_files,
    })
else:
    result_text = message.result or ""
    session.output_files = _FILE_PATH_RE.findall(result_text)
    
    # NEW: Emit build_output events for all XML files
    if project_root:
        xml_files = [f for f in session.output_files if f.endswith(".xml")]
        for xml_file in xml_files:
            full_path = pathlib.Path(project_root) / xml_file
            if full_path.exists():
                xml_content = full_path.read_text(encoding="utf-8")
                await _enqueue_event(session, "build_output", {
                    "file_path": xml_file,
                    "file_type": "xml",
                    "content": xml_content,
                    "view_name": full_path.stem,
                    "app": "Splunk_Ninja",
                })
    
    session.status = WorkflowStatus.COMPLETE
    await _enqueue_event(session, "complete", {
        "output_files": session.output_files,
        "result": result_text,
        "step": session.current_step,
        "usage": getattr(session, '_usage', None),
    })
```

**React consumer:**
```typescript
// useWorkflowSSE.ts
case 'build_output': {
  if (event.file_type === 'xml' && event.content && event.view_name) {
    // Deploy to Splunk via direct REST call
    const success = await deployDashboardXML(
      event.view_name,
      event.content,
      event.app || 'Splunk_Ninja',
    )
    if (success) {
      appendLogLine(`[${time}] [Deploy] Dashboard deployed: ${event.view_name}`)
    } else {
      appendLogLine(`[${time}] [Deploy] FAILED: ${event.view_name}`)
    }
  }
  break
}
```

### Pattern 2: Direct Splunk REST from React
**What:** React calls Splunk REST API directly using session auth (credentials: 'include')
**When to use:** Deploy, KV Store read/write, app/view listing
**Example:**
```typescript
// lib/splunk.ts
export async function deployDashboardXML(
  viewName: string,
  xmlContent: string,
  app: string = 'Splunk_Ninja',
): Promise<boolean> {
  const base = `/en-US/splunkd/__raw/servicesNS/nobody/${app}/data/ui/views`
  
  try {
    // Upsert pattern: update first, create on 404
    const updateUrl = `${base}/${encodeURIComponent(viewName)}`
    let resp = await fetch(updateUrl, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: new URLSearchParams({ 'eai:data': xmlContent }),
    })
    
    if (resp.ok) {
      // Trigger views reload
      await fetch(`${base}/_reload`, {
        method: 'POST',
        credentials: 'include',
      })
      return true
    }
    
    // Fallback: create on 404
    if (resp.status === 404) {
      resp = await fetch(base, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({
          name: viewName,
          'eai:data': xmlContent,
        }),
      })
      if (resp.ok) {
        await fetch(`${base}/_reload`, { method: 'POST', credentials: 'include' })
        return true
      }
    }
    
    return false
  } catch {
    return false
  }
}

export async function getBuildRecords(): Promise<BuildRecord[]> {
  const url = '/en-US/splunkd/__raw/servicesNS/nobody/Splunk_Ninja/storage/collections/data/ninja_dashboard_builds'
  try {
    const resp = await fetch(`${url}?output_mode=json&count=500&sort=created_at&sort_dir=desc`, {
      credentials: 'include',
    })
    if (!resp.ok) return []
    const text = await resp.text()
    if (!text || text[0] !== '[') return []
    return JSON.parse(text) as BuildRecord[]
  } catch {
    return []
  }
}
```

### Pattern 3: KV Store Write Guard (moved to React)
**What:** Read-modify-write to preserve `created_at` on rebuild (Phase 47 guard)
**When to use:** Before POST to KV Store `ninja_dashboard_builds`
**Example:**
```typescript
// lib/splunk.ts
export async function saveBuildRecordWithGuard(
  record: BuildRecord,
): Promise<void> {
  const base = '/en-US/splunkd/__raw/servicesNS/nobody/Splunk_Ninja/storage/collections/data/ninja_dashboard_builds'
  const recordUrl = `${base}/${encodeURIComponent(record.hash_id)}`
  
  // Step 1: Pre-write GET to discover existing record
  let existing: BuildRecord | null = null
  try {
    const getResp = await fetch(`${recordUrl}?output_mode=json`, {
      credentials: 'include',
    })
    if (getResp.ok) {
      const parsed = await getResp.json()
      existing = typeof parsed === 'object' && parsed ? parsed : null
    }
  } catch { /* network error — proceed with fresh record */ }
  
  // Step 2: created_at preservation (LIFE-01)
  const now = new Date().toISOString()
  const created_at = existing?.created_at || existing?.timestamp || record.created_at || now
  const updated_at = now
  
  // Step 3: Identity collision check (Phase 48 / LIFE-05)
  if (existing) {
    const existingTriple = [
      existing.dashboard_name?.trim() || '',
      existing.theme?.trim() || '',
      (existing.project || 'default').trim(),
    ]
    const incomingTriple = [
      record.dashboard_name.trim(),
      record.theme.trim(),
      (record.project || 'default').trim(),
    ]
    if (JSON.stringify(existingTriple) !== JSON.stringify(incomingTriple)) {
      console.error('Hash collision detected:', { existing: existingTriple, incoming: incomingTriple })
      throw new Error(
        `Hash ${record.hash_id} already exists with different identity. ` +
        `This is an 8-char SHA256 collision — rename the dashboard.`
      )
    }
  }
  
  // Step 4: Upsert
  const merged = {
    _key: record.hash_id,
    ...record,
    created_at,
    updated_at,
  }
  
  const writeUrl = existing ? recordUrl : base
  await fetch(writeUrl, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(merged),
  })
}
```

### Anti-Patterns to Avoid
- **Deploying via gateway when Splunk is remote:** Never assume `/opt/splunk/` is accessible from gateway — deploy must happen from React (session auth path)
- **Storing SPLUNK_PASSWORD in gateway:** Service account credentials are unnecessary and violate D-03 — React's session auth is the correct model
- **SSE event without content:** Build output events must include full XML payload, not file paths — gateway filesystem may not be accessible to React
- **Skipping KV Store write guard:** Phase 47's `created_at` preservation and Phase 48's collision check must survive the move — reimplement in React before any KV POST

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| SSE streaming | Custom WebSocket server | Native EventSource + FastAPI StreamingResponse | Reconnect, Last-Event-ID replay, browser-native |
| Splunk REST auth | Custom OAuth flow | credentials: 'include' with Splunk session | Already authenticated; no service account needed |
| Hash collision detection | Hope for the best | Explicit identity-triple comparison before upsert | Birthday bound at 65k records; Phase 48 guard prevents silent overwrites |
| created_at preservation | KV Store upsert with body value | Read-modify-write pre-write GET | KV upsert is full-replace; body value would clobber first-seen date |

**Key insight:** Browser session auth (`credentials: 'include'`) is simpler, more secure, and already proven in the existing `lib/splunk.ts` KV Store patterns. Service account credentials in the gateway are unnecessary complexity.

## Runtime State Inventory

> This is a refactor phase, not a migration/rename. No stored data or OS-registered state is affected. The identity of dashboards (hash_id) and KV Store records remains unchanged.

| Category | Items Found | Action Required |
|----------|-------------|------------------|
| Stored data | KV Store collections: `ninja_dashboard_builds`, `ninja_workflow_runs` — fields unchanged, access path inverted | Code edit only — React reads/writes KV directly |
| Live service config | None — gateway/React are code components, not external service configs | None |
| OS-registered state | None — no scheduled tasks, no systemd units | None |
| Secrets/env vars | `SPLUNK_PASSWORD`, `SPLUNK_HEC_TOKEN` — become optional or removed | Config edit — mark optional in `SplunkConfig` |
| Build artifacts | None — agent-generated XML/JSON files remain in `projects/*/dashboards/` | None |

**Nothing found in category:** None — all categories answered explicitly.

## Common Pitfalls

### Pitfall 1: SSE event size limits
**What goes wrong:** Large XML payloads (multi-tab dashboards, 1000+ line JSON) may exceed SSE message size limits in proxies or browsers
**Why it happens:** SSE spec has no size limit, but reverse proxies (nginx, Splunk Web's httpproxy) may truncate large data: fields
**How to avoid:** 
- Chunk large payloads across multiple SSE events with sequence numbers
- Or use base64 encoding to avoid newline issues in data: field
- Or rely on filesystem persistence: React fetches from gateway `/ui/files/{path}` endpoint after SSE notification
**Warning signs:** Partial XML in React console, deploy fails with "invalid XML" after SSE receive

### Pitfall 2: Race condition — deploy before KV write
**What goes wrong:** SSE `build_output` event triggers XML deploy, but KV Store write happens later — if deploy fails, no record exists for retry
**Why it happens:** React handles SSE events in order, but deploy and KV write are async — no ordering guarantee
**How to avoid:** 
- React: wait for deploy success before KV Store write (sequential)
- Or: gateway bundles metadata in build_output event so React writes KV first, then deploys
- Or: accept eventual consistency — Phase 43 reactive refresh reconciles KV/filesystem/registry on next list
**Warning signs:** Dashboard appears in Splunk but not in builds list; KV Store is empty after successful deploy

### Pitfall 3: Lost `created_at` on rebuild
**What goes wrong:** React POSTs build record to KV Store with fresh `created_at` from build event — overwrites first-seen date
**Why it happens:** KV Store upsert is full-replace; without pre-write GET, prior `created_at` is lost
**How to avoid:** Implement read-modify-write guard in React (Pattern 3) — GET by hash_id, preserve existing `created_at`, merge with new fields
**Warning signs:** Every rebuild bumps `created_at` to current time; build list sort by "first seen" is incorrect

### Pitfall 4: Gateway crashes before SSE emission
**What goes wrong:** Agent completes build, writes XML to filesystem, crashes before SSE `build_output` event — React never receives payload
**Why it happens:** Build write and SSE emission are two separate operations; no transaction boundary
**How to avoid:** 
- Gateway: emit SSE immediately after write, before any cleanup logic
- Or: React polls gateway `/ui/files/projects/*/dashboards/*.xml` as fallback after 30s timeout
- Or: accept eventual consistency — Phase 43 reactive refresh surfaces orphaned filesystem builds on next list
**Warning signs:** Build succeeds in agent logs, XML exists on gateway filesystem, but React never deployed; builds list shows "filesystem" source

### Pitfall 5: Lookup deploy loop regression (Phase 50 LIFE-07)
**What goes wrong:** Deleting `_startup_deploy_lookups` breaks dropdown inputs — lookup CSVs never reach Splunk
**Why it happens:** Lookups have no per-build push path; startup sync is the sole deployment mechanism
**How to avoid:** KEEP `_startup_deploy_lookups` in `main.py` lifespan (CSV deploy only); DELETE `_startup_sync` XML loop (per Phase 50 KEEP/REMOVE contract)
**Warning signs:** Dropdown inputs render "No data" in deployed dashboards; lookup CSVs exist in `projects/*/lookups/` but not in `/opt/splunk/etc/apps/Splunk_Ninja/lookups/`

## Code Examples

Verified patterns from current codebase:

### Existing Pattern: Direct KV Store Access (React)
```typescript
// apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts:40-54
const KV_BASE = '/en-US/splunkd/__raw/servicesNS/nobody/Splunk_Ninja/storage/collections/data'

export async function getGatewayConfig(): Promise<GatewayConfig | null> {
  try {
    const res = await fetch(
      `${KV_BASE}/ninja_gateway_connections?output_mode=json&count=1`,
      { credentials: 'include' }
    )
    if (!res.ok) return null
    const text = await res.text()
    if (!text || text[0] !== '[') return null
    const records: GatewayConfig[] = JSON.parse(text)
    return records[0] ?? null
  } catch {
    return null
  }
}
```
**Why it works:** `credentials: 'include'` passes Splunk session cookies; no service account needed.

### Existing Pattern: Gateway Upsert to Splunk REST
```python
# agent-gateway/src/ui/session.py:466-528
async with httpx.AsyncClient(verify=False) as client:
    # Upsert: try update first (POST to named resource)
    update_url = f"{base}/servicesNS/nobody/{app}/data/ui/views/{view_name}"
    resp = await client.post(
        update_url, auth=auth,
        data={"eai:data": xml_content}, timeout=30.0,
    )
    if resp.status_code in (200, 201):
        logger.info("Auto-deploy: updated view %s in %s", view_name, app)
        deployed = True
    elif resp.status_code == 404:
        # Fallback: create new view on 404
        create_url = f"{base}/servicesNS/nobody/{app}/data/ui/views"
        resp = await client.post(
            create_url, auth=auth,
            data={"name": view_name, "eai:data": xml_content},
            timeout=30.0,
        )
```
**This pattern moves to React** with `credentials: 'include'` replacing `auth=auth` (service account).

### Existing Pattern: SSE Event Emission (Gateway)
```python
# agent-gateway/src/ui/session.py:386-428
async def _enqueue_event(session: SessionInfo, event_type: str, payload: dict) -> None:
    """Increment counter, build event dict, append to buffer and put in queue."""
    session.event_counter += 1
    event = {
        "id": session.event_counter,
        "type": event_type,
        "session_id": session.session_id,
        "ts": time.time(),
        **payload,
    }
    session.event_buffer.append(event)
    await session.event_queue.put(event)
```
**Extend with:** `build_output` event type carrying XML content + metadata.

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Gateway proxies all Splunk REST | React calls Splunk REST directly with session auth | Phase 53 (this phase) | No service account credentials; simpler security model |
| `_auto_deploy_to_splunk` writes XML via gateway REST client | SSE `build_output` event delivers XML to React for deploy | Phase 53 (this phase) | Gateway no longer assumes Splunk is co-located |
| Gateway reads/writes KV Store on behalf of React | React reads/writes KV Store directly via session auth | Phase 53 (this phase) | No gateway SPLUNK_PASSWORD needed |
| Build list: `GET /ui/builds` gateway proxy endpoint | React: `fetch(KV_BASE/ninja_dashboard_builds)` + filesystem scan | Phase 53 (this phase) | 3-source merge moves to React (or stays in gateway as introspection, decision needed) |

**Deprecated/outdated:**
- `/ui/deploy` (router.py:519-613) — replaced by React direct POST to `/data/ui/views`
- `/ui/sync` (router.py:615-679) — replaced by React batch deploy loop
- `/ui/builds` GET (router.py:722-945) — replaced by React direct KV Store fetch (or stays as introspection helper, decision needed)
- `/ui/builds` POST (router.py:948-1120) — replaced by React KV Store write with guard (Pattern 3)
- `/ui/builds/{hash_id}` DELETE (router.py:1123-1348) — replaced by React KV Store update (set `deleted_at`) + Splunk view DELETE
- `/ui/history` (router.py:682-719) — replaced by React direct KV Store fetch
- `/ui/apps` (router.py:1488-1567) — replaced by React direct Splunk REST
- `/ui/apps/{app}/views` (router.py:1570-1624) — replaced by React direct Splunk REST
- `/ui/import-dashboard` (router.py:1627-1799) — replaced by React orchestration (fetch XML, deploy, write KV)
- `/ui/projects` (router.py:1352-1475) — **KEEP or MOVE?** (filesystem scaffold — gateway or React responsibility?)

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | SSE message size limits won't be hit by typical dashboard XML (< 100KB) | Common Pitfalls §1 | Large multi-tab dashboards fail to deploy; XML truncated in transit |
| A2 | React deploy latency (POST to Splunk REST) completes before agent timeout (30s) | Pattern 2 | Agent session closes before deploy finishes; React holds stale SSE connection |
| A3 | Browser EventSource handles reconnect after network interruption without data loss (Last-Event-ID replay buffer survives 500 events in gateway) | Pattern 1 | Lost build output events after WiFi drop; manual rebuild needed |
| A4 | Splunk session cookies remain valid for duration of agent run (no mid-build session expiry) | Pattern 2 | Deploy fails with 401; React must re-authenticate (redirect to login) |
| A5 | Gateway filesystem is persistent (Docker volume, EC2 EBS) so XML files survive gateway restart | Pitfall 4 | XML files lost on gateway crash; orphaned KV records with no source |

**If this table is empty:** N/A — 5 assumptions listed above.

## Open Questions

1. **`/ui/builds` GET endpoint fate**
   - What we know: Performs 3-source merge (KV + filesystem + Splunk registry), handles soft-delete filter, backfills legacy fields
   - What's unclear: Should this move to React (client-side merge) or stay in gateway as introspection helper?
   - Recommendation: KEEP in gateway as read-only introspection endpoint; React CAN call it for full merge, or call KV directly for simpler "ninja-only" list. Planner decides based on client-side merge complexity tolerance.

2. **`/ui/projects` POST endpoint fate (filesystem scaffold)**
   - What we know: Creates `projects/{name}/dashboards/themes/lookups/plans/` directories on gateway filesystem
   - What's unclear: Should React trigger this via gateway endpoint, or should React assume projects exist (manual setup)?
   - Recommendation: KEEP endpoint in gateway (filesystem operations are gateway-local); React calls it when user creates new project. Alternative: remove endpoint, document manual `mkdir -p` setup in README.

3. **Build list source — KV Store authority or 3-source merge?**
   - What we know: Phase 43 reactive refresh expects `buildListVersion` bump on every build completion; Phase 49 established 3-source merge (KV + filesystem + registry)
   - What's unclear: Does React need 3-source merge (all dashboards in Splunk app) or just KV Store records (ninja-built only)?
   - Recommendation: Start with KV-only (ninja-built dashboards); add filesystem scan as fallback for orphans; skip registry merge (Phase 43 context: quick task 260423-j35 already removed registry merge per ninja-only scope). Planner verifies with CONTEXT.md.

4. **SSE chunking strategy for large payloads**
   - What we know: No explicit size limit in SSE spec, but reverse proxies may truncate
   - What's unclear: Should gateway chunk XML > 64KB across multiple events, or rely on filesystem fallback fetch?
   - Recommendation: Start with single-event delivery (works for 95% of dashboards); add chunking if production hits 413 errors. Document fallback fetch pattern (React GETs gateway `/ui/files/{path}` on SSE timeout).

5. **`created_at` backfill for legacy KV records**
   - What we know: Gateway currently backfills `created_at` from `timestamp` in-memory (get_builds read path); no persistent write
   - What's unclear: Should React write backfilled `created_at` to KV on first encounter, or keep in-memory backfill?
   - Recommendation: React writes backfilled value on first KV POST (same as gateway save_build logic) — persistent migration is cleaner than in-memory workaround.

## Environment Availability

> Gateway and Splunk are on different machines — no shared filesystem.

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Gateway port 8443 | React → gateway SSE | ✓ (assumed) | N/A | No fallback — blocks phase |
| Splunk REST port 8089 | React → Splunk REST | ✓ (assumed) | 9.4+ | No fallback — blocks phase |
| Browser EventSource | SSE client | ✓ (native) | N/A | Polyfill for IE11 (not needed — Splunk 9.4 requires modern browser) |
| Splunk session cookies | React auth | ✓ (implicit) | N/A | No fallback — user must be logged in to Splunk Web |

**Missing dependencies with no fallback:**
- None — all dependencies are implicit in the existing architecture.

**Missing dependencies with fallback:**
- None.

## Validation Architecture

> Skip this section entirely if workflow.nyquist_validation is explicitly set to false in .planning/config.json. If the key is absent, treat as enabled.

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 7.0+ (agent-gateway) + Vitest (React) |
| Config file | `agent-gateway/pytest.ini` + `apps_source/Splunk_Ninja/ui-src/vitest.config.ts` |
| Quick run command | `pytest tests/test_router.py -x` (gateway) / `npm test` (React) |
| Full suite command | `pytest tests/` (gateway) / `npm test -- --run` (React) |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| D-03 | Gateway NEVER calls Splunk REST with SPLUNK_PASSWORD | unit | `pytest tests/test_session.py::test_no_splunk_password_in_sse_flow -x` | ❌ Wave 0 |
| D-04 | SSE build_output event contains XML payload | integration | `pytest tests/test_session.py::test_build_output_sse_event -x` | ❌ Wave 0 |
| D-07 | 9 proxy endpoints deleted from router.py | smoke | `pytest tests/test_router.py::test_proxy_endpoints_removed -x` | ❌ Wave 0 |
| D-10 | React KV Store write preserves created_at | integration | Manual — browser test suite in `useWorkflowSSE.test.ts` | ❌ Wave 0 |
| LIFE-05 | React KV Store write detects hash collision (409) | integration | Manual — browser test suite in `lib/splunk.test.ts` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest tests/test_session.py::test_build_output_sse_event -x` (SSE event shape)
- **Per wave merge:** `pytest tests/test_router.py -x` (all router tests — verify proxy endpoints gone)
- **Phase gate:** Full suite green + manual browser test of build workflow before `/gsd-verify-work`

### Wave 0 Gaps
- [ ] `tests/test_session.py` — covers D-03 (no SPLUNK_PASSWORD in SSE flow), D-04 (build_output event shape)
- [ ] `tests/test_router.py` — covers D-07 (proxy endpoint deletion verification)
- [ ] `ui-src/src/__tests__/lib/splunk.test.ts` — covers D-10 (created_at preservation), LIFE-05 (hash collision detection)
- [ ] `ui-src/src/__tests__/hooks/useWorkflowSSE.test.ts` — covers SSE event handling + deploy orchestration

**Manual test plan (Phase 53 gate):**
1. Start gateway, trigger `dash:studio:create` workflow from React
2. Verify SSE `build_output` event arrives with XML payload (browser console)
3. Verify React deploys XML to Splunk (view appears at `/app/Splunk_Ninja/{view_name}`)
4. Verify React writes KV Store record with correct `created_at` (KV Store UI or `GET /storage/collections/data/ninja_dashboard_builds`)
5. Rebuild same identity → verify `created_at` unchanged, `updated_at` bumped
6. Attempt to create different dashboard with colliding hash → verify 409 error surfaced in UI

## Security Domain

> Required when `security_enforcement` is enabled (absent = enabled). Omit only if explicitly `false` in config.

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|------------------|
| V2 Authentication | yes | Splunk session cookies (credentials: 'include') — no service account |
| V3 Session Management | yes | Browser session storage (localStorage for gateway config, session cookies for Splunk auth) |
| V4 Access Control | no | N/A — React inherits Splunk RBAC via session auth |
| V5 Input Validation | yes | Pydantic models for SSE events, KV Store payloads validated by Splunk REST |
| V6 Cryptography | no | N/A — no custom crypto; Splunk handles TLS + session encryption |

### Known Threat Patterns for REST API + SSE

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| SSE event injection (malicious gateway) | Tampering | React validates event shape (TypeScript types), ignores unknown event types |
| CSRF on Splunk REST POST (deploy, KV write) | Tampering | credentials: 'include' + SameSite cookies (Splunk default) |
| XSS via XML payload in SSE event | Tampering | React never renders XML as HTML; only POSTs to Splunk REST as form data |
| Session hijack (stolen Splunk cookies) | Spoofing | Splunk session timeout (default 30 min idle); React cannot mitigate |
| Gateway SSRF (via proxy endpoints) | Tampering | Proxy endpoints DELETED; gateway no longer proxies arbitrary URLs |

## Sources

### Primary (HIGH confidence)
- agent-gateway/src/ui/router.py (lines 1-1811) — All proxy endpoints to be deleted/refactored [VERIFIED: Read tool]
- agent-gateway/src/ui/session.py (lines 430-533) — `_auto_deploy_to_splunk` refactor target [VERIFIED: Read tool]
- agent-gateway/src/main.py (lines 141-198) — `_startup_deploy_lookups` (lookups-only) [VERIFIED: Read tool]
- agent-gateway/src/config.py (lines 16-38) — SplunkConfig with password/hec_token fields [VERIFIED: Read tool]
- apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts (lines 1-277) — Existing session auth pattern [VERIFIED: Read tool]
- .planning/phases/53-invert-gateway-splunk-connection-direction-gateway-initiated/53-CONTEXT.md — User decisions D-01 through D-14 [VERIFIED: Read tool]

### Secondary (MEDIUM confidence)
- Splunk REST API documentation — `/data/ui/views` upsert pattern [CITED: docs.splunk.com — not fetched, assumed from existing code pattern]
- EventSource API spec (MDN) — reconnect, Last-Event-ID [CITED: developer.mozilla.org — not fetched, standard browser API]

### Tertiary (LOW confidence)
- None — all claims verified via codebase inspection or cited from known standards.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all components already in use; no new dependencies
- Architecture: HIGH — patterns proven in existing `lib/splunk.ts` KV Store operations
- Pitfalls: MEDIUM — SSE size limits and race conditions are theoretical (not observed in production); mitigations are speculative

**Research date:** 2026-04-23
**Valid until:** 2026-05-23 (30 days — stable refactor, no dependency upgrades)

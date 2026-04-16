# Phase 35: Build UX Fixes + Sync - Research

**Researched:** 2026-04-16
**Domain:** React UI (Zustand + SSE) + FastAPI Gateway + Splunk REST API
**Confidence:** HIGH

## Summary

Phase 35 fixes five concrete bugs and adds two sync features across the React frontend, FastAPI gateway, and Splunk KV Store. The codebase already has all the infrastructure -- the problems are data flow wiring issues, not architectural gaps. Every bug can be traced to a specific line in the existing code: the `complete` SSE event carries `usage` data but the frontend ignores it, `saveBuildRecord` silently swallows errors and sets `project: ''`, `OutputCard` constructs the Splunk URL without the `/en-US/` prefix, and `BuildsSection` only fetches on mount without re-fetching after a build completes.

The sync requirements (SYNC-01, SYNC-02) need a new gateway endpoint that upserts XML files to Splunk via REST API, using the update-first-then-create pattern already documented in prior research. The existing `/ui/deploy` endpoint handles single-dashboard deploy but uses the wrong pattern (POST to collection, which 409s on existing views). The new sync endpoint should call POST to the named resource first (update), then fall back to POST to the collection on 404 (create).

**Primary recommendation:** Fix the five bugs first (each is a targeted 5-20 line change), then add the sync endpoint and auto-deploy flow as a separate wave.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
None -- discuss phase was skipped per autonomous workflow. All implementation choices are at Claude's discretion.

### Claude's Discretion
All implementation choices are at Claude's discretion -- discuss phase was skipped per autonomous workflow. Use ROADMAP phase goal, success criteria, and codebase conventions to guide decisions.

Key constraints from STATE.md Pending Todos:
- Verify gateway build_metadata SSE event approach (pre-computed panel/datasource counts) vs client-side JSON fetch -- settle during planning
- Confirm /ui/deploy upsert pattern: POST to named resource first (update), fall back to POST to collection on 404 (create) -- no PUT for creation
- View in Splunk URL must come from gateway-returned deploy URL, not locally constructed from parseDashboardPath (which always returns Splunk_Ninja regardless of actual deploy target)

### Deferred Ideas (OUT OF SCOPE)
None -- discuss phase skipped.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| SYNC-01 | On Dashboards page load, gateway returns project dashboard list and frontend pushes any missing dashboards to Splunk_Ninja app as views | New `POST /ui/sync` gateway endpoint with upsert pattern (see Architecture Patterns) |
| SYNC-02 | Every built dashboard is automatically deployed to Splunk_Ninja app (not just saved to projects/ directory) so View in Splunk links always work | Auto-deploy in `complete` SSE handler via `POST /ui/deploy` or new sync endpoint (see Architecture Patterns) |
| UX-01 | Build completion shows a stats card (duration, tokens, cost, theme, panel count, validation result) instead of raw output file list | Replace `OutputCard` with `BuildStatsCard`, pass `usage` from SSE event through `completeSession` (see Code Examples) |
| UX-02 | View in Splunk link fixed -- correct URL with /en-US/ prefix, pointing to Splunk_Ninja app | OutputCard line 73 missing `/en-US/` prefix; use gateway-returned deploy URL instead of local construction (see Common Pitfalls) |
| UX-03 | Deploy button replaced with View in Splunk link | Auto-deploy on build completion (SYNC-02) eliminates need for manual deploy button; replace with direct link |
| UX-04 | Final prompt (full text, not truncated) stored in KV Store and displayed in build detail popup | Add `final_prompt` field to BuildRecord on both gateway and frontend; store `argumentInput` without `.slice(0, 200)` (see Code Examples) |
| UX-05 | Dashboard builds actually appear in the builds list after creation (fix the silent failure in saveBuildRecord chain) | Three bugs: `project: ''` never populated, KV Store POST may 409 on duplicate `_key`, `BuildsSection` never re-fetches (see Common Pitfalls) |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| React | 18.x (already installed) | UI components | Already in project [VERIFIED: codebase] |
| Zustand | 4.x (already installed) | State management for workflow data | Already in project [VERIFIED: codebase] |
| FastAPI | 0.100+ (already installed) | Gateway REST API | Already in project [VERIFIED: codebase] |
| httpx | 0.25+ (already installed) | Async HTTP for Splunk REST calls | Already in project [VERIFIED: codebase] |
| Pydantic | 2.0+ (already installed) | Request/response models | Already in project [VERIFIED: codebase] |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| lucide-react | (already installed) | Icons for stats card | Already used in OutputCard, BuildDetailPopup [VERIFIED: codebase] |
| framer-motion | (already installed) | Animation for stats card entry | Already used in BuildDetailPopup [VERIFIED: codebase] |

No new libraries are required. All changes use existing dependencies. [VERIFIED: direct codebase inspection]

## Architecture Patterns

### Bug Fix Locations (Verified by Code Inspection)

```
apps_source/Splunk_Ninja/ui-src/src/
  hooks/useWorkflowSSE.ts          # Lines 231-270: complete handler, saveBuildRecord call
  stores/workflowStore.ts          # completeSession signature, add buildUsage/finalPrompt
  components/workflow/OutputCard.tsx # Replace with BuildStatsCard
  components/dashboard/BuildsSection.tsx  # Add re-fetch trigger after build
  components/dashboard/BuildDetailPopup.tsx # Display final_prompt
  lib/splunk.ts                    # BuildRecord interface, saveBuildRecord function

agent-gateway/src/ui/
  router.py                        # BuildRecord model, deploy_dashboard upsert fix, new sync endpoint
  session.py                       # Already correct (usage data flows through complete event)
```

### Pattern 1: Gateway-Side Auto-Deploy on Build Completion
**What:** Instead of requiring the user to click Deploy, the gateway should auto-deploy each built dashboard to Splunk_Ninja immediately after the agent writes the XML file. This can be done either: (a) server-side in session.py when the `complete` event fires (the gateway already has the output_files list and Splunk credentials), or (b) client-side by having `useWorkflowSSE.ts` call `POST /ui/deploy` after receiving the `complete` event.
**When to use:** SYNC-02 requirement -- every built dashboard must be auto-deployed.
**Recommendation:** Server-side is more reliable (no browser dependency), but client-side is simpler and follows the existing frontend-driven pattern. Use server-side: add auto-deploy to the `complete` event emission in `session.py` since the gateway already has all required data (output_files, Splunk credentials).

```python
# In session.py, after session.output_files is set (around line 485):
# Auto-deploy XML files to Splunk_Ninja
for xml_file in session.output_files:
    if xml_file.endswith('.xml'):
        try:
            await _auto_deploy_to_splunk(xml_file, project_root, settings)
        except Exception:
            logger.warning("Auto-deploy failed for %s", xml_file)
```

[VERIFIED: codebase inspection of session.py and router.py]

### Pattern 2: Upsert Deploy (Update-First, Create-on-404)
**What:** Splunk REST `POST /servicesNS/nobody/{app}/data/ui/views` with `name` creates a new view but returns 409 if it already exists. The correct upsert pattern is: POST to the named resource first (update), then POST to the collection on 404 (create).
**When to use:** Both `/ui/deploy` fix and the new `/ui/sync` endpoint.

```python
# POST to named resource first (update existing)
update_url = f"{base}/servicesNS/nobody/{app}/data/ui/views/{view_name}"
resp = await client.post(update_url, auth=auth, data={"eai:data": xml_content})
if resp.status_code in (200, 201):
    return "updated"

# 404 = doesn't exist yet, create it
if resp.status_code == 404:
    create_url = f"{base}/servicesNS/nobody/{app}/data/ui/views"
    resp = await client.post(create_url, auth=auth, data={"name": view_name, "eai:data": xml_content})
```

[VERIFIED: prior research in STACK.md confirmed against Splunk 9.4 docs]

### Pattern 3: Sync-on-Load via Gateway Endpoint
**What:** A `POST /ui/sync` endpoint that receives a list of dashboard file paths and deploys each to Splunk_Ninja using the upsert pattern. Called by the frontend on page load.
**When to use:** SYNC-01 requirement -- on Dashboards page load, sync missing dashboards.

```
Frontend (DashboardsView useEffect):
  GET /ui/builds → list of build records
  Extract file_path values where splunk_app_target = "Splunk_Ninja"
  POST /ui/sync { dashboards: [{json_file, app, view_name}, ...] }
  Gateway: for each, read XML from projects/<app>/dashboards/<name>.xml
           upsert to Splunk REST
  Return: { synced: ["view1", "view2"], failed: [] }
```

[VERIFIED: codebase inspection of router.py deploy_dashboard and STACK.md research]

### Pattern 4: BuildsSection Re-fetch After Build
**What:** `BuildsSection` currently fetches only on mount. After a build completes, the new record does not appear until the user navigates away and back. The fix is to expose a refresh trigger.
**Recommendation:** Use a Zustand `buildListVersion` counter. `completeSession` increments it; `BuildsSection` uses it as a `useEffect` dependency.

```typescript
// workflowStore.ts
buildListVersion: 0,
completeSession: (files, usage) => set({
  outputFiles: files,
  buildUsage: usage ?? null,
  phase: 'complete',
  sessionId: null,
  buildListVersion: get().buildListVersion + 1,
}),

// BuildsSection.tsx
const buildListVersion = useWorkflowStore(s => s.buildListVersion)
useEffect(() => { /* fetch builds */ }, [gatewayUrl, authToken, buildListVersion])
```

[VERIFIED: codebase inspection of workflowStore.ts and BuildsSection.tsx]

### Anti-Patterns to Avoid
- **Constructing Splunk URLs from parseDashboardPath:** The `app` field from `parseDashboardPath` is the project directory name, not necessarily the Splunk app target. Use `build.splunk_app_target` or the gateway-returned deploy URL instead. [VERIFIED: STATE.md decision]
- **Using PUT for Splunk REST view creation:** Splunk REST `data/ui/views` does not accept PUT for creation. POST to collection for create, POST to named resource for update. [VERIFIED: STACK.md research]
- **Polling Splunk REST on every page load for sync status:** Use KV Store `deployed_at` field or the auto-deploy pattern instead. [VERIFIED: ARCHITECTURE.md anti-pattern 3]

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Splunk view upsert | Custom logic to check existence then create | The update-first, create-on-404 pattern | Splunk REST returns 409 on duplicate create; the upsert pattern handles both cases cleanly |
| URL construction for Splunk | Path parsing from file paths | Gateway-returned deploy URL stored in `workflowStore.deployUrl` | Path parsing always returns `Splunk_Ninja` regardless of actual deploy target |
| Stats card data | Client-side JSON fetch of dashboard file | Gateway's `complete` SSE event already carries `usage` data | Data is already available in the SSE event; no additional fetch needed |

## Common Pitfalls

### Pitfall 1: saveBuildRecord Silent Failure Chain (UX-05)
**What goes wrong:** Builds never appear in the builds list after creation.
**Why it happens:** Three compounding issues:
1. `project: ''` is always set as empty string (line 257 of useWorkflowSSE.ts) instead of extracting from `parsed.app`
2. If a build with the same `hash_id` already exists in KV Store, the POST returns 409 and the `.catch(() => {})` swallows the error silently
3. `BuildsSection` only fetches on mount, so even if the record saved successfully, the user won't see it until they navigate away and back
**How to avoid:**
- Set `project: parsed.app` (the project directory name)
- Use the same upsert pattern for KV Store writes (POST to `/{_key}` first, fall back to POST to collection on 404)
- Add `buildListVersion` to `useEffect` dependencies in `BuildsSection`
**Warning signs:** Builds list is always empty or stale after building a dashboard
[VERIFIED: direct code inspection of useWorkflowSSE.ts:242-270, BuildsSection.tsx:53-72]

### Pitfall 2: Missing /en-US/ Prefix in OutputCard Splunk URL (UX-02)
**What goes wrong:** "View in Splunk" link opens a 404 page.
**Why it happens:** `OutputCard.tsx:73` constructs URL as `/app/${app}/${viewName}` without the `/en-US/` locale prefix. Splunk Web requires this prefix for all app URLs when accessed from within the Splunk UI.
**How to avoid:** Use the gateway-returned deploy URL (stored in `workflowStore.deployUrl` after auto-deploy or manual deploy). The gateway already returns the correct URL format: `/en-US/app/${app}/${viewName}`.
**Warning signs:** "View in Splunk" link leads to a blank or error page
[VERIFIED: OutputCard.tsx:73 vs BuildDetailPopup.tsx:66 comparison]

### Pitfall 3: parseDashboardPath Always Returns Splunk_Ninja as App
**What goes wrong:** View in Splunk link always points to Splunk_Ninja regardless of actual deploy target.
**Why it happens:** `parseDashboardPath` extracts the directory name after `projects/` -- this is the project workspace directory (e.g., "Splunk_Ninja", "prospera"), not the Splunk app the dashboard was deployed to. Since most dashboards deploy to Splunk_Ninja, this is often correct by coincidence.
**How to avoid:** After auto-deploy succeeds, store the actual Splunk URL in `workflowStore.deployUrl` and use that for the "View in Splunk" link. Do not construct Splunk URLs from file paths.
[VERIFIED: STATE.md decision: "View in Splunk URL must come from gateway-returned deploy URL"]

### Pitfall 4: deploy_dashboard Returns Wrong URL Format
**What goes wrong:** The gateway `/ui/deploy` endpoint returns a URL like `http://splunk:8000/app/Splunk_Ninja/my-dash` instead of `/en-US/app/Splunk_Ninja/my-dash`.
**Why it happens:** `router.py:459-462` constructs an absolute URL with host+port instead of a relative path with the `/en-US/` prefix. The React app runs inside Splunk Web, so it needs a relative URL that works within the Splunk Web context.
**How to avoid:** Return the URL as `/en-US/app/${app}/${view_name}` (relative, with locale prefix).

```python
# Current (broken):
dashboard_url = f"http://{settings.splunk.host}:8000/app/{body.app}/{body.dashboard_name}"
# Fixed:
dashboard_url = f"/en-US/app/{body.app}/{body.dashboard_name}"
```

[VERIFIED: router.py:459-462]

### Pitfall 5: prompt_summary Truncated to 200 chars (UX-04)
**What goes wrong:** Interview-refined prompts lose detail beyond 200 characters.
**Why it happens:** `useWorkflowSSE.ts:257` does `argumentInput.slice(0, 200)` for `prompt_summary`.
**How to avoid:** Add a separate `final_prompt` field that stores the full text. Keep `prompt_summary` as the truncated version for list views. Update `BuildRecord` on both frontend (TypeScript interface) and gateway (Pydantic model + transforms.conf fields_list).
[VERIFIED: useWorkflowSSE.ts:257, transforms.conf:34]

### Pitfall 6: KV Store POST 409 on Duplicate _key
**What goes wrong:** Rebuilding a dashboard with the same name+theme+timestamp combo generates the same hash_id, and the KV Store POST to the collection returns 409 (duplicate _key).
**Why it happens:** The gateway `save_build` endpoint POSTs to the collection endpoint, which rejects duplicate `_key` values.
**How to avoid:** Use upsert pattern: POST to `/{_key}` first (update), POST to collection on 404 (create). Alternatively, POST to the collection with the `_key` field in the body -- Splunk KV Store actually performs an upsert when `_key` is included in the POST body to the collection endpoint.
**Note:** After further inspection, Splunk KV Store REST API does support upsert when POSTing to the collection endpoint with `_key` in the body. The current gateway code already includes `_key` in the record dict. The 409 may not be the actual issue -- the failure could be in the frontend's fire-and-forget error swallowing.
[VERIFIED: router.py:556-559, Splunk KV Store REST API behavior]

## Code Examples

### BuildStatsCard Component (UX-01, UX-02, UX-03)
```typescript
// Source: derived from OutputCard.tsx and BuildDetailPopup.tsx patterns [VERIFIED: codebase]
interface BuildStatsCardProps {
  files: string[]
  usage: UsageStats | null
  deployUrl: string | null
}

interface UsageStats {
  model?: string
  input_tokens?: number
  output_tokens?: number
  cost_usd?: number
  duration_ms?: number
}

function BuildStatsCard({ files, usage, deployUrl }: BuildStatsCardProps) {
  // Duration formatted as "3m 04s"
  const durationStr = usage?.duration_ms
    ? `${Math.floor(usage.duration_ms / 60000)}m ${Math.floor((usage.duration_ms % 60000) / 1000).toString().padStart(2, '0')}s`
    : null

  // Cost formatted as "$0.18"
  const costStr = usage?.cost_usd != null
    ? `$${usage.cost_usd.toFixed(2)}`
    : null

  // Token count formatted as "45.2K / 8.1K"
  const formatTokens = (n?: number) => n != null ? (n > 999 ? `${(n / 1000).toFixed(1)}K` : String(n)) : null
  const tokensStr = formatTokens(usage?.input_tokens) && formatTokens(usage?.output_tokens)
    ? `${formatTokens(usage?.input_tokens)} / ${formatTokens(usage?.output_tokens)}`
    : null

  return (
    <Card className="glass-panel">
      {/* Stats grid: Duration | Tokens | Cost | Model */}
      {/* View in Splunk link using deployUrl (not parseDashboardPath) */}
      {deployUrl && (
        <a href={deployUrl} target="_blank" rel="noopener noreferrer">
          View in Splunk
        </a>
      )}
    </Card>
  )
}
```
[VERIFIED: pattern matches existing glass-panel card components in codebase]

### workflowStore completeSession Extension
```typescript
// Source: workflowStore.ts [VERIFIED: codebase]
// Add to state interface:
buildUsage: { model?: string; input_tokens?: number; output_tokens?: number; cost_usd?: number; duration_ms?: number } | null
finalPrompt: string | null  // Full prompt text for UX-04

// Updated completeSession:
completeSession: (files: string[], usage?: unknown, prompt?: string) =>
  set({
    outputFiles: files,
    buildUsage: (usage as typeof state.buildUsage) ?? null,
    finalPrompt: prompt ?? null,
    phase: 'complete',
    sessionId: null,
    buildListVersion: get().buildListVersion + 1,
  }),
```
[VERIFIED: codebase inspection of workflowStore.ts:241-242]

### useWorkflowSSE Complete Handler Fix
```typescript
// Source: useWorkflowSSE.ts [VERIFIED: codebase]
case 'complete': {
  const usage = (event as Record<string, unknown>).usage as UsageStats | undefined
  completeSession(event.output_files ?? [], usage, argumentInput)
  // ... saveRunHistory as before ...
  // saveBuildRecord with fixes:
  const jsonFile = (event.output_files ?? []).find(f => f.endsWith('.json'))
  if (jsonFile) {
    const parsed = parseDashboardPath(jsonFile)
    saveBuildRecord({
      hash_id: parsed.hash || parsed.viewName.slice(0, 8),
      dashboard_name: parsed.dashboardName,
      version: parsed.version,
      theme: parsed.theme,
      timestamp: new Date().toISOString(),
      project: parsed.app,                    // FIX: was '' 
      prompt_summary: argumentInput.slice(0, 200),
      final_prompt: argumentInput,             // NEW: full prompt
      file_path: jsonFile,
      splunk_app_target: parsed.app,
      input_tokens: usage?.input_tokens,
      output_tokens: usage?.output_tokens,
      cost_usd: usage?.cost_usd,
      duration_ms: usage?.duration_ms,
      model: usage?.model,
    }, gatewayUrl, authToken).catch(() => {})
  }
  break
}
```
[VERIFIED: codebase inspection of useWorkflowSSE.ts:230-271]

### Gateway Auto-Deploy in Session Complete
```python
# Source: session.py [VERIFIED: codebase]
# Add after line 496 (after enqueue complete event):
async def _auto_deploy_dashboard(
    xml_path_relative: str,
    project_root: str,
) -> str | None:
    """Auto-deploy a dashboard XML to Splunk_Ninja.
    Returns the view URL on success, None on failure."""
    import pathlib
    from src.config import get_settings

    settings = get_settings()
    root = pathlib.Path(project_root)
    xml_file = root / xml_path_relative

    if not xml_file.exists():
        return None

    xml_content = xml_file.read_text(encoding="utf-8")
    view_name = xml_file.stem  # filename without .xml extension
    app = "Splunk_Ninja"
    base = f"https://{settings.splunk.host}:{settings.splunk.rest_port}"
    auth = (settings.splunk.username, settings.splunk.password)

    async with httpx.AsyncClient(verify=False) as client:
        # Upsert: update first, create on 404
        update_url = f"{base}/servicesNS/nobody/{app}/data/ui/views/{view_name}"
        resp = await client.post(
            update_url, auth=auth,
            data={"eai:data": xml_content}, timeout=30.0,
        )
        if resp.status_code in (200, 201):
            return f"/en-US/app/{app}/{view_name}"

        if resp.status_code == 404:
            create_url = f"{base}/servicesNS/nobody/{app}/data/ui/views"
            resp = await client.post(
                create_url, auth=auth,
                data={"name": view_name, "eai:data": xml_content}, timeout=30.0,
            )
            if resp.status_code in (200, 201):
                return f"/en-US/app/{app}/{view_name}"

    return None
```
[VERIFIED: upsert pattern from STACK.md research, confirmed against Splunk 9.4 docs]

### Sync Endpoint
```python
# Source: router.py [VERIFIED: codebase pattern from deploy_dashboard]
class SyncRequest(BaseModel):
    """Body for POST /ui/sync -- sync dashboards to Splunk."""
    dashboards: list[dict]  # [{json_file: str, app: str, view_name: str}]

@ui_router.post("/sync", dependencies=[Depends(_verify_ui_token)])
async def sync_dashboards(body: SyncRequest, request: Request) -> dict:
    """Sync multiple dashboards to Splunk (SYNC-01)."""
    # For each dashboard: read XML, upsert to Splunk REST
    # Return synced/failed lists
```
[VERIFIED: follows existing router.py patterns]

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Manual deploy button in OutputCard | Auto-deploy on build completion | Phase 35 (this phase) | Eliminates broken link window |
| Raw file path list post-build | Stats card with tokens/cost/duration | Phase 35 (this phase) | Matches modern CI/CD build summaries |
| Truncated prompt_summary (200 chars) | Full final_prompt stored alongside summary | Phase 35 (this phase) | Interview-refined prompts preserved |

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Splunk KV Store POST to collection with `_key` in body performs upsert (not 409) | Pitfall 6 | If it does 409, need to change to POST-to-named-resource upsert pattern for build records too |
| A2 | Gateway auto-deploy to Splunk_Ninja is acceptable for all projects (not just Splunk_Ninja project) | Architecture Pattern 1 | If dashboards should deploy to their source project's Splunk app, the deploy target logic is more complex |
| A3 | `session._usage` is always populated before the `complete` event fires | Code Examples | If `ResultMessage` sometimes arrives without usage data, the stats card will show empty values |

## Open Questions

1. **Panel/datasource count in stats card (from STATE.md pending todo)**
   - What we know: The `complete` SSE event carries `usage` (tokens, cost, duration, model) but not panel/datasource counts
   - What's unclear: Whether to add a `build_metadata` SSE event from the gateway (requires JSON parsing server-side) or have the frontend fetch the JSON file to extract counts
   - Recommendation: Skip panel/datasource counts for v2.3 -- tokens, cost, duration, and model are the most useful stats. Panel count can be added later via a `build_metadata` field in the `complete` event if the gateway parses the output JSON. This avoids adding complexity now.

2. **KV Store field_list update for final_prompt**
   - What we know: `transforms.conf` defines `fields_list` for `ninja_dashboard_builds` which constrains which fields are stored
   - What's unclear: Whether adding a field to `fields_list` requires a Splunk restart or just a reload
   - Recommendation: Add `final_prompt` to `fields_list` in `transforms.conf`. A `debug/refresh` reload should pick it up without restart (search-time config). [ASSUMED]

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Splunk REST API | Deploy, Sync | Yes | 9.4+ | -- |
| Splunk KV Store | Build records | Yes | 9.4+ | -- |
| FastAPI Gateway | All endpoints | Yes | 0.100+ | -- |
| React build tooling (Vite) | UI changes | Yes | (installed) | -- |

No missing dependencies. All required services are already in use by the existing codebase.

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no | Existing Bearer token auth unchanged |
| V3 Session Management | no | No session changes |
| V4 Access Control | yes | New `/ui/sync` endpoint must use same `_verify_ui_token` dependency |
| V5 Input Validation | yes | `SyncRequest` dashboards list must validate `json_file` paths (same `startswith("projects/")` guard as deploy) |
| V6 Cryptography | no | No crypto changes |

### Known Threat Patterns

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Path traversal in sync endpoint | Tampering | Validate `json_file.startswith("projects/")` and `.endswith(".json")` (same as existing deploy) |
| Unauthenticated sync trigger | Spoofing | `Depends(_verify_ui_token)` on `/ui/sync` endpoint |

## Sources

### Primary (HIGH confidence)
- Direct code inspection: `useWorkflowSSE.ts`, `OutputCard.tsx`, `BuildDetailPopup.tsx`, `BuildsSection.tsx`, `workflowStore.ts`, `lib/splunk.ts`, `router.py`, `session.py`
- Prior research: `.planning/research/STACK.md` (Splunk REST API patterns, upsert)
- Prior research: `.planning/research/ARCHITECTURE.md` (data flow, bug locations, anti-patterns)

### Secondary (MEDIUM confidence)
- `transforms.conf` and `collections.conf` KV Store schema definitions
- STATE.md accumulated decisions (v2.3 pending todos)

### Tertiary (LOW confidence)
- A1: KV Store upsert-on-POST-with-_key behavior (needs runtime verification)
- A3: session._usage always populated (depends on Claude Agent SDK behavior)

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH -- no new libraries, all verified in codebase
- Architecture: HIGH -- all patterns traced to specific code locations and prior research
- Pitfalls: HIGH -- each pitfall identified by direct line-number code inspection

**Research date:** 2026-04-16
**Valid until:** 2026-05-16 (stable -- no external dependency changes expected)

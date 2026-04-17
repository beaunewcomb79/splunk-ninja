# Phase 43: Build List Sync - Research

**Researched:** 2026-04-17
**Domain:** FastAPI SSE gateway + React/Zustand state sync + Splunk REST API deploy
**Confidence:** HIGH

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
None — this is an infrastructure phase. All implementation is Claude's discretion.

### Claude's Discretion
All implementation choices are at Claude's discretion. Key constraints carried from STATE.md:
- Current `_startup_sync` in `agent-gateway/src/main.py` only runs on gateway start — extend to fire on every build completion
- `GET /ui/builds` in `agent-gateway/src/ui/router.py` already merges Splunk views with KV Store — preserve this pattern, don't replace
- Deploy should be integrated into the build pipeline, not a separate manual step

### Deferred Ideas (OUT OF SCOPE)
None.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| SYNC-01 | Every completed dashboard build is automatically deployed as a Splunk view in the Splunk_Ninja app (XML copied to `local/data/ui/views`, permissions fixed, views reloaded) | `_auto_deploy_to_splunk` already does REST upsert in `session.py:415–473` but is **missing** permission fix + `_reload` call — extend it (see Architecture Pattern 1) |
| SYNC-02 | A newly completed build appears in the builds list within 2 seconds without requiring a page refresh | `workflowStore.buildListVersion` counter already bumps on `completeSession` (`workflowStore.ts:271`), which triggers `BuildsSection.tsx:75` refetch — the mechanism exists; verify it fires reliably and add a fallback SSE `builds_updated` event if the complete event is dropped (see Architecture Pattern 2) |
| SYNC-03 | The builds list fetch merges Splunk view registry with KV Store metadata — any view in the app is represented | `get_builds` endpoint at `router.py:599–758` already implements the three-source merge (Splunk views → KV Store enrichment → filesystem JSON fallback) — verify the merge is complete and the unit does not filter out views lacking a KV record (see Pitfall 5) |
</phase_requirements>

## Summary

This phase closes the last-mile gap between the dashboard build pipeline and the live Dashboards list. Much of the plumbing already exists from Phase 35: `_auto_deploy_to_splunk` upserts XML via Splunk REST after a build completes, `deploy_url` rides along in the `complete` SSE event, the frontend bumps `buildListVersion` on `completeSession`, and `GET /ui/builds` merges the Splunk view registry with KV Store metadata and with filesystem JSON files.

The **three remaining gaps** that cause SYNC-01/02/03 to fail in practice:

1. **Permissions gap (SYNC-01):** `_auto_deploy_to_splunk` POSTs XML via REST API which creates the file as `-rw------- root:root`. This makes the file group-unreadable by the `splunk` daemon user only until a subsequent gateway restart runs `_startup_sync`'s batch `chmod/chown` pass. Verified by `ls -la /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/` showing `internal-events-dashboard--splunk-classic--v1.xml -rw------- 1 root root` while every other XML is `-rw-r--r-- root:splunk`. The auto-deploy path must fix permissions per-file.
2. **Reload gap (SYNC-01):** `_auto_deploy_to_splunk` does not POST `_reload` after the deploy. REST-created views usually register immediately (Splunk picks them up from the underlying EAI handler on write) but `_startup_sync` calls `_reload` defensively — the per-build path should too, to match the restart-free expectation stated in the success criteria.
3. **Observation gap (SYNC-02):** `BuildsSection` refetches when `buildListVersion` bumps, and `buildListVersion` bumps in `completeSession` which is called from the SSE `complete` handler. The mechanism works, BUT: there is no server-side audit that the deploy succeeded before the UI treats the build as "complete + listed" — failures in `_auto_deploy_to_splunk` are logged only at warning level and return `None`, leaving the UI in an ambiguous state.

**Primary recommendation:** Refactor `_auto_deploy_to_splunk` into a single post-build step that (a) writes the XML, (b) fixes permissions via `sudo chmod/chown`, (c) calls the views `_reload` endpoint, and (d) emits a dedicated `deploy_complete` SSE event the frontend can listen to. Keep `_startup_sync` for cold-start backfill of dashboards that existed before the gateway came online. Preserve the existing three-source merge in `get_builds`; add a lightweight server-side assertion that `get_builds` rows correspond to files in `projects/` OR views in Splunk (both paths satisfy SYNC-03).

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| FastAPI | 0.100+ [VERIFIED: agent-gateway/pyproject.toml] | SSE + REST routing | Already the gateway framework — no new deps needed |
| httpx | 0.25+ [VERIFIED: agent-gateway/pyproject.toml] | Async REST client to Splunk | Already used in `_auto_deploy_to_splunk` and `_startup_sync` |
| Zustand | (frontend, installed) [VERIFIED: `BuildsSection.tsx` imports `useWorkflowStore`] | Reactive state for `buildListVersion` counter | Already used — monotonic counter pattern in place |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| Python `subprocess` | stdlib | `sudo chmod`/`chown`/`cp` for file permission fix | Gateway runs as `ec2-user`, Splunk files owned by `root:splunk` — matches existing pattern in `_startup_sync` (`main.py:187–200`) |
| Python `asyncio` | stdlib | Fire-and-forget task creation for non-blocking side effects | Already used by `_hec_write_hook` pattern; SSE `_reload` call must not block `complete` event emission beyond 2s |
| EventSource (browser) | native | SSE consumer in `useWorkflowSSE.ts` | Already wired — extend switch to handle a new `deploy_complete` event type if we emit one |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Gateway-side auto-deploy in `_route_sdk_message` | Frontend POSTs `/ui/deploy` after `complete` event | Frontend-driven is simpler but unreliable: if the user closes the browser tab before the POST fires the dashboard never lands in Splunk. Gateway-side is strictly better and already in place. [CITED: `.planning/phases/35-build-ux-fixes-sync/35-RESEARCH.md:85–87`] |
| Polling `/ui/builds` every 2s while `pageState === 'grid'` | Event-driven refetch via `buildListVersion` bump | Polling wastes REST calls and still has up-to-2s latency; event-driven is already wired and deterministic |
| Running `scripts/deploy-dashboard.sh` as a subprocess | In-process `httpx.POST` upsert | Shell script depends on `SPLUNK_APP` / `SPLUNK_USERNAME` env var mismatches (flagged in Phase 35 Pitfall 7) — in-process call is already used |

**Installation:** None — all dependencies already in the gateway.

**Version verification:** No new packages. Existing versions verified via `cat agent-gateway/pyproject.toml` on 2026-04-17.

## Project Constraints (from CLAUDE.md)

The following project directives apply to this phase:

- **Reload over restart (MANDATORY):** Use the views `_reload` endpoint (`/servicesNS/nobody/Splunk_Ninja/data/ui/views/_reload`) after deploying a view. Never trigger a full `splunk restart`. [CLAUDE.md § Configuration Reload vs Restart]
- **Permissions standard:** Views in `/opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/` must be `root:splunk` with `g+r` at minimum. The REST API creates files as `root:root` with mode `600` — a `sudo chown root:splunk` + `sudo chmod a+r` pass is required. [CLAUDE.md § Deployment — filesystem copy pattern]
- **ID naming + output convention:** Dashboard filenames follow `<name>--<theme>--v<N>.xml`. View names in Splunk match the filename stem (no extension). The existing `_auto_deploy_to_splunk` already uses `full_path.stem` as the view name. [CLAUDE.md § Output Files]
- **REST auth pattern:** Use `(settings.splunk.username, settings.splunk.password)` with `verify=False` on `httpx.AsyncClient`. Follow the upsert pattern (POST to named resource first, fall back to POST to collection on 404). [CLAUDE.md § Deployment]
- **Nav management (conditional):** Dashboards built via `dash:studio:create` do NOT become the default view — they go into the list. The `splunk_health_command_center` is already the default per prior phases. Do NOT touch nav default for build-list-sync.
- **GSD workflow enforcement:** All edits flow through a GSD command; no direct file edits. This phase runs under `/gsd-execute-phase`. [CLAUDE.md § GSD Workflow Enforcement]

## Architecture Patterns

### Recommended Project Structure (no new files)

```
agent-gateway/src/ui/
├── session.py        # MODIFY: _auto_deploy_to_splunk — add perm fix + _reload + deploy_complete event
├── router.py         # VERIFY: get_builds already merges 3 sources — no changes expected
└── (no new modules)

apps_source/Splunk_Ninja/ui-src/src/
├── hooks/useWorkflowSSE.ts       # MODIFY (optional): handle deploy_complete event → bump buildListVersion early
├── stores/workflowStore.ts        # OPTIONAL: expose bumpBuildListVersion() action for use from SSE handler
└── components/dashboard/BuildsSection.tsx  # VERIFY: useEffect deps already include buildListVersion
```

### Pattern 1: Server-side post-build deploy (SYNC-01)

**What:** Inside `_auto_deploy_to_splunk`, after the REST upsert succeeds, fix filesystem permissions and reload the views endpoint.

**When to use:** Every time a `ResultMessage` arrives in `_route_sdk_message` with XML output files.

**Example (add to `agent-gateway/src/ui/session.py` `_auto_deploy_to_splunk`):**

```python
# After the REST upsert succeeds (after the `return f"/en-US/app/{app}/{view_name}"` lines),
# but before returning, fire-and-forget the permission fix + reload:

# 1. Fix permissions (views REST API creates 600 root:root — splunkd needs g+r)
import subprocess
view_file = f"/opt/splunk/etc/apps/{app}/local/data/ui/views/{view_name}.xml"
try:
    subprocess.run(
        ["sudo", "chown", "root:splunk", view_file],
        capture_output=True, timeout=5, check=False,
    )
    subprocess.run(
        ["sudo", "chmod", "644", view_file],
        capture_output=True, timeout=5, check=False,
    )
except Exception:
    logger.warning("Permission fix failed for %s — dashboard may not render in browser", view_file)

# 2. Reload views (no restart needed)
try:
    await client.post(
        f"{base}/servicesNS/nobody/{app}/data/ui/views/_reload",
        auth=auth, timeout=10.0,
    )
except Exception:
    logger.debug("Views reload failed — view may take up to a minute to appear")
```

Source pattern: `agent-gateway/src/main.py:181–225` (`_startup_sync`). [VERIFIED: codebase read]

### Pattern 2: Frontend reactive refetch on build completion (SYNC-02)

**What:** The monotonic `buildListVersion` counter in `workflowStore` is bumped inside `completeSession` and is a dependency of the `fetch` inside `BuildsSection`'s mount `useEffect`, causing an automatic refetch.

**When to use:** Already in use — this is the canonical way to trigger the builds list refresh. Phase 43 must verify it fires reliably and consider a second trigger on a new `deploy_complete` event if the deploy finishes after the `complete` event.

**Example (verify; already present in `workflowStore.ts:263–272`):**

```typescript
completeSession: (files, usage, finalPrompt, deployUrl) =>
  set((state) => ({
    outputFiles: files,
    buildUsage: usage ?? null,
    finalPrompt: finalPrompt ?? null,
    deployUrl: deployUrl ?? state.deployUrl,
    phase: 'complete',
    sessionId: null,
    buildListVersion: state.buildListVersion + 1, // <-- bump triggers BuildsSection refetch
  })),
```

And `BuildsSection.tsx:56–75`:

```typescript
useEffect(() => {
  setLoading(true)
  fetch(`${gatewayUrl}/ui/builds`, { headers: { Authorization: `Bearer ${authToken}` }, ... })
    .then((res) => (res.ok ? (res.json() as Promise<BuildRecord[]>) : []))
    .then((data) => setBuilds(Array.isArray(data) ? data : []))
    .finally(() => setLoading(false))
}, [gatewayUrl, authToken, buildListVersion])  // <-- bump triggers refetch
```

Source: [VERIFIED: `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` + `BuildsSection.tsx`]

### Pattern 3: Three-source merge for builds list (SYNC-03)

**What:** `GET /ui/builds` merges (a) the Splunk view registry, (b) the `ninja_dashboard_builds` KV Store collection, and (c) undeployed JSON files in `projects/*/dashboards/*.json`. Each row has a `needs_deploy` flag when the XML has not yet been pushed to Splunk.

**When to use:** Already in place — no changes expected. Phase 43 must verify:

- A deployed view with no KV record still shows up (Splunk view registry is primary).
- An undeployed JSON file still shows up with `needs_deploy: true` (filesystem fallback).
- KV metadata enriches but never gates inclusion.

**Example (already at `router.py:699–717`):**

```python
deployed_names = {v["dashboard_name"] for v in views}
if projects_dir.is_dir():
    for proj_child in sorted(projects_dir.iterdir()):
        dash_dir = proj_child / "dashboards"
        if not dash_dir.is_dir():
            continue
        for json_file in sorted(dash_dir.glob("*.json")):
            stem = json_file.stem
            if stem not in deployed_names:
                views.append({
                    "dashboard_name": stem,
                    "splunk_url": f"/en-US/app/Splunk_Ninja/{stem}",
                    "updated": "",
                    "label": stem,
                    "needs_deploy": True,
                    "file_path": f"projects/{proj_child.name}/dashboards/{json_file.name}",
                })
                deployed_names.add(stem)
```

Source: [VERIFIED: `agent-gateway/src/ui/router.py:599–758`]

### Anti-Patterns to Avoid

- **Full `splunk restart` after deploy:** Never. Use the `_reload` endpoint. Restart takes 30-60s and disrupts active searches. [CITED: CLAUDE.md § Configuration Reload vs Restart]
- **`| inputcsv` for lookups:** This reads from `$SPLUNK_HOME/var/run/splunk/csv/` not app lookups. Use `| inputlookup <file>.csv` with the `.csv` extension. [CITED: CLAUDE.md § Dropdown Lookup Optimization]
- **Shelling out to `deploy-dashboard.sh`:** Env var name mismatch (`SPLUNK_APP` vs in-process settings) flagged in Phase 35 — use in-process `httpx` upsert. [CITED: `.planning/phases/35-build-ux-fixes-sync/35-RESEARCH.md:162`]
- **Polling `/ui/builds` every N seconds:** Wastes REST calls and still has latency. Use the `buildListVersion` counter + event-driven refetch. [CITED: `.planning/phases/35-build-ux-fixes-sync/35-RESEARCH.md:162`]
- **Fetching builds list inside SSE event handler synchronously:** Blocks the SSE queue. Bump the Zustand counter and let the `useEffect` do the fetch — already the pattern in place.
- **Constructing Splunk URLs from file paths client-side:** Use the gateway-returned `deploy_url` field on the `complete` event — already wired. [CITED: Phase 35 Pitfall 4]

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Async HTTP to Splunk | `urllib` + threads | `httpx.AsyncClient(verify=False)` already imported in `session.py` | Matches existing codebase pattern; `verify=False` is required for the self-signed Splunk cert |
| Filesystem permission fix | Custom Python stat chown | `subprocess.run(["sudo", "chown", "root:splunk", f])` | Gateway runs as `ec2-user`; passwordless sudo verified (`sudo -l` shows `NOPASSWD: ALL`); this matches `_startup_sync` (`main.py:187–213`) |
| Monotonic counter for reactive refetch | Timestamps, random keys, polling | Existing `buildListVersion: number` in `workflowStore` | Already works; incrementing int is the canonical Zustand/React pattern |
| SSE replay on reconnect | Custom offset tracking | Existing `Last-Event-ID` header handler (`router.py:276–331`) | Already handles client reconnect gracefully |
| Upsert semantics for Splunk views | Custom "does this exist?" check | Update-first, create-on-404 pattern | Already used in `_auto_deploy_to_splunk` and `/ui/sync` |

**Key insight:** 90% of this phase is verification + filling two specific gaps (permissions, reload). The existing architecture — SSE for completion signal, Zustand counter for reactive refetch, 3-source merge for list endpoint — is already sound.

## Runtime State Inventory

| Category | Items Found | Action Required |
|----------|-------------|------------------|
| Stored data | KV Store `ninja_dashboard_builds` holds build metadata keyed by `hash_id` (`router.py:761–798`). Gateway uses `SPLUNK_HOST`, `SPLUNK_USERNAME`, `SPLUNK_PASSWORD` from AWS SSM. | None — existing KV writes are unchanged. New deploys will create new records via existing `POST /ui/builds`. |
| Live service config | Splunk view registry at `/servicesNS/nobody/Splunk_Ninja/data/ui/views` — lives in Splunk's internal conf store, NOT in git. Current state: 10 views deployed (verified via `ls /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/`). One view (`internal-events-dashboard--splunk-classic--v1.xml`) has broken `root:root 600` perms from a prior REST-only deploy. | Phase 43's `_auto_deploy_to_splunk` fix + permission repair will heal existing broken views on next deploy through that path; no manual migration needed. |
| OS-registered state | None — gateway runs as a disowned `nohup` process launched from shell (no systemd unit, no pm2). | None. |
| Secrets/env vars | `SPLUNK_HEC_TOKEN` (aliased as `NINJA_HEC_TOKEN`), `SPLUNK_USERNAME`, `SPLUNK_PASSWORD`, `ANTHROPIC_API_KEY` — all read at gateway startup. | None — Phase 43 does not touch credentials. |
| Build artifacts | React UI bundle at `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` (compiled from `ui-src/`). If frontend changes are made (e.g., handling a new `deploy_complete` event), the bundle must be rebuilt. | If UI changes are made, `cd apps_source/Splunk_Ninja/ui-src && npm run build` — and call `https://<host>:8000/en-US/_bump` or follow CLAUDE.md static-asset refresh pattern. |

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3.11 | Gateway runtime (pyproject requires `>=3.11`) | ✓ | 3.11 (via `python3.11` in ps output) | — |
| httpx | Splunk REST calls | ✓ | 0.25+ (pyproject-pinned) | — |
| Splunk REST API (port 8089) | Views upsert + reload | ✓ (verified by existing `_startup_sync` success logs and current deployed views) | Splunk 9.4+ | — |
| `sudo` passwordless for `chown`/`chmod` | Per-file permission fix | ✓ (`sudo -l` shows `NOPASSWD: ALL` for `ec2-user`) | — | — |
| Write access to `/opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/` | File permission repair (via `sudo`) | ✓ (already used by `_startup_sync`) | dir mode 755, owned `root:splunk` | — |
| Splunk `ninja_dashboard_builds` KV collection | Build metadata enrichment | ✓ (verified by `get_builds` already querying it at `router.py:670–689`) | — | Endpoint degrades gracefully — KV failures do not remove views from the list |
| Splunk `data/ui/views/_reload` endpoint | Immediate view registration | ✓ (verified in `_startup_sync` at `main.py:219`) | — | — |

**Missing dependencies with no fallback:** None.

**Missing dependencies with fallback:** None.

## Common Pitfalls

### Pitfall 1: REST-deployed views have `root:root 600` permissions
**What goes wrong:** Dashboard appears in the REST API view list but returns 404 or blank page in the browser because `splunkd` (running as `splunk` user) cannot read the XML.
**Why it happens:** When the gateway POSTs to `/servicesNS/nobody/Splunk_Ninja/data/ui/views`, splunkd (as root via the embedded REST listener) writes the file owned by root with mode 600.
**How to avoid:** After every successful upsert, `sudo chown root:splunk <file>` + `sudo chmod a+r <file>` (or 644). Do not rely on `_startup_sync`'s batch repair — that only runs at gateway start.
**Warning signs:** `ls -la /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/` shows `-rw------- 1 root root` on a recently-deployed view (confirmed present for `internal-events-dashboard--splunk-classic--v1.xml` as of 2026-04-17).

### Pitfall 2: `complete` SSE event fires before deploy finishes
**What goes wrong:** Frontend bumps `buildListVersion`, refetches `/ui/builds`, but Splunk hasn't registered the new view yet (or the permission repair is still mid-sudo), so the row is missing.
**Why it happens:** `_auto_deploy_to_splunk` is `await`ed before the `complete` event is enqueued, so this is **only a risk if** we move the deploy to a fire-and-forget task. Current code awaits → safe. Do NOT refactor to fire-and-forget.
**How to avoid:** Keep the `await _auto_deploy_to_splunk(...)` ordering before the `_enqueue_event(session, "complete", ...)` call. The additional permission + reload logic added in Pattern 1 must also complete before the `complete` event.
**Warning signs:** First fetch after a build shows `needs_deploy: true` for the new dashboard — indicates deploy hadn't finished.

### Pitfall 3: Sudo timeout / failure blocks the deploy path
**What goes wrong:** If `sudo chown` hangs (e.g., password prompt due to misconfigured sudoers), the entire `_route_sdk_message` handler stalls and no `complete` event is ever emitted.
**Why it happens:** Subprocess calls are synchronous within the async handler; a 60-second sudo timeout = 60-second SSE stall.
**How to avoid:** Use `subprocess.run(..., timeout=5, check=False)` exactly as `_startup_sync` does. Swallow non-zero exit codes with a warning log. Never `check=True` here.
**Warning signs:** Gateway logs show `subprocess.CalledProcessError` followed by SSE stream timeout on the client.

### Pitfall 4: Multiple XML files in one build output
**What goes wrong:** An update workflow can regenerate several XMLs (e.g., old + new theme). The current code deploys all of them but returns only the first successful URL — the frontend then shows only one build in the list, but the refetch of `/ui/builds` via `buildListVersion` picks them all up on the next render.
**Why it happens:** `session.output_files = _FILE_PATH_RE.findall(result_text)` collects multiple paths; `_auto_deploy_to_splunk` is called in a loop; `deploy_url` keeps the first successful result only.
**How to avoid:** This behavior is correct. Do not change it. Just confirm every XML gets the perm fix + reload, not just the first one.
**Warning signs:** Only some XMLs have correct permissions after a multi-output build — indicates the perm fix was scoped to the first file only.

### Pitfall 5: `get_builds` filtering out views lacking `rootNode: "dashboard"`
**What goes wrong:** A newly-deployed dashboard doesn't appear in the list because its `rootNode` content field is missing or wrong (e.g., Simple XML vs Dashboard Studio).
**Why it happens:** `router.py:658` filters: `if root_node != "dashboard" or name in _BUILTIN: continue`. Dashboard Studio views have `rootNode: "dashboard"`; Simple XML views have `<dashboard>` or `<form>` as root. The filter correctly excludes built-ins but may silently drop non-Studio dashboards.
**How to avoid:** For SYNC-03, confirm Dashboard Studio is the only build target (it is — `CLAUDE.md § Dashboard Lifecycle` confirms only Studio). If Simple XML support is ever added, broaden the filter.
**Warning signs:** A deployed view exists at `http://<splunk>/app/Splunk_Ninja/<name>` but does not appear in `GET /ui/builds`.

### Pitfall 6: Gateway not restarted after code change
**What goes wrong:** `_auto_deploy_to_splunk` changes don't take effect because uvicorn is running stale code.
**Why it happens:** Gateway is launched via `nohup python3.11 -m uvicorn src.main:app` — no auto-reload in production mode.
**How to avoid:** Kill the running uvicorn PID (1498389 per current `ps`) and relaunch using the same shell incantation from CLAUDE.md memory `feedback_gateway_startup.md`.
**Warning signs:** After deploy, permissions are still `root:root 600` → old code is running.

### Pitfall 7: `completeSession` not called due to early `error` event
**What goes wrong:** An intermittent agent failure fires the `error` event path, which calls `failSession` (no `buildListVersion` bump), so even if a partial XML was produced and deployed, the list doesn't refresh.
**Why it happens:** The `error` branch at `useWorkflowSSE.ts:321–341` never bumps `buildListVersion`.
**How to avoid:** Consider also bumping `buildListVersion` in `failSession` when `outputFiles.length > 0` — OR emit a separate gateway-side `deploy_complete` event independent of the session's success/fail status that the frontend reacts to.
**Warning signs:** Build fails near the end but a valid XML was written; dashboard appears in Splunk but not in the list until the user navigates away and back.

## Code Examples

### Example 1: Extend `_auto_deploy_to_splunk` with permission fix + reload

```python
# agent-gateway/src/ui/session.py — modify _auto_deploy_to_splunk (lines 415–473)

async def _auto_deploy_to_splunk(xml_path_relative: str, project_root: str) -> str | None:
    """Deploy XML to Splunk_Ninja via REST upsert, then fix perms and reload views."""
    import subprocess

    try:
        full_path = pathlib.Path(project_root) / xml_path_relative
        if not full_path.exists():
            logger.warning("Auto-deploy: XML file not found: %s", full_path)
            return None

        xml_content = full_path.read_text(encoding="utf-8")
        view_name = full_path.stem
        app = "Splunk_Ninja"

        settings = get_settings()
        base = f"https://{settings.splunk.host}:{settings.splunk.rest_port}"
        auth = (settings.splunk.username, settings.splunk.password)

        deployed = False
        async with httpx.AsyncClient(verify=False) as client:
            # --- upsert unchanged ---
            update_url = f"{base}/servicesNS/nobody/{app}/data/ui/views/{view_name}"
            resp = await client.post(update_url, auth=auth,
                                     data={"eai:data": xml_content}, timeout=30.0)
            if resp.status_code in (200, 201):
                deployed = True
            elif resp.status_code == 404:
                create_url = f"{base}/servicesNS/nobody/{app}/data/ui/views"
                resp = await client.post(create_url, auth=auth,
                                         data={"name": view_name, "eai:data": xml_content},
                                         timeout=30.0)
                if resp.status_code in (200, 201):
                    deployed = True

            if not deployed:
                logger.warning("Auto-deploy: Splunk REST returned %d for view %s",
                               resp.status_code, view_name)
                return None

            # --- NEW: permission fix (SYNC-01) ---
            view_file = f"/opt/splunk/etc/apps/{app}/local/data/ui/views/{view_name}.xml"
            try:
                subprocess.run(["sudo", "chown", "root:splunk", view_file],
                               capture_output=True, timeout=5, check=False)
                subprocess.run(["sudo", "chmod", "644", view_file],
                               capture_output=True, timeout=5, check=False)
            except Exception:
                logger.warning("Permission fix failed for %s", view_file)

            # --- NEW: views reload (SYNC-01) ---
            try:
                await client.post(
                    f"{base}/servicesNS/nobody/{app}/data/ui/views/_reload",
                    auth=auth, timeout=10.0,
                )
            except Exception:
                logger.debug("Views reload failed — view may take up to a minute to appear")

            logger.info("Auto-deploy: deployed + repaired view %s in %s", view_name, app)
            return f"/en-US/app/{app}/{view_name}"

    except Exception:
        logger.warning("Auto-deploy failed for %s", xml_path_relative, exc_info=True)
        return None
```

Source pattern: `agent-gateway/src/main.py:181–225` (existing `_startup_sync`). [VERIFIED: codebase read]

### Example 2: Optional — emit explicit `deploy_complete` SSE event

```python
# In _route_sdk_message where ResultMessage is handled (session.py:680–704),
# after the loop over xml_files, enqueue a dedicated deploy event the frontend
# can react to independently of the complete event:

for xml_file in xml_files:
    url = await _auto_deploy_to_splunk(xml_file, project_root)
    if url:
        await _enqueue_event(session, "deploy_complete", {
            "view_name": pathlib.Path(xml_file).stem,
            "deploy_url": url,
            "file_path": xml_file,
        })
        if deploy_url is None:
            deploy_url = url
```

Then in `useWorkflowSSE.ts` switch (around line 255–262), add a case:

```typescript
case 'deploy_complete':
  // bump build list early — user sees new build in the list even before
  // the `complete` event arrives (covers multi-XML builds)
  useWorkflowStore.getState().bumpBuildListVersion()
  break
```

And expose a `bumpBuildListVersion` action on `workflowStore`:

```typescript
// in workflowStore.ts
bumpBuildListVersion: () => set((s) => ({ buildListVersion: s.buildListVersion + 1 })),
```

This is **optional** — the existing `complete`-driven bump already satisfies SYNC-02 for single-XML builds. Use only if multi-XML or late-deploy cases show lag.

### Example 3: Verify `get_builds` three-source merge (SYNC-03, verification only — no code change)

```bash
# From the gateway host, confirm a deployed view with no KV record shows up:
curl -sk -u "$SPLUNK_USERNAME:$SPLUNK_PASSWORD" \
  https://localhost:8089/servicesNS/nobody/Splunk_Ninja/data/ui/views \
  -d output_mode=json -d count=200 -d search="isDashboard=1 AND isVisible=1" \
  | python3 -c "import json,sys; d=json.load(sys.stdin); \
                print([e['name'] for e in d['entry'] if e['content']['rootNode']=='dashboard'])"

# Then curl the gateway:
curl -sk http://localhost:8443/ui/builds \
  -H "Authorization: Bearer $GATEWAY_TOKEN" \
  | python3 -c "import json,sys; print([r['view_name'] for r in json.load(sys.stdin)])"

# The two lists should match (modulo filesystem-only entries with needs_deploy=true).
```

Source: [VERIFIED: `CLAUDE.md § MCP Data Discovery` pattern adapted]

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Manual `scripts/deploy-dashboard.sh` invocation after build | In-process `_auto_deploy_to_splunk` in `session.py` | Phase 35 (commit `7945be4`) | Removes manual deploy step; gateway becomes the single source of truth for deploys |
| Frontend polls `/ui/builds` every N seconds | Reactive `buildListVersion` counter triggers refetch on `completeSession` | Phase 35 (commit `c9f5999`) | Eliminates wasted REST calls; sub-second list refresh |
| KV Store as primary source for builds list | Splunk view registry as primary, KV as enrichment | Phase 35 (abe662d) | Views deployed outside the UI (e.g., via `sudo cp`) still appear in the list |

**Deprecated / outdated:**
- `POST /ui/sync` with explicit dashboard list — supplanted by auto-deploy on complete. Still exists in `router.py:492–556` for backfill scenarios but should not be called from the happy-path UI. [VERIFIED: `router.py` + `BuildsSection.tsx` doesn't call it]
- `_startup_sync` as the *only* deploy path — now it's a cold-start backfill only. Per-build deploys go through `_auto_deploy_to_splunk`. [VERIFIED: `main.py:141–227`]

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `sudo chown root:splunk` + `sudo chmod 644` on the view file is sufficient for splunkd to serve the dashboard (no ACL or SELinux context required) | Pattern 1 | If SELinux is enforcing or xattrs matter, the view would still 404 — verified workaround in existing XMLs which are all `root:splunk 644` and serve correctly |
| A2 | `POST /servicesNS/nobody/Splunk_Ninja/data/ui/views/_reload` correctly re-registers newly-deployed views even when called from an auth'd httpx session | Pattern 1 | This matches existing `_startup_sync` pattern which is known to work; if the reload is silently failing post-REST-create, the view would appear only after a splunkd restart — acceptable fallback |
| A3 | The one-in-loop awaited `await _auto_deploy_to_splunk(...)` per XML adds <500ms per XML (REST upsert + chown + chmod + reload all local) | Pitfall 2 | If per-XML takes >1s, a 3-XML build hits SYNC-02's 2-second budget — recommendation is to keep the permission fix + reload inside the loop; if latency budget is tight, move the perm fix to a fire-and-forget task |
| A4 | The current `rootNode == "dashboard"` filter in `get_builds` is correct for all builds this phase ships — no Simple XML output | Pattern 3 / Pitfall 5 | Dashboard Studio is the only supported build target per CLAUDE.md, so this holds; if Simple XML is ever added, the filter must broaden |
| A5 | Passwordless sudo will remain configured for `ec2-user` (verified via `sudo -l` today) | Pitfall 3 | If sudo config changes, the per-file perm fix silently warns and leaves the view unreadable — the `check=False, timeout=5` guards against hangs but does not repair |
| A6 | The `buildListVersion` counter is only bumped on success (`completeSession`); errored builds that produced a valid XML still need the list to refresh | Pitfall 7 | Medium risk — user may see a "View in Splunk" link but no row in the list until they navigate away and back. Recommendation to emit `deploy_complete` or bump on error-with-outputs would close this |

## Open Questions (RESOLVED)

All open questions have been resolved during planning. Resolutions are inlined below.

1. **Should `deploy_complete` be emitted even when the agent reported overall error but partial XML output exists?**
   - What we know: `_route_sdk_message`'s `message.is_error` path doesn't run the auto-deploy loop — it only runs in the success branch (`session.py:675–692`).
   - What's unclear: Whether a partial-success build (XML written but agent timed out) should still deploy.
   - Recommendation: Defer — safer to leave the current gating in place. Partial XMLs can be surfaced in the builds list via the filesystem fallback in `get_builds` with `needs_deploy: true`.
   - **RESOLVED:** Keep the current gating — auto-deploy only runs in the success branch, no `deploy_complete` on error. The filesystem fallback in `get_builds` surfaces partial XMLs as `needs_deploy: true` rows, which is sufficient. Pitfall 7 (error-with-XML-output refresh) is addressed separately by Plan 02's frontend `deploy_complete` handler + `bumpBuildListVersion` action — so even if a future phase decides to emit `deploy_complete` on partial-success error paths, the UI wiring already supports it.

2. **Should the frontend expose a "deploy now" button for `needs_deploy: true` rows?**
   - What we know: `BuildsSection.tsx:288-289` already has a `Deploy` action button but it is `enabled: false` currently.
   - What's unclear: Whether enabling it is in scope for this phase or deferred.
   - Recommendation: Out of scope. Phase 43 only needs SYNC-01/02/03; manual re-deploy is a polish item — track as a phase-44+ idea.
   - **RESOLVED:** Out of scope for Phase 43. The `Deploy` button remains `enabled: false` — SYNC-01/02/03 do not require manual re-deploy since auto-deploy runs on every successful build. Track enabling the button as a future polish item (phase 44+).

3. **Are multi-XML builds common enough to justify the optional `deploy_complete` SSE event?**
   - What we know: Theme re-application and update flows can generate 2+ XMLs; review flows do not.
   - What's unclear: Real-world frequency.
   - Recommendation: Skip the optional event for v1; add if Phase 43 verification shows missing rows after multi-XML builds.
   - **RESOLVED:** Implement the `deploy_complete` event (overriding the "skip for v1" recommendation). Rationale: (a) closes Pitfall 7 — if a build errors after emitting partial XMLs, the event gives the frontend an independent refresh trigger that doesn't depend on `completeSession`; (b) provides a clean extension point for multi-XML builds without requiring a follow-up phase to wire it in retroactively; (c) implementation cost is low (one `_enqueue_event` call in session.py + one switch case + one Zustand action) compared to the cost of a dedicated phase 44 later. The research's caution was reasonable but the planning review concluded the benefits outweigh the minimal added surface area.

## Sources

### Primary (HIGH confidence)
- `/opt/projects/splunk-ninja/agent-gateway/src/main.py:141–227` — `_startup_sync` — canonical pattern for chown/chmod/_reload via sudo [VERIFIED: codebase read]
- `/opt/projects/splunk-ninja/agent-gateway/src/ui/session.py:415–473` — current `_auto_deploy_to_splunk` [VERIFIED: codebase read]
- `/opt/projects/splunk-ninja/agent-gateway/src/ui/session.py:680–704` — how auto-deploy is wired to `ResultMessage` handling [VERIFIED]
- `/opt/projects/splunk-ninja/agent-gateway/src/ui/router.py:599–758` — `GET /ui/builds` three-source merge [VERIFIED]
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx:56–75` — reactive refetch on `buildListVersion` [VERIFIED]
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts:263–272` — `completeSession` bumping `buildListVersion` [VERIFIED]
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts:267–319` — SSE `complete` event handler [VERIFIED]
- `/opt/projects/splunk-ninja/CLAUDE.md` — deployment + reload conventions [VERIFIED: project instructions]
- Live Splunk filesystem state: `ls -la /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/` — confirmed broken permissions on one view [VERIFIED: direct fs inspection 2026-04-17]
- `sudo -l` — confirmed `NOPASSWD: ALL` for `ec2-user` [VERIFIED: direct shell check 2026-04-17]

### Secondary (MEDIUM confidence)
- `/opt/projects/splunk-ninja/.planning/phases/35-build-ux-fixes-sync/35-RESEARCH.md` — prior research establishing the auto-deploy + 3-source merge patterns [CITED: file read]
- Git log (commits `7945be4`, `c9f5999`, `abe662d`) — evolution from polling → reactive → 3-source merge [CITED: `git log --oneline --grep`]

### Tertiary (LOW confidence)
None — all claims are grounded in live codebase reads or filesystem inspection.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all packages already installed and in use; versions verified in `pyproject.toml`
- Architecture: HIGH — existing codebase patterns cover every piece; Phase 43 is a targeted extension of `_auto_deploy_to_splunk`
- Pitfalls: HIGH — one pitfall (broken perms) verified by direct filesystem inspection; others derived from observable code paths
- Assumptions: 6 assumptions listed, all LOW-to-MEDIUM risk with clear validation steps

**Research date:** 2026-04-17
**Valid until:** 2026-05-17 (30 days — stable infrastructure, no fast-moving dependencies)

# Architecture Research

**Domain:** React + FastAPI UI Control Plane — Rename, Sync, Preview & Polish
**Researched:** 2026-04-13
**Confidence:** HIGH (all findings from direct code inspection, no inference)

---

## System Overview

```
┌──────────────────────────────────────────────────────────────────┐
│  Splunk Web (port 8000) — React SPA inside Mako template         │
│                                                                  │
│  DashboardsView → useWorkflowSSE → useSSEStream                 │
│       │                 │                                        │
│       │          workflowStore (Zustand)                         │
│       │         ┌──────┴──────────────────────────────┐          │
│       │         │ appList / dashboardList / outputFiles│          │
│       │         │ selectedApp / selectedDashboard      │          │
│       │         └─────────────────────────────────────┘          │
│       │                                                          │
│  lib/splunk.ts → parseDashboardPath() → "apps/<app>/..."        │
│  OutputCard   → /app/<app>/<view>   (BROKEN: missing /en-US/)   │
│  BuildDetailPopup → /en-US/app/<app>/<view>   (CORRECT)         │
└──────────────────┬───────────────────────────────────────────────┘
                   │ HTTPS + Bearer token
┌──────────────────▼───────────────────────────────────────────────┐
│  FastAPI Gateway (port 8443)                                     │
│                                                                  │
│  /ui/context  → scans project_root/apps/ for app subdirs        │
│  /ui/deploy   → reads project_root/apps/<app>/dashboards/*.xml  │
│  /ui/builds   → KV Store ninja_dashboard_builds CRUD            │
│  /ui/run      → spawns ClaudeSDKClient with cwd=project_root    │
│  /ui/stream   → SSE: progress, tool_use, complete               │
│                                                                  │
│  session.py: _FILE_PATH_RE = r"apps/[^\s]+/dashboards/..."      │
│  session.py: complete event → output_files: ["apps/..."]        │
└──────────────────┬───────────────────────────────────────────────┘
                   │ cwd = /opt/projects/splunk-ninja
┌──────────────────▼───────────────────────────────────────────────┐
│  Claude SDK Agent (filesystem)                                   │
│                                                                  │
│  Writes: apps/<APP>/dashboards/<name>--<theme>--v<N>--<hash>.json│
│  Writes: apps/<APP>/dashboards/<name>--<theme>--v<N>--<hash>.xml │
│  NEVER writes to: /opt/splunk/etc/apps/...                       │
└──────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────┐
│  Splunk SH (separate write path)                                 │
│                                                                  │
│  /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/*.xml    │
│  Currently contains: 2 activity dashboard files                  │
│  Built dashboards DO NOT automatically appear here               │
└──────────────────────────────────────────────────────────────────┘
```

---

## Component Responsibilities

| Component | Responsibility | Key File:Line |
|-----------|---------------|---------------|
| `parseDashboardPath()` | Parse `apps/<app>/dashboards/<name>--<theme>--v<N>--<hash>.json` into structured parts | `lib/splunk.ts:152` |
| `_FILE_PATH_RE` | Regex that extracts file paths from agent result text | `session.py:93` |
| `/ui/context` endpoint | Scans `project_root/apps/` for app dirs with `dashboards/` subdirs; returns `{apps, indexes, dashboards}` | `router.py:186` |
| `/ui/deploy` endpoint | Validates `json_file` starts with `"apps/"`, reads companion `.xml`, POSTs to Splunk REST | `router.py:383` |
| `DeployButton` | Calls `/ui/deploy`, extracts app via `parts.indexOf('apps')` | `DeployButton.tsx:21-26` |
| `DashboardFilePicker` | Groups `dashboardList` from workflowStore by `parts[1]` (app name after "apps/") | `DashboardFilePicker.tsx:28-30` |
| `useWorkflowSSE` | On `complete` event: extracts `output_files`, calls `parseDashboardPath`, saves `BuildRecord` | `useWorkflowSSE.ts:243-269` |
| `OutputCard` | Renders file list, Deploy button, View in Splunk link using `/app/<app>/<view>` | `OutputCard.tsx:72-73` |
| `BuildDetailPopup` | Renders build metadata, uses `/en-US/app/<app>/<view>` | `BuildDetailPopup.tsx:66` |
| `BuildsSection` | Fetches `/ui/builds`, renders filterable/sortable table | `BuildsSection.tsx:37` |
| `workflowStore` | Holds `appList`, `dashboardList`, `selectedApp`, `selectedDashboard`, `outputFiles` | `workflowStore.ts` |
| `BuildRecord` | Pydantic model (gateway) and TypeScript interface (UI) — must stay in sync | `router.py:92`, `splunk.ts:123` |

---

## Rename: `apps/` to `projects/` — Full Touch Point Map

The rename is filesystem + string references only. `apps_source/` is Splunk app source code and must not be renamed.

### Files with Hardcoded `"apps/"` Strings

**Gateway — Python**

| File | Line | Current | New |
|------|------|---------|-----|
| `agent-gateway/src/ui/session.py` | 93 | `r"apps/[^\s]+/dashboards/[^\s]+"` | `r"projects/[^\s]+/dashboards/[^\s]+"` |
| `agent-gateway/src/ui/router.py` | 87, 102 | docstring comments mentioning `"apps/..."` | Update to `"projects/..."` |
| `agent-gateway/src/ui/router.py` | 199-201 | `apps_dir = project_root / "apps"` | `projects_dir = project_root / "projects"` |
| `agent-gateway/src/ui/router.py` | 224-231 | iterates `apps_dir`, emits `f"apps/{app_child.name}/..."` | Use `projects_dir`, emit `f"projects/{...}"` |
| `agent-gateway/src/ui/router.py` | 391, 402, 405 | `json_path.startswith("apps/")` security guard | `json_path.startswith("projects/")` |

**Frontend — TypeScript**

| File | Line | Current | New |
|------|------|---------|-----|
| `lib/splunk.ts` | 142, 145 | JSDoc comments `apps/{app}/dashboards/` | Update to `projects/` |
| `lib/splunk.ts` | 163-165 | `parts.indexOf('apps')` | `parts.indexOf('projects')` |
| `components/dashboard/forms/DashboardFilePicker.tsx` | 26, 35 | JSDoc comments `apps/Splunk_Ninja/dashboards/` | Update comment |
| `components/workflow/DeployButton.tsx` | 22, 25-26 | `parts.indexOf('apps')` | `parts.indexOf('projects')` |

Note: `DashboardFilePicker.tsx:29` uses `parts[1]` (index-based, not name-based) so it continues to work without change.

**CLAUDE.md** (~15 occurrences of `apps/<app>/`) — documentation only, update all to `projects/<app>/`

**Claude command files** — these are the prompts the AI uses; they must be updated or the agent will write files to the wrong path:

| File | Occurrences |
|------|------------|
| `.claude/commands/dash/studio/create.md` | ~12 — `apps/<APP_NAME>/dashboards/`, `apps/<APP_NAME>/plans/`, `apps/<APP_NAME>/themes/` |
| `.claude/commands/dash/studio/update.md` | 1 — `apps/<app>/dashboards/` |
| `.claude/commands/dash/studio/deploy.md` | 1 — `apps/<app>/dashboards/` |
| `.claude/commands/dash/studio/review.md` | ~6 — `apps/*/dashboards/`, `apps/<APP>/reviews/` |
| `.claude/commands/dash/studio/theme.md` | 1 — `apps/<app>/dashboards/` |
| `.claude/commands/dash/studio/theme/create.md` | 1 — `apps/search/dashboards/` |

**Deploy script**

| File | Line | Change |
|------|------|--------|
| `scripts/deploy-dashboard.sh` | 40-41, 54 | Update example paths and comment from `apps/` to `projects/` |

**Filesystem — the rename itself**

```bash
mv /opt/projects/splunk-ninja/apps /opt/projects/splunk-ninja/projects
```

**KV Store migration concern:** Existing `ninja_dashboard_builds` records store `file_path` values beginning with `"apps/"`. After rename, new records will have `"projects/"`. `parseDashboardPath` must handle both prefixes, or old Build popup links will break. Add a fallback: `parts.indexOf('apps') !== -1 ? parts.indexOf('apps') : parts.indexOf('projects')`.

---

## Dashboard Sync: Gateway to Splunk SH

**Current state:** Built dashboards land in `projects/<APP>/dashboards/*.xml`. Splunk SH has `/opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/` with only 2 manually-deployed files. There is no automatic sync — user must click Deploy in OutputCard.

**The existing `/ui/deploy` endpoint** already handles the push correctly (reads XML, POSTs to Splunk REST, returns `{status, url}`). What is missing is surface area to trigger it from the Builds section.

**Recommended sync approach (KV-based, simpler):**

Track deploy status in KV Store rather than polling Splunk REST on every load.

1. Add `deployed_at: str = ""` to `BuildRecord` Pydantic model and TypeScript interface
2. When `/ui/deploy` succeeds, call `POST /ui/builds` with the matching `hash_id` to upsert `deployed_at = now`
3. `BuildsSection` shows a "Not deployed" badge when `deployed_at` is empty, "Deploy" button on hover

```
BuildsSection mounts
    ↓ GET /ui/builds (existing)
    ↓ Each record has deployed_at field (empty = not synced)
    ↓
User clicks "Deploy" on a row → POST /ui/deploy {json_file, app, dashboard_name}
    ↓ Gateway: reads projects/<APP>/dashboards/<name>.xml
    ↓          POSTs to Splunk REST
    ↓ Returns {status: "deployed", url: "/en-US/app/<APP>/<name>"}
    ↓
Frontend: upsert BuildRecord with deployed_at = now via POST /ui/builds
    ↓ Row shows green "Deployed" badge
```

**Alternative (REST polling, more accurate):** `GET /ui/sync/status` endpoint that compares `projects/*/dashboards/*.xml` against Splunk REST `GET /data/ui/views`. More accurate but adds Splunk REST latency on every load.

---

## Build Completion: Replace OutputCard with BuildStatsCard

**What the `complete` SSE event currently carries** (confirmed in `session.py:484-496`):

```python
{
    "output_files": ["projects/.../foo.json", "projects/.../foo.xml"],
    "result": "<full agent result text>",
    "step": "Validator",
    "usage": {
        "model": "claude-opus-4-5",
        "input_tokens": 45230,
        "output_tokens": 8102,
        "cost_usd": 0.1834,
        "duration_ms": 184200
    }
}
```

`useWorkflowSSE.ts:232` calls `completeSession(event.output_files)` — usage is extracted separately for `saveBuildRecord` but not stored in `workflowStore`.

**Touch points for BuildStatsCard:**

| File | Change |
|------|--------|
| `stores/workflowStore.ts` | Add `buildUsage: UsageStats \| null` to state; update `completeSession(files, usage?)` signature |
| `hooks/useWorkflowSSE.ts:231-232` | Pass `(event as ...).usage` as second arg to `completeSession` |
| `components/workflow/OutputCard.tsx` | Replace or augment: show stats card (tokens, cost, duration, model) + Deploy button + View link |
| `views/DashboardsView.tsx:397` | No change to render point — just the component rendered changes |

---

## View in Splunk Link — Bug

**Bug location:** `components/workflow/OutputCard.tsx:73`

```typescript
const splunkUrl = `/app/${app}/${viewName}`  // WRONG — missing /en-US/
```

**Correct pattern** (as used in `BuildDetailPopup.tsx:66`):

```typescript
const splunkUrl = `/en-US/app/${app}/${viewName}`  // CORRECT
```

Inside Splunk Web, all app links require the `/en-US/` locale prefix. Without it the browser resolves relative to the current URL and breaks.

**Second issue:** The `app` extracted from `parseDashboardPath` is the workspace project directory name (e.g., `"prospera"`). The Splunk link should use `splunk_app_target` from the `BuildRecord` if available, since that is the actual Splunk app the dashboard was deployed to. `OutputCard` does not have the `BuildRecord` at render time — it only has `output_files`. Options:

1. Pass `splunkAppTarget` as a prop to `OutputCard` (requires the BuildRecord hash to be resolved before render)
2. Infer from the file path — since all current projects deploy to `Splunk_Ninja`, this is acceptable for v2.3
3. After deploy succeeds, `DeployButton` gets the URL back from the gateway — use that URL as the "View" link instead of constructing it locally

Option 3 is cleanest: the Deploy button already receives `{url}` from `/ui/deploy`, and `DeployButton` already calls `setDeployUrlInStore(url)`. The `OutputCard` can read `deployUrl` from `workflowStore` for the "View in Splunk" link, avoiding path construction entirely.

---

## Final Prompt Storage

**Current state:** `useWorkflowSSE.ts:257` stores `argumentInput.slice(0, 200)` as `prompt_summary`. This is the final argument string sent to the agent (post-interview if interview ran).

**Finding:** The final prompt is already correctly captured. `setArguments(args)` in `handleRun` stores the refined + flagged prompt string before the session starts, and `argumentInput` from the store is what gets saved.

**The one gap:** The truncation to 200 chars. For prompts built by the interview overlay, the refined prompt may be longer and meaningful beyond 200 chars.

**Touch points to store full prompt:**

| File | Change |
|------|--------|
| `agent-gateway/src/ui/router.py:BuildRecord` | Add `final_prompt: str = ""` field |
| `apps_source/.../lib/splunk.ts:BuildRecord` | Add `final_prompt?: string` to interface |
| `hooks/useWorkflowSSE.ts:257` | Set `final_prompt: argumentInput` (no slice) alongside truncated `prompt_summary` |
| `components/dashboard/BuildDetailPopup.tsx` | Show `final_prompt` in metadata panel when present |

---

## Data Flow Summary

### Complete Build Flow (after rename)

```
CreateWizard submits
    ↓ handleRun(command, args)  — args includes --app, --theme flags
DashboardsView: setArguments(args), POST /ui/run
    ↓ Gateway: session.arguments = args
    ↓ Agent writes: projects/<APP>/dashboards/<name>--<theme>--v<N>--<hash>.json + .xml
    ↓
complete SSE event: {output_files: ["projects/..."], usage: {...}}
    ↓
useWorkflowSSE:
    → completeSession(output_files, usage)
    → parseDashboardPath("projects/<APP>/dashboards/...") → {app, dashboardName, theme, version, hash}
    → saveBuildRecord({..., file_path: "projects/..."})  → POST /ui/builds → KV Store
    ↓
BuildStatsCard: show usage stats + Deploy button (uses file_path)
    → POST /ui/deploy {json_file: "projects/<APP>/dashboards/..."}
    → Gateway validates startswith("projects/"), reads XML, POSTs Splunk REST
    → Returns {status: "deployed", url: "/en-US/app/<APP>/<view>"}
    → "View in Splunk" link uses gateway-returned url (no local construction)
```

---

## Anti-Patterns

### Anti-Pattern 1: Renaming `apps_source/` alongside `apps/`

`apps_source/` contains Splunk app source (React code, Python binaries). It is not generated artifacts. Renaming would cascade into npm build config, Mako templates, setup scripts. Only `apps/` → `projects/`.

### Anti-Pattern 2: Using path-parsed `app` for Splunk links without fallback

`parseDashboardPath("projects/prospera/dashboards/foo.json").app` returns `"prospera"`. If `prospera` was never deployed to Splunk, the link 404s. Prefer `build.splunk_app_target` from KV, or use the gateway-returned deploy URL.

### Anti-Pattern 3: Polling Splunk REST on every BuildsSection mount for sync status

Calling `GET /data/ui/views` per dashboard per load creates unnecessary Splunk REST traffic. Use KV Store `deployed_at` field instead — set it on successful deploy, read it on list load.

### Anti-Pattern 4: Not updating `_FILE_PATH_RE` before renaming the directory

`session.py:93` will stop extracting output file paths from agent result text the moment the agent writes to `projects/` instead of `apps/`. The SSE `complete` event will have an empty `output_files` list. Update the regex in the same commit as the directory rename.

### Anti-Pattern 5: Path traversal validation string mismatch after rename

`router.py:402` rejects any `json_file` that doesn't start with `"apps/"`. After rename, all deploy requests from the UI will be rejected with HTTP 400. Update to `"projects/"` before deploying the rename.

### Anti-Pattern 6: KV Store `file_path` values becoming stale after rename

Existing records in `ninja_dashboard_builds` have `file_path = "apps/..."`. After rename, new records have `"projects/..."`. `parseDashboardPath` must handle both prefixes. Make `indexOf` check both: `const idx = parts.indexOf('projects') !== -1 ? parts.indexOf('projects') : parts.indexOf('apps')`.

---

## Integration Points

### External Services

| Service | Integration | Notes |
|---------|-------------|-------|
| Splunk KV Store | Direct REST via `/en-US/splunkd/__raw/...` from browser; via httpx from gateway | `ninja_dashboard_builds`, `ninja_gateway_connections`, `ninja_workflow_runs` |
| Splunk REST API | httpx async POST from gateway `/ui/deploy` | `POST /servicesNS/nobody/<app>/data/ui/views` |
| Splunk HEC | Async dual-write from `session.py` | `_enqueue_event` fires-and-forgets to HEC |
| Claude Agent SDK | `ClaudeSDKClient` with `cwd=project_root` | Path written to by agents is relative to `cwd` |

### Internal Boundaries

| Boundary | Communication | Notes |
|----------|---------------|-------|
| Frontend ↔ Gateway | HTTPS + Bearer token; SSE for stream | EventSource uses `?token=` query param (no custom headers) |
| Gateway ↔ Agent SDK | Subprocess via `ClaudeSDKClient` | `project_root` as `cwd` — agents resolve relative paths from there |
| Gateway ↔ Splunk REST | httpx async, SSL verify=False (dev) | Credentials from `Settings.splunk` |
| `workflowStore` ↔ components | Zustand subscribe pattern | No context providers — direct hook access |

---

## Sources

- Direct code inspection (no inference): `agent-gateway/src/ui/session.py`, `agent-gateway/src/ui/router.py`, `agent-gateway/src/main.py`
- Direct code inspection: `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts`, `stores/workflowStore.ts`, `hooks/useWorkflowSSE.ts`
- Direct code inspection: `components/workflow/OutputCard.tsx`, `DeployButton.tsx`, `forms/DashboardFilePicker.tsx`
- Direct code inspection: `components/dashboard/BuildDetailPopup.tsx`, `BuildsSection.tsx`, `views/DashboardsView.tsx`
- Filesystem inspection: `ls apps/` (3 subdirs: Splunk_Ninja, prospera, test), `ls /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/` (2 activity files)
- `.planning/PROJECT.md` — v2.3 milestone requirements

---
*Architecture research for: Splunk Ninja UI v2.3 — Projects, Sync, Live Preview & Polish*
*Researched: 2026-04-13*

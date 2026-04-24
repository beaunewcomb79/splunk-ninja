---
phase: 260423-knr
plan: 01
subsystem: ui
tags: [ui-bug, url-construction, bundle-rebuild]
dependency_graph:
  requires:
    - "agent-gateway/src/ui/router.py provides splunk_url + view_name on every /ui/builds row"
    - "Splunk Web locale redirect shim (latent dep for /app/ → /en-US/app/ — now removed as a dep)"
  provides:
    - "BuildDetailPopup uses server-authoritative splunk_url"
    - "OutputCard + LogsView use explicit /en-US/ locale prefix"
    - "Rebuilt UI bundle at apps_source/Splunk_Ninja/appserver/static/js/bundle.js"
  affects:
    - "Any future gateway URL/name transform (hash-prefix, rename) will flow through to UI without client edits"
tech-stack:
  added: []
  patterns:
    - "Server-first URL sourcing with client-side fallbacks (progressive degradation)"
key-files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/OutputCard.tsx
    - apps_source/Splunk_Ninja/ui-src/src/views/LogsView.tsx
    - apps_source/Splunk_Ninja/appserver/static/js/bundle.js
decisions:
  - "Prefer build.splunk_url over client-side parseDashboardPath — keeps UI compatible with any future gateway name transform"
  - "Kept parseDashboardPath as a third-tier fallback for legacy records (defensive)"
metrics:
  duration: "~3 minutes"
  completed: 2026-04-23
requirements:
  - QT-260423-knr
---

# Quick Task 260423-knr: Fix dashboard links in Build list that return 404 — Summary

Switched the Builds list popup to read the gateway-authoritative `splunk_url` field instead of reconstructing it from `file_path`, and added the `/en-US/` locale prefix to two other link sites (`OutputCard`, `LogsView`) that were relying on Splunk's redirect shim.

## Before/After — Three URL sites

### 1. `BuildDetailPopup.tsx` (lines 76-80)

**Before:**
```typescript
// Build Splunk view URL — splunk_app_target is the deploy target (always Splunk_Ninja
// for current deploys); fall back to 'Splunk_Ninja' for legacy records without the field
const { viewName } = parseDashboardPath(build.file_path)
const splunkApp = build.splunk_app_target || 'Splunk_Ninja'
const splunkUrl = `/en-US/app/${splunkApp}/${viewName}`
```

**After:**
```typescript
// Prefer the server-authoritative splunk_url (gateway already computed the correct
// /en-US/app/<app>/<view_name> for every row — see agent-gateway/src/ui/router.py).
// Fall back to view_name, then to file-stem parsing, to handle any legacy row that
// pre-dates the gateway's splunk_url field.
const splunkApp = build.splunk_app_target || 'Splunk_Ninja'
const splunkUrl =
  build.splunk_url ||
  `/en-US/app/${splunkApp}/${build.view_name || parseDashboardPath(build.file_path).viewName}`
```

### 2. `OutputCard.tsx` (line 75)

**Before:**
```typescript
const splunkUrl = `/app/Splunk_Ninja/${viewName}`
```

**After:**
```typescript
const splunkUrl = `/en-US/app/Splunk_Ninja/${viewName}`
```

### 3. `LogsView.tsx` (line 61)

**Before:**
```typescript
const dashboardUrl = '/app/Splunk_Ninja/ninja-activity--modern-slate--v1'
```

**After:**
```typescript
const dashboardUrl = '/en-US/app/Splunk_Ninja/ninja-activity--modern-slate--v1'
```

## Bundle Rebuild

```bash
cd apps_source/Splunk_Ninja/ui-src && npm run build
```

- Build start: 2026-04-23T15:02:12Z
- Duration: 2.21s
- Output: `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` (696,770 bytes, mtime 15:02)
- Output: `apps_source/Splunk_Ninja/appserver/static/css/bundle.css` (76,992 bytes, mtime 15:02)

### Bundle URL verification

```
$ grep -oE "/en-US/app/[^\`']{1,80}|[^/]/app/Splunk_Ninja/[^\`']{1,80}" apps_source/Splunk_Ninja/appserver/static/js/bundle.js | sort -u
/en-US/app/${n}/${e.view_name||Wh(e.file_path).viewName}
/en-US/app/Splunk_Ninja/${e}
/en-US/app/Splunk_Ninja/ninja-activity--modern-slate--v1
c/app/Splunk_Ninja/images/ninja-hero.png
c/app/Splunk_Ninja/images/ninja-icon.png
```

- All three dashboard-link sites now emit `/en-US/app/...`
- `c/app/Splunk_Ninja/images/...` are Vite-minified asset paths (static resources, not dashboard routes) — expected and fine
- Zero bare `` `/app/Splunk_Ninja/...` `` template-literal patterns for dashboard routes

## Post-deploy reload (user step)

After the bundle is in place on the Splunk host, reload static assets so the browser picks up the new bundle (no full restart):

```bash
curl -sk -u "$SPLUNK_USERNAME:$SPLUNK_PASSWORD" -X POST https://localhost:8000/en-US/_bump
```

Then hard-reload the Splunk Ninja UI tab (Shift+Cmd+R / Shift+Ctrl+R).

## Manual Verification Checklist (Task 3)

From `/en-US/app/Splunk_Ninja/control_plane`, navigate to the Dashboards view and verify:

### Deployed views (expected to open without 404)

Recommended candidates — 14 of 19 current builds have deployed Splunk views (evidence: `/servicesNS/nobody/Splunk_Ninja/data/ui/views`):

- `dashboard-builder--modern-slate--v1`
- `ninja-activity--modern-slate--v1`
- `internal-event-count--arctic-frost--v1`

For each:

1. Click the row → `BuildDetailPopup` opens
2. Click **"View dashboard"** button → new tab opens at `/en-US/app/Splunk_Ninja/<view_name>` and renders the dashboard
3. Click **"Splunk view"** hyperlink in metadata grid → same behavior
4. DevTools → right-click link → Inspect: `href` should exactly match `build.splunk_url` from the Network tab's `/ui/builds` payload for that row (not a client-reconstructed URL)

### Filesystem-only builds (expected 404 — pre-existing gap, NOT fixed by this task)

These 5 rows are on disk but have NO deployed Splunk view. They will 404 by construction:

- `splunk_usage_stats_liquidglass`
- `splunk_usage_stats_a-sunny-beach-day`
- `total-events-24h--neon-pulse--v1`
- `basic-dahboard-timechart-events--default--v1--89f4496f`
- `splunk_health_command_center`

**This is the out-of-scope deployment gap called out in the plan's objective.** Resolving these requires either a deploy pass (redeploy JSON → view) or a `needs_deploy` flag surfaced in the UI. Tracked for a future quick task — NOT part of 260423-knr.

### Other link sites

- **OutputCard** ("View in Splunk" after a build completes) — should open `/en-US/app/Splunk_Ninja/<stem>`
- **LogsView** Activity Dashboard card (sidebar → Logs) — should open `/en-US/app/Splunk_Ninja/ninja-activity--modern-slate--v1`

## Follow-up: fs-only deployment gap (separate task)

The `splunkd_access` log analysis during planning showed the gateway's `_auto_deploy_to_splunk` path POSTed once to the update URL, got a 404, and did not fall through to a create. See `agent-gateway/src/ui/session.py:464-492`. This is a latent gateway logic bug — worth its own quick task, explicitly out of scope for 260423-knr.

## Commits

| Task | Description | Commit |
|------|-------------|--------|
| 1 | Fix BuildDetailPopup to use gateway-authoritative splunk_url | `130ea1d` |
| 2 | Add /en-US/ locale prefix to OutputCard + LogsView + rebuild bundle | `32fa391` |

## Deviations from Plan

None — plan executed exactly as written. All three URL sites patched as specified, bundle rebuilt, grep verification passed cleanly.

## Self-Check: PASSED

- File `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx`: FOUND (modified)
- File `apps_source/Splunk_Ninja/ui-src/src/components/workflow/OutputCard.tsx`: FOUND (modified)
- File `apps_source/Splunk_Ninja/ui-src/src/views/LogsView.tsx`: FOUND (modified)
- File `apps_source/Splunk_Ninja/appserver/static/js/bundle.js`: FOUND (rebuilt, mtime 2026-04-23 15:02)
- Commit `130ea1d` (Task 1): FOUND
- Commit `32fa391` (Task 2): FOUND
- TypeScript compile: clean (exit 0)
- Bundle grep: zero bare dashboard-link template literals

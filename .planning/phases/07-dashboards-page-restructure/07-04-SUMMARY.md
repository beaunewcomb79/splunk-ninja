---
phase: 07-dashboards-page-restructure
plan: "04"
subsystem: ui-gateway
tags: [gap-closure, db-05, context-dropdowns, fastapi, react, zustand]
dependency_graph:
  requires: ["07-03"]
  provides: ["DB-05-complete"]
  affects: ["CommandForm", "/ui/context", "workflowStore"]
tech_stack:
  added: []
  patterns:
    - "GET /ui/context authenticated endpoint (pathlib directory scan + markdown parse)"
    - "Conditional dropdown pattern: omit when array is empty (appList.length > 0)"
    - "useEffect fetch pattern for context data (no commandsLoaded guard — lightweight)"
key_files:
  created: []
  modified:
    - agent-gateway/src/ui/router.py
    - apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/CommandForm.tsx
decisions:
  - "No contextLoaded guard in DashboardsView — context data is lightweight/idempotent, empty array default handles not-yet-loaded case"
  - "App discovery filters apps/ subdirectories to those containing a dashboards/ subfolder (excludes TAs)"
  - "Index discovery parses instance/indexes.md markdown table first column — gracefully returns [] when file missing"
  - "buildFinalArgs order: --app first, --theme second, --index third"
metrics:
  duration_minutes: 8
  completed_date: "2026-04-13"
  tasks_completed: 2
  tasks_total: 2
  files_modified: 4
requirements: [DB-05]
---

# Phase 7 Plan 04: App/Index Dropdowns (DB-05 Gap Closure) Summary

**One-liner:** Added `/ui/context` gateway endpoint and wired app-name/index-name Select dropdowns into CommandForm to fully satisfy DB-05 contextual inputs requirement.

## What Was Built

This plan closes the DB-05 verification gap found in `07-VERIFICATION.md`: CommandForm previously only had a theme dropdown. App names and index names dropdowns were absent because the `/ui/context` gateway endpoint did not exist.

### Backend: GET /ui/context

New authenticated endpoint added to `agent-gateway/src/ui/router.py` after the `/ui/themes` endpoint (line 165). Returns:

```json
{"apps": ["Splunk_Ninja"], "indexes": []}
```

- **App discovery**: scans `apps/` directory for subdirectories containing a `dashboards/` subfolder (filters out TA add-ons)
- **Index discovery**: parses `instance/indexes.md` markdown table first column; returns `[]` gracefully when file is absent (gitignored cache)
- **Auth**: uses `_verify_ui_token` dependency (same as all other `/ui/*` endpoints — T-07-13 mitigation)

### Frontend: workflowStore additions

Added `appList`/`setAppList` and `indexList`/`setIndexList` to `WorkflowState` interface and store implementation in `workflowStore.ts`, following the existing `themeList`/`setThemeList` pattern exactly.

### Frontend: DashboardsView context fetch

Added `setAppList` and `setIndexList` to the store destructure. Added a new `useEffect` after the commands fetch that calls `/ui/context` on mount when gateway is connected, then populates the store. No `contextLoaded` guard — context data is lightweight and idempotent.

### Frontend: CommandForm dropdowns

- Added `selectedApp` and `selectedIndex` local state
- Subscribed to `appList` and `indexList` from `workflowStore`
- Updated `buildFinalArgs()` to append `--app <name>` and `--index <name>` flags when selected
- Added **App** dropdown before the Theme dropdown (conditional: omitted when `appList.length === 0`)
- Added **Index** dropdown after the Theme dropdown (conditional: omitted when `indexList.length === 0`)
- Placeholder text matches UI-SPEC Copywriting Contract: "Select app...", "Select index..."
- Same `glass-input` / `glass-panel` styling as theme dropdown (T-07-12 mitigation: values from gateway arrays only)

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Add GET /ui/context endpoint + appList/indexList store state | d6eac09 | router.py, workflowStore.ts |
| 2 | Wire /ui/context fetch in DashboardsView + app/index dropdowns in CommandForm | 63153d4 | DashboardsView.tsx, CommandForm.tsx |

## Verification Results

All 6 verification checks passed:

1. TypeScript: `tsc --noEmit` — zero errors
2. Gateway endpoint: `grep "def get_context" router.py` — match found
3. App dropdown placeholder: `grep "Select app..."` — match found
4. Index dropdown placeholder: `grep "Select index..."` — match found
5. Store appList: `grep "appList" workflowStore.ts` — interface + implementation found
6. DashboardsView fetches context: `grep "ui/context" DashboardsView.tsx` — match found

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None. App and index dropdowns are fully wired to gateway response data. The `apps/` directory currently contains `Splunk_Ninja` (has a `dashboards/` subfolder), so the dropdown will show one item in the current project state. Index list will be empty until `instance/indexes.md` is populated via `/sys:meta:indexes`.

## Threat Flags

None. The `/ui/context` endpoint returns only directory names and cached metadata — no secrets or file contents. Auth is enforced via `_verify_ui_token` (same as all `/ui/*` endpoints).

## Self-Check: PASSED

- `agent-gateway/src/ui/router.py` — modified, `get_context` function present
- `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` — modified, `appList`/`indexList` present
- `apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` — modified, `/ui/context` fetch present
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/CommandForm.tsx` — modified, app/index dropdowns present
- Commit d6eac09 — confirmed in git log
- Commit 63153d4 — confirmed in git log

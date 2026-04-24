---
phase: 53-invert-gateway-splunk-connection-direction-gateway-initiated
plan: 04
subsystem: ui-frontend
tags: [react-components, sse-handler, direct-rest, session-auth, builds-crud, import-modal]
dependency_graph:
  requires:
    - 53-02
    - 53-03
  provides:
    - react-direct-splunk-integration
    - sse-deploy-handler
    - builds-kv-store-ui
    - import-direct-ui
  affects:
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/ImportDashboardModal.tsx
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx
tech_stack:
  added: []
  patterns:
    - sse-build-output-deploy
    - direct-kv-store-crud
    - react-session-auth
    - phase-43-reactive-refresh
key_files:
  created: []
  modified:
    - path: apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts
      changes: [build_output handler, deployDashboardXML integration, saveBuildRecordWithGuard migration, deploy_complete removal]
    - path: apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx
      changes: [getBuildRecords fetch, deleteBuildDirect action, props simplified]
    - path: apps_source/Splunk_Ninja/ui-src/src/components/dashboard/ImportDashboardModal.tsx
      changes: [listSplunkApps fetch, listSplunkAppViews fetch, importDashboardDirect action, props simplified]
    - path: apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx
      changes: [BuildsSection caller updated, ImportDashboardModal caller updated]
decisions:
  - "SSE build_output event triggers React-side deploy via deployDashboardXML (D-04)"
  - "BuildsSection reads from KV Store directly via getBuildRecords (D-08)"
  - "ImportDashboardModal calls Splunk REST directly for apps/views/import (D-08)"
  - "deploy_complete SSE event removed (obsolete after gateway no longer deploys)"
  - "Phase 43 reactive refresh (bumpBuildListVersion) preserved in all completion paths"
  - "Phase 47 created_at guard and Phase 48 collision detection preserved via saveBuildRecordWithGuard"
metrics:
  duration_seconds: 180
  tasks_completed: 3
  files_modified: 4
  commits: 3
  completed_at: "2026-04-24T04:13:00Z"
---

# Phase 53 Plan 04: Wire Direct Splunk REST into React Components

**Complete connection inversion by wiring lib/splunk.ts functions into UI components**

## One-liner

Wired 7 direct Splunk REST functions from Plan 53-03 into React components: SSE build_output handler deploys XML via React, BuildsSection reads KV Store directly, ImportDashboardModal calls Splunk REST for apps/views/import, eliminating all gateway proxy dependencies for these workflows while preserving Phase 43 reactive refresh and Phase 47/48 guards.

## Completed Tasks

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Handle build_output SSE event in useWorkflowSSE.ts | a7470e3 | apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts |
| 2 | Refactor BuildsSection to use direct KV Store fetch and delete | d98f376 | apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx, apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx |
| 3 | Refactor ImportDashboardModal to use direct Splunk REST calls | 295580a | apps_source/Splunk_Ninja/ui-src/src/components/dashboard/ImportDashboardModal.tsx, apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx |

## What Was Built

### Task 1: SSE Build Output Handler (useWorkflowSSE.ts)

**New `build_output` case handler:**
- Receives XML content + view_name + app from gateway SSE stream
- Calls `deployDashboardXML(viewName, xmlContent, app)` to deploy to Splunk via React
- Logs deploy progress with timestamps in workflow log panel
- Bumps buildListVersion on success to trigger BuildsSection refetch (Phase 43 reactive refresh)

**Migration to `saveBuildRecordWithGuard`:**
- Replaced `saveBuildRecord(record, gatewayUrl, authToken)` with `saveBuildRecordWithGuard(record)`
- Preserves Phase 47 LIFE-01 guard (created_at preservation on rebuild)
- Preserves Phase 48 LIFE-05 guard (identity triple collision detection)
- Logs hash collision errors to console without disrupting completion UX (D-11)

**`deploy_complete` case removed:**
- Obsolete after gateway no longer deploys (Plan 53-02 removed `_auto_deploy_to_splunk`)
- Deploy bumps buildListVersion via build_output handler instead

**`complete` case updated:**
- Computes deployUrl locally from build output files (gateway no longer provides deploy_url)
- Pattern: `jsonFile ? /en-US/app/Splunk_Ninja/${parseDashboardPath(jsonFile).viewName} : null`

### Task 2: BuildsSection Direct KV Store Operations

**Fetch refactor:**
- Replaced `fetch(${gatewayUrl}/ui/builds)` with `getBuildRecords()` (direct KV Store read)
- useEffect dependency array simplified: removed gatewayUrl and authToken (no longer needed)

**Delete refactor:**
- Replaced `deleteBuildRecord(hashId, gatewayUrl, authToken)` with `deleteBuildDirect(hashId)`
- Confirm message updated to reflect direct Splunk REST pattern (no mention of gateway filesystem per D-01)

**Props simplified:**
- Removed `gatewayUrl: string` and `authToken: string` from BuildsSectionProps
- Only `onAction?: (commandName, dashboardPath) => void` remains
- Updated DashboardsView caller to pass only onAction

**Phase 43 reactive refresh preserved:**
- `bumpBuildListVersion()` call preserved in handleDelete success path
- useEffect refetch trigger intact via buildListVersion dependency

### Task 3: ImportDashboardModal Direct Splunk REST

**Apps fetch refactor:**
- Replaced `fetch(${gatewayUrl}/ui/apps)` with `listSplunkApps()`
- useEffect dependency array simplified: `[]` (no deps)

**Views fetch refactor:**
- Replaced `fetch(${gatewayUrl}/ui/apps/${app}/views)` with `listSplunkAppViews(appName)` in toggleApp handler

**Import action refactor:**
- Replaced `fetch(${gatewayUrl}/ui/import-dashboard, POST)` with `importDashboardDirect(sourceApp, viewName, project)`
- Error handling simplified: catch block logs to browser console (per direct REST pattern)

**Props simplified:**
- Removed `gatewayUrl: string` and `authToken: string` from ImportDashboardModalProps
- Only `projects: Project[]` and `onClose: () => void` remain
- Updated DashboardsView caller to pass only projects and onClose

**Phase 43 reactive refresh preserved:**
- `bumpBuildListVersion()` call preserved in handleImport success path

## Deviations from Plan

None — plan executed exactly as written. All tasks completed with no blocking issues discovered.

## Verification Results

**Task 1 acceptance criteria (all passed):**
- ✅ `grep -c "build_output" useWorkflowSSE.ts` → 1 (case exists)
- ✅ `grep -c "deployDashboardXML" useWorkflowSSE.ts` → 2 (import + usage)
- ✅ `grep -c "saveBuildRecordWithGuard" useWorkflowSSE.ts` → 3 (import + usage + comment)
- ✅ `grep -c "saveBuildRecord\b" useWorkflowSSE.ts` → 0 (old function removed)
- ✅ `grep -c "deploy_complete" useWorkflowSSE.ts` → 0 (case removed)
- ✅ `grep -c "bumpBuildListVersion" useWorkflowSSE.ts` → 4 (build_output + error + declaration + store)

**Task 2 acceptance criteria (all passed):**
- ✅ `grep -c "getBuildRecords" BuildsSection.tsx` → 2 (import + usage)
- ✅ `grep -c "deleteBuildDirect" BuildsSection.tsx` → 2 (import + usage)
- ✅ `grep -c "gatewayUrl.*ui/builds" BuildsSection.tsx` → 0 (no gateway fetch)
- ✅ `grep -c "deleteBuildRecord" BuildsSection.tsx` → 0 (old function removed)
- ✅ `grep -c "bumpBuildListVersion" BuildsSection.tsx` → 3 (handleDelete + declaration + store)

**Task 3 acceptance criteria (all passed):**
- ✅ `grep -c "listSplunkApps" ImportDashboardModal.tsx` → 2 (import + usage)
- ✅ `grep -c "listSplunkAppViews" ImportDashboardModal.tsx` → 2 (import + usage)
- ✅ `grep -c "importDashboardDirect" ImportDashboardModal.tsx` → 2 (import + usage)
- ✅ `grep -c "gatewayUrl" ImportDashboardModal.tsx` → 0 (no gateway references)
- ✅ `grep -c "authToken" ImportDashboardModal.tsx` → 0 (no gateway auth)
- ✅ `grep -c "bumpBuildListVersion" ImportDashboardModal.tsx` → 2 (handleImport + declaration)

**Overall success criteria:**
- ✅ `build_output` case exists in useWorkflowSSE with deployDashboardXML call
- ✅ No remaining gateway proxy calls in updated components (BuildsSection, ImportDashboardModal, useWorkflowSSE)
- ⚠️  Out-of-scope components still reference gateway proxies (DeployButton.tsx, UsageView.tsx) — planned for future waves

## Success Criteria Met

- ✅ SSE build_output event triggers React-side deploy to Splunk via deployDashboardXML
- ✅ Builds list fetches from KV Store directly without gateway proxy
- ✅ Delete action calls Splunk REST directly without gateway proxy
- ✅ Import modal lists apps/views from Splunk REST directly without gateway proxy
- ✅ Import action deploys and writes KV Store directly without gateway proxy
- ✅ Phase 43 reactive refresh (bumpBuildListVersion on complete/error) still works
- ✅ Phase 47 created_at preservation guard preserved via saveBuildRecordWithGuard
- ✅ Phase 48 identity triple collision detection preserved via saveBuildRecordWithGuard

## Phase Dependencies Preserved

- **Phase 43 (SYNC-02)** — Reactive refresh intact: bumpBuildListVersion called in build_output success, error with outputs, delete success, import success
- **Phase 47 (LIFE-01)** — created_at preservation guard intact via saveBuildRecordWithGuard pre-write GET
- **Phase 48 (LIFE-05)** — Hash collision detection intact via saveBuildRecordWithGuard identity triple comparison
- **Phase 50 (LIFE-07)** — No regression: deploy pattern matches gateway's upsert logic (update-first, create-on-404)

## Threat Surface Scan

No new threat surface introduced beyond plan scope. All operations use Splunk session auth with same-origin cookies (CSRF protection implicit via `credentials: 'include'` + SameSite default). Threat register items T-53-10 (SSE XML injection) and T-53-11 (race: build_output before complete) accepted with mitigations noted in PLAN.md.

## Known Stubs

None — all functions fully implemented with complete logic paths (success, error handling, logging).

## Self-Check: PASSED

✅ **Modified files exist:**
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` — FOUND
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx` — FOUND
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/ImportDashboardModal.tsx` — FOUND
- `apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` — FOUND

✅ **Commits exist:**
- a7470e3 — feat(53-04): handle build_output SSE event with direct Splunk deploy
- d98f376 — feat(53-04): refactor BuildsSection to use direct KV Store operations
- 295580a — feat(53-04): refactor ImportDashboardModal to use direct Splunk REST

✅ **Integration verified:**
- All updated components import from lib/splunk.ts
- All updated components use credentials: 'include' pattern (via lib/splunk.ts functions)
- No direct gateway proxy calls remain in scope components

## Next Steps

Wave 3 (Plan 53-05+) will:
- Refactor remaining gateway proxy calls (DeployButton.tsx for `/ui/deploy`, UsageView.tsx for `/ui/builds`)
- Remove gateway `/ui/*` proxy endpoints from router.py (Plans 53-02 and 53-07 deleted some, remaining TBD)
- Update gateway `SplunkConfig` to make SPLUNK_PASSWORD optional (Phase 53 decision D-09)
- Complete connection inversion so NO React component calls a gateway endpoint for Splunk data operations

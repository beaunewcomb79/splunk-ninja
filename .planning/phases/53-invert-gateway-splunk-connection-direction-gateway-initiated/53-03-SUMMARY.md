---
phase: 53-invert-gateway-splunk-connection-direction-gateway-initiated
plan: 03
subsystem: ui-frontend
tags: [rest-client, kv-store, session-auth, splunk-views, import-modal]
dependency_graph:
  requires: []
  provides:
    - direct-splunk-rest-operations
    - kv-store-write-guards
    - build-records-crud
    - apps-views-listing
    - dashboard-import
  affects:
    - apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts
tech_stack:
  added: []
  patterns:
    - credentials-include-session-auth
    - read-modify-write-guard
    - identity-triple-collision-check
    - content-addressed-hash
    - upsert-pattern
key_files:
  created: []
  modified:
    - path: apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts
      exports: [deployDashboardXML, getBuildRecords, saveBuildRecordWithGuard, deleteBuildDirect, listSplunkApps, listSplunkAppViews, importDashboardDirect]
      lines_added: 368
decisions:
  - "Use credentials: 'include' for all Splunk REST operations — no service account needed (D-02, D-08)"
  - "Implement read-modify-write guard in React to preserve created_at on rebuild (D-10)"
  - "Implement identity triple collision check to detect 8-char SHA256 hash conflicts (D-11)"
  - "Deploy pattern: update-first, create-on-404 matching gateway _auto_deploy_to_splunk behavior"
  - "Import workflow: fetch XML + deploy + KV write (no gateway filesystem write per D-01)"
metrics:
  duration_seconds: 125
  tasks_completed: 2
  files_modified: 1
  commits: 2
  completed_at: "2026-04-24T04:03:52Z"
---

# Phase 53 Plan 03: React Direct Splunk REST Library

**Complete set of Splunk direct REST operations for React app using session auth**

## One-liner

Extended lib/splunk.ts with 7 new session-authenticated functions: deploy XML via upsert pattern, read/write KV Store build records with Phase 47 created_at preservation guard and Phase 48 collision detection, soft-delete with view cleanup, list apps/views with built-in filters, and import dashboards with content-addressed hashing.

## Completed Tasks

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Add deploy and builds CRUD functions to lib/splunk.ts | 737ab7c | apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts |
| 2 | Add apps/views listing and import functions to lib/splunk.ts | fd1a20a | apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts |

## What Was Built

### New Functions (7 total)

**Deploy and Builds CRUD (Task 1):**

1. **`deployDashboardXML(viewName, xmlContent, app)`** — Deploy dashboard XML to Splunk via direct REST API upsert (update-first, create-on-404 pattern matching gateway `_auto_deploy_to_splunk`). Triggers `/_reload` endpoint to register the view immediately. Uses `credentials: 'include'` for session auth.

2. **`getBuildRecords()`** — Fetch build records from KV Store `ninja_dashboard_builds` collection directly. Filters out soft-deleted records (`deleted_at` present), backfills legacy `created_at` from `timestamp` (LIFE-01 in-memory backfill), and sorts by `created_at` descending.

3. **`saveBuildRecordWithGuard(record)`** — Save build record to KV Store with read-modify-write guard. Implements Phase 47 LIFE-01 guard (preserves `created_at` from existing record on rebuild) and Phase 48 LIFE-05 guard (detects identity triple collision and throws descriptive error). Uses pre-write GET to discover existing record, compares identity triple `(dashboard_name, theme, project)`, and preserves `created_at` while bumping `updated_at`.

4. **`deleteBuildDirect(hashId)`** — Soft-delete a build by marking KV Store record with `deleted_at` timestamp and removing the Splunk view via DELETE to `/data/ui/views/{viewName}`. Does NOT remove gateway filesystem files (per D-01: gateway may be on different machine). Idempotent — returns true if already deleted.

**Apps/Views Listing and Import (Task 2):**

5. **`listSplunkApps()`** — List visible Splunk apps with dashboard counts for the import modal. Fetches from `/services/apps/local`, filters out `Splunk_Ninja` and disabled/invisible apps, counts dashboards per app (excluding built-in views via `BUILTIN_VIEWS` set), returns only apps with dashboard_count > 0 sorted by label.

6. **`listSplunkAppViews(appName)`** — List importable dashboards in a given Splunk app. Fetches from `/data/ui/views` with `isDashboard=1 AND isVisible=1` filter, excludes built-in views, returns sorted by label.

7. **`importDashboardDirect(sourceApp, viewName, project)`** — Import a dashboard from another Splunk app into a ninja project. Computes content-addressed hash (SHA-256 of `viewName|sourceApp|project`, 8-char prefix matching gateway pattern), fetches source view XML from Splunk REST, deploys to `Splunk_Ninja` app under hashed view name `{viewName}--imported--v1--{hashId}`, and saves KV Store record via `saveBuildRecordWithGuard`. Does NOT write to gateway filesystem (per D-01).

### Supporting Infrastructure

- **`VIEWS_BASE` constant** — Added Splunk REST views base URL: `/en-US/splunkd/__raw/servicesNS/nobody`
- **`BUILTIN_VIEWS` set** — Filter for system dashboards (21 built-in view names like `search`, `dashboards`, `alerts`, etc.) to prevent import of Splunk-owned views

### Pattern Verification

All 7 functions use `credentials: 'include'` for Splunk session auth (verified: 17 occurrences total in file). No `SPLUNK_PASSWORD` or service account credentials needed.

## Deviations from Plan

### Auto-fixed Issues

None — plan executed exactly as written. All functions implemented per specification with no blocking issues discovered.

## Verification Results

**Automated checks (all passed):**
- ✅ `grep -c "export async function deployDashboardXML"` → 1
- ✅ `grep -c "export async function getBuildRecords"` → 1
- ✅ `grep -c "export async function saveBuildRecordWithGuard"` → 1
- ✅ `grep -c "export async function deleteBuildDirect"` → 1
- ✅ `grep -c "export async function listSplunkApps"` → 1
- ✅ `grep -c "export async function listSplunkAppViews"` → 1
- ✅ `grep -c "export async function importDashboardDirect"` → 1
- ✅ `grep -c "credentials.*include"` → 17 (exceeds minimum of 10)
- ✅ `grep -c "VIEWS_BASE"` → 4 (exceeds minimum of 3)
- ✅ `grep -c "BUILTIN_VIEWS"` → 4 (2 definitions + 2 usages, exceeds minimum of 2)
- ✅ `grep -c "crypto.subtle.digest"` → 1 (content-addressed hash in import)
- ✅ `grep -c "^export"` → 19 (7 existing + 7 new + 5 interfaces/types, exceeds minimum of 14)

**Integration:**
- All existing exports preserved: `getGatewayConfig`, `saveGatewayConfig`, `getRunHistory`, `saveRunHistory`, `saveBuildRecord`, `deleteBuildRecord`, `parseDashboardPath`, `getDefaultGatewayUrl`, `getSplunkUser`, plus interfaces `GatewayConfig`, `RunHistoryRecord`, `BuildRecord`
- New functions placed after existing builds section and before user identity section for logical grouping
- TypeScript signature compatibility: all parameters and return types specified with proper `Promise<T>` wrappers

## Success Criteria Met

- ✅ lib/splunk.ts exports 7 new functions: deployDashboardXML, getBuildRecords, saveBuildRecordWithGuard, deleteBuildDirect, listSplunkApps, listSplunkAppViews, importDashboardDirect
- ✅ All functions use `credentials: 'include'` for Splunk session auth
- ✅ `saveBuildRecordWithGuard` preserves `created_at` (D-10) and rejects collisions (D-11)
- ✅ `importDashboardDirect` computes SHA-256 hash matching the gateway's `_generate_build_hash` pattern (8-char prefix from hex digest)

## Phase Dependencies Preserved

- **Phase 47 (LIFE-01)** — `created_at` preservation guard implemented in `saveBuildRecordWithGuard`: pre-write GET discovers existing record, preserves `created_at` from existing or falls back to `timestamp` → new record → now
- **Phase 48 (LIFE-05)** — Hash collision detection implemented: identity triple `(dashboard_name, theme, project)` compared before upsert, throws descriptive error on mismatch with existing hash_id
- **Phase 50 (LIFE-07)** — No regression: deploy pattern matches gateway's `_auto_deploy_to_splunk` upsert logic (update-first, create-on-404)

## Threat Surface Scan

No new threat surface introduced beyond plan scope. All operations use Splunk session auth with same-origin cookies (CSRF protection implicit via `credentials: 'include'` + SameSite default). Session timeout handled by Splunk — React inherits logged-in user's identity and RBAC permissions.

## Known Stubs

None — all functions fully implemented with complete logic paths (success, 404 fallback, error handling).

## Self-Check: PASSED

✅ **Modified file exists:**
- `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts` — FOUND

✅ **Commits exist:**
- 737ab7c — feat(53-03): add deploy and builds CRUD functions to lib/splunk.ts
- fd1a20a — feat(53-03): add apps/views listing and import functions to lib/splunk.ts

✅ **Exports verified:**
- All 7 new functions exported
- All existing exports intact (12 existing + 7 new = 19 total exports)

## Next Steps

Plan 53-04 will refactor React components to call these new direct functions instead of gateway proxy endpoints, replacing:
- `saveBuildRecord(record, gatewayUrl, authToken)` → `saveBuildRecordWithGuard(record)`
- `deleteBuildRecord(hashId, gatewayUrl, authToken)` → `deleteBuildDirect(hashId)`
- Gateway `/ui/builds` GET → `getBuildRecords()`
- Gateway `/ui/deploy` POST → `deployDashboardXML(viewName, xmlContent, app)`
- Gateway `/ui/apps` GET → `listSplunkApps()`
- Gateway `/ui/apps/{app}/views` GET → `listSplunkAppViews(appName)`
- Gateway `/ui/import-dashboard` POST → `importDashboardDirect(sourceApp, viewName, project)`

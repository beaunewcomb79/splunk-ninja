---
phase: 53-invert-gateway-splunk-connection-direction-gateway-initiated
plan: 01
subsystem: gateway-refactor
tags:
  - architecture
  - rest-api
  - proxy-removal
  - phase-53
dependency_graph:
  requires: []
  provides:
    - proxy-endpoints-deleted
    - router-cleaned
  affects:
    - agent-gateway/src/ui/router.py
tech_stack:
  added: []
  patterns:
    - endpoint-deletion
    - smoke-testing
key_files:
  created:
    - agent-gateway/tests/test_proxy_endpoints_removed.py
  modified:
    - agent-gateway/src/ui/router.py
decisions:
  - "Kept BuildRecord model for SSE event typing reference (Plan 53-02 dependency)"
  - "Updated module docstring to reflect current 12-endpoint roster"
  - "Smoke test uses minimal FastAPI app with basic app.state setup"
metrics:
  duration_seconds: 324
  completed_date: "2026-04-24T04:07:04Z"
  tasks_completed: 2
  files_modified: 2
  lines_deleted: 1180
  lines_added: 59
---

# Phase 53 Plan 01: Delete Splunk REST Proxy Endpoints — Summary

**One-liner:** Removed all 9 Splunk REST proxy endpoints from gateway router per D-07, leaving only agent orchestration and introspection endpoints.

## Objective

Delete all Splunk REST proxy endpoints from the gateway router per D-07. The gateway must NEVER call Splunk REST API directly (D-03). These proxy endpoints used SPLUNK_PASSWORD to proxy Splunk REST calls on behalf of the React app. The React app will call Splunk directly using session auth instead.

## What Was Done

### Task 1: Delete 9 proxy endpoints and associated models from router.py

**Deleted 9 endpoint functions:**
1. `deploy_dashboard` — `POST /ui/deploy` (lines 499-593)
2. `sync_dashboards` — `POST /ui/sync` (lines 499-563)
3. `get_history` — `GET /ui/history` (lines 499-536)
4. `get_builds` — `GET /ui/builds` (lines 499-722, largest deletion: 224 lines)
5. `save_build` — `POST /ui/builds` (lines 499-671)
6. `delete_build` — `DELETE /ui/builds/{hash_id}` (lines 499-724)
7. `list_splunk_apps` — `GET /ui/apps` (lines 625-704)
8. `list_splunk_app_views` — `GET /ui/apps/{app_name}/views` (lines 625-679)
9. `import_dashboard` — `POST /ui/import-dashboard` (lines 625-797)

**Deleted 4 Pydantic models:**
- `DeployRequest` (lines 159-165)
- `SyncDashboard` (lines 193-196)
- `SyncRequest` (lines 199-202)
- `ImportDashboardRequest` (lines 1480-1486)

**Kept `BuildRecord` model** (lines 167-190) — used by Plan 53-02 for SSE event typing and may still be referenced in tests.

**Kept 12 endpoints per D-12/D-13/D-14:**
- `/ui/health` — public liveness probe
- `/ui/config` — gateway configuration
- `/ui/commands` — command catalog
- `/ui/agents` — agent metadata
- `/ui/themes` — theme catalog
- `/ui/context` — contextual data for command forms
- `/ui/run` — start workflow session
- `/ui/stream/{session_id}` — SSE stream
- `/ui/answer/{session_id}` — resume paused session
- `/ui/cancel/{session_id}` — cancel session
- `/ui/projects` — create project workspace
- `/ui/interview` — AI interview for prompt refinement

**Updated module docstring** to reflect the current 12-endpoint roster (removed references to `/ui/deploy`, `/ui/sync`, `/ui/history`, etc.).

**Verified:** File parses without syntax errors. All 9 proxy endpoints deleted, all 12 kept endpoints present.

**Commit:** `41af961` — `refactor(53-01): delete 9 Splunk REST proxy endpoints from gateway router`

### Task 2: Add smoke test verifying proxy endpoints are removed

Created `agent-gateway/tests/test_proxy_endpoints_removed.py` with:
- **Parametrized test** `test_proxy_endpoints_removed` — verifies all 9 deleted endpoints return 404 or 405
- **Positive test** `test_health_endpoint_kept` — verifies `/ui/health` still returns 200 with `status=ok`
- **Fixture** `client` — minimal FastAPI app with `ui_router` and basic `app.state` setup

**Test coverage:** 10 assertions (9 deleted endpoints + 1 kept endpoint).

**Commit:** `8d94281` — `test(53-01): add smoke test verifying proxy endpoints are removed`

## Deviations from Plan

None — plan executed exactly as written.

## Known Issues

None.

## Threat Flags

None — removal of proxy endpoints REDUCES attack surface (SSRF eliminated per T-53-02).

## Next Steps

**Plan 53-02** will refactor `_auto_deploy_to_splunk` in `session.py` to emit SSE `build_output` events instead of deploying via gateway REST client. React will receive the XML payload and deploy it to Splunk via direct REST call with session auth.

## Verification

All acceptance criteria met:
- ✅ All 9 proxy endpoints deleted from `router.py`
- ✅ All 4 proxy-only Pydantic models deleted
- ✅ `BuildRecord` model kept (1 occurrence)
- ✅ All 12 kept endpoints present
- ✅ File parses without syntax errors
- ✅ Smoke test file created with 10 test cases
- ✅ Automated verification passed: "All 9 proxy endpoints deleted, all 12 kept endpoints present"

## Self-Check

**Created files exist:**
```bash
$ ls -la agent-gateway/tests/test_proxy_endpoints_removed.py
-rw-r--r--@ 1 beaunewcomb  staff  1707 Apr 24 00:06 agent-gateway/tests/test_proxy_endpoints_removed.py
```

**Modified file exists:**
```bash
$ ls -la agent-gateway/src/ui/router.py
-rw-r--r--@ 1 beaunewcomb  staff  24563 Apr 24 00:05 agent-gateway/src/ui/router.py
```

**Commits exist:**
```bash
$ git log --oneline -2
8d94281 test(53-01): add smoke test verifying proxy endpoints are removed
41af961 refactor(53-01): delete 9 Splunk REST proxy endpoints from gateway router
```

## Self-Check: PASSED

All created files exist, all modified files exist, all commits exist in git history.

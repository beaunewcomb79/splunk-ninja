---
phase: 35-build-ux-fixes-sync
plan: 01
subsystem: gateway
tags: [auto-deploy, upsert, sync, build-record]
dependency_graph:
  requires: []
  provides: [auto-deploy, sync-endpoint, final-prompt-field]
  affects: [ui-frontend, splunk-views, kv-store]
tech_stack:
  added: []
  patterns: [upsert-rest-pattern, auto-deploy-on-complete]
key_files:
  created: []
  modified:
    - agent-gateway/src/ui/session.py
    - agent-gateway/src/ui/router.py
    - apps_source/Splunk_Ninja/default/transforms.conf
decisions:
  - "Auto-deploy runs BEFORE complete SSE event so deploy_url is included in the event payload"
  - "Upsert pattern: POST to named resource first (update), fallback to collection POST on 404 (create)"
  - "Deploy URLs use relative format /en-US/app/{app}/{name} instead of absolute http://host:8000/..."
  - "Sync endpoint hardcodes app=Splunk_Ninja since all UI dashboards deploy there"
metrics:
  duration: 4m
  completed: "2026-04-16T04:33:23Z"
  tasks_completed: 3
  tasks_total: 3
  files_modified: 3
---

# Phase 35 Plan 01: Gateway Auto-Deploy, Upsert Fix, Sync Endpoint & BuildRecord Summary

Gateway-side auto-deploy with REST upsert pattern, /ui/sync bulk endpoint, and final_prompt field for full prompt storage.

## What Was Done

### Task 1: Auto-deploy on build completion + fix deploy_dashboard upsert + fix URL format

Added `_auto_deploy_to_splunk` async helper function to session.py that deploys XML dashboard files to Splunk_Ninja app via REST API using the upsert pattern (POST to named resource first, create on 404). Modified `_route_sdk_message` to accept `project_root` parameter and call auto-deploy for each XML output file before emitting the complete SSE event. The complete event now includes a `deploy_url` field (string or null). Fixed `deploy_dashboard` in router.py to use the same upsert pattern instead of always POSTing to the collection (which 409s on existing views). Changed all deploy URLs to relative format `/en-US/app/{app}/{name}`.

**Commit:** 7945be4

### Task 2: Add POST /ui/sync endpoint for page-load dashboard sync

Added `SyncDashboard` and `SyncRequest` Pydantic models and the `sync_dashboards` endpoint (`POST /ui/sync`) to router.py. The endpoint accepts a list of dashboard file paths, validates each for path traversal (must start with `projects/` and end with `.json`), reads companion XML files, and upserts each to Splunk_Ninja via REST API. Returns `{"synced": [...], "failed": [...]}` for frontend status reporting. Protected by `_verify_ui_token` dependency.

**Commit:** e71306f

### Task 3: Add final_prompt to BuildRecord model and transforms.conf

Added `final_prompt: str = ""` field to the `BuildRecord` Pydantic model in router.py (positioned after `prompt_summary`). Updated the `ninja_dashboard_builds` KV Store stanza in transforms.conf to include `final_prompt` in `fields_list` after `prompt_summary`. This enables storing the full user prompt text alongside the existing truncated summary.

**Commit:** 223b408

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Added httpx import to session.py**
- **Found during:** Task 1
- **Issue:** `_auto_deploy_to_splunk` uses `httpx.AsyncClient` but httpx was not imported in session.py
- **Fix:** Added `import httpx` to the import block
- **Files modified:** agent-gateway/src/ui/session.py
- **Commit:** 7945be4

## Verification Results

All 13 verification checks passed:
- `_auto_deploy_to_splunk` function exists in session.py
- Auto-deploy called before complete event enqueue
- `deploy_url` field included in complete SSE event
- `deploy_dashboard` uses upsert pattern (update_url to named resource)
- Deploy URLs use `/en-US/app/` prefix (relative)
- `SyncRequest` and `SyncDashboard` models exist
- `sync_dashboards` endpoint with `/sync` route
- Auth dependency (`_verify_ui_token`) on sync endpoint
- Path traversal validation (`startswith("projects/")`)
- `final_prompt` in BuildRecord model
- `final_prompt` in transforms.conf fields_list

## Threat Surface

No new threat surface beyond what was planned. All three mitigations from the threat model are implemented:
- T-35-01: Path traversal validation on sync endpoint (projects/ prefix + .json suffix)
- T-35-02: _verify_ui_token dependency on /ui/sync endpoint
- T-35-03: Auto-deploy errors logged server-side only, deploy_url returns null on failure

## Self-Check: PASSED

All files exist, all commits verified, SUMMARY.md created.

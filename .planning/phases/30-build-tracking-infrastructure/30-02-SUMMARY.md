---
phase: 30-build-tracking-infrastructure
plan: "02"
subsystem: build-tracking
tags: [kvstore, gateway, api, builds]
dependency_graph:
  requires: []
  provides: [ninja_dashboard_builds-collection, GET-/ui/builds, POST-/ui/builds]
  affects: [agent-gateway, Splunk_Ninja-app]
tech_stack:
  added: []
  patterns: [kvstore-crud, pydantic-request-model, httpx-async-client]
key_files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/default/collections.conf
    - apps_source/Splunk_Ninja/default/transforms.conf
    - agent-gateway/src/ui/router.py
decisions:
  - "hash_id used as KV Store _key for idempotent upserts — re-saving the same build is safe"
  - "GET /builds returns [] on error for graceful frontend degradation, consistent with /history pattern"
  - "POST /builds raises HTTPException(500) on KV Store failure so caller knows the save failed"
metrics:
  duration_minutes: 5
  completed_at: "2026-04-16T01:15:28Z"
  tasks_completed: 2
  tasks_total: 2
  files_modified: 3
---

# Phase 30 Plan 02: Build Tracking KV Store + Gateway Endpoints Summary

**One-liner:** KV Store collection `ninja_dashboard_builds` with gateway CRUD endpoints (GET/POST `/ui/builds`) using hash_id as idempotent upsert key.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Add ninja_dashboard_builds to collections.conf and transforms.conf | 1d67ea7 | collections.conf, transforms.conf |
| 2 | Add GET /ui/builds and POST /ui/builds endpoints to router.py | 0fe1b00 | router.py |

## What Was Built

### KV Store Collection (Task 1)

`apps_source/Splunk_Ninja/default/collections.conf` — appended `[ninja_dashboard_builds]` stanza with `enforceTypes = false` and `replicate = false`, following the existing pattern used by `ninja_workflow_runs` and `ninja_gateway_connections`.

`apps_source/Splunk_Ninja/default/transforms.conf` — appended `[ninja_dashboard_builds]` stanza with `external_type = kvstore`, `collection = ninja_dashboard_builds`, and a complete `fields_list` containing all 9 required fields:

- `_key` — auto-set to hash_id on write
- `hash_id` — 8-char SHA256 prefix (matches filename hash from Plan 01)
- `dashboard_name` — base name (e.g., "splunk-usage-stats")
- `version` — version string (e.g., "1")
- `theme` — theme name (e.g., "ocean-glass") or empty string
- `timestamp` — ISO 8601 build completion time
- `project` — project/workspace name
- `prompt_summary` — first 200 chars of user prompt
- `file_path` — relative path to dashboard JSON file
- `splunk_app_target` — Splunk app the dashboard was deployed to

### Gateway Endpoints (Task 2)

`agent-gateway/src/ui/router.py` additions:

**`BuildRecord` Pydantic model** — validates all 9 fields at the trust boundary (T-30-03 mitigation). `theme`, `project`, and `prompt_summary` default to empty string; all other fields are required.

**`GET /ui/builds`** — queries `ninja_dashboard_builds` with `sort=timestamp`, `sort_dir=desc`, `count=100`. Returns `[]` on any error (graceful degradation). Auth required via `_verify_ui_token`.

**`POST /ui/builds`** — writes a `BuildRecord` to KV Store with `_key` set to `hash_id` (idempotent upsert). Returns `{"status": "saved", "hash_id": "..."}` on success. Raises `HTTPException(500)` on KV Store failure. Auth required via `_verify_ui_token`.

Both endpoints follow the identical httpx/KV Store pattern established by `GET /history`.

## Decisions Made

1. **hash_id as _key for idempotent upserts** — using hash_id (the 8-char SHA256 prefix from the filename) as `_key` means re-saving the same build is safe and overwrites rather than duplicates.
2. **GET returns [] on error** — consistent with the `/history` endpoint's graceful degradation pattern; the frontend renders an empty state rather than crashing.
3. **POST raises 500 on error** — unlike GET, callers need to know if a build save failed so they can retry or alert the user.

## Deviations from Plan

None - plan executed exactly as written.

## Threat Coverage

| Threat ID | Mitigation Applied |
|-----------|-------------------|
| T-30-03 (Tampering) | Pydantic BuildRecord validates all fields; _key server-controlled as hash_id; auth required |
| T-30-05 (Spoofing) | Both endpoints use `Depends(_verify_ui_token)` |
| T-30-06 (DoS) | Pydantic validates payload; httpx timeout=10s on all KV Store calls |

## Known Stubs

None — no placeholder values or hardcoded empty data introduced.

## Self-Check

- [x] `apps_source/Splunk_Ninja/default/collections.conf` contains `[ninja_dashboard_builds]`
- [x] `apps_source/Splunk_Ninja/default/transforms.conf` contains all 9 fields in `fields_list`
- [x] `agent-gateway/src/ui/router.py` contains `BuildRecord`, `get_builds`, `save_build`, `ninja_dashboard_builds`
- [x] Commit `1d67ea7` exists (Task 1)
- [x] Commit `0fe1b00` exists (Task 2)
- [x] Python syntax check passed on router.py

## Self-Check: PASSED

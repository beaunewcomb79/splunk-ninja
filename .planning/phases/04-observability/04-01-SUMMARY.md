---
phase: 04-observability
plan: "01"
subsystem: gateway-observability
tags: [hec, telemetry, session-manager, splunk-user, dual-write]
dependency_graph:
  requires: []
  provides: [hec-dual-write, llm-metrics, splunk-user-identity]
  affects: [agent-gateway/src/ui/session.py, agent-gateway/src/ui/router.py, agent-gateway/src/main.py, apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts, apps_source/Splunk_Ninja/ui-src/src/components/workflow/WorkflowRunner.tsx]
tech_stack:
  added: []
  patterns: [fire-and-forget HEC writes, TYPE_CHECKING guard for circular imports, Splunk REST current-context for user identity]
key_files:
  created: []
  modified:
    - agent-gateway/src/ui/session.py
    - agent-gateway/src/ui/router.py
    - agent-gateway/src/main.py
    - apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/WorkflowRunner.tsx
decisions:
  - "Use _hec_writer._post() directly (not send_event) to omit the index field per D-41"
  - "TYPE_CHECKING guard avoids circular import between session.py and hec.py"
  - "getSplunkUser() calls /en-US/splunkd/__raw/services/authentication/current-context with credentials:include"
  - "splunk_user defaults to empty string in all signatures — backward compatible"
metrics:
  duration_seconds: 111
  completed_date: "2026-04-13"
  tasks_completed: 2
  files_modified: 5
---

# Phase 4 Plan 1: HEC Dual-Write and Splunk User Identity Summary

**One-liner:** Async fire-and-forget HEC dual-write on every SSE event with structured activity telemetry and end-to-end Splunk user identity propagation.

## What Was Built

Every SSE event emitted by the gateway session manager is now simultaneously written to Splunk HEC with full structured metadata. LLM token usage is extracted from Claude CLI `result` events and logged as a separate `llm_usage` HEC event. Splunk user identity flows end-to-end: the React frontend fetches the authenticated username via the Splunk REST API, includes it in the POST `/ui/run` request body, and it propagates through session creation into every HEC event.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | HEC dual-write in session.py and LLM metric extraction | 1a38c9f | agent-gateway/src/ui/session.py, agent-gateway/src/main.py |
| 2 | Pass splunk_user from React frontend through gateway API | 38e2726 | agent-gateway/src/ui/router.py, apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts, apps_source/Splunk_Ninja/ui-src/src/components/workflow/WorkflowRunner.tsx |

## Decisions Made

| Decision | Rationale |
|----------|-----------|
| Call `_hec_writer._post()` directly | `send_event()` always adds an `index` field via `_build_payload()` — D-41 requires no `index` key so the HEC token's default routing applies |
| `TYPE_CHECKING` guard for HECWriter import | Avoids circular import (session.py ← ui/__init__ ← main.py ← hec.py) while preserving type annotation for editors |
| `set_hec_writer` called inside lifespan after `app.state.hec = hec` | Ensures hec is fully initialized before being wired; import is local to lifespan to avoid module-level circular dependency |
| `getSplunkUser()` returns `"unknown"` on all errors | Robustness: user identity is informational (audit trail), not used for authorization; failures must never break workflow start |

## Verification Results

All plan verification checks passed:
- `session.py` syntax valid
- `router.py` syntax valid
- `main.py` syntax valid
- `ninja:activity` appears 2 times in session.py (SSE events + LLM usage)
- `splunk_user` appears 5 times in session.py (field, HEC payload x2, LLM payload, create_session param)
- `getSplunkUser` exported from splunk.ts
- `splunk_user` in WorkflowRunner.tsx POST body

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None. All data paths are wired: HEC writes use real `_hec_writer._post()`, `getSplunkUser()` calls the live Splunk REST endpoint, and `splunk_user` propagates through the full call chain.

## Threat Surface

No new network endpoints or auth paths introduced. The `splunk_user` field is accepted from the client as informational only (T-04-01: spoofing accepted — field supplements Splunk's own audit trail, not used for authorization). HEC writes go to the existing configured HEC token destination (T-04-02: mitigated by existing Splunk auth). HEC failures are silent catch-and-log (T-04-03: mitigated by fire-and-forget pattern).

## Self-Check: PASSED

| Item | Status |
|------|--------|
| agent-gateway/src/ui/session.py | FOUND |
| agent-gateway/src/ui/router.py | FOUND |
| agent-gateway/src/main.py | FOUND |
| apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts | FOUND |
| apps_source/Splunk_Ninja/ui-src/src/components/workflow/WorkflowRunner.tsx | FOUND |
| .planning/phases/04-observability/04-01-SUMMARY.md | FOUND |
| commit 1a38c9f | FOUND |
| commit 38e2726 | FOUND |

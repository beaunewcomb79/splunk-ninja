---
phase: 53-invert-gateway-splunk-connection-direction-gateway-initiated
plan: 02
subsystem: gateway
tags:
  - refactor
  - architecture
  - sse
  - connection-inversion
dependency_graph:
  requires:
    - 53-01
  provides:
    - sse-build-output-delivery
    - optional-splunk-credentials
  affects:
    - agent-gateway/src/ui/session.py
    - agent-gateway/src/main.py
    - agent-gateway/src/config.py
tech_stack:
  added: []
  patterns:
    - SSE event emission for build output
    - React-side deployment with session auth
    - Optional SplunkConfig credentials
key_files:
  created:
    - agent-gateway/tests/test_session_build_output.py
  modified:
    - agent-gateway/src/ui/session.py
    - agent-gateway/src/main.py
    - agent-gateway/src/config.py
decisions:
  - Replace _auto_deploy_to_splunk with SSE build_output emission
  - Remove startup lookup deployment (D-06)
  - Make SPLUNK_PASSWORD optional (ML-only after Phase 53)
metrics:
  duration_minutes: 3
  tasks_completed: 3
  files_modified: 4
  lines_added: 148
  lines_removed: 161
  test_coverage: 4 test cases added
  completed_date: 2026-04-24
---

# Phase 53 Plan 02: Gateway Build Output SSE Emission Summary

**One-liner:** Gateway now emits dashboard XML via SSE events instead of deploying directly to Splunk, enabling React to deploy using session auth and removing SPLUNK_PASSWORD dependency from the build flow.

## What Was Built

Refactored the gateway's build output delivery to use SSE events instead of direct Splunk REST calls. The gateway no longer calls Splunk REST API with SPLUNK_PASSWORD during the dashboard build flow — all deployment happens in React using session auth.

### Task 1: Replace _auto_deploy_to_splunk with SSE build_output emission (721d570)

**Objective:** Eliminate direct Splunk REST calls from the gateway build flow per D-03.

**Changes:**
- **DELETED:** `_auto_deploy_to_splunk` function (100 lines) that used httpx + subprocess to deploy XML and fix filesystem permissions
- **ADDED:** `_emit_build_output` async function (51 lines) that reads XML from gateway filesystem and emits SSE event with full payload
- **UPDATED:** `_route_sdk_message` error branch to call `_emit_build_output` instead of `_auto_deploy_to_splunk`
- **UPDATED:** `_route_sdk_message` success branch to call `_emit_build_output` for all XML files
- **REMOVED:** `deploy_url` field from error and complete SSE event payloads (React determines URL after successful deploy)
- **REMOVED:** `import httpx` (no longer used anywhere in session.py)

**Rationale:** Per D-03, the gateway must NEVER call Splunk REST API directly. Build output flows to React via SSE (D-04), and React deploys using the logged-in user's session auth. This removes the need for SPLUNK_PASSWORD in the build flow and enables the gateway to run on a separate machine from Splunk (D-01).

**Files:** agent-gateway/src/ui/session.py

### Task 2: Delete _startup_deploy_lookups and make SplunkConfig optional (48d7fce)

**Objective:** Remove Splunk filesystem operations from gateway startup per D-06.

**Changes:**
- **DELETED:** `_startup_deploy_lookups` async function (53 lines) that used subprocess + httpx to copy lookup CSVs to Splunk filesystem
- **DELETED:** `asyncio.create_task(_startup_deploy_lookups())` call
- **DELETED:** Background sync comment section
- **UPDATED:** `SplunkConfig.password` description: "optional — only used by ML module agents; UI proxy endpoints removed in Phase 53"
- **UPDATED:** `SplunkConfig.hec_token` description: "optional — only used for telemetry writes; empty disables HEC"
- **UPDATED:** `require_auth()` docstring and error message with Phase 53 context (ML-only)

**Rationale:** Per D-06, the gateway has no business writing to the Splunk filesystem. The gateway and Splunk may run on different machines (D-01), so filesystem operations like `sudo cp` are invalid in the general case. Lookup CSV deployment will be handled by React in a future phase if needed. Per D-09, SPLUNK_PASSWORD and SPLUNK_HEC_TOKEN become optional — only used by ML module agents for drift/quality analysis, not for UI operations.

**Files:** agent-gateway/src/main.py, agent-gateway/src/config.py

### Task 3: Add test for build_output SSE event emission (deeeb09)

**Objective:** Verify SSE event shape and contract compliance (D-04, D-03).

**Changes:**
- **CREATED:** `test_session_build_output.py` with 4 test cases:
  1. `test_build_output_emits_xml_content` — verifies event contains full XML payload
  2. `test_build_output_includes_json_companion` — verifies JSON companion included when available
  3. `test_build_output_missing_xml_no_event` — verifies no event emitted when XML missing
  4. `test_no_splunk_password_in_build_output` — verifies no httpx calls made (D-03 enforcement)

**Rationale:** Tests enforce the Phase 53 contract: gateway emits SSE events instead of calling Splunk REST API directly. The `test_no_splunk_password_in_build_output` test uses `patch("httpx.AsyncClient")` to ensure no outbound HTTP calls are made, proving D-03 compliance.

**Files:** agent-gateway/tests/test_session_build_output.py

## Deviations from Plan

None. Plan executed exactly as written.

## Architecture Impact

**Before Phase 53:**
```
Gateway (session.py)
  ├─ Agent builds dashboard JSON/XML
  ├─ _auto_deploy_to_splunk (httpx + subprocess)
  │   ├─ POST to Splunk REST with SPLUNK_PASSWORD
  │   ├─ sudo cp + chmod on Splunk filesystem
  │   └─ POST to views/_reload endpoint
  └─ SSE complete event with deploy_url
```

**After Phase 53 Plan 02:**
```
Gateway (session.py)
  ├─ Agent builds dashboard JSON/XML
  ├─ _emit_build_output (no Splunk interaction)
  │   ├─ Read XML from gateway filesystem
  │   └─ Emit SSE build_output event with full payload
  └─ SSE complete event (no deploy_url)

React App (receives SSE)
  ├─ Handle build_output event
  ├─ POST XML to Splunk REST with session auth
  └─ Determine deploy_url from response
```

**Key Changes:**
1. **No SPLUNK_PASSWORD in build flow** — gateway never calls Splunk REST during dashboard builds
2. **No filesystem assumptions** — gateway doesn't need `/opt/splunk/` access; XML read from local projects/ directory
3. **Session auth path** — React uses `credentials: 'include'` (Splunk session cookies) for all Splunk operations
4. **SSE payload delivery** — XML content flows back to React via SSE event, not via filesystem or deploy URL

## Verification

All acceptance criteria met:

**Task 1 (session.py):**
- ✅ `_auto_deploy_to_splunk` deleted (0 references)
- ✅ `_emit_build_output` added (3 references: definition + 2 call sites)
- ✅ `build_output` SSE event type (6 occurrences)
- ✅ `require_auth` removed from session.py (0 references)
- ✅ `subprocess` removed (0 imports, 1 comment-only reference)
- ✅ `deploy_url` removed from SSE events (0 references)
- ✅ `_route_sdk_message` preserved (5 references)
- ✅ Python syntax valid

**Task 2 (main.py + config.py):**
- ✅ `_startup_deploy_lookups` deleted (0 references)
- ✅ "deploy lookups" comment removed (0 references)
- ✅ `sudo` removed (0 references)
- ✅ `lifespan` preserved (3 references)
- ✅ "Phase 53" in config.py (3 references)
- ✅ `require_auth` preserved in config.py (1 reference)
- ✅ Python syntax valid (both files)

**Task 3 (tests):**
- ✅ File exists: `agent-gateway/tests/test_session_build_output.py`
- ✅ `test_build_output_emits_xml_content` defined (1 reference)
- ✅ `test_no_splunk_password_in_build_output` defined (1 reference)
- ✅ `build_output` event type tested (14 occurrences)
- ✅ Python syntax valid

## Known Stubs

None. All functionality is complete.

## Threat Flags

None detected. All files modified are gateway internal refactoring — no new network endpoints, auth paths, file access patterns, or schema changes at trust boundaries.

## Self-Check: PASSED

**Files created:**
- ✅ `agent-gateway/tests/test_session_build_output.py` exists

**Files modified:**
- ✅ `agent-gateway/src/ui/session.py` exists
- ✅ `agent-gateway/src/main.py` exists
- ✅ `agent-gateway/src/config.py` exists

**Commits:**
- ✅ `721d570` exists: refactor(53-02): replace _auto_deploy_to_splunk with SSE build_output emission
- ✅ `48d7fce` exists: refactor(53-02): remove startup lookup deploy and make SplunkConfig optional
- ✅ `deeeb09` exists: test(53-02): add build_output SSE event emission tests

## What's Next

**Immediate (Phase 53 continuations):**
1. **Plan 53-03:** Delete REST proxy endpoints from router.py (deploy, sync, builds CRUD, history, apps, views, import, projects)
2. **Plan 53-04:** Extend React `lib/splunk.ts` with direct REST operations (deploy XML, apps/views listing, KV Store write guards)
3. **Plan 53-05:** Update React SSE handler to consume build_output events and deploy to Splunk

**Future phases:**
- Phase 54: Move KV Store write guards (created_at preservation, hash collision check) to React
- Phase 55: Remove or deprecate ML module Splunk client if session auth path can be extended

## Lessons Learned

**What worked well:**
- Clear separation of concerns: gateway owns agent orchestration, React owns Splunk interaction
- SSE event emission is simpler than REST proxy pattern — no auth management, no HTTP client lifecycle
- `_emit_build_output` is 51 lines vs `_auto_deploy_to_splunk` 100 lines — payload delivery is cleaner than deploy logic

**Challenges:**
- None encountered during implementation

**Patterns to reuse:**
- SSE payload delivery for large artifacts (XML, JSON) instead of file paths or URLs
- Optional config fields with updated descriptions (Phase 53 context) for backward compatibility
- Test-driven contract verification (D-03 enforcement via httpx mock)

---

*Summary created: 2026-04-24*
*Plan execution: 3 minutes*
*Commits: 721d570, 48d7fce, deeeb09*

---
phase: 35-build-ux-fixes-sync
plan: 02
subsystem: frontend
tags: [zustand, sse, build-records, state-management]
dependency_graph:
  requires: []
  provides: [buildListVersion, UsageStats, finalPrompt, deployUrl-passthrough]
  affects: [BuildsSection, useWorkflowSSE, workflowStore]
tech_stack:
  added: []
  patterns: [monotonic-counter-re-fetch, sse-event-field-extraction]
key_files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts
    - apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx
decisions:
  - buildListVersion is a monotonic counter, intentionally NOT reset by reset() -- only incremented by completeSession
  - deploy_url extracted from SSE event and merged with existing deployUrl via fallback (deployUrl ?? state.deployUrl)
metrics:
  duration: 127s
  completed: "2026-04-16T04:31:56Z"
  tasks_completed: 2
  tasks_total: 2
  files_modified: 4
---

# Phase 35 Plan 02: Frontend State and Data Flow Fixes Summary

Extended workflowStore with usage/prompt/deployUrl/buildListVersion state, fixed three SSE complete handler bugs, and added auto-refresh to BuildsSection.

## What Was Done

### Task 1: Extend workflowStore and BuildRecord interface
**Commit:** `5c26b88`

- Added `UsageStats` interface export to workflowStore.ts (model, input_tokens, output_tokens, cost_usd, duration_ms)
- Added `buildUsage`, `finalPrompt`, `buildListVersion` fields to WorkflowState interface and initial state
- Updated `completeSession` signature from `(files: string[])` to `(files, usage?, finalPrompt?, deployUrl?)` with updater function that increments buildListVersion
- Updated `startSession` to clear buildUsage/finalPrompt on new session start
- Updated `reset` to clear buildUsage/finalPrompt but preserve buildListVersion (monotonic counter)
- Added `final_prompt?: string` field to BuildRecord interface in splunk.ts

### Task 2: Fix useWorkflowSSE complete handler and BuildsSection re-fetch
**Commit:** `9a5bb27`

- Fixed `project` field in saveBuildRecord: changed from `''` (empty string) to `parsed.app` (UX-05 bug fix)
- Added `final_prompt: argumentInput` to saveBuildRecord call (UX-04 new feature)
- Extract `usage` and `deploy_url` from SSE complete event with proper type casting
- Pass all four arguments to `completeSession(files, usage, argumentInput, deployUrl)` instead of just files
- Added `useWorkflowStore` import and `buildListVersion` subscription to BuildsSection.tsx
- Added `buildListVersion` to useEffect dependency array so builds list re-fetches automatically after completion

## Deviations from Plan

None -- plan executed exactly as written.

## Verification Results

- `buildListVersion` increments in `completeSession` and is in BuildsSection useEffect deps: PASS
- `project: parsed.app` in saveBuildRecord (not empty string): PASS
- `final_prompt: argumentInput` in saveBuildRecord (full text): PASS
- `completeSession` accepts and stores usage, finalPrompt, and deployUrl: PASS
- `BuildRecord` interface has `final_prompt` field: PASS
- `UsageStats` interface exported from workflowStore.ts: PASS

## Self-Check: PASSED

All 4 modified files verified on disk. Both commit hashes (5c26b88, 9a5bb27) confirmed in git log.

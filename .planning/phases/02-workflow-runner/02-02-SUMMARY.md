---
phase: 02-workflow-runner
plan: "02"
subsystem: ui-state-management
tags: [react, zustand, sse, kv-store, shadcn, typescript]
dependency_graph:
  requires: []
  provides: [workflowStore, useSSEStream, splunk-run-history, shadcn-primitives]
  affects: [02-03, 02-04, 02-05, 02-06]
tech_stack:
  added: [dialog, select, checkbox, textarea, scroll-area, progress (shadcn)]
  patterns: [zustand-store, sse-eventsource, kv-store-crud]
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useSSEStream.ts
    - apps_source/Splunk_Ninja/ui-src/src/components/ui/dialog.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/ui/select.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/ui/checkbox.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/ui/textarea.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/ui/scroll-area.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/ui/progress.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts
decisions:
  - Auth token for SSE passed as query param (native EventSource cannot send Authorization header)
  - useRef pattern for onEvent callback avoids recreating EventSource on render cycles
  - INITIAL_STEPS defined as constant to support both startSession reset and store reset actions
metrics:
  duration_minutes: 1
  completed_date: "2026-04-13"
  tasks_completed: 2
  tasks_total: 2
  files_created: 9
  files_modified: 1
---

# Phase 02 Plan 02: State Management Infrastructure Summary

Zustand workflowStore, native SSE hook, KV Store run history helpers, and 6 shadcn primitives — all TypeScript-clean, enabling all remaining workflow runner UI plans.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Install shadcn components and create workflowStore | 6a4b116 | 7 files created |
| 2 | Create useSSEStream hook and extend splunk.ts with run history | 9cea6ae | 2 files (1 created, 1 modified) |

## What Was Built

### Task 1: shadcn Components + workflowStore

Six shadcn/ui primitives installed via `npx shadcn@latest add`:
- `dialog.tsx` — abort confirmation modal
- `select.tsx` — command/option dropdowns
- `checkbox.tsx` — multi-select Q&A forms
- `textarea.tsx` — free-text argument input
- `scroll-area.tsx` — log terminal scrolling
- `progress.tsx` — step progress indicator

Zustand `workflowStore` created following the exact `gatewayStore.ts` pattern with:
- **Types exported:** `StepStatus`, `WorkflowPhase`, `CommandMeta`, `StepState`, `QuestionPayload`, `RunHistoryItem`
- **State:** command catalog, active session (phase, sessionId, steps, logLines, currentQuestion, outputFiles), run history
- **6 initial pipeline steps:** Builder, Optimizer, Viz Tuner, Theme Builder, Validator, Deploy (all `idle`)
- **All 14 actions:** selectCommand, clearCommand, setArguments, startSession, appendLogLine, updateStep, setQuestion, completeSession, failSession, cancelSession, setDeployUrl, reset, setCommands, setRunHistory

### Task 2: useSSEStream Hook + splunk.ts Extension

`useSSEStream` hook:
- Uses native browser `EventSource` (no npm library required)
- Auth token passed as `?token=` query param (EventSource cannot send custom headers)
- Registers listeners for all 6 SSE event types: `progress`, `question`, `tool_use`, `heartbeat`, `complete`, `error`
- `useRef` for `onEvent` callback prevents EventSource recreation on re-renders
- Browser handles `Last-Event-ID` reconnect automatically
- Cleanup via `es.close()` in `useEffect` return

`splunk.ts` extended with:
- `RunHistoryRecord` interface matching KV Store schema
- `getRunHistory()` — fetches latest 50 records from `ninja_workflow_runs`, sorted desc by `started_at`
- `saveRunHistory()` — POST to `ninja_workflow_runs` (Splunk generates `_key`)
- Both functions reuse existing `KV_BASE` constant and `credentials: 'include'` pattern
- Existing `getGatewayConfig` and `saveGatewayConfig` unchanged

## Verification

- `npx tsc --noEmit` exits 0 (no TypeScript errors)
- All 6 shadcn components exist in `src/components/ui/`
- workflowStore imports from `zustand` and exports `useWorkflowStore`
- useSSEStream uses native `new EventSource(url)` — no npm eventsource package
- splunk.ts contains both `getRunHistory` and `saveRunHistory` with `ninja_workflow_runs`

## Deviations from Plan

None — plan executed exactly as written.

Node modules were not pre-installed in the worktree; `npm install --legacy-peer-deps` was run to enable TypeScript compilation verification. This is expected in a fresh worktree.

## Known Stubs

None. Infrastructure layer — no rendering stubs.

## Threat Flags

None. No new network endpoints or auth paths introduced beyond what was specified in the plan's threat model (T-02-06, T-02-07 accepted).

## Self-Check: PASSED

All created files verified to exist:
- `src/components/ui/dialog.tsx` — FOUND
- `src/components/ui/select.tsx` — FOUND
- `src/components/ui/checkbox.tsx` — FOUND
- `src/components/ui/textarea.tsx` — FOUND
- `src/components/ui/scroll-area.tsx` — FOUND
- `src/components/ui/progress.tsx` — FOUND
- `src/stores/workflowStore.ts` — FOUND
- `src/hooks/useSSEStream.ts` — FOUND
- `src/lib/splunk.ts` (modified) — FOUND

Commits verified:
- `6a4b116` — feat(02-02): install shadcn components and create workflowStore
- `9cea6ae` — feat(02-02): add useSSEStream hook and extend splunk.ts with run history

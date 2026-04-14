---
phase: 10-sse-pipeline-fix
plan: "02"
subsystem: ui-src
tags: [refactor, sse, hooks, dead-code]
dependency_graph:
  requires: []
  provides: [useWorkflowSSE]
  affects: [DashboardsView, ThemesView, workflowStore, useThemeList]
tech_stack:
  added: []
  patterns: [shared-hook-extraction, step-transition-auto-complete]
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx
    - apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx
    - apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useThemeList.ts
  deleted:
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useElapsedTimer.ts
    - apps_source/Splunk_Ninja/ui-src/src/components/pipeline/InfoBubble.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/WorkflowRunner.tsx
decisions:
  - "selectedCommand passed as hook param (not from store) — preserves Pitfall 3 separation"
  - "Both views keep saveRunHistory for handleAbort (cancelled status) — hook handles complete/error only"
metrics:
  duration: "~12 minutes"
  completed: "2026-04-14T03:49:00Z"
  tasks_completed: 2
  files_changed: 8
---

# Phase 10 Plan 02: SSE Hook Extraction & Dead Code Removal Summary

**One-liner:** Extracted duplicate SSE handler into shared `useWorkflowSSE` hook with step-transition auto-complete (PIP-03); deleted three dead v1.0 files (InfoBubble, WorkflowRunner, useElapsedTimer).

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Create useWorkflowSSE hook with step-transition auto-complete | 02a40d8 | hooks/useWorkflowSSE.ts (created) |
| 2 | Wire views to useWorkflowSSE and remove dead code | a4cee84 | DashboardsView.tsx, ThemesView.tsx, workflowStore.ts, useThemeList.ts, 3 deleted |

## What Was Built

### useWorkflowSSE.ts

New shared hook at `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` that:

- Exports `parseBubbleMessage` and `formatLogLine` as module-level utility functions (available for future test use)
- Implements step-transition auto-complete: before calling `updateStep(event.step, 'running')`, finds any currently running step with a different name and auto-completes it — fixes PIP-03 where previously running DAG nodes never turned green when the next step started
- Handles all SSE event types: `progress`, `question`, `tool_use`, `heartbeat`, `complete`, `error`
- Marks the final step green on `complete` event
- Saves run history to KV Store on `complete` and `error` events
- Accepts `selectedCommand` as a parameter (not from store) to preserve Pitfall 3 separation
- Wires to `useSSEStream` as the final call in the hook

### Views simplified

Both `DashboardsView.tsx` and `ThemesView.tsx`:
- Replaced `import { useSSEStream, type SSEEvent }` with `import { useWorkflowSSE }`
- Removed ~70 lines of inline SSE handler code each (parseBubbleMessage, formatLogLine, handleSSEEvent useCallback, useSSEStream call)
- Trimmed store destructure: removed `appendLogLine`, `updateStep`, `completeSession` (now consumed inside hook)
- Single replacement line: `useWorkflowSSE(gatewayUrl, sessionId, authToken, selectedCommand)`
- Phase 13 scope items preserved in ThemesView: `THEME_COMMANDS`, `agentDescription`, `CommandGrid`

### Stale comments updated

- `workflowStore.ts` line 17: `"drives InfoBubble"` → `"drives ChatBubble"`
- `useThemeList.ts` docstring: `"PipelineView/WorkflowRunner"` → `"DashboardsView"`

### Dead code deleted (PIP-05)

Pre-deletion grep confirmed zero live imports from any non-dead-code file for all three:
- `hooks/useElapsedTimer.ts` — only imported by InfoBubble (dead)
- `components/pipeline/InfoBubble.tsx` — no live imports; replaced by ChatBubble in v1.1
- `components/workflow/WorkflowRunner.tsx` — no live imports; absorbed into DashboardsView in v1.1

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None. All functionality is wired end-to-end.

## Threat Flags

No new security surface introduced. The hook consolidation does not add new network endpoints, auth paths, or trust boundary crossings. Threat mitigations T-10-04 through T-10-07 from the plan's threat model are implemented as designed:
- `event.step` only used as a lookup key against INITIAL_STEPS (6 known names)
- Switch statement handles only known event types
- `useSSEStream` wraps JSON.parse in try/catch

## Self-Check

### Files exist:
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` — FOUND
- DashboardsView.tsx contains `useWorkflowSSE` — FOUND
- ThemesView.tsx contains `useWorkflowSSE` — FOUND

### Deleted files absent:
- `src/hooks/useElapsedTimer.ts` — DELETED (confirmed)
- `src/components/pipeline/InfoBubble.tsx` — DELETED (confirmed)
- `src/components/workflow/WorkflowRunner.tsx` — DELETED (confirmed)

### Commits exist:
- `02a40d8` feat(10-02): create useWorkflowSSE hook — FOUND
- `a4cee84` feat(10-02): wire views to useWorkflowSSE, remove dead code files — FOUND

### TypeScript build: PASSED (zero errors)

## Self-Check: PASSED

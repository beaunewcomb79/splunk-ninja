---
phase: 11-audit-log
plan: "01"
subsystem: ui-workflow-store
tags: [zustand, sse, audit-log, typescript]
dependency_graph:
  requires: []
  provides: [agentLogs-state, appendAgentLog-action, AgentLogEntry-type]
  affects: [useWorkflowSSE, workflowStore]
tech_stack:
  added: []
  patterns: [500-entry-cap-per-key, satisfies-type-assertion]
key_files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts
decisions:
  - "500-entry cap per agent key matches T-02-13 pattern (5000 logLines / ~6 agents); mitigates T-11-01/02 DoS via SSE flood"
  - "satisfies AgentLogEntry used at call sites for inline type safety without extra variable"
metrics:
  duration: "2 minutes"
  completed: "2026-04-14T04:01:44Z"
  tasks_completed: 2
  tasks_total: 2
  files_modified: 2
---

# Phase 11 Plan 01: Audit Log Data Layer Summary

Per-agent structured log data layer using `AgentLogEntry` type stored in `agentLogs: Record<string, AgentLogEntry[]>` with 500-entry cap and SSE population on progress/tool_use events.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Add AgentLogEntry type and agentLogs state to workflowStore | af90abb | workflowStore.ts |
| 2 | Populate agentLogs from SSE events in useWorkflowSSE | 09024ee | useWorkflowSSE.ts |

## What Was Built

**workflowStore.ts additions:**
- `AgentLogEntry` interface exported: `{ ts: number, type: 'progress' | 'tool_use', message: string }`
- `agentLogs: Record<string, AgentLogEntry[]>` state field
- `appendAgentLog(stepName, entry)` action — appends to per-agent list, caps at 500 entries (T-11-01/02 mitigation)
- `agentLogs: {}` cleared in initial state, `startSession`, and `reset` (3 total reset points)

**useWorkflowSSE.ts additions:**
- `AgentLogEntry` imported from workflowStore
- `appendAgentLog` destructured from store
- In `progress` case: calls `appendAgentLog(event.step, { ts, type: 'progress', message })` when `event.step` is present
- In `tool_use` case: calls `appendAgentLog(event.step, { ts, type: 'tool_use', message: 'toolName: input[:120]' })` when `event.step` is present
- `appendAgentLog` added to `useCallback` dependency array

## Deviations from Plan

None — plan executed exactly as written. The `satisfies AgentLogEntry` assertion was added at both call sites as a minor enhancement for inline type safety; it adds no runtime cost and eliminates the need for intermediate typed variables.

## Known Stubs

None. This plan creates a pure data layer — no UI rendering, no data flows to components yet. Plan 02 will consume `agentLogs` in the accordion UI.

## Threat Flags

None. All trust boundaries from the plan's threat model were addressed:
- T-11-01/02 (DoS via SSE flood): mitigated via 500-entry cap in `appendAgentLog`
- T-11-03 (info disclosure): accepted — same surface as existing `logLines`
- T-11-04 (step key spoofing): accepted — arbitrary keys create extra UI sections but cause no functional harm

## Self-Check: PASSED

- `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` — modified, committed af90abb
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` — modified, committed 09024ee
- TypeScript compiles with zero errors
- `agentLogs: {}` appears 3 times in workflowStore.ts (initial + startSession + reset)
- `appendAgentLog(event.step` appears 2 times in useWorkflowSSE.ts (progress + tool_use)

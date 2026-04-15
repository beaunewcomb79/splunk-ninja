---
phase: 21-interview-overlay-ui
plan: "01"
subsystem: ui-react
tags: [zustand, interview, state-machine, react, typescript]
dependency_graph:
  requires: [20-01]
  provides: [interviewStore, DashboardsView-interviewing-state, CreateWizard-onInterview]
  affects: [DashboardsView, CreateWizard, workflowStore-handoff]
tech_stack:
  added: [interviewStore.ts]
  patterns: [zustand-slice, AbortController-cleanup, 4-state-page-machine]
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/stores/interviewStore.ts
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/CreateWizard.tsx
decisions:
  - "interviewStore is a separate Zustand store independent from workflowStore (prevents cross-store contamination per CONTEXT.md Pitfall 6)"
  - "onInterview prop is optional on CreateWizard for backward compatibility — falls back to handleCreate when absent"
  - "handleBuildFromInterview and handleSkipInterview defined in DashboardsView now; wired to overlay UI in Plan 02"
  - "AbortController stored in useRef (not useState) to avoid re-render on assignment"
metrics:
  completed: "2026-04-15"
  tasks_completed: 2
  files_changed: 3
  lines_added: 207
  commits: 2
---

# Phase 21 Plan 01: Interview State Infrastructure Summary

**One-liner:** Zustand interviewStore with 7-phase state machine + DashboardsView 4-state page machine wired to POST /ui/interview with AbortController cleanup.

## What Was Built

### Task 1: interviewStore Zustand store (commit aa9cbbf)

New store at `src/stores/interviewStore.ts`:

- `InterviewPhase` union: `idle | loading | ready | answering | refining | done | error`
- `InterviewState` interface with: `understanding`, `questions`, `answers`, `currentQuestionIndex`, `refinedPrompt`, `originalPrompt`, `originalArgs`, `errorMessage`
- 7 actions: `startInterview`, `setResponse`, `answerQuestion`, `nextQuestion`, `setRefinedPrompt`, `setError`, `reset`
- Phase transitions: `startInterview` → `loading`; `setResponse` → `ready` (questions exist) or `refining` (no questions); `nextQuestion` → `answering` or `refining` when exhausted; `setRefinedPrompt` → `done`; `setError` → `error`; `reset` → `idle`
- Completely independent from `workflowStore` — no cross-store imports

### Task 2: DashboardsView + CreateWizard wiring (commit 1318c9a)

**DashboardsView.tsx:**
- `pageState` widened to `'grid' | 'form' | 'interviewing' | 'running'`
- `abortControllerRef = useRef<AbortController | null>(null)` for in-flight request tracking
- `handleInterviewStart(prompt, args)`: calls `interviewStore.startInterview`, sets `pageState='interviewing'`, POSTs to `${gatewayUrl}/ui/interview` with Bearer auth, parses `--app/--theme/--layout` from args string, calls `interviewStore.setResponse` on 200 or `interviewStore.setError` on failure
- `handleBuildFromInterview(refinedArgs?)`: reads `refinedPrompt` (or falls back to `originalArgs`), calls `interviewStore.reset()` first, then `handleRun` (per CONTEXT.md ordering requirement)
- `handleSkipInterview()`: aborts controller, resets store, fires `handleRun` with original args
- `useEffect` cleanup aborts in-flight fetch on unmount (INT-10, T-21-04)
- Form layer blurs on `pageState === 'interviewing'` (same pattern as `'running'`)
- Interview overlay mount point: `<div data-testid="interview-overlay-mount" />` — replaced by `NinjaInterviewOverlay` in Plan 02
- `onInterview={handleInterviewStart}` spread onto `FormComponent` only when `selectedCommand.name === 'dash:studio:create'`

**CreateWizard.tsx:**
- `SmartFormProps` adds `onInterview?: (prompt: string, args: string) => void`
- "Skip Interview" text button shown only when `onInterview` is provided (INT-09); calls `handleCreate` directly
- "Create Dashboard" button fires `onInterview(prompt, buildFinalArgs())` when prop present, falls back to `handleCreate` for backward compatibility

## Deviations from Plan

None — plan executed exactly as written.

## Security: Threat Model Coverage

| Threat ID | Mitigation Applied |
|-----------|-------------------|
| T-21-01 | Authorization: Bearer token sent with all /ui/interview fetch calls |
| T-21-04 | useEffect cleanup + handleSkipInterview both call abortControllerRef.current?.abort() |

## Known Stubs

| Stub | File | Reason |
|------|------|--------|
| `<div data-testid="interview-overlay-mount" />` | DashboardsView.tsx:331 | Placeholder — NinjaInterviewOverlay component wired in Plan 02 |
| `handleBuildFromInterview` defined but not called from UI | DashboardsView.tsx:249 | Will be called from NinjaInterviewOverlay approval button in Plan 02 |
| `handleSkipInterview` defined but not called from UI | DashboardsView.tsx:256 | Will be called from NinjaInterviewOverlay skip button in Plan 02 |

These stubs do not prevent the plan's goal (state infrastructure) — they are intentional forward-declarations for Plan 02 consumption.

## Self-Check: PASSED

- [x] `apps_source/Splunk_Ninja/ui-src/src/stores/interviewStore.ts` exists
- [x] `useInterviewStore` and `InterviewPhase` exported
- [x] All 7 actions present in store
- [x] No `workflowStore` import in interviewStore
- [x] `pageState` includes `'interviewing'` in DashboardsView
- [x] `onInterview` prop accepted by CreateWizard
- [x] `Skip Interview` button rendered when `onInterview` provided
- [x] `AbortController` cleanup wired on unmount
- [x] POST to `/ui/interview` with Bearer auth
- [x] TypeScript compiles clean (`noUnusedLocals: true`, `strict: true`)
- [x] Commits aa9cbbf and 1318c9a exist

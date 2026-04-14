---
phase: 15-dashboard-forms-polish
plan: "01"
subsystem: ui-frontend
tags: [zustand, react, forms, resilience, sticky-state]
dependency_graph:
  requires: []
  provides: [selectedApp-state, selectedDashboard-state, resilient-context-fetch]
  affects: [DashboardFilePicker-Plan02, all-command-forms]
tech_stack:
  added: []
  patterns: [zustand-sticky-state, useEffect-retry-pattern, cleanup-cancel-guard]
key_files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx
decisions:
  - "Single retry after 3s (not unbounded loop) — satisfies T-15-02 DoS threat mitigation"
  - "selectedApp/selectedDashboard survive selectCommand/clearCommand but reset on full reset()"
metrics:
  duration: "~10 minutes"
  completed: "2026-04-14"
  tasks_completed: 2
  tasks_total: 2
  files_modified: 2
---

# Phase 15 Plan 01: Sticky Form State and Resilient Context Fetch Summary

**One-liner:** Zustand sticky app/dashboard selections (FRM-22) + single-retry /ui/context fetch that re-runs on gateway reconnect (FRM-20).

## Tasks Completed

| # | Task | Commit | Files |
|---|------|--------|-------|
| 1 | Add sticky selectedApp/selectedDashboard to workflowStore | 616e003 | workflowStore.ts |
| 2 | Make /ui/context fetch resilient in DashboardsView | 9bf86dd | DashboardsView.tsx |

## What Was Built

### Task 1 — Sticky form state in workflowStore

Added four new fields to `WorkflowState`:

- `selectedApp: string | null` / `setSelectedApp`
- `selectedDashboard: string | null` / `setSelectedDashboard`

These fields survive `selectCommand()` and `clearCommand()` (neither action touches them), so selections persist when the user navigates between commands. They are cleared only by `reset()` (full session reset). Plan 02's `DashboardFilePicker` will consume these via `useWorkflowStore`.

### Task 2 — Resilient /ui/context fetch

Replaced the bare `.catch(() => {})` context fetch with a structured retry pattern:

- `fetchContext()` is extracted as a named inner function
- On failure, schedules a single retry after 3 seconds via `retryTimer`
- `cancelled` guard prevents stale updates after unmount or dependency change
- Cleanup function clears `retryTimer` and sets `cancelled = true`
- `gwStatus` dependency ensures a fresh fetch whenever the gateway reconnects

This fixes FRM-20 (dashboardList stays empty when gateway connects after initial mount).

## Deviations from Plan

None — plan executed exactly as written.

## Threat Surface

T-15-02 mitigated: retry is bounded to a single attempt (`!retryTimer` guard prevents stacking). `cancelled` flag ensures the retry is torn down on cleanup.

## Self-Check: PASSED

| Item | Status |
|------|--------|
| workflowStore.ts exists | FOUND |
| DashboardsView.tsx exists | FOUND |
| Commit 616e003 exists | FOUND |
| Commit 9bf86dd exists | FOUND |

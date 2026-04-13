---
phase: 07-dashboards-page-restructure
plan: 01
subsystem: ui-react
tags: [navigation, routing, framer-motion, cleanup]
dependency_graph:
  requires: []
  provides: [DashboardsView skeleton, /dashboards route, clean component foundation]
  affects: [Sidebar.tsx, App.tsx, WorkflowRunner.tsx]
tech_stack:
  added: []
  patterns: [AnimatePresence state machine, local command state (not workflowStore.selectCommand)]
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/components/layout/Sidebar.tsx
    - apps_source/Splunk_Ninja/ui-src/src/App.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/WorkflowRunner.tsx
  deleted:
    - apps_source/Splunk_Ninja/ui-src/src/views/PipelineView.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/RunHistory.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/RunHistoryItem.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/CommandPalette.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/CommandItem.tsx
decisions:
  - "selectedCommand kept in local React state in DashboardsView, not workflowStore.selectCommand, per RESEARCH.md Pitfall 3"
  - "saveRunHistory calls kept in WorkflowRunner SSE handler and handleAbort — Logs page depends on them (RESEARCH.md Pitfall 4)"
  - "Command loading effect moved from WorkflowRunner to DashboardsView — WorkflowRunner no longer rendered by any view"
metrics:
  duration: "~15 minutes"
  completed: "2026-04-13"
  tasks_completed: 1
  files_changed: 9
---

# Phase 07 Plan 01: Rename Pipeline to Dashboards — Summary

Renamed the Pipeline page to Dashboards across navigation and routing, deleted 5 obsolete components, and created the DashboardsView skeleton with a 3-state AnimatePresence machine ready for Plan 02 (CommandGrid) and Plan 03 (running state).

## What Was Built

**Sidebar.tsx** — replaced `Workflow` icon with `LayoutGrid`, changed label from "Pipeline" to "Dashboards", updated route from `/pipeline` to `/dashboards`.

**App.tsx** — swapped `PipelineView` import for `DashboardsView`, updated route path to `/dashboards`, updated catch-all redirect to `/dashboards`.

**DashboardsView.tsx** (new) — top-level page view with:
- `useState<'grid' | 'form' | 'running'>('grid')` page state machine
- `useState<CommandMeta | null>(null)` for selected command in LOCAL state (not workflowStore)
- `useThemeList()` pre-cache hook
- Command loading effect (moved from WorkflowRunner, uses `useGatewayStore` + `useWorkflowStore.setCommands`)
- `AnimatePresence mode="wait"` with three conditional `motion.div` sections keyed `"grid"`, `"form"`, `"running"`
- Framer Motion variants from UI-SPEC fly-out animation contract (gridVariants, formVariants, runningVariants)
- Placeholder divs for all three states (Plan 02 and 03 will replace)

**WorkflowRunner.tsx** — removed `CommandPalette` and `RunHistory` imports and their JSX, removed run history load effect, removed `gwStatus`/`commandsLoaded`/`setCommands`/`setRunHistory` from destructure. Kept all SSE handling, `handleRun`, `handleAnswer`, `handleAbort`, and `saveRunHistory` calls.

**Deleted files** — PipelineView.tsx, RunHistory.tsx, RunHistoryItem.tsx, CommandPalette.tsx, CommandItem.tsx.

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

The following placeholder divs exist intentionally in DashboardsView.tsx — they will be replaced by Plan 02 and Plan 03:

| Stub | File | Line | Resolved by |
|------|------|------|-------------|
| `<div>Command grid placeholder</div>` | DashboardsView.tsx | ~74 | Plan 02 (CommandGrid) |
| `<div>Command form placeholder</div>` | DashboardsView.tsx | ~84 | Plan 02 (CommandForm) |
| `<div>Running state placeholder</div>` | DashboardsView.tsx | ~94 | Plan 03 (running state) |

These stubs are intentional scaffolding — DashboardsView renders and TypeScript compiles clean. The plan's goal (establishing page identity, clean foundation) is achieved.

## Verification

All acceptance criteria passed:
- LayoutGrid icon in Sidebar.tsx
- "Dashboards" label with `/dashboards` route in Sidebar.tsx
- DashboardsView imported and routed in App.tsx
- Catch-all redirect updated to `/dashboards`
- DashboardsView.tsx created with AnimatePresence, state machine type, useThemeList
- All 5 files deleted from disk
- No CommandPalette or RunHistory component references in WorkflowRunner
- `npx tsc --noEmit` exits 0 (zero TypeScript errors)

## Self-Check: PASSED

- Commit b926805 exists: confirmed
- DashboardsView.tsx exists at correct path: confirmed
- Sidebar.tsx contains "Dashboards": confirmed
- App.tsx contains "/dashboards": confirmed
- All 5 deleted files absent from disk: confirmed
- TypeScript clean: confirmed

---
phase: 35-build-ux-fixes-sync
plan: 03
title: "BuildStatsCard, Prompt Display & Page-Load Sync"
subsystem: frontend
tags: [ux, stats-card, sync, popup, build-detail]
dependency_graph:
  requires: [35-01, 35-02]
  provides: [BuildStatsCard, page-load-sync, final-prompt-display]
  affects: [DashboardsView, BuildDetailPopup]
tech_stack:
  added: []
  patterns: [zustand-selector, fire-and-forget-fetch]
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/BuildStatsCard.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx
decisions:
  - "BuildStatsCard reads from Zustand store directly (no props) -- consistent with other store-connected components"
  - "View in Splunk link uses deployUrl from gateway, not locally constructed URL from parseDashboardPath"
  - "Page-load sync fires once on mount, fire-and-forget -- errors are non-fatal"
  - "final_prompt takes precedence over prompt_summary in popup, with whitespace-pre-wrap for readability"
metrics:
  duration: "117s"
  completed: "2026-04-16T04:38:01Z"
  tasks_completed: 2
  tasks_total: 2
  files_created: 1
  files_modified: 2
---

# Phase 35 Plan 03: BuildStatsCard, Prompt Display & Page-Load Sync Summary

Post-build UI replaced with polished stats card showing duration/tokens/cost/model from Zustand store, full prompt displayed in build detail popup, and page-load sync wired to push all known dashboards to Splunk.

## Changes Made

### Task 1: Create BuildStatsCard and replace OutputCard in DashboardsView
**Commit:** c9f5999

- Created `BuildStatsCard.tsx` that reads `buildUsage`, `deployUrl`, and `outputFiles` from `useWorkflowStore`
- Stats grid displays four metrics with Lucide icons: Duration (Clock), Tokens in/out (Zap), Cost (Coins), Model (Cpu)
- Each metric conditionally renders only when data is available
- Dashboard name and theme extracted from output file path via `parseDashboardPath`
- View in Splunk link uses `deployUrl` from the gateway (not locally constructed)
- No Deploy button exists -- auto-deploy makes it unnecessary
- Replaced `OutputCard` import/render with `BuildStatsCard` in `DashboardsView.tsx`
- `BuildStatsCard` takes no props -- reads everything from Zustand selectors

### Task 2: Display final_prompt in BuildDetailPopup and wire page-load sync
**Commit:** 9796ef5

- `BuildDetailPopup.tsx` now shows `build.final_prompt` (full prompt text) with fallback to `build.prompt_summary` for older records
- Label changed from "Prompt summary" to "Prompt"
- Added `whitespace-pre-wrap` CSS class for multi-line prompt readability
- Added `useEffect` in `DashboardsView` that calls `POST /ui/sync` on page load
- Sync fetches all build records from `GET /ui/builds`, extracts JSON file paths, and sends them to `POST /ui/sync`
- Sync is fire-and-forget -- errors caught and swallowed with `.catch(() => {})`
- Sync only runs when gateway is connected (`gwStatus === 'connected'`)
- Placed after context-fetching useEffect, before SSE connection

## Deviations from Plan

None -- plan executed exactly as written.

## Self-Check: PASSED

- [x] `BuildStatsCard.tsx` exists at `apps_source/Splunk_Ninja/ui-src/src/components/workflow/BuildStatsCard.tsx`
- [x] `DashboardsView.tsx` imports `BuildStatsCard`, not `OutputCard`
- [x] `BuildDetailPopup.tsx` references `final_prompt`
- [x] `DashboardsView.tsx` references `/ui/sync`
- [x] Commit c9f5999 exists
- [x] Commit 9796ef5 exists

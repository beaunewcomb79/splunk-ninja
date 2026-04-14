---
phase: 12-smart-command-forms
plan: "01"
subsystem: ui
tags: [react, typescript, zustand, fastapi, shadcn, tailwind]

# Dependency graph
requires:
  - phase: 11-audit-log
    provides: DashboardsView context fetch pattern, workflowStore appList/indexList wiring
provides:
  - /ui/context endpoint returning dashboards array of relative JSON file paths
  - workflowStore.dashboardList field and setDashboardList action
  - DashboardFilePicker shared component (grouped dropdown, glass styling, empty state)
affects:
  - 12-02 through 12-08 smart form plans (DashboardFilePicker import)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Context data field pattern: appList/indexList/dashboardList in workflowStore, populated on DashboardsView mount from /ui/context"
    - "DashboardFilePicker grouped Select pattern: groupByApp() helper + SelectGroup + SelectLabel"
    - "forms/ subdirectory under dashboard/ for shared sub-components used across smart forms"

key-files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/DashboardFilePicker.tsx
  modified:
    - agent-gateway/src/ui/router.py
    - apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx

key-decisions:
  - "dashboardList excluded from reset() — persists across workflow resets like appList/indexList/themeList"
  - "DashboardFilePicker placed in components/dashboard/forms/ — establishes forms/ as shared sub-component home"
  - "groupByApp() extracts app name from path[1] — simple split on '/' without regex"

patterns-established:
  - "forms/ subdirectory pattern: shared field components used by multiple smart forms live in components/dashboard/forms/"
  - "DashboardFilePicker interface: value/onChange/required/label — matches shadcn controlled component convention"

requirements-completed:
  - "FRM-02"

# Metrics
duration: 8min
completed: 2026-04-14
---

# Phase 12 Plan 01: Dashboard File Picker Foundation Summary

**Gateway /ui/context extended with dashboards glob, workflowStore wired end-to-end, and DashboardFilePicker grouped-dropdown component built ready for 6 smart forms**

## Performance

- **Duration:** ~8 min
- **Started:** 2026-04-14T04:19:00Z
- **Completed:** 2026-04-14T04:27:36Z
- **Tasks:** 2
- **Files modified:** 4 (3 modified, 1 created)

## Accomplishments
- Extended gateway `get_context()` to scan `apps/*/dashboards/*.json` and return sorted relative paths alongside existing apps/indexes
- Added `dashboardList: string[]` + `setDashboardList` to WorkflowState interface and create() body (excluded from reset)
- Wired `setDashboardList` in DashboardsView context fetch — populates on mount whenever gateway is connected
- Built `DashboardFilePicker` with grouped SelectGroup/SelectLabel layout, glass styling, disabled empty state, and value/onChange controlled interface

## Task Commits

Each task was committed atomically:

1. **Task 1: Extend /ui/context with dashboards list, add dashboardList to store** - `6e473d9` (feat)
2. **Task 2: Build DashboardFilePicker shared component** - `ce2be70` (feat)

## Files Created/Modified
- `agent-gateway/src/ui/router.py` — added dashboard file discovery block; returns `{apps, indexes, dashboards}`
- `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` — added `dashboardList` field + `setDashboardList` action to interface and create() body
- `apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` — added `setDashboardList` to destructure, updated type annotation, added `if (data?.dashboards) setDashboardList(data.dashboards)`
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/DashboardFilePicker.tsx` — new shared component with groupByApp() helper, SelectGroup grouping, glass-input/glass-panel styling, disabled empty state

## Decisions Made
- `dashboardList` is NOT reset in `reset()` — consistent with appList/indexList/themeList which all persist (the list is infrastructure data, not session state)
- Placed the component in `components/dashboard/forms/` — establishes the `forms/` subdirectory as the home for all Phase 12 shared field components
- Used a simple `split('/')[1]` to extract app name rather than regex — paths are always structured as `apps/<app>/dashboards/<file>.json`

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## Known Stubs
None — DashboardFilePicker reads from `workflowStore.dashboardList` which is populated from the live gateway. No hardcoded or mock data.

## Threat Flags
None — the dashboard file discovery in `get_context()` only returns relative path strings from within the `apps/` subdirectory (already path-constrained per T-12-01). No file content is read or returned.

## Next Phase Readiness
- `DashboardFilePicker` is importable from `@/components/dashboard/forms/DashboardFilePicker`
- `dashboardList` is populated on every DashboardsView mount when the gateway is connected
- Plans 02–08 can immediately import and use `DashboardFilePicker` with `value`/`onChange` props
- No blockers for Phase 12 Plan 02

---
*Phase: 12-smart-command-forms*
*Completed: 2026-04-14*

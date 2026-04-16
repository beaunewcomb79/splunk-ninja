---
phase: 32-builds-list
plan: "01"
subsystem: ui
tags: [react, typescript, dashboard, builds, filter, sort, glassmorphism]

requires:
  - phase: 31-build-completion-ux
    provides: saveBuildRecord + GET /ui/builds gateway endpoint + BuildRecord interface in lib/splunk.ts

provides:
  - BuildsSection component: sortable table of past builds with filter bar (project text, theme dropdown, date range)
  - DashboardsView renders BuildsSection below CommandGrid in grid state when gateway is connected

affects:
  - 33-future-builds-detail (if any detail view for individual builds)
  - Any phase that reads build history from the UI layer

tech-stack:
  added: []
  patterns:
    - "Local filter state derived from build data (unique themes from actual records, not global store)"
    - "useMemo for filtered+sorted rows — pure derivation from filter+sort state + builds array"
    - "BuildsSection rendered outside AnimatePresence — static content not part of page transition animation"

key-files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx

key-decisions:
  - "Theme dropdown options derived from actual build records (not global themeList store) so only themes with builds appear"
  - "BuildsSection placed outside AnimatePresence block in DashboardsView — prevents it from sliding away with the command grid during transitions"
  - "hash_id used only as React key prop (never rendered) to satisfy T-32-01 information disclosure mitigation"
  - "Project column not sortable per BLD-09 spec — only Name, Version, Theme, Date are sortable headers"

patterns-established:
  - "Filter bar pattern: glass-panel row with label+input columns, flex-wrap for responsiveness"
  - "Sort icon pattern: ArrowUpDown (inactive), ArrowUp/ArrowDown (active) with foreground color on active column"

requirements-completed: [BLD-07, BLD-08, BLD-09, BLD-10]

duration: 18min
completed: 2026-04-13
---

# Phase 32 Plan 01: Builds List Summary

**BuildsSection component with gateway fetch, filter bar (project/theme/date), and sortable table showing dashboard build history on the Dashboards page**

## Performance

- **Duration:** 18 min
- **Started:** 2026-04-13T00:00:00Z
- **Completed:** 2026-04-13T00:18:00Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- Created `BuildsSection.tsx` — self-contained component fetching GET /ui/builds on mount, with local filter state and useMemo-derived sorted rows
- Filter bar: project text input (substring match), theme dropdown (options from build data), date from/to (ISO range comparison)
- Sortable columns: Name, Version, Theme, Date — ArrowUpDown/ArrowUp/ArrowDown icons, version sorted numerically
- Table rows show only dashboard_name, version (Badge secondary), theme (Badge outline), formatted date, project — hash_id appears only as React key prop (BLD-10 / T-32-01)
- Empty state: "No dashboards built yet" vs "No builds match filters" distinguishes zero builds from filtered zero
- Wired into DashboardsView outside AnimatePresence block, guarded on pageState === 'grid' && gwStatus === 'connected'

## Task Commits

1. **Task 1: Create BuildsSection component** - `a49d3b2` (feat)
2. **Task 2: Wire BuildsSection into DashboardsView** - `35f7fbe` (feat)

## Files Created/Modified

- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx` — Builds table component with fetch, filters, sort, glass-panel styling
- `apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` — Added BuildsSection import and render below AnimatePresence

## Decisions Made

- Theme dropdown derives options from actual build data (`Array.from(new Set(builds.map(b => b.theme)))`) — only themes that have real builds appear, not the full global theme library
- BuildsSection rendered outside AnimatePresence so it stays visible as static content while command forms animate in/out
- Project column is not sortable (BLD-09 spec) — only the four data columns have clickable sort headers
- `hash_id` only used as React key prop (line 253 of BuildsSection.tsx) — never rendered as table cell text, satisfying T-32-01 information disclosure mitigation

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

- The `worktree-agent-a4726cf6` branch was cut before `DashboardsView.tsx` was tracked in git, so the file didn't exist in the worktree's working directory. Resolved by copying the file from `main` branch into the worktree using `git show main:...` before modifying it.

## User Setup Required

None — no external service configuration required. BuildsSection fetches from existing GET /ui/builds endpoint introduced in Phase 31.

## Next Phase Readiness

- Builds list is fully functional and visible on the Dashboards page when gateway is connected
- Data arrives from GET /ui/builds (Phase 31 endpoint) — no additional backend work needed
- Ready for any future phase that adds build detail views or build management actions (delete, re-deploy)

---
*Phase: 32-builds-list*
*Completed: 2026-04-13*

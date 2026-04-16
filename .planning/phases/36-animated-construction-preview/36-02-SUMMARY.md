---
phase: 36-animated-construction-preview
plan: 02
subsystem: ui
tags: [react, css-transitions, skeleton-ui, construction-preview, zustand]

# Dependency graph
requires:
  - phase: 36-01
    provides: ConstructionPhase type, deriveConstructionPhase, extractBuildTheme, PHASE_STYLES, skeleton-shimmer CSS
provides:
  - ConstructionPreview component with 5-panel skeleton dashboard
  - DashboardsView integration rendering preview during running state
affects: [dashboards-view, build-experience]

# Tech tracking
tech-stack:
  added: []
  patterns: [conditional-render-by-page-state, css-only-skeleton-animation]

key-files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/ConstructionPreview.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx

key-decisions:
  - "ConstructionPreview replaces FormComponent in the blurred layer only when pageState === running -- interviewing state keeps the form visible"
  - "All panel transitions use CSS transition: all 0.6s ease-out -- zero Framer Motion dependencies in the component"
  - "Theme colors applied to panel backgrounds from SKELETON phase (low opacity), content colors only in THEMED+ phases"

requirements-completed: [PREV-01, PREV-02, PREV-03]

# Metrics
duration: 4min
completed: 2026-04-16
---

# Phase 36 Plan 02: Construction Preview Component Summary

**5-panel skeleton dashboard preview with CSS-only phase transitions, wired into DashboardsView blurred background layer**

## Performance

- **Duration:** 4 min
- **Started:** 2026-04-16T05:05:12Z
- **Completed:** 2026-04-16T05:09:49Z
- **Tasks:** 2
- **Files created:** 1
- **Files modified:** 1

## Accomplishments

- Created ConstructionPreview component (247 lines) with 5 skeleton panels: 3 KPI single-values, 1 bar chart (10 bars), 1 table (header + 3 data rows)
- Panels transition through 5 visual states driven by PHASE_STYLES: opacity increases, shimmer stops, theme colors saturate, ShieldCheck badge appears
- Wired component into DashboardsView so it replaces the form in the blurred background layer during running state
- Zero Framer Motion usage in the component -- all animations are CSS transitions and the skeleton-shimmer class

## Task Commits

Each task was committed atomically:

1. **Task 1: Build ConstructionPreview component** - `9a3ade6` (feat)
2. **Task 2: Wire ConstructionPreview into DashboardsView** - `75a42dd` (feat)
3. **Build assets rebuild** - `a20b29c` (chore)

## Files Created/Modified

- `apps_source/Splunk_Ninja/ui-src/src/components/workflow/ConstructionPreview.tsx` - New component: 5-panel skeleton with CSS phase transitions, theme color extraction, ShieldCheck badge
- `apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` - Conditional render: ConstructionPreview when running, FormComponent otherwise
- `apps_source/Splunk_Ninja/appserver/static/ui/assets/main.js` - Rebuilt bundle (727KB -> 731KB)
- `apps_source/Splunk_Ninja/appserver/static/ui/assets/main.css` - Rebuilt styles

## Decisions Made

- ConstructionPreview replaces FormComponent only in running state, not interviewing (per RESEARCH.md Pitfall 4)
- All animations use CSS `transition: all 0.6s ease-out` -- no Framer Motion layout prop on any skeleton panel
- Theme colors (panelBg, dashBg) tint the background from SKELETON phase at 0.4 opacity; full saturated content colors only appear in THEMED/VALIDATED/COMPLETE states
- Used individual Zustand selectors (steps, phase, argumentInput, themeList) to minimize re-renders

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

- Worktree was based on older commit (19363e0) missing UI source files -- rebased onto main HEAD (1180178) to get full source tree
- Cherry-picked 36-01 commits were dropped during rebase since they already existed on main
- Vite build regenerated tracked asset files -- committed as separate chore

## Known Stubs

None -- all panel content is either placeholder bars (grey) or themed values (dummy data like "99.9%", "1,204", "47ms"). This is intentional: the preview is a visual skeleton, not live data.

## Self-Check: PASSED

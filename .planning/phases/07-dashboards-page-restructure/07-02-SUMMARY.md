---
phase: 07-dashboards-page-restructure
plan: 02
subsystem: ui
tags: [react, framer-motion, lucide-react, zustand, tailwind, shadcn, typescript]

# Dependency graph
requires:
  - phase: 07-01
    provides: DashboardsView skeleton with state machine and animation variants, CommandMeta type

provides:
  - CommandCard component — glass card with Lucide icon map, slug label, description
  - CommandGrid component — responsive CSS Grid auto-fill with empty state handling
  - CommandForm component — Back button, argument input, theme dropdown, Run Workflow CTA
  - DashboardsView wired with real grid-to-form-to-running state machine
  - handleRun calling gateway /ui/run with getSplunkUser and startSession

affects: [07-03, 07-04]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "CSS Grid auto-fill minmax(180px,1fr) via inline style (Tailwind v4 has no built-in utility)"
    - "CommandCard uses native <button> (not shadcn Button) per UI-SPEC"
    - "Theme names sourced exclusively from themeList array — never user-injected (T-07-04 mitigation)"
    - "Local pageState machine for grid/form/running — workflowStore.selectCommand NOT called for grid-to-form"
    - "useEffect focus management on CommandForm mount — first focusable element focused"

key-files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/CommandCard.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/CommandGrid.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/CommandForm.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx

key-decisions:
  - "CommandCard uses native <button> not shadcn Button — per UI-SPEC spec"
  - "inline style for gridTemplateColumns — Tailwind v4 has no auto-fill minmax utility"
  - "app/index dropdowns omitted — /ui/context endpoint does not exist (per RESEARCH.md Open Question 2)"
  - "handleRun absorbed directly into DashboardsView (not separate hook) — keeps state machine in one place"

patterns-established:
  - "dashboard/ component directory for Dashboards page components (separate from workflow/)"
  - "CommandForm reads themeList from workflowStore — no local fetch needed (pre-cached by useThemeList)"

requirements-completed: [DB-02, DB-03, DB-04, DB-05]

# Metrics
duration: 12min
completed: 2026-04-13
---

# Phase 7 Plan 02: CommandGrid, CommandCard, CommandForm + DashboardsView Wiring Summary

**Glass card command grid with animated fly-out to contextual form: three new React components (CommandCard, CommandGrid, CommandForm) wired into DashboardsView's state machine with full grid-to-form-to-running flow and gateway /ui/run integration**

## Performance

- **Duration:** ~12 min
- **Started:** 2026-04-13T17:16:00Z
- **Completed:** 2026-04-13T17:28:34Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments
- CommandCard: glass card with 9-entry Lucide icon map, stripped slug label, description, hover/focus states per UI-SPEC
- CommandGrid: responsive CSS Grid auto-fill minmax(180px,1fr) with empty-state copy per Copywriting Contract
- CommandForm: Back button (ArrowLeft), capitalized command heading, description, separator, glass-input free-text field, conditional theme dropdown (from themeList), Run Workflow CTA — disabled when args empty
- DashboardsView: placeholders replaced with real CommandGrid and CommandForm, handleRun calls gateway /ui/run with getSplunkUser, startSession on success, failSession on error, AnimatePresence transitions intact

## Task Commits

1. **Task 1: Create CommandCard and CommandGrid components** - `3cbd655` (feat)
2. **Task 2: Create CommandForm and wire grid/form states in DashboardsView** - `5e6edf9` (feat)

## Files Created/Modified
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/CommandCard.tsx` — Glass card with Lucide icon map, slug label, description (68 lines)
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/CommandGrid.tsx` — CSS Grid container with empty state (50 lines)
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/CommandForm.tsx` — Full form with Back, argument input, theme dropdown, Run Workflow (163 lines)
- `apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` — Wired state machine replacing placeholders (149 lines)

## Decisions Made
- **Native button for CommandCard**: UI-SPEC specifies `<button>` element, not shadcn Button — preserves exact class control
- **Inline style for gridTemplateColumns**: Tailwind v4 has no `repeat(auto-fill, minmax(...))` utility; inline style is the correct approach per RESEARCH.md Pattern 2
- **App/index dropdowns omitted**: `/ui/context` endpoint does not exist on gateway; per RESEARCH.md Open Question 2 recommendation and UI-SPEC "if endpoint unavailable, dropdown omitted"
- **handleRun in DashboardsView**: Keeps the state machine logic co-located with state declarations rather than extracting to a hook

## Deviations from Plan

None - plan executed exactly as written. App/index dropdown omission was explicitly documented in the plan (per RESEARCH.md Open Question 2 recommendation).

## Issues Encountered
- Worktree was not based on `65db4c4d` — rebased onto correct base before starting execution
- Files initially written to main repo path instead of worktree path — copied to correct worktree location before first commit

## Known Stubs
- Running state in DashboardsView still shows `<div>Running state placeholder</div>` — this is intentional and documented in the plan as "Plan 03 adds handleRun logic here" (the running state with DAG/LogPanel is scope for Plan 03+)

## Threat Surface Scan
No new network endpoints introduced. Theme dropdown values sourced exclusively from `themeList` array (T-07-04 mitigated — shadcn Select only allows `SelectItem` children, preventing arbitrary injection). Free-text args sent as JSON string to gateway (T-07-05 — server-side validation is gateway's responsibility, unchanged).

## Next Phase Readiness
- CommandGrid, CommandCard, CommandForm complete and TypeScript-clean
- DashboardsView state machine fully wired for grid → form → running transitions
- Running state (`pageState === 'running'`) stub ready for Plan 03 to wire in PipelineDAG + LogPanel

---
*Phase: 07-dashboards-page-restructure*
*Completed: 2026-04-13*

## Self-Check: PASSED

- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/dashboard/CommandCard.tsx
- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/dashboard/CommandGrid.tsx
- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/dashboard/CommandForm.tsx
- FOUND: apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx
- FOUND: .planning/phases/07-dashboards-page-restructure/07-02-SUMMARY.md
- FOUND commit: 3cbd655 (Task 1)
- FOUND commit: 5e6edf9 (Task 2)

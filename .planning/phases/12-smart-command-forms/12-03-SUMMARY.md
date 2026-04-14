---
phase: 12-smart-command-forms
plan: 03
subsystem: ui
tags: [react, typescript, framer-motion, dispatch-table, smart-forms]

requires:
  - phase: 12-02
    provides: Eight smart form components (CreateForm, UpdateForm, DeployForm, OptimizeForm, ValidateForm, ThemeForm, ReviewForm, PullForm) implementing SmartFormProps

provides:
  - forms/index.ts dispatch table mapping all 8 dash:studio command names to their smart form components
  - getCommandForm() resolver with generic CommandForm fallback for unknown commands
  - DashboardsView wired to use smart forms via dispatch — no more generic ARGUMENTS textarea for known commands
  - key={selectedCommand.name} on FormComponent preventing stale form state on command switch

affects: [DashboardsView, smart-forms, command-dispatch]

tech-stack:
  added: []
  patterns:
    - "Static dispatch table pattern: COMMAND_FORMS record maps command name strings to React component types"
    - "IIFE pattern in JSX: (() => { ... })() to resolve component then render within AnimatePresence"
    - "key-on-component stale-state prevention: key={selectedCommand.name} forces remount on command switch"

key-files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/index.ts
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx

key-decisions:
  - "Static dispatch table (not dynamic schema parsing) — preserves D-15 decision, zero runtime overhead"
  - "IIFE pattern in JSX for local variable resolution within AnimatePresence conditional block"
  - "key on FormComponent (not motion.div) — AnimatePresence key stays as 'form', inner component gets selectedCommand.name for React reconciliation"

patterns-established:
  - "Dispatch table in forms/index.ts: import all forms, export COMMAND_FORMS record + getCommandForm() resolver — extensible for future commands"
  - "Fallback to generic CommandForm for unknown commands — no crash, no blank screen"

requirements-completed: ["FRM-01"]

duration: 12min
completed: 2026-04-14
---

# Phase 12 Plan 03: Smart Command Forms Dispatch Table Summary

**Static dispatch table in forms/index.ts wires all 8 dash:studio smart forms into DashboardsView, replacing the generic ARGUMENTS textarea with command-specific interfaces.**

## Performance

- **Duration:** 12 min
- **Tasks:** 1
- **Files modified:** 2 (1 created, 1 modified)

## Accomplishments

- Created `forms/index.ts` with `COMMAND_FORMS` record mapping all 8 `dash:studio:*` command names to their smart form components, plus `getCommandForm()` resolver with generic CommandForm fallback
- Replaced `import { CommandForm }` with `import { getCommandForm }` in DashboardsView and rewired the form rendering block to dispatch via `getCommandForm(selectedCommand.name)`
- Added `key={selectedCommand.name}` on the FormComponent element to force full remount when switching commands, preventing stale form state (Pitfall 17)
- AnimatePresence behavior preserved — `key="form"` on the motion.div is unchanged; only the inner component dispatch changed

## Task Commits

1. **Task 1: Create dispatch table and wire DashboardsView** - `ed3b556` (feat)

## Files Created/Modified

- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/index.ts` — Dispatch table: `COMMAND_FORMS` record + `getCommandForm()` exported resolver
- `apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` — Import replaced, form block wired to dispatch with stale-state prevention key

## Deviations from Plan

None — plan executed exactly as written.

## Self-Check

- `forms/index.ts` exists: PASS
- `COMMAND_FORMS` exported with 8 entries: PASS (grep count = 2, exports present)
- `getCommandForm` exported: PASS
- `getCommandForm` in DashboardsView (import + usage): PASS (grep count = 2)
- `key={selectedCommand.name}` on FormComponent: PASS
- Old direct `CommandForm` import removed from DashboardsView: PASS (grep count = 0)
- All 8 command names in COMMAND_FORMS: PASS (all 8 verified)
- Commit `ed3b556` exists: PASS

## Self-Check: PASSED

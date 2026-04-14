---
phase: 15-dashboard-forms-polish
plan: "02"
subsystem: ui-forms
tags:
  - react
  - forms
  - dashboard
  - sticky-state
  - ux
dependency_graph:
  requires:
    - 15-01  # workflowStore selectedApp/selectedDashboard fields
  provides:
    - FixForm component for dash:studio:fix
    - sticky app/dashboard selection across all 7 file-picker forms
    - app dropdown on every file-picker form
    - None theme option + MiniDashPreview in CreateForm
    - Layout Style dropdown in ThemeForm (defaults to Absolute)
  affects:
    - DashboardsView command dispatch (FixForm now registered)
    - All file-picker form arg assembly (--app now included)
tech_stack:
  added: []
  patterns:
    - base-ui Select.Root onValueChange receives string | null (not string)
    - sticky Zustand store sync via handleFileChange/handleAppChange wrappers
    - IIFE pattern for conditional MiniDashPreview render
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/FixForm.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/index.ts
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/DeployForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/UpdateForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/OptimizeForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/ValidateForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/ReviewForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/CreateForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/ThemeForm.tsx
decisions:
  - base-ui Select.Root onValueChange type is (string | null) — handler signatures updated accordingly
  - FixForm modeled after DeployForm without theme or light/dark toggle
  - ThemeForm always appends --layout (default absolute) even when no theme selected
metrics:
  duration_minutes: 35
  completed_date: "2026-04-13"
  tasks_completed: 3
  files_changed: 9
---

# Phase 15 Plan 02: Dashboard Forms Polish Summary

**One-liner:** Sticky app/dashboard selections wired across all 7 file-picker forms, new FixForm added, CreateForm gains None theme option + MiniDashPreview, ThemeForm gains Layout Style dropdown defaulting to Absolute.

## What Was Built

### Task 1: FixForm + Sticky Selections in All File-Picker Forms

Created `/apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/FixForm.tsx` — a smart form for `dash:studio:fix` with DashboardFilePicker (required), app dropdown (required), no theme dropdown, CTA "Fix Dashboard". Registered in the COMMAND_FORMS dispatch table in `index.ts`.

Wired sticky `selectedApp` / `selectedDashboard` from `workflowStore` into all 7 file-picker forms (UpdateForm, OptimizeForm, ValidateForm, ReviewForm, DeployForm, ThemeForm, FixForm). Each form reads initial state from the store on mount and syncs changes back via `handleFileChange` / `handleAppChange` wrappers.

Added app dropdown (Target App) to UpdateForm, OptimizeForm, ValidateForm, ReviewForm — forms that previously lacked one. Updated `buildFinalArgs` in each to include `--app ${selectedApp}`. Made app required (`isDisabled` checks `!selectedApp`).

### Task 2: Per-Form Field Fixes

**CreateForm (FRM-23):**
- Added `import { MiniDashPreview }` from themes component
- Added `__none__` sentinel value so theme dropdown defaults to "None (no theme)"
- MiniDashPreview renders conditionally when a real theme is selected (hidden for None)
- Wired sticky `selectedApp` via `setStoreApp` (FRM-22)

**ThemeForm (FRM-24 + FRM-26):**
- Added `layoutStyle` state initialized to `'absolute'`
- Added Layout Style dropdown (Absolute / Grid) after theme dropdown
- `buildFinalArgs` always appends `--layout ${layoutStyle}`
- Added app dropdown + sticky `selectedApp` / `selectedDashboard` (FRM-21/22)

### Task 3: TypeScript Compilation Check

Discovered that `@base-ui/react/select`'s `onValueChange` callback signature is `(value: string | null, eventDetails) => void` — all `handleAppChange` functions were typed as `(val: string)` which the TypeScript compiler rejected. Fixed all 7 handler signatures to `(val: string | null)`.

`tsc --noEmit` exits 0. `npm run build` (tsc -b && vite build) exits 0 in 1.95s.

## Commits

| Hash | Message |
|------|---------|
| `6e889c0` | feat(15-02): create FixForm and wire sticky selections into all file-picker forms |
| `dc784bf` | feat(15-02): per-form field fixes — Create None+preview, Theme layout style |
| `c3ea190` | fix(15-02): fix handleAppChange signature to accept string | null for base-ui Select |

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] base-ui Select onValueChange type mismatch**
- **Found during:** Task 3 (TypeScript build)
- **Issue:** All `handleAppChange(val: string)` functions were incompatible with base-ui's `onValueChange: (value: string | null, eventDetails) => void` signature. TypeScript reported 5 errors across OptimizeForm, ReviewForm, ThemeForm, UpdateForm, ValidateForm.
- **Fix:** Changed all 7 handler signatures (including DeployForm, FixForm, CreateForm proactively) from `val: string` to `val: string | null`
- **Files modified:** All 7 forms with app dropdown
- **Commit:** `c3ea190`

## Known Stubs

None — all form fields assemble real args from live store data (appList, themeList, dashboardList).

## Threat Flags

None — no new network endpoints, auth paths, or schema changes introduced.

## Self-Check: PASSED

- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/FixForm.tsx` — FOUND
- `grep "dash:studio:fix" index.ts` — FOUND: 1 match
- `grep -c "appList" OptimizeForm.tsx` — 2 (selector + JSX map)
- `grep -c "MiniDashPreview" CreateForm.tsx` — 3 (import + conditional + component)
- `grep -c "layoutStyle" ThemeForm.tsx` — 3 (state + onValueChange + buildFinalArgs)
- `tsc --noEmit` — exit 0
- Commits `6e889c0`, `dc784bf`, `c3ea190` — all present in git log

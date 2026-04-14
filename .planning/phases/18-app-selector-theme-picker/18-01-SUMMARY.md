---
phase: 18-app-selector-theme-picker
plan: "01"
subsystem: ui-wizard
tags: [combobox, app-selector, react-memo, base-ui, wizard]
dependency_graph:
  requires: [17-02]
  provides: [AppCombobox, MiniDashPreview-memo]
  affects: [CreateWizard, ThemesView]
tech_stack:
  added: []
  patterns: ["@base-ui/react/combobox controlled combobox", "React.memo for pure preview components"]
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/AppCombobox.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/CreateWizard.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/MiniDashPreview.tsx
decisions:
  - "Use @base-ui/react/combobox (not cmdk/shadcn Command+Popover) — matches existing select.tsx primitive pattern"
  - "Validate app names at input time with /^[a-z0-9_-]+$/ before allowing Create selection (T-18-01)"
  - "nextDisabled=false on app step — app selection is optional per wizard design"
metrics:
  duration_minutes: 2
  tasks_completed: 2
  tasks_total: 2
  files_created: 1
  files_modified: 2
  completed_date: "2026-04-14"
---

# Phase 18 Plan 01: App Selector + MiniDashPreview Memo Summary

AppCombobox using @base-ui/react Combobox primitive with inline "Create" option and app name validation, wired into CreateWizard app step; MiniDashPreview wrapped in React.memo.

## What Was Built

**AppCombobox** (`AppCombobox.tsx`) — New combobox component for the wizard's App step:
- Uses `@base-ui/react/combobox` primitive, consistent with `select.tsx` using `@base-ui/react/select`
- Filters `apps` prop by typed input (case-insensitive `.includes()`)
- Shows `+ Create: {typedValue}` option when typed name not in list and length >= 1 (WIZ-05)
- Validates app name with `/^[a-z0-9_-]+$/` regex before enabling Create (T-18-01 mitigation)
- Shows inline error "App names: lowercase, a-z, 0-9, _ or -" for invalid characters
- Calls `onChange(app, isNew)` — `isNew=true` for typed names not in list, `false` for existing
- Styled with Tailwind classes matching the glass-panel design system (same as SelectTrigger/SelectContent)

**CreateWizard** (`CreateWizard.tsx`) — App step wired:
- Replaced `PlaceholderStep` ("App selector — Coming in Phase 18") with real `AppCombobox`
- Reads `appList` and `setSelectedApp` from `workflowStore`
- `onChange` writes to both `wizardData.selectedApp/isNewApp` and the sticky store (`setSelectedApp` for FRM-22)
- `showBack=false` (app is first step), `nextDisabled=false` (optional selection)
- `PlaceholderStep` definition kept — still used by review step (Phase 19)

**MiniDashPreview** (`MiniDashPreview.tsx`) — Performance prerequisite for Plan 02:
- Wrapped in `React.memo` — prevents re-renders when parent state changes
- Default shallow comparison sufficient (theme prop is stable object from Zustand)

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Build AppCombobox + wrap MiniDashPreview in React.memo | bc28c03 | AppCombobox.tsx (new), MiniDashPreview.tsx |
| 2 | Wire AppCombobox into CreateWizard app step | 12b9148 | CreateWizard.tsx |

## Decisions Made

1. **@base-ui/react/combobox over cmdk**: Matches the existing primitive pattern used by `select.tsx`. Plan explicitly forbids cmdk/shadcn Command+Popover.
2. **App name validation at input**: Regex `/^[a-z0-9_-]+$/` applied before showing active "Create" option — disable + show error for invalid names (T-18-01 mitigation).
3. **nextDisabled=false on app step**: App selection is optional — user can skip to use default app. Consistent with wizard design spec.
4. **Controlled combobox with local inputValue state**: `onInputValueChange` updates local `inputValue` for filtering; `onValueChange` handles existing item selection. Create option uses `onClick` for explicit `isNew=true` signaling.

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None. AppCombobox is fully functional. MiniDashPreview has no stub data — it renders real theme colors from its prop.

## Self-Check: PASSED

- `AppCombobox.tsx` exists at `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/AppCombobox.tsx`
- `MiniDashPreview.tsx` contains `memo(function MiniDashPreview`
- `CreateWizard.tsx` contains `AppCombobox` import and usage
- Commits `bc28c03` and `12b9148` exist in git log
- TypeScript compiles with zero errors (`npx tsc --noEmit` clean)

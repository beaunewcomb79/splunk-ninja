---
phase: 19-review-step-integration
plan: "01"
subsystem: ui-wizard
tags: [react, combobox, wizard, theme-picker, base-ui, memo]
dependency_graph:
  requires: []
  provides: [AppCombobox, ThemePicker wired in CreateWizard, memo'd MiniDashPreview]
  affects: [CreateWizard.tsx, ThemePicker.tsx, MiniDashPreview.tsx]
tech_stack:
  added: ["@base-ui/react Combobox primitives"]
  patterns: [React.memo shallow comparison, controlled combobox with inline create, CSS-grid theme picker]
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/AppCombobox.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/CreateWizard.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/ThemePicker.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/MiniDashPreview.tsx
decisions:
  - "Used @base-ui/react Combobox (already installed) rather than a custom input — consistent with select.tsx pattern"
  - "App name validated with /^[a-z0-9_-]+$/ before enabling Create option (T-19-01 mitigation)"
  - "PlaceholderStep kept for review case only — replaced in Plan 02 as planned"
metrics:
  duration_minutes: 8
  tasks_completed: 2
  files_created: 1
  files_modified: 3
  completed_date: "2026-04-14"
---

# Phase 19 Plan 01: App + Theme Wizard Steps Summary

**One-liner:** Wired App selector (AppCombobox with @base-ui/react + injection-safe regex) and Theme picker (CSS Grid of MiniDashPreview thumbnails) into CreateWizard, replacing both Phase 18 placeholders.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Build AppCombobox + wrap MiniDashPreview in React.memo | f851d04 | AppCombobox.tsx (new), MiniDashPreview.tsx |
| 2 | Wire AppCombobox and ThemePicker into CreateWizard | 408a30c | CreateWizard.tsx, ThemePicker.tsx |

## What Was Built

### AppCombobox.tsx

New controlled combobox component using `@base-ui/react/combobox` primitives:

- Props: `apps: string[]`, `value: string | null`, `onChange: (app, isNew) => void`
- Filters existing apps by typed input (case-insensitive includes)
- Shows `+ Create: {name}` option when typed value is valid (`/^[a-z0-9_-]+$/`) and not already in list
- Shows inline validation error when characters are invalid
- Clear (X) button resets selection via `onChange(null, false)`
- Styled with `glass-panel`, `border-input`, `bg-popover` design system classes

### MiniDashPreview.tsx

Wrapped existing function in `React.memo` — default shallow comparison prevents re-renders when sibling theme cards are selected, since the `theme` prop is a stable object from Zustand.

### CreateWizard.tsx

- Added `import { AppCombobox }` and `import { ThemePicker }` 
- Added `appList`, `themeList`, `setSelectedApp` selectors from `useWorkflowStore`
- Replaced `case 'app':` PlaceholderStep with `StepShell` + `AppCombobox`
- Replaced `case 'theme':` PlaceholderStep with `StepShell` + `ThemePicker`
- `review` case retains PlaceholderStep with label "Review & Build — loading..." and comment `// Replaced by ReviewStep in Plan 02`

## Deviations from Plan

None — plan executed exactly as written.

## Threat Model Coverage

| Threat ID | Status | Notes |
|-----------|--------|-------|
| T-19-01 | Mitigated | `/^[a-z0-9_-]+$/` enforced in `validateAppName()` before enabling Create option |
| T-19-02 | Accepted | ThemePicker already has `max-h-[400px] overflow-y-auto` scroll container |

## Known Stubs

The `review` case in CreateWizard still renders `PlaceholderStep` with label "Review & Build — loading...". This is intentional — Plan 02 replaces it with ReviewStep. The wizard's core value (running the build pipeline) is not blocked since the review step calls `handleNext()` → `onRun()` which executes the build.

## Self-Check

- FOUND: AppCombobox.tsx
- FOUND: ThemePicker.tsx
- FOUND: 19-01-SUMMARY.md
- FOUND: commit f851d04
- FOUND: commit 408a30c

## Self-Check: PASSED

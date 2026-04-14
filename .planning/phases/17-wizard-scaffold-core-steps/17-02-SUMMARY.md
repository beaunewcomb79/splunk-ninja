---
phase: 17-wizard-scaffold-core-steps
plan: "02"
subsystem: ui-wizard
tags: [react, wizard, layout-picker, prompt-step, dispatch-table]
dependency_graph:
  requires: ["17-01"]
  provides: ["layout-step-content", "prompt-step-content", "dispatch-table-swap"]
  affects: ["forms/index.ts", "CreateWizard.tsx"]
tech_stack:
  added: []
  patterns:
    - "StepShell wrapper pattern — navigation buttons extracted from step content"
    - "Inline disabled gate — prompt.trim().length < 20 passed directly as nextDisabled prop"
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/LayoutPicker.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/PromptStep.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/index.ts
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/CreateWizard.tsx
decisions:
  - "StepShell introduced to wrap real step content with nav buttons, avoiding duplication with PlaceholderStep"
  - "isNextDisabled() helper removed — logic inlined as nextDisabled prop per call site for clarity"
metrics:
  duration_minutes: 15
  completed_date: "2026-04-14"
  tasks_completed: 2
  tasks_total: 2
  files_created: 2
  files_modified: 2
---

# Phase 17 Plan 02: Layout + Prompt Steps & Dispatch Table Swap Summary

**One-liner:** LayoutPicker radio cards and PromptStep textarea wired into CreateWizard, dispatch table swapped from CreateForm to CreateWizard for dash:studio:create.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Build LayoutPicker and PromptStep components | `83acabc` | LayoutPicker.tsx, PromptStep.tsx |
| 2 | Wire dispatch table and integrate step content | `a88ce7a` | index.ts, CreateWizard.tsx |

## What Was Built

### LayoutPicker.tsx

Visual card selector for layout type (WIZ-09). Two `role="radio"` buttons in a `role="radiogroup"` container:

- **Grid card** — `LayoutGrid` icon (lucide-react, size 28), responsive columns description
- **Absolute card** — `LayoutDashboard` icon (lucide-react, size 28), pixel-perfect positioning description

Selected card gets `ring-2 ring-primary bg-primary/10 border-primary/40`. Parent (CreateWizard) initializes `selectedLayout: 'absolute'` so Absolute is pre-selected.

### PromptStep.tsx

Large textarea step with 20-char minimum gate (WIZ-10, WIZ-11):

- `min-h-[160px]` textarea with multi-line placeholder example
- Character count display: `{charCount} / 20 min` — text turns `text-primary` once >= 20 chars
- Tips box (`glass-panel`) with 4 bullet points using inline `Lightbulb` icons (size 12)
- Navigation buttons are NOT in this component — handled by `StepShell` in CreateWizard

### forms/index.ts

One-line swap: `'dash:studio:create': CreateForm` → `'dash:studio:create': CreateWizard`. CreateForm import removed. DashboardsView.tsx untouched — wizard plugs in purely through the dispatch table (WIZ-03).

### CreateWizard.tsx updates

- Added `LayoutPicker` and `PromptStep` imports
- Layout step: renders `LayoutPicker` inside `StepShell`
- Prompt step: renders `PromptStep` inside `StepShell` with `nextDisabled={wizardData.prompt.trim().length < 20}`
- App/Theme steps: keep `PlaceholderStep` with "Coming in Phase 18" labels
- Review step: keeps `PlaceholderStep` with "Coming in Phase 19" label, `nextDisabled` when prompt < 20 chars
- New `StepShell` component: wraps real step content with Back + Next navigation buttons

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Removed dead `isNextDisabled()` helper**
- **Found during:** Task 2 implementation
- **Issue:** The `isNextDisabled()` function was written but never called — logic was inlined at each call site instead
- **Fix:** Removed the dead function entirely, keeping the inline `nextDisabled={wizardData.prompt.trim().length < 20}` pattern
- **Files modified:** CreateWizard.tsx
- **Commit:** a88ce7a

**2. [Rule 2 - Missing functionality] Added `StepShell` component**
- **Found during:** Task 2 — integrating real step content
- **Issue:** Plan showed `LayoutPicker` and `PromptStep` rendered directly in switch cases, but both need navigation buttons (Back/Next). The existing `PlaceholderStep` bundled content + nav together; real steps needed nav separated from content.
- **Fix:** Introduced `StepShell` — a thin wrapper that accepts `children` (the step content) plus `showBack`, `onBack`, `onNext`, `nextDisabled` props for the nav row. PlaceholderStep kept its own nav buttons unchanged.
- **Files modified:** CreateWizard.tsx
- **Commit:** a88ce7a

**3. [Rule 1 - Bug] Fixed HTML entity in JSX string**
- **Found during:** Task 2 review
- **Issue:** Used `&amp;` in a JSX string prop (`label="Review &amp; submit..."`), which would render the literal text `&amp;` in the browser
- **Fix:** Changed to plain `&` which JSX handles correctly in string props
- **Files modified:** CreateWizard.tsx
- **Commit:** a88ce7a

## Known Stubs

| Stub | File | Reason |
|------|------|--------|
| App selector placeholder | CreateWizard.tsx (case 'app') | Phase 18 work — app combobox with /ui/context integration |
| Theme picker placeholder | CreateWizard.tsx (case 'theme') | Phase 18 work — MiniDashPreview carousel |
| Review placeholder | CreateWizard.tsx (case 'review') | Phase 19 work — review/confirm step before onRun |

These stubs do NOT prevent the plan's goal: the Layout and Prompt steps are fully functional, and the wizard correctly gates the Build Dashboard action on prompt length. The stubs are intentional placeholders for future phases.

## Verification Results

All 8 plan checks passed:

1. `npx tsc --noEmit` — zero type errors
2. `grep 'CreateWizard' src/components/dashboard/forms/index.ts` — import + dispatch entry present
3. `grep 'CreateForm' src/components/dashboard/forms/index.ts` — nothing returned (removed)
4. `git diff src/views/DashboardsView.tsx` — zero bytes (untouched)
5. LayoutPicker.tsx contains `LayoutGrid` and `LayoutDashboard` icon imports
6. PromptStep.tsx contains `minLength` prop and `charCount / minLength min` display
7. CreateWizard.tsx imports `LayoutPicker` and `PromptStep`
8. CreateWizard.tsx contains `prompt.trim().length < 20` gate in two call sites

## Self-Check: PASSED

- `LayoutPicker.tsx` — exists at `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/LayoutPicker.tsx`
- `PromptStep.tsx` — exists at `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/PromptStep.tsx`
- Commit `83acabc` — Task 1 components
- Commit `a88ce7a` — Task 2 dispatch table + wiring

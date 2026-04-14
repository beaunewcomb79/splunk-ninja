---
phase: 19-review-step-integration
plan: "02"
subsystem: ui-wizard
tags: [react, wizard, review-step, build-cta, mini-dash-preview, stepperize]
dependency_graph:
  requires: [19-01]
  provides: [ReviewStep, CreateWizard fully wired, production build]
  affects: [CreateWizard.tsx, ReviewStep.tsx, AppCombobox.tsx, appserver/static/ui/]
tech_stack:
  added: []
  patterns: [review summary card, expand/collapse prompt, controlled edit navigation with goTo, production vite build]
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/ReviewStep.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/CreateWizard.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/AppCombobox.tsx
    - apps_source/Splunk_Ninja/appserver/static/ui/assets/main.js
    - apps_source/Splunk_Ninja/appserver/static/ui/assets/main.css
decisions:
  - "onEdit typed as 'app'|'theme'|'layout'|'prompt' union (not string) to satisfy goTo(id) type constraint"
  - "ReviewStep manages its own Back + Build Dashboard nav row — not wrapped in StepShell (plan spec)"
  - "Prompt truncate at 200 chars with local useState expand/collapse toggle"
metrics:
  duration_minutes: 6
  tasks_completed: 2
  files_created: 1
  files_modified: 4
  completed_date: "2026-04-14"
---

# Phase 19 Plan 02: Review Step Integration Summary

**One-liner:** Built ReviewStep summary card with edit links + MiniDashPreview thumbnail, wired into CreateWizard replacing PlaceholderStep, production build passes with zero errors.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Build ReviewStep component with summary card and edit links | 15facab | ReviewStep.tsx (new) |
| 2 | Wire ReviewStep into CreateWizard, remove PlaceholderStep, production build | a845e5f | CreateWizard.tsx, AppCombobox.tsx, main.js, main.css |

## What Was Built

### ReviewStep.tsx (new)

Review summary card component — the final wizard step before the build pipeline runs:

- **4 sections** inside a `glass-panel` card with `divide-y divide-border` separators:
  - **App** — shows `selectedApp` with a "New" Badge when `isNewApp=true`; "Default" muted text when null
  - **Theme** — shows theme name + `<MiniDashPreview>` thumbnail (max-w-[200px]) when selected; "None" muted text when null; finds theme via `themes.find(t => t.name === selectedTheme)`
  - **Layout** — shows "Grid" or "Absolute" with matching Lucide icon (LayoutGrid / LayoutDashboard)
  - **Prompt** — shows full prompt text; truncates at 200 chars with expand/collapse toggle via local `useState`
- **Edit links** on every section: `<Pencil size={12}> Edit` button calling `onEdit(stepId)` with the correct step ID
- **Nav row**: Back (secondary) + Build Dashboard (primary, disabled when `buildDisabled`)
- **No StepShell wrapper** — ReviewStep owns its own nav as specified in plan

### CreateWizard.tsx (modified)

- Added `import { ReviewStep } from './ReviewStep'`
- Replaced `case 'review': <PlaceholderStep ...>` with `<ReviewStep wizardData themeList onEdit onBuild buildDisabled onBack>`
- `onEdit` wired to `stepper.navigation.goTo(stepId)` — navigates to any step by ID without clearing other field values (wizard state is local `useState`, preserved across transitions)
- `onBuild` wired to `handleNext()` — which calls `onRun(command.name, buildFinalArgs())` since review is the last step
- **PlaceholderStep component and PlaceholderStepProps interface completely removed** (`grep -c 'PlaceholderStep'` returns 0)
- **StepShell cleaned up**: removed `isReview` prop (no longer needed since ReviewStep has its own CTA)

### buildFinalArgs() verified

Assembles CLI args string:
- Prompt text (always, as base)
- `--app {name}` only when `selectedApp` is not null
- `--theme {name}` only when `selectedTheme` is not null
- `--layout absolute` only when layout is `'absolute'` (grid is default, no flag)

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed Combobox.ItemText does not exist in @base-ui/react**
- **Found during:** Task 2 production build
- **Issue:** `AppCombobox.tsx` used `<Combobox.ItemText>` which is not exported by `@base-ui/react/combobox`. TypeScript error: `Property 'ItemText' does not exist on type`.
- **Fix:** Removed the `<Combobox.ItemText>` wrapper — rendered `{displayLabel}` directly inside `<Combobox.Item>`. This is the correct pattern per `@base-ui/react` Combobox API.
- **Files modified:** `AppCombobox.tsx`
- **Commit:** a845e5f

**2. [Rule 1 - Bug] Fixed onEdit type mismatch with goTo(id) constraint**
- **Found during:** Task 2 production build
- **Issue:** `ReviewStep.onEdit` was typed as `(stepId: string) => void` but `stepper.navigation.goTo()` expects `Get.Id<Steps>` which resolves to `"app" | "theme" | "layout" | "prompt" | "review"`. TypeScript error: `Argument of type 'string' is not assignable to parameter of type '"theme" | "review" | ...`.
- **Fix:** Changed `onEdit` prop type to `(stepId: 'app' | 'theme' | 'layout' | 'prompt') => void` — the four navigable steps from the review screen.
- **Files modified:** `ReviewStep.tsx`
- **Commit:** a845e5f

**3. [Rule 3 - Blocker] Symlinked node_modules for worktree build**
- **Found during:** Task 2 production build
- **Issue:** Worktree had an empty `node_modules/` directory (only `.tmp/` with tsbuildinfo files). `npm run build` (tsc -b && vite build) failed to find type definitions.
- **Fix:** Removed the empty worktree node_modules, created a symlink to the main project's node_modules (`/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/node_modules`).
- **Impact:** Build infrastructure only — no source code changed.

## Known Stubs

None. All 4 review sections display real data from `wizardData` props. No placeholder text or hardcoded empty values.

## Threat Model Coverage

| Threat ID | Status | Notes |
|-----------|--------|-------|
| T-19-03 | Mitigated | buildFinalArgs() uses app name already validated by AppCombobox regex; theme name from trusted server list; prompt is positional arg handled by gateway |
| T-19-04 | Accepted | ReviewStep shows user's own selections — no cross-user data, no PII risk |

## Self-Check

- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/ReviewStep.tsx
- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/CreateWizard.tsx
- FOUND: appserver/static/ui/assets/main.js (production build output)
- FOUND: commit 15facab
- FOUND: commit a845e5f

## Self-Check: PASSED

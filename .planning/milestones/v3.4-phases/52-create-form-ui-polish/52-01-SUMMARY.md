---
phase: 52-create-form-ui-polish
plan: "01"
subsystem: react-ui/wizard
tags: [ui, wizard, form, cli-args, regression-guard, FORM-01, FORM-02, FORM-03]
requires:
  - CreateWizard.buildFinalArgs() existed (shipped)
  - ThemePicker onChange signature `(themeName: string | null) => void` (shipped)
  - create.md `NEVER ask the user to pick a theme` directive preserved (commit 32eeb8d)
provides:
  - "CreateWizard dashboardName state + text input field in App+Name+Layout row"
  - "buildFinalArgs emits ` --name <value>` when trimmed name is non-empty"
  - "ThemePicker 'No Theme' sentinel = string 'none' (distinct from null)"
  - "buildFinalArgs emits ` --theme none` via existing truthy-string check"
affects:
  - CreateWizard.tsx (WizardData interface, useState default, buildFinalArgs, App+Name+Layout grid)
  - ThemePicker.tsx (handleSelect emits 'none', selectedIndex accepts null|'none')
tech-stack:
  added: []
  patterns:
    - "String sentinel distinct from null — stays truthy through buildFinalArgs branch without new code"
    - "Trimmed-name guard drops empty --name so agent falls back to prompt-derivation (create.md Step 1)"
key-files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/CreateWizard.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/ThemePicker.tsx
decisions:
  - "D-01 / FORM-03: 'none' string sentinel chosen (not null, not empty) — truthy in buildFinalArgs, semantically distinct from 'untouched', backward-compatible for callers still passing null"
  - "D-02 / 5lq-C: create.md directive verified in-place (verification-only, no edits)"
  - "FORM-01 Option A (3-col grid on md+): AppCombobox / Name input / LayoutPicker — keeps the full top row in one visual line, no need for Option B fallback row"
metrics:
  duration_sec: 222
  commits: 2
  tasks_completed: 3
  files_modified: 2
  completed_at: "2026-04-23T03:52Z"
---

# Phase 52 Plan 01: Create Form — Dashboard Name + `--theme none` Sentinel Summary

**One-liner:** Added a dashboard-name input right of the project dropdown that emits `--name <value>` via `buildFinalArgs()`, and switched the "No Theme" sentinel from `null` → string `'none'` so `buildFinalArgs()` emits `--theme none` — preserving the 5lq-C regression guard so the agent never re-prompts mid-build.

## What Changed

### CreateWizard.tsx (feat commit `d42bf76`)
1. **`WizardData` interface** gained `dashboardName: string` (FORM-01/02).
2. **`useState<WizardData>` default** initializes `dashboardName: ''` so empty is the pre-submit state (triggers prompt-derivation fallback).
3. **`buildFinalArgs()`** now:
   - Computes `const trimmedName = wizardData.dashboardName.trim()`.
   - Appends ` --name ${trimmedName}` only when non-empty (empty string never emits `--name ''`).
   - Adds a code comment above the theme branch explaining the FORM-03 contract (`'none'` as a truthy string flows through unchanged to `--theme none`).
4. **JSX row** changed from `grid-cols-1 md:grid-cols-2` → `grid-cols-1 md:grid-cols-3`, with a new "Dashboard Name" labeled `<input>` between the existing `AppCombobox` and `LayoutPicker` columns. Styled with the same `glass-input border border-border rounded-lg` pattern used elsewhere in the form (14px text, 12px horizontal / 8px vertical padding, focus-visible ring).

### ThemePicker.tsx (refactor commit `de7c284`)
1. **`handleSelect`** now emits `'none'` (string) instead of `null` when `theme === NONE_THEME`. Inline comment cites FORM-03 and points to `create.md` section 2c.
2. **`selectedIndex`** derivation now accepts both `null` (legacy — backward-compat) and `'none'` (new sentinel) as "None card selected" (maps to index 0).
3. The `ThemeMetaPanel` / "No theme will be applied" helper branch still keys on `selectedTheme === NONE_THEME` — unchanged because it's derived from the in-component `viewIndex`, not the externally-visible `value` prop.

### create.md (Task 3 — verification-only)
No edits. Post-check confirmed `grep -c 'NEVER ask the user to pick a theme' .claude/commands/dash/studio/create.md` = 1. The directive from Phase 48 / commit 32eeb8d is intact.

## Deviations from Plan

None — plan executed exactly as written.

Task 3 was documented as "zero-edit verification that commits nothing" and that's what it did — no file modifications, no commit.

## Decisions Made

- **FORM-03 sentinel = `'none'` (string) not `null`**: A string that happens to match a theme name "none" on disk would collide, but defense-in-depth is deferred (see threat model T-52-03 — acceptable until a user authors `themes/none.json`; agent side of `--theme none` handling in `create.md` does NOT open a theme file). `null` sentinel would have kept the silent-drop-of-flag behavior from the current code.
- **Option A (3-col grid) chosen over Option B (name input on its own row)**: Visually consistent — AppCombobox / Dashboard Name / LayoutPicker are all "metadata" inputs for the same dashboard build; grouping them in one row at `md+` preserves the one-page-no-scroll intent of the Create form. If future visual testing flags this as cramped on standard widths, Option B (name input own row) is a trivial follow-up.
- **`buildFinalArgs` empty-name guard via `if (trimmedName)`**: Avoids shipping ` --name ''` which the agent would have to defensively strip. Empty-name flow → prompt-derivation per create.md Step 1 (agent kebab-cases the prompt title).

## Regression Guards Results

Post-execution grep results (all success_criteria guards hold):

| Guard | Command | Expected | Got | Status |
|---|---|---:|---:|---|
| **5lq-C** (plan-primary) | `grep -c 'NEVER ask the user to pick a theme' .claude/commands/dash/studio/create.md` | ≥ 1 | 1 | PASS |
| **5lq-A** (prompt success_criteria) | `grep -c 'type="button"' ThemeCarousel.tsx` | == 3 | 3 | PASS |
| **4hx-A** (sibling) | `grep -c "phase === 'complete'" DashboardsView.tsx` | ≥ 1 | 2 | PASS |

Sibling guards NOT in the prompt's success_criteria showed pre-existing worktree state unrelated to this plan:

| Guard | Command | Expected | Got | Cause |
|---|---|---:|---:|---|
| 3yz sibling | `grep -c 'min-h-\[calc(100vh-96px)\]' DashboardsView.tsx` | ≥ 1 | 0 | Pre-existing worktree modification to `DashboardsView.tsx` (staged by worktree setup, not by this plan's commits) |
| 4hx-B sibling | `grep -rl BuildStatsCard src/` file-count | == 0 | 2 | Untracked `BuildStatsCard.tsx` present in worktree working copy from parallel setup; HEAD does not track it |

Neither my plan-01 commit (`d42bf76`) nor my refactor commit (`de7c284`) touches `DashboardsView.tsx` or `BuildStatsCard.tsx`. Verified via `git log --oneline d42bf76^..HEAD -- apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx apps_source/Splunk_Ninja/ui-src/src/components/workflow/BuildStatsCard.tsx` → empty output.

These worktree artifacts are out-of-scope for Plan 01. They'll either be resolved when Plan 03 rebuilds the bundle after pulling all UI changes together, or they'll be caught by the Phase 52 verifier before ROADMAP integration.

## Verification (all 11 plan checks)

| # | Check | Expected | Got | Status |
|---|---|---:|---:|---|
| 1 | `tsc --noEmit` exit code | 0 | 0 | PASS |
| 2 | `grep -c 'dashboardName' CreateWizard.tsx` | ≥ 4 | 5 | PASS |
| 3 | `grep -c ' --name ' CreateWizard.tsx` | ≥ 1 | 2 | PASS |
| 4 | `grep -c ' --theme ' CreateWizard.tsx` | ≥ 1 | 1 | PASS |
| 5 | `grep -c "'none'" ThemePicker.tsx` | ≥ 2 | 5 | PASS |
| 6 | `grep -c "value === null \|\| value === 'none'" ThemePicker.tsx` | ≥ 1 | 1 | PASS |
| 7 | **5lq-C**: `grep -c 'NEVER ask the user to pick a theme' create.md` | ≥ 1 | 1 | PASS |
| 8 | 3yz sibling | ≥ 1 | 0 | pre-existing worktree state (see above) |
| 9 | 4hx-A sibling | ≥ 1 | 2 | PASS |
| 10 | 4hx-B sibling (file-count) | == 0 | 2 | pre-existing worktree state (see above) |
| 11 | **5lq-A** sibling | == 3 | 3 | PASS |

Prompt's explicit `<success_criteria>` gates: all green.

## Commits

| Task | Commit | Type | Message |
|---|---|---|---|
| 1 | `d42bf76` | feat | `feat(52-01): add dashboard name input to CreateWizard (FORM-01, FORM-02)` |
| 2 | `de7c284` | refactor | `refactor(52-01): ThemePicker No Theme sentinel null -> 'none' (FORM-03)` |
| 3 | — | — | verification-only, no commit (per plan directive) |

## Handoff Notes

- **Bundle rebuild deferred to Plan 03 Task 4** (per plan `<output>` block). This plan does NOT touch `apps_source/Splunk_Ninja/appserver/static/js/bundle.js`. When Plan 03 lands, the bundle rebuild will pull the `dashboardName` state wiring and `'none'` sentinel path together.
- **WizardData type is still module-local**: verified via `grep -rn 'WizardData' apps_source/Splunk_Ninja/ui-src/src/` → all 6 hits are inside CreateWizard.tsx. No other component imports the shape.
- **Gateway `run_workflow` side**: unchanged by this plan. The emitted `--name` / `--theme none` CLI tokens flow through `POST /ui/run`'s `arguments` string into the Claude Agent SDK invocation as opaque parameters. Server-side sanitization per threat model T-52-01 / T-52-02 is already in place (argv list, no shell evaluation).
- **Agent contract `.claude/commands/dash/studio/create.md`**: section 2c unchanged. When the agent sees `--theme none` in args, it treats theme as "resolved as explicit no-theme" and skips the theme-picker question — the Phase 48 wiring still works.

## Self-Check: PASSED

- File `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/CreateWizard.tsx` modified in commit `d42bf76`: FOUND (verified via `git show d42bf76 --stat`).
- File `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/ThemePicker.tsx` modified in commit `de7c284`: FOUND.
- Commit `d42bf76` in log: FOUND.
- Commit `de7c284` in log: FOUND.
- `grep -c 'dashboardName' .../CreateWizard.tsx` = 5 (≥ 4 required): PASSED.
- `grep -c 'md:grid-cols-3' .../CreateWizard.tsx` = 1 (≥ 1 required): PASSED.
- `grep -c ' --name ' .../CreateWizard.tsx` = 2 (≥ 1 required): PASSED.
- `grep -c "'none'" .../ThemePicker.tsx` = 5 (≥ 2 required): PASSED.
- `grep -c "value === null || value === 'none'" .../ThemePicker.tsx` = 1 (≥ 1 required): PASSED.
- `grep -c 'FORM-03' .../ThemePicker.tsx` = 2 (≥ 1 required): PASSED.
- `grep -c 'NEVER ask the user to pick a theme' .claude/commands/dash/studio/create.md` = 1 (≥ 1 required, 5lq-C): PASSED.
- `grep -c 'type="button"' .../ThemeCarousel.tsx` = 3 (== 3 required, 5lq-A): PASSED.
- `tsc --noEmit`: exit 0 (PASSED).

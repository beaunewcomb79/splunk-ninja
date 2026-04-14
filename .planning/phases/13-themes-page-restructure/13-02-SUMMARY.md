---
phase: 13-themes-page-restructure
plan: "02"
subsystem: ui-themes
tags: [react, typescript, themes, forms, live-preview]
dependency_graph:
  requires: [13-01]
  provides: [THM-02, THM-03]
  affects: [ThemesView, ThemeCreateForm]
tech_stack:
  added: []
  patterns: [useMemo-derived-preview, pill-toggle-selection, seed-color-live-swatch]
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeCreateForm.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx
decisions:
  - "No onBack prop on ThemeCreateForm — pill tabs in ThemesView handle navigation, form stays stateless"
  - "seedColor hex validated with /^#[0-9a-fA-F]{6}$/ before deriving previewTheme — prevents broken color swatch"
  - "buildFinalArgs prefixes 'create' so gateway routes to theme creation, not theme apply"
metrics:
  duration: ~15 minutes
  completed: "2026-04-14"
  tasks_completed: 2
  tasks_total: 2
  files_created: 1
  files_modified: 1
---

# Phase 13 Plan 02: ThemeCreateForm — Prompt-Driven Theme Creation with Live Preview Summary

ThemeCreateForm component with prompt textarea, seed color input with live hex swatch, 8 style preset pills, useMemo-derived MiniDashPreview that updates live as seed color changes, and Generate Theme CTA wired into ThemesView's Create tab.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Build ThemeCreateForm component | 57fa170 | ThemeCreateForm.tsx (created, 179 lines) |
| 2 | Wire ThemeCreateForm into ThemesView Create tab | f529a79, 1c22491 | ThemesView.tsx (import + render, stale comment fix) |

## What Was Built

### ThemeCreateForm.tsx

New component at `apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeCreateForm.tsx`:

- **Prompt textarea** (required): primary input labeled "Description" with glass-input styling, min-h-[100px]
- **Seed color input** (optional): text field for hex value (e.g. `#264653`) with a live color swatch that appears when the hex passes `/^#[0-9a-fA-F]{6}$/` validation
- **Style preset pills** (optional): 8 toggle buttons — glassmorphic, neumorphic, flat, aurora, neon, corporate, terminal, organic — single-select with toggle-off support
- **Live MiniDashPreview** (THM-03): `useMemo`-derived `previewTheme` recalculates on every `seedColor` change, deriving 4 series colors and background/text tokens from the hex input. Defaults to `#3b82f6` when no valid hex is present.
- **Generate Theme CTA**: disabled when prompt is empty; calls `onRun('dash:studio:theme', buildFinalArgs())` where `buildFinalArgs()` returns `"create <prompt> [--hex <hex>] [--style <style>]"`

### ThemesView.tsx updates

- Added import for `ThemeCreateForm`
- Replaced `<p>Theme creation form loading...</p>` placeholder with `<ThemeCreateForm onRun={handleRun} />`
- Updated stale JSDoc comment referencing "placeholder for Plan 02"
- `handleRun` already passes `commandName` directly to the gateway — no synthetic command mapping needed

## Verification Results

All acceptance criteria met:

```
ThemeCreateForm count in ThemesView.tsx:    2  (import + render)
onRun={handleRun} in ThemesView.tsx:        1
Theme creation form loading (should be 0):  0
theme:create synthetic mapping (0):         0
MiniDashPreview in ThemeCreateForm.tsx:     5
STYLE_PRESETS count:                        2
previewTheme count:                         3
seedColor count:                            9
Generate Theme count:                       2
onRun count:                                4
TypeScript (npx tsc --noEmit):              0 errors
```

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None. MiniDashPreview receives a fully-derived `previewTheme` object with real color values on every render. No hardcoded empty values or placeholder text remain in the Create tab flow.

## Threat Surface Scan

No new network endpoints, auth paths, file access patterns, or schema changes introduced. User input (prompt, seedColor) is assembled into an args string and passed to the existing `handleRun` gateway POST — the same path used by all other forms. Mitigation T-13-04 (prompt injection) and T-13-05 (seedColor hex injection) are addressed: hex is validated client-side before preview use and wrapped in double quotes in args assembly; the gateway passes it to the Claude CLI subprocess which handles further validation.

## Self-Check: PASSED

- ThemeCreateForm.tsx exists: FOUND
- ThemesView.tsx modified: FOUND
- Commit 57fa170 exists: FOUND
- Commit f529a79 exists: FOUND
- Commit 1c22491 exists: FOUND

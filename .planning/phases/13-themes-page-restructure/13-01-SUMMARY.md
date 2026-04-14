---
phase: 13-themes-page-restructure
plan: "01"
subsystem: ui
tags: [react, themes, refactor, dead-code-removal]
dependency_graph:
  requires: []
  provides: [THM-01, THM-04]
  affects: [ThemesView.tsx]
tech_stack:
  added: []
  patterns: [pill-toggle-tabs, 2-state-machine, browseTab-sub-state]
key_files:
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx
decisions:
  - "Pass null to useWorkflowSSE — selectedCommand removed, theme runs log command as empty string (acceptable for now)"
  - "Apply button hardcodes 'dash:studio:theme' command name — aligns with threat model T-13-01 accept disposition"
metrics:
  duration: "~5 minutes"
  completed: "2026-04-14T04:48:35Z"
  tasks_completed: 1
  tasks_total: 1
  files_modified: 1
---

# Phase 13 Plan 01: ThemesView Restructure Summary

ThemesView rewritten from 3-state (browse/form/running) to 2-state (browse/running) with pill-toggle Browse/Create tabs and all dead code removed.

## Tasks Completed

| # | Task | Commit | Files |
|---|------|--------|-------|
| 1 | Restructure ThemesView to 2-state machine with browseTab pill toggle | `713463f` | `ThemesView.tsx` |

## What Was Built

ThemesView now has a clean 2-state machine (`ThemePageState = 'browse' | 'running'`) with a `browseTab` sub-state (`'browse' | 'create'`) controlling content within the browse page state.

**Browse tab** shows: ThemeScrollStrip carousel + ThemeMetaPanel + "Apply [Theme] to a Dashboard" button that calls `handleRun('dash:studio:theme', themeName)`.

**Create tab** shows: a placeholder div (`{/* ThemeCreateForm — wired in Plan 02 */}`) with temporary loading text, ready for Plan 02 to wire in the real form.

All dead code per THM-04 removed:
- `THEME_COMMANDS` constant array (synthetic CommandMeta objects)
- `selectedCommand` state variable
- `agentDescription` state variable
- `/ui/agents` useEffect fetch block
- `CommandGrid` import and Commands section rendering
- `CommandForm` import and `pageState === 'form'` AnimatePresence block
- `form` from `ThemePageState` union type

## Acceptance Criteria Verification

| Check | Result |
|-------|--------|
| `grep -c "THEME_COMMANDS" ThemesView.tsx` | 0 |
| `grep -c "CommandGrid" ThemesView.tsx` | 0 |
| `grep -c "CommandForm" ThemesView.tsx` | 0 |
| `grep -c "/ui/agents" ThemesView.tsx` | 0 |
| `grep -c "agentDescription" ThemesView.tsx` | 0 |
| `grep -c "browseTab" ThemesView.tsx` | 6 (>= 4) |
| `ThemePageState = 'browse' | 'running'` present | yes |
| `grep -c "ThemeScrollStrip" ThemesView.tsx` | 2 |
| `grep -c "ThemeMetaPanel" ThemesView.tsx` | 2 |
| `grep -c "Apply.*Dashboard" ThemesView.tsx` | 2 |
| `grep -c "pageState === 'form'" ThemesView.tsx` | 0 |
| `npx tsc --noEmit` | 0 errors |

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

| File | Description | Resolves in |
|------|-------------|-------------|
| `ThemesView.tsx` (Create tab) | Placeholder div with "Theme creation form loading..." text — no form wired | Plan 02 |

The stub is intentional: Plan 01 restructures the page shell; Plan 02 wires the ThemeCreateForm component.

## Threat Flags

None. No new network endpoints, auth paths, or security-relevant surface introduced. The `handleRun` command name is a hardcoded string `'dash:studio:theme'` (not user-supplied), consistent with threat model T-13-01 accept disposition.

## Self-Check: PASSED

- `apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx` — exists, verified
- Commit `713463f` — confirmed in git log

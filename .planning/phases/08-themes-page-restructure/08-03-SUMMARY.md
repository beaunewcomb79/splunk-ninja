---
phase: 08-themes-page-restructure
plan: "03"
subsystem: ui/themes
tags: [react, framer-motion, themes, workflow, sse, zustand]
dependency_graph:
  requires: ["08-01", "08-02"]
  provides: ["ThemesView-3-state-machine", "TH-07", "TH-08"]
  affects: ["ThemesView.tsx"]
tech_stack:
  added: []
  patterns:
    - "3-state page machine (browse/form/running) — identical pattern to DashboardsView"
    - "Synthetic CommandMeta objects for theme namespace — not fetched from /ui/commands"
    - "Gateway command mapping (theme:create -> dash:studio:theme) in handleRun allowlist"
    - "Agent introspection via /ui/agents with AbortSignal.timeout(10000) + graceful fallback"
key_files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx
decisions:
  - "Synthetic THEME_COMMANDS defined as module-level constant (not fetched) — /ui/commands only serves dash:studio namespace"
  - "Agent description displayed as supplementary <p> below CommandForm, not modifying CommandForm itself"
  - "theme:create and theme:browse both map to dash:studio:theme — single gateway command handles all theme workflows"
  - "ThemeCarousel import removed from ThemesView; ThemeCarousel.tsx preserved for CarouselInline"
metrics:
  duration_minutes: 8
  completed_date: "2026-04-13"
  tasks_completed: 1
  tasks_total: 1
  files_changed: 1
requirements:
  - TH-07
  - TH-08
---

# Phase 8 Plan 03: ThemesView 3-State Machine Summary

**One-liner:** ThemesView rewritten as a 3-state machine (browse/form/running) wiring ThemeScrollStrip + ThemeMetaPanel + synthetic CommandGrid + agent introspection via /ui/agents.

## What Was Built

Task 1 completely rewrote `ThemesView.tsx` from a minimal carousel wrapper (~27 lines) into a full-featured interactive page (~310 lines) matching the DashboardsView architecture.

### Browse State
- Header section (Theme Browser title + description)
- `ThemeScrollStrip` carousel with `selectedThemeIndex` state
- `ThemeMetaPanel` conditionally rendered below strip (only when theme selected)
- Command section separated by a border-top divider: `CommandGrid` with `THEME_COMMANDS`

### Form State
- `CommandForm` with `selectedCommand` and back-to-browse navigation
- Agent description helper text from `/ui/agents` rendered as a `<p>` node below the form (TH-08)

### Running State
- 1:1 copy of DashboardsView running state: `PipelineDAG`, `QuestionForm`, `LogPanel`, `AbortButton`, `AbortDialog`, `OutputCard`, error display
- Back button appears after workflow completes/errors

### Key Wiring
- `THEME_COMMANDS` constant (2 synthetic `CommandMeta` objects): `theme:create` and `theme:browse`
- `handleRun` maps both to `dash:studio:theme` for gateway `/ui/run`
- `useSSEStream` hook connected for real-time workflow events
- `/ui/context` fetch for app/index dropdowns in CommandForm
- `/ui/agents` fetch for Theme Builder description (TH-08)
- `saveRunHistory` called on complete/error/cancel with duration_ms

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None — all data sources are wired. `agentDescription` conditionally renders only when populated by the `/ui/agents` fetch; null state shows nothing (no placeholder text).

## Threat Flags

No new threat surface beyond what was declared in the plan's threat model (T-08-07 through T-08-10). All mitigations applied:
- `agentDescription` rendered as React text node (auto-escaped)
- `handleRun` command mapping uses hardcoded allowlist
- `/ui/agents` fetch uses `AbortSignal.timeout(10000)` with graceful fallback

## Self-Check: PASSED

- [x] `apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx` exists and is 310 lines
- [x] Commit `7a8d606` exists: `feat(08-03): rewrite ThemesView with 3-state machine...`
- [x] TypeScript compiles without errors (`npx tsc --noEmit`)
- [x] All 14 acceptance criteria pass (ThemeScrollStrip, ThemeMetaPanel, CommandGrid, CommandForm, PipelineDAG, THEME_COMMANDS, theme:create, dash:studio:theme, ui/agents, agentDescription, pageState, AnimatePresence; ThemeCarousel absent from imports; ThemeCarousel.tsx preserved)

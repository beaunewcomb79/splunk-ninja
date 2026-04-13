---
phase: 06-glass-neumorphism-design-system
plan: 02
subsystem: ui
tags: [glass-neumorphism, css-tokens, tailwind, react, design-system]
dependency_graph:
  requires: [06-01]
  provides: [tokenized-layout-components, glass-panel-surfaces]
  affects: [AppShell, Sidebar, NavItem, HealthDot, GatewayBanner, LogsView, ThemesView, SettingsView, SettingsForm, AgentList]
tech_stack:
  added: []
  patterns: [css-custom-properties, tailwind-token-classes, glass-panel-utility]
key_files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/components/layout/AppShell.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/layout/Sidebar.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/layout/NavItem.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/health/HealthDot.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/health/GatewayBanner.tsx
    - apps_source/Splunk_Ninja/ui-src/src/views/LogsView.tsx
    - apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx
    - apps_source/Splunk_Ninja/ui-src/src/views/SettingsView.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/settings/SettingsForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/settings/AgentList.tsx
decisions:
  - "Used glass-panel utility class on Card elements in SettingsForm/AgentList rather than bg-secondary, to apply frosted glass backdrop-filter effect"
  - "AgentList model text used var(--color-step-idle) instead of text-muted-foreground to distinguish it further from description text"
  - "LogsView dashboard link anchor got glass-panel class alongside border-border to give it the same frosted card treatment as summary cards"
metrics:
  duration: "12 minutes"
  completed: "2026-04-13"
  tasks_completed: 2
  tasks_total: 2
  files_modified: 10
---

# Phase 06 Plan 02: Replace Hardcoded Hex in Layout, Health, View, and Settings Components Summary

Replaced ~60 hardcoded hex color instances across 10 high-visibility components with CSS custom property token classes and glass utility classes from Plan 01.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Replace hex in layout and health components | e8b756b | AppShell, Sidebar, NavItem, HealthDot, GatewayBanner |
| 2 | Replace hex in view and settings components | bc5fa84 | LogsView, ThemesView, SettingsView, SettingsForm, AgentList |

## What Was Built

### Task 1: Layout and Health Components

**AppShell.tsx** — replaced `min-h-screen bg-[#141A1E]` with `bg-app-gradient`, which applies the linear gradient background (`#0F1A24` → `#0A0A0F`) and `min-height: 100vh` from `glass.css`.

**Sidebar.tsx** — replaced `bg-[#141A1E]` with `glass-panel` on the aside container (frosted glass with `backdrop-filter: blur(12px)`, rgba background, subtle border). Logo text replaced with `text-sidebar-primary` and `text-foreground`.

**NavItem.tsx** — replaced all 6 hex instances: active/hover backgrounds now use `bg-sidebar-accent`, active border uses `border-sidebar-primary`, icon colors use `text-sidebar-primary` / `text-muted-foreground` / `hover:text-foreground`, label uses `text-foreground`. Focus outline uses `outline-ring`.

**HealthDot.tsx** — status dot colors now reference CSS custom properties: `bg-[var(--color-status-connected)]`, `bg-[var(--color-status-connecting)]`, `bg-destructive`. Status label uses `text-muted-foreground`, error tooltip text uses `text-destructive`.

**GatewayBanner.tsx** — banner uses `bg-destructive/10 border-destructive/40`, title and description use `text-foreground` / `text-foreground/80`, icon uses `text-destructive`.

### Task 2: View and Settings Components

**LogsView.tsx** — header uses `text-foreground` / `text-muted-foreground`. Three summary cards use `glass-panel border-border`. Dashboard link anchor uses `glass-panel border-border hover:border-[var(--color-link-blue)]`. Link text uses `text-[var(--color-link-blue)]`.

**ThemesView.tsx** — header and subtitle replaced with `text-foreground` / `text-muted-foreground`.

**SettingsView.tsx** — heading and subtitle replaced with `text-foreground` / `text-muted-foreground`.

**SettingsForm.tsx** — card uses `glass-panel border-border`. Inputs use `glass-input border-border` with `focus-visible:ring-1 focus-visible:ring-ring`. "Test Connection" button uses `bg-secondary hover:bg-secondary/80`. "Save Settings" button uses `bg-primary hover:bg-primary/80 text-primary-foreground`. Toast notification uses `glass-panel border-border`. Toast icons use `text-[var(--color-status-connected)]` (success) and `text-destructive` (error).

**AgentList.tsx** — card uses `glass-panel border-border`. Bot icon uses `text-sidebar-primary`. Agent name uses `text-foreground`, description uses `text-muted-foreground`, model text uses `text-[var(--color-step-idle)]`. Dividers use `border-border`.

## Deviations from Plan

None — plan executed exactly as written. The hex replacement map from the plan's `<interfaces>` block was applied faithfully across all 10 files.

## Known Stubs

None. All components render live data; no placeholder or hardcoded stub values were introduced.

## Self-Check: PASSED

- AppShell: `bg-app-gradient` present, zero hex — FOUND
- Sidebar: `glass-panel` present, zero hex — FOUND
- HealthDot: `color-status-connected` reference present — FOUND
- SettingsForm: `glass-panel` present — FOUND
- AgentList: `glass-panel` present — FOUND
- All 10 files: zero hardcoded hex (`grep -rn "#[0-9A-Fa-f]{6}"` returns 0) — CONFIRMED
- Build: `npm run build` exits 0 — CONFIRMED
- Task 1 commit e8b756b — FOUND
- Task 2 commit bc5fa84 — FOUND

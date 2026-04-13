---
phase: 08-themes-page-restructure
plan: "02"
subsystem: ui
tags: [themes, animation, framer-motion, typescript, components]
dependency_graph:
  requires: ["08-01"]
  provides: ["ThemeMetaPanel", "ThemeData.generation", "CommandCard.browse"]
  affects: ["ThemesView", "CommandCard"]
tech_stack:
  added: []
  patterns: ["AnimatePresence key-swap parallax", "useReducedMotion accessibility", "WCAG luminance classification"]
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeMetaPanel.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/CommandCard.tsx
decisions:
  - "Used useReducedMotion hook to provide reduced animation fallback for accessibility compliance"
  - "Generation metadata fields filtered via .filter(Boolean) join — avoids empty slots in model·date display"
  - "getDarkLightLabel defaults to 'Dark' for invalid/short hex strings to prevent runtime errors"
metrics:
  duration: "~10 minutes"
  completed: "2026-04-13T20:55:21Z"
  tasks_completed: 2
  tasks_total: 2
  files_created: 1
  files_modified: 2
---

# Phase 8 Plan 02: ThemeMetaPanel + Browse Icon Summary

**One-liner:** Animated theme metadata panel with WCAG luminance badge, parallax key-swap via AnimatePresence, and Search icon for browse command cards.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Extend ThemeData + create ThemeMetaPanel | 2d7ee7c | workflowStore.ts, ThemeMetaPanel.tsx (new) |
| 2 | Add browse icon to CommandCard | 9bf330c | CommandCard.tsx |

## What Was Built

### ThemeMetaPanel.tsx (new)

Animated metadata panel that renders when a theme is selected in the scroll strip. Key behaviors:

- `AnimatePresence mode="wait"` with `key={theme.name}` — triggers content swap animation on theme selection change
- **Parallax animation:** exit slides up (`y: -8`), enter slides in from below (`y: 10 → 0`) with spring physics (`stiffness: 400, damping: 28`)
- **Reduced motion:** when `useReducedMotion()` returns true, animations reduce to opacity-only fades (0.1s duration)
- **Dark/Light badge:** `getDarkLightLabel()` computes WCAG relative luminance from `theme.backgrounds.dashboard` hex — luminance < 0.2 = Dark, else Light
- **Series color swatches:** first 8 colors rendered as 12px circle dots
- **Generation metadata:** conditionally rendered only when `theme.generation` is present; model + date joined with ` · ` separator, empty values filtered out
- **XSS safety:** all text values rendered via React text nodes; `generation.prompt` (potentially user-supplied) auto-escaped by React

### ThemeData interface extension

Added backward-compatible `generation?` field:
```typescript
generation?: {
  prompt?: string
  model?: string
  date?: string
  source?: string
}
```

Existing code that reads ThemeData is unaffected. The gateway `/ui/themes` endpoint already returns `generation` in 4 of 13 themes.

### CommandCard.tsx

Added `Search` to lucide-react imports and `browse: Search` to `COMMAND_ICONS` map. Theme "Browse" command cards now display the Search icon instead of the Terminal fallback icon.

## Deviations from Plan

None — plan executed exactly as written.

## Threat Mitigations Applied

| Threat ID | Mitigation |
|-----------|------------|
| T-08-04 (Injection) | `generation.prompt` rendered via `{theme.generation.prompt}` React text node — HTML auto-escaped, no dangerouslySetInnerHTML used anywhere in ThemeMetaPanel |

## Known Stubs

None — ThemeMetaPanel displays real theme data from the store. No hardcoded placeholders.

## Threat Flags

None — ThemeMetaPanel is a read-only display component. No new network endpoints, auth paths, or file access patterns introduced.

## Self-Check: PASSED

- `apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeMetaPanel.tsx` — FOUND
- `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` (generation? field) — FOUND
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/CommandCard.tsx` (browse: Search) — FOUND
- Commit 2d7ee7c — FOUND
- Commit 9bf330c — FOUND

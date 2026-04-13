---
phase: 06-glass-neumorphism-design-system
plan: "04"
subsystem: ui-pipeline-theme-components
tags: [glass-neumorphism, css-vars, framer-motion, pipeline, theme-carousel]
dependency_graph:
  requires: [06-01]
  provides: [pipeline-glass-tokens, theme-glass-tokens]
  affects: [PipelineDAG, PipelineNode, NodeConnector, InfoBubble, ThemeCarousel, ThemeCard, CarouselInline, MiniDashPreview]
tech_stack:
  added: []
  patterns:
    - CSS var() strings in TypeScript Record<StepStatus, string> inline style maps
    - Concrete rgba/oklch for Framer Motion animated stroke (cannot interpolate var())
    - glass-panel + glass-tooltip utility classes replacing inline backgroundColor
    - New-palette oklch/rgba fallbacks in MiniDashPreview replacing old hardcoded hex
key_files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/components/pipeline/PipelineDAG.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/pipeline/PipelineNode.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/pipeline/NodeConnector.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/pipeline/InfoBubble.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeCarousel.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeCard.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/CarouselInline.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/MiniDashPreview.tsx
decisions:
  - "SVG circle stroke attributes replaced with style prop to allow var() usage in JSX (stroke=... attribute cannot use CSS var(), but style={{stroke:...}} can)"
  - "NodeConnector Framer Motion variants use concrete rgba(46,125,168,1) for active stroke — CSS var() cannot be interpolated by Framer Motion"
  - "MiniDashPreview #0F1A24 retained as concrete fallback for dashBg — new palette value (top of gradient), not old hex"
metrics:
  duration_minutes: 12
  completed_date: "2026-04-13"
  tasks_completed: 2
  tasks_total: 2
  files_changed: 8
---

# Phase 06 Plan 04: Pipeline and Theme Component Hex Elimination Summary

**One-liner:** Replaced all old-palette hardcoded hex in 8 pipeline and theme components with CSS var() references, glass utility classes, and concrete new-palette rgba/oklch values for Framer Motion constraints.

## What Was Built

Zero old-palette hardcoded hex remains in the 4 pipeline components and 4 theme components. Each file was updated according to its specific constraints:

**Pipeline components (Task 1):**
- `PipelineDAG.tsx` — container uses `glass-panel` class; heading uses `text-foreground`; idle message uses `text-muted-foreground`
- `PipelineNode.tsx` — all 5 status color maps updated: RING_COLOR, ICON_COLOR, LABEL_COLOR use `var(--color-step-*)` strings; FILL_TINT uses concrete rgba tints; GLOW_FILTER uses rgba drop-shadows; spinning arc SVG circle uses `style={{stroke: 'var(--color-step-running)'}}` (not a direct attribute)
- `NodeConnector.tsx` — Framer Motion variants use `rgba(255,255,255,0.08)` for idle and `rgba(46,125,168,1)` for active stroke (no CSS var — Framer Motion cannot interpolate them)
- `InfoBubble.tsx` — `glass-tooltip` class for bubble body; `var(--color-link-blue)` for border and arrow; `text-foreground`/`text-muted-foreground` token classes

**Theme components (Task 2):**
- `ThemeCarousel.tsx` — nav buttons use `var(--border)`, `var(--foreground)`, `var(--muted-foreground)`; pagination dots use `var(--primary)` / `var(--secondary)`; empty state uses token classes
- `ThemeCard.tsx` — card bg uses `rgba(15,26,36,0.65)` with `backdropFilter: blur(12px)`; borders use `var(--border)` / `var(--primary)`; Select Theme button uses `var(--primary)` / `var(--primary-foreground)`
- `CarouselInline.tsx` — container uses `glass-panel` class; prompt text uses `text-foreground`; confirmation uses `var(--color-step-complete)`
- `MiniDashPreview.tsx` — all fallback hex updated: `seriesColors[0]` → `oklch(0.55 0.15 230)`, `panelBg` → `rgba(15,26,36,0.65)`, `dashBg` → `#0F1A24` (new palette), `textColor` → `oklch(0.93 0.005 210)`, `borderColor` → `oklch(0.52 0.01 215)`

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] SVG circle stroke attribute cannot use CSS var() as a direct attribute**
- **Found during:** Task 1 (PipelineNode TypeScript build)
- **Issue:** The spinning arc circle had `stroke="#D4891A"` as a JSX attribute. Replacing with `stroke="var(--color-step-running)"` produces a TypeScript error (TS17001: duplicate attributes) when combined with the `style` prop. Direct SVG `stroke` attribute does not resolve CSS var() in all browsers anyway.
- **Fix:** Moved `stroke` into `style={{ stroke: 'var(--color-step-running)', transformOrigin: ... }}` on the circle, removing the direct attribute and the duplicate `style` prop
- **Files modified:** `PipelineNode.tsx`
- **Commit:** b645faf

## Known Stubs

None — all color values are either CSS var() references (resolved at runtime from the dark theme tokens set in Plan 01) or concrete new-palette rgba/oklch values.

## Threat Flags

None — this plan only replaces color values; no new trust boundaries, endpoints, or auth paths introduced.

## Self-Check: PASSED

Files exist:
- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/pipeline/PipelineDAG.tsx
- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/pipeline/PipelineNode.tsx
- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/pipeline/NodeConnector.tsx
- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/pipeline/InfoBubble.tsx
- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeCarousel.tsx
- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeCard.tsx
- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/themes/CarouselInline.tsx
- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/themes/MiniDashPreview.tsx

Commits exist:
- FOUND: b645faf (feat(06-04): replace hardcoded hex in pipeline components)
- FOUND: 905c43f (feat(06-04): replace hardcoded hex in theme components)

Build: PASSED (vite build exits 0, no TypeScript errors)

Acceptance criteria:
- Old-palette hex count in all 8 files: 0 (PASS)
- PipelineNode contains var(--color-step-idle): PASS
- PipelineNode contains var(--color-step-running): PASS
- NodeConnector has no var(-- in Framer Motion variants: PASS
- MiniDashPreview contains rgba(15, 26, 36, 0.65) and #0F1A24 fallbacks: PASS

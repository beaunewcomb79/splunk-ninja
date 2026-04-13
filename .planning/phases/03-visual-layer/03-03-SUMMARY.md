---
phase: 03-visual-layer
plan: "03"
subsystem: ui-theme-carousel
tags: [react, themes, carousel, css-3d, accessibility]
dependency_graph:
  requires: ["03-01"]
  provides: ["theme-carousel-ui", "ThemesView-carousel"]
  affects: ["ThemesView", "workflowStore.themeList"]
tech_stack:
  added: []
  patterns: ["CSS 3D perspective transforms", "pointer capture drag", "role=option carousel a11y"]
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/PaletteSwatch.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/MiniDashPreview.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeCard.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeCarousel.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx
decisions:
  - "CSS transitions (not Framer Motion) for 3D carousel rotation — avoids layout animation conflict with preserve-3d (per RESEARCH.md Pitfall 3)"
  - "overflow:hidden on viewport wrapper, NOT on preserve-3d container — prevents 3D clipping (per RESEARCH.md Pitfall 2)"
  - "Only render offset ±2 cards to keep DOM light while still allowing transition-out animation"
metrics:
  duration: "~12 minutes"
  completed: "2026-04-13T05:42:05Z"
  tasks_completed: 2
  files_created: 4
  files_modified: 1
---

# Phase 03 Plan 03: 3D Theme Carousel Summary

**One-liner:** CSS 3D perspective carousel (800px/35deg/60px) with PaletteSwatch, MiniDashPreview, ThemeCard, and ThemeCarousel components wired into ThemesView.

## What Was Built

### Task 1: PaletteSwatch, MiniDashPreview, ThemeCard (commit e25e394)

**PaletteSwatch** — Row of 14px colored circles (series[0:6]) + row of 8px status squares (critical/warning/healthy). Uses inline `style={{ backgroundColor }}` with fallback-safe array slicing.

**MiniDashPreview** — Mock dashboard using theme's actual palette:
- KPI row: two side-by-side panels with colored value text (seriesColors[0/1]) and trend arrows (status.healthy/critical)
- Sparkline bar chart: 10 thin bars at varying heights colored with seriesColors[0]
- Table: dark header row (backgrounds.header) + 2 data rows (backgrounds.panel)
- All container backgrounds use theme.backgrounds.* values

**ThemeCard** — 220×280px card composing PaletteSwatch + MiniDashPreview + theme name + "Select Theme" button. Selected state uses teal border (#62929E), center-only button visibility, role="option" accessibility attribute.

### Task 2: ThemeCarousel + ThemesView update (commit e354ce5)

**ThemeCarousel** — 3D CSS perspective carousel:
- Outer viewport: `perspective: 800px`, `overflow: hidden` (safe — not preserve-3d)
- Inner container: `transformStyle: preserve-3d`, `overflow: visible`
- Card transform: `rotateY(offset × 35deg) translateZ(|offset| × -60px)`
- Center opacity 1.0, side cards (±1) at 0.6, beyond ±1 at 0.0
- CSS transition: `0.35s cubic-bezier(0.4, 0, 0.2, 1)` for smooth rotation
- Navigation: pointer capture drag (60px threshold), ArrowLeft/ArrowRight keys, prev/next buttons, pagination dots
- Empty state: "No themes available" heading + connection hint body text
- A11y: `role="region"`, `aria-label="Theme browser"`, `aria-roledescription="carousel"`, keyboard Enter/Space selects center card

**ThemesView** — Replaced Phase 2 placeholder with:
- "Theme Browser" h1 heading (18px/semibold/#E8EEF2)
- Subtitle: "Browse and preview dashboard themes."
- `<ThemeCarousel themes={themeList} />` wired to workflowStore via useThemeList() hook

## Deviations from Plan

None — plan executed exactly as written.

Key implementation notes matching plan exactly:
- `perspective: '800px'` as string on viewport wrapper (React CSSProperties)
- `getCardStyle` function matches UI-SPEC verbatim
- `dragStartX` ref pattern from RESEARCH.md Pattern 7

## Known Stubs

None. All components use live ThemeData values from workflowStore. When themeList is empty (gateway not connected), ThemeCarousel shows the empty state — this is intentional design, not a stub.

## Threat Surface Scan

No new network endpoints, auth paths, or schema changes introduced. Theme colors used as CSS `backgroundColor` inline styles only — React's style prop prevents XSS (per T-03-06 accepted in plan threat model).

## Self-Check: PASSED

Files exist:
- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/themes/PaletteSwatch.tsx
- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/themes/MiniDashPreview.tsx
- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeCard.tsx
- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeCarousel.tsx
- FOUND: apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx (updated)

Commits exist:
- e25e394: feat(03-03): add PaletteSwatch, MiniDashPreview, and ThemeCard components
- e354ce5: feat(03-03): add ThemeCarousel and wire ThemesView with 3D carousel

TypeScript: compiles without errors (npx tsc --noEmit passes)

---
phase: 08-themes-page-restructure
plan: "01"
subsystem: ui-themes
tags: [react, tailwind, scroll-snap, carousel, theme-card]
dependency_graph:
  requires: []
  provides:
    - ThemeScrollStrip component (Apple-style horizontal scroll carousel)
    - Enlarged ThemeCard at 340x420 with glass-panel styling
    - Proportionally scaled MiniDashPreview
    - scrollbar-hide Tailwind v4 custom utility
  affects:
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeScrollStrip.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeCard.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/MiniDashPreview.tsx
    - apps_source/Splunk_Ninja/ui-src/src/index.css
tech_stack:
  added: []
  patterns:
    - CSS scroll-snap-type: x mandatory with scrollIntoView centering
    - Tailwind v4 @utility block for custom CSS utility (scrollbar-hide)
    - Controlled carousel component (selectedIndex + onSelect from parent)
key_files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeScrollStrip.tsx
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/ThemeCard.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/themes/MiniDashPreview.tsx
    - apps_source/Splunk_Ninja/ui-src/src/index.css
decisions:
  - isCenter prop prefixed as _isCenter in ThemeCard (kept for CarouselInline backward compat, unused in new render)
  - Select Theme button removed from ThemeCard; selection is implicit via centering in scroll strip
  - ThemeScrollStrip is a controlled component; ThemesView (Plan 02) owns selectedIndex state
metrics:
  duration_seconds: 131
  completed_date: "2026-04-13"
  tasks_completed: 2
  tasks_total: 2
  files_created: 1
  files_modified: 3
---

# Phase 08 Plan 01: ThemeScrollStrip + Enlarged ThemeCard Summary

**One-liner:** Apple-style CSS scroll-snap carousel (ThemeScrollStrip) with 340x420 glass-panel theme cards and proportionally scaled MiniDashPreview panels.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Add scrollbar-hide utility, create ThemeScrollStrip | `6912c6d` | `index.css`, `ThemeScrollStrip.tsx` |
| 2 | Enlarge ThemeCard to 340x420, scale MiniDashPreview | `8a3b9fd` | `ThemeCard.tsx`, `MiniDashPreview.tsx` |

## What Was Built

### ThemeScrollStrip (`ThemeScrollStrip.tsx`)

New controlled component replacing the 3D CSS perspective carousel for the Themes page. Key behaviors:

- **CSS scroll-snap**: `scrollSnapType: 'x mandatory'` on the container; each card wrapper has `scrollSnapAlign: 'center'`
- **Programmatic centering**: `useEffect` calls `card.scrollIntoView({ behavior: 'smooth', inline: 'center' })` on `selectedIndex` change
- **Scale/opacity animation**: Selected card at `scale(1)` / `opacity: 1`; others at `scale(0.88)` / `opacity: 0.5` with `transition: 0.3s ease`
- **Keyboard navigation**: `ArrowLeft`/`ArrowRight` call `advance(±1)` clamped to theme bounds
- **Scrollbar hidden**: `scrollbar-hide` Tailwind utility (Firefox `scrollbar-width: none` + WebKit `::-webkit-scrollbar { display: none }`)
- **Controlled state**: `selectedIndex` and `onSelect` props from parent (ThemesView will own state in Plan 02)
- **Accessibility**: `role="region"`, `aria-roledescription="carousel"`, prev/next buttons with `aria-label`, pagination dots as `role="tablist"`

### ThemeCard changes (`ThemeCard.tsx`)

- Dimensions: `220x280` → `340x420`, `borderRadius` 8 → 10
- Styling: removed inline `backgroundColor` + `backdropFilter`; uses `className="glass-panel"` instead
- Border: selected = `2px solid var(--primary)`; unselected = no override (glass-panel provides default border)
- Removed: "Select Theme" button — selection now handled by scroll strip centering
- Backward compat: `isCenter` prop kept (prefixed `_isCenter`) for `CarouselInline` → `ThemeCarousel` dependency chain

### MiniDashPreview changes (`MiniDashPreview.tsx`)

All values scaled proportionally to fill the larger 340x420 card:

| Property | Before | After |
|----------|--------|-------|
| Outer padding | 8 | 12 |
| KPI number fontSize | 11 | 14 |
| KPI trend fontSize | 8 | 10 |
| KPI panel padding | `'4px 6px'` | `'6px 8px'` |
| Sparkline height | 32 | 48 |
| Table header row height | 8 | 12 |
| Table data row height | 7 | 10 |

### index.css addition

```css
@utility scrollbar-hide {
  scrollbar-width: none;
  &::-webkit-scrollbar {
    display: none;
  }
}
```

Placed after the last `@keyframes` block, following Tailwind v4 `@utility` pattern (not a plugin).

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None — ThemeScrollStrip is a complete implementation. The parent (ThemesView) that passes `selectedIndex` and `onSelect` is built in Plan 02.

## Threat Flags

None — theme data is read-only display, rendered as React text nodes (auto-escaped). No `dangerouslySetInnerHTML`.

## Self-Check: PASSED

- `ThemeScrollStrip.tsx` exists: FOUND
- `index.css` has `@utility scrollbar-hide`: FOUND
- `ThemeCard.tsx` has `width: 340` and `height: 420`: FOUND
- `ThemeCard.tsx` uses `glass-panel`: FOUND
- `MiniDashPreview.tsx` has `padding: 12`, `fontSize: 14`, `height: 48`: FOUND
- `ThemeCarousel.tsx` preserved (CarouselInline dependency): FOUND
- `tsc --noEmit` passes: PASSED
- Commit `6912c6d` exists: FOUND
- Commit `8a3b9fd` exists: FOUND

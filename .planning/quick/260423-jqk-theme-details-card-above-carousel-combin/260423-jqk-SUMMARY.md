# Quick Task 260423-jqk — Theme details card above carousel + combined

**Date:** 2026-04-23
**Status:** Complete

## Change

Reflowed the Themes page Browse tab so the theme metadata panel renders above the scroll-strip carousel (previously: carousel on top, metadata below). Both are now wrapped in a single bordered rounded card with a thin divider between, so they visually present as one combined card rather than two independent sections.

## Files modified

- `apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx` — reordered `ThemeMetaPanel` above `ThemeScrollStrip`; added a shared container (`border border-border bg-white/[0.02] rounded-[12px] p-[20px]`) with `flex-col gap-[20px]` and a thin divider between the sub-sections. Added an empty-state placeholder inside the combined card ("Select a theme to see details.") so the card height doesn't collapse when no theme is selected.
- `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` + `bundle.css` — vite rebuild.

## Verification

- `npx tsc --noEmit` — exit 0
- `npm run build` — exit 0, bundle 689149 bytes
- Splunk Web `_bump` executed; browser hard-refreshed
- Playwright screenshot: details card renders above the carousel inside a single bordered container; "Apply {theme} to a Dashboard" button remains below.
- Selection sync: clicking "Arctic Frost" tile in the carousel updates the combined card's title + series palette + Apply button label to "Apply Arctic Frost to a Dashboard".
- No other behavior regressions — empty-state, create-tab, AnimatePresence transitions all intact.

## Notes

- "Combine the cards" interpreted as wrapping MetaPanel + ScrollStrip into one shared container with a divider between. If a different interpretation was intended (e.g. merging MetaPanel content onto the selected carousel tile itself), this can be reworked as a follow-up.
- The Apply button is deliberately kept outside the combined card so it functions as a page-level action, not a card-local one.

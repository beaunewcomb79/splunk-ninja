# Phase 8: Themes Page Restructure - Context

**Gathered:** 2026-04-13
**Status:** Ready for planning

<domain>
## Phase Boundary

Restructure the Themes page with a larger Apple-style horizontal scroll strip carousel, animated parallax metadata display below the selected theme, and "Create" and "Browse" command buttons that follow the Dashboards page interaction pattern (fly-out animation to contextual forms).

</domain>

<decisions>
## Implementation Decisions

### Carousel & Metadata
- 2x current card size — bigger thumbnails showing more dashboard panel detail in the preview
- Metadata displayed below carousel: theme name, creation prompt (if stored in theme JSON), color count, series count, dark/light indicator
- Replace existing CSS perspective 3D carousel with Apple-style horizontal scroll strip — smooth snap scrolling, cards slide through with momentum
- Metadata populates below the selected theme in an animated parallax way — synchronized with card transitions as themes slide in and out

### Command Buttons & Form Introspection
- "Create" and "Browse" as primary command buttons — same glass-panel card pattern as the Dashboards page CommandCard component
- Introspect the theme agent definition via `/ui/agents` endpoint at runtime — extract parameter hints from the agent's description to construct intelligent form fields
- Same fly-out pattern as Dashboards — buttons animate out, form slides in with Back button (reuse CommandForm pattern)
- Command buttons positioned below the carousel and metadata panel — secondary section with subtle divider

### Claude's Discretion
- Scroll strip momentum and snap behavior tuning
- Parallax animation timing and offset values
- MiniDashPreview sizing within the larger cards
- How to extract/present "creation prompt" from theme JSON metadata

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `ThemeCarousel.tsx` — existing 3D carousel (to be replaced with scroll strip)
- `ThemeCard.tsx` — theme preview card component
- `MiniDashPreview.tsx` — mini dashboard panel previewer using theme colors
- `CarouselInline.tsx` — inline carousel variant
- `PaletteSwatch.tsx` — color palette display
- `useThemeList.ts` — hook for fetching theme data from gateway
- `CommandCard.tsx` (Phase 7) — glass-panel command card pattern to reuse
- `CommandForm.tsx` (Phase 7) — fly-out form pattern to reuse

### Established Patterns
- Framer Motion AnimatePresence for enter/exit transitions
- Glass design system (Phase 6) — glass-panel, glass-input utilities
- Fly-out animation pattern from Phase 7 Dashboards page
- Gateway `/ui/themes` endpoint for theme listing
- Gateway `/ui/agents` endpoint for agent introspection

### Integration Points
- `ThemesView.tsx` — current themes page (primary file to restructure)
- `workflowStore.ts` — theme list state
- Gateway `/ui/agents` — for Create form introspection

</code_context>

<specifics>
## Specific Ideas

- Apple-style horizontal scroll strip with smooth snap — NOT the existing 3D perspective carousel
- Parallax metadata animation synchronized with theme card sliding transitions
- Reuse CommandCard and CommandForm components from Phase 7 where possible
- Theme agent introspection via /ui/agents for Create form fields

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope.

</deferred>

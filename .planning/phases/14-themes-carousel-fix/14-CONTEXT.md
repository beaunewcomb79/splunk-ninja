# Phase 14: Themes Carousel Fix - Context

**Gathered:** 2026-04-14
**Status:** Ready for planning
**Mode:** Auto-generated (discuss skipped — single bug fix)

<domain>
## Phase Boundary

Fix the bug where scrolling through the theme carousel causes the page background to scroll off-screen. The background should stay fixed or scroll should be clamped so the gradient never moves out of view.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
All implementation choices are at Claude's discretion. Either fix the background to `position: fixed` / `background-attachment: fixed`, or prevent scroll propagation from the carousel to the page body, or clamp the page scroll range. The simplest, most robust fix is preferred.

</decisions>

<code_context>
## Existing Code Insights

Codebase context will be gathered during plan-phase research.

</code_context>

<specifics>
## Specific Ideas

The bg-app-gradient class sets `min-height: 100vh` — if content exceeds viewport height the gradient scrolls with the page. Fix should ensure the gradient background is always visible.

</specifics>

<deferred>
## Deferred Ideas

None.

</deferred>

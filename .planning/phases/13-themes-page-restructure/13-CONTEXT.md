# Phase 13: Themes Page Restructure - Context

**Gathered:** 2026-04-14
**Status:** Ready for planning
**Mode:** Auto-generated (discuss skipped per user request — fully autonomous)

<domain>
## Phase Boundary

Restructure ThemesView into browse/create tab layout. Move the carousel into Browse tab. Build a structured ThemeCreateForm in the Create tab with prompt textarea as primary input, optional seed color and style toggles. Add live MiniDashPreview that updates as the user modifies creation parameters. Remove synthetic THEME_COMMANDS, CommandGrid, and /ui/agents fetch.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
All implementation choices are at Claude's discretion. Key research findings:

- ThemesView state machine shrinks from `browse/form/running` to `browse/running` with a local `browseTab: 'browse' | 'create'` for the tab switch
- Remove THEME_COMMANDS, CommandGrid import, selectedCommand state, agentDescription, /ui/agents fetch
- ThemeCreateForm: prompt textarea (primary), optional seed color input, optional style preset pill toggles
- Live MiniDashPreview: derive temporary preview colors from seed color input using the existing color utilities
- "Create Theme" button triggers handleRun with assembled args, transitions to running state
- Use pill buttons for Browse/Create tab toggle (not shadcn Tabs component — per research recommendation)

</decisions>

<code_context>
## Existing Code Insights

Codebase context will be gathered during plan-phase research.

</code_context>

<specifics>
## Specific Ideas

- Only freeform text boxes should be for the prompt/description
- Carousel stays in Browse tab exactly as-is (ThemeScrollStrip + ThemeMetaPanel)
- Create form should feel intuitive and purpose-built for theme creation

</specifics>

<deferred>
## Deferred Ideas

None.

</deferred>

# Phase 18: App Selector + Theme Picker - Context

**Gathered:** 2026-04-14
**Status:** Ready for planning
**Mode:** Auto-generated (fully autonomous)

<domain>
## Phase Boundary

Build the App combobox step (with inline new-app creation) and Theme thumbnail grid step (MiniDashPreview cards with "None" option and accent-ring selection) for the CreateWizard.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
Key research findings:
- Use shadcn/ui Command + Popover pattern for combobox (NOT Radix Select — cannot host interactive children)
- Inline new-app: type a name not in the list → it becomes the selected value → scaffolded at build time
- Theme grid: CSS Grid of MiniDashPreview components, each wrapped in a selectable card
- "None" option as the first card (no theme applied)
- Selected theme gets accent ring (ring-2 ring-primary)
- React.memo on MiniDashPreview BEFORE integrating into grid (performance pitfall from research)
- Read themeList from workflowStore (already populated by DashboardsView)
- Read appList from workflowStore (already populated by /ui/context fetch)

</decisions>

<code_context>
## Existing Code Insights

Codebase context from milestone research.

</code_context>

<specifics>
## Specific Ideas

- Theme thumbnails should show actual dashboard panel colors from the theme
- App selector should persist selection in workflowStore.selectedApp (FRM-22 sticky)

</specifics>

<deferred>
## Deferred Ideas

None.

</deferred>

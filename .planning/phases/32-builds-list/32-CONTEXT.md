# Phase 32: Builds List - Context

**Gathered:** 2026-04-16
**Status:** Ready for planning
**Mode:** Auto-generated (frontend phase)

<domain>
## Phase Boundary

Add a "Builds" section below the command grid on the Dashboards page showing all dashboards built with Splunk Ninja. Filterable by project, theme, date. Sortable by name, version, theme, date. Hash not visible in UI.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
- Fetch builds from gateway GET /ui/builds on page load
- Store in workflowStore or local state
- Table/list component with glass-panel styling
- Filter controls: project text input, theme dropdown (from themeList), date range
- Sort by clicking column headers (toggle asc/desc)
- Rows show: name, version, theme, date, project — NO hash or file_path
- Empty state: "No dashboards built yet. Use the Create command to get started."

</decisions>

<code_context>
## Existing Code Insights

- DashboardsView.tsx renders CommandGrid in the grid state
- Gateway GET /ui/builds returns BuildRecord[] sorted by timestamp desc
- Glass design system available (glass-panel, glass-input)
- Badge component for version/theme labels

</code_context>

<specifics>
## Specific Ideas

- Section appears below CommandGrid, always visible (not just in grid state)
- Could use a Separator between commands and builds

</specifics>

<deferred>
## Deferred Ideas

None.

</deferred>

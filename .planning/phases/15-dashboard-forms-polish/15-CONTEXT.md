# Phase 15: Dashboard Forms Polish - Context

**Gathered:** 2026-04-14
**Status:** Ready for planning
**Mode:** Auto-generated (discuss skipped per user request)

<domain>
## Phase Boundary

Fix "No Dashboards Found" bug, add app dropdown to all file-picker forms, make app/dashboard selections session-sticky, fix per-form issues (Create: None theme + preview, Theme: grid style dropdown, Fix: app+dashboard not theme), and default layout to absolute.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
All choices at Claude's discretion. User requirements are specific and unambiguous — 7 concrete fixes.

</decisions>

<code_context>
## Existing Code Insights

Codebase context will be gathered during plan-phase research.

</code_context>

<specifics>
## Specific Ideas

- FRM-20: Debug why /ui/context dashboards returns empty — likely glob path issue
- FRM-21: Every DashboardFilePicker form needs an app dropdown alongside it
- FRM-22: Store selectedApp/selectedDashboard in workflowStore (not local state) so they persist across command switches
- FRM-23: Create form: add "None" to theme dropdown, show MiniDashPreview of selected theme
- FRM-24: Theme form: add Layout Style dropdown (grid/absolute) defaulting to absolute
- FRM-25: Fix form: remove theme dropdown, add app + dashboard pickers
- FRM-26: Default layout arg = "absolute"

</specifics>

<deferred>
## Deferred Ideas

None.

</deferred>

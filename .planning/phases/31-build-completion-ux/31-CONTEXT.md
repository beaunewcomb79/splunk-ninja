# Phase 31: Build Completion UX - Context

**Gathered:** 2026-04-16
**Status:** Ready for planning
**Mode:** Auto-generated (frontend phase)

<domain>
## Phase Boundary

When a build completes, show a clickable Splunk link to the deployed dashboard. Automatically save build metadata to KV Store on workflow completion — no user action required.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
- OutputCard (shown on completion) gets a "View in Splunk" link derived from the output_files paths
- Splunk URL pattern: /app/<app>/<dashboard-name>
- Auto-save: after completeSession, POST to /ui/builds with metadata extracted from the workflow
- Metadata includes: dashboard_name (parsed from filename), version, theme, timestamp, project (from wizard data), prompt (from argumentInput), file_path, hash_id
- Use workflowStore data + the output_files from the complete event

</decisions>

<code_context>
## Existing Code Insights

- OutputCard.tsx already shows output file paths with copy buttons
- DashboardsView/ThemesView call completeSession on SSE complete event
- workflowStore has argumentInput, sessionStartedAt
- Gateway POST /ui/builds endpoint created in Phase 30

</code_context>

<specifics>
## Specific Ideas

None beyond requirements.

</specifics>

<deferred>
## Deferred Ideas

None.

</deferred>

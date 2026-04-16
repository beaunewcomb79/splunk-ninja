# Phase 35: Build UX Fixes + Sync - Context

**Gathered:** 2026-04-16
**Status:** Ready for planning
**Mode:** Auto-generated (discuss skipped via autonomous workflow)

<domain>
## Phase Boundary

Dashboard builds reliably appear in the builds list after creation, the View in Splunk link works with the correct URL, the post-build stats card replaces the raw file list, the final prompt is stored and displayable, and every built dashboard is auto-deployed to the Splunk_Ninja app so links are always valid.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
All implementation choices are at Claude's discretion — discuss phase was skipped per autonomous workflow. Use ROADMAP phase goal, success criteria, and codebase conventions to guide decisions.

Key constraints from STATE.md Pending Todos:
- Verify gateway build_metadata SSE event approach (pre-computed panel/datasource counts) vs client-side JSON fetch — settle during planning
- Confirm /ui/deploy upsert pattern: POST to named resource first (update), fall back to POST to collection on 404 (create) — no PUT for creation
- View in Splunk URL must come from gateway-returned deploy URL, not locally constructed from parseDashboardPath (which always returns Splunk_Ninja regardless of actual deploy target)

</decisions>

<code_context>
## Existing Code Insights

Codebase context will be gathered during plan-phase research.

</code_context>

<specifics>
## Specific Ideas

No specific requirements — refer to ROADMAP phase description and success criteria.

</specifics>

<deferred>
## Deferred Ideas

None — discuss phase skipped.

</deferred>

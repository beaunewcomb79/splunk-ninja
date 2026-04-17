# Phase 43: Build List Sync - Context

**Gathered:** 2026-04-17
**Status:** Ready for planning
**Mode:** Auto-generated (infrastructure phase)

<domain>
## Phase Boundary

Every completed dashboard build is deployed as a Splunk view in the Splunk_Ninja app and appears in the builds list within 2 seconds — no gateway restart, no page refresh required.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
All implementation choices are at Claude's discretion — infrastructure phase. Requirements: SYNC-01, SYNC-02, SYNC-03.

Key constraints from STATE.md:
- Current `_startup_sync` in main.py only runs on gateway start — extend to fire on every build completion
- `GET /ui/builds` in router.py already merges Splunk views with KV Store — preserve this pattern, don't replace
- Deploy should be integrated into the build pipeline, not a separate manual step

</decisions>

<code_context>
## Existing Code Insights

Codebase context will be gathered during plan-phase research.

</code_context>

<specifics>
## Specific Ideas

Refer to agent-gateway/src/main.py `_startup_sync` and router.py `get_builds` for existing patterns.

</specifics>

<deferred>
## Deferred Ideas

None.

</deferred>

# Phase 34: Atomic app→project Rename - Context

**Gathered:** 2026-04-16
**Status:** Ready for planning
**Mode:** Auto-generated (infrastructure phase — discuss skipped)

<domain>
## Phase Boundary

The word "app" is replaced by "project" everywhere it is load-bearing — filesystem directory, gateway regex and path guards, frontend store fields and form labels, agent instruction markdown files — in one atomic commit so the system is never in a partial-rename state.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
All implementation choices are at Claude's discretion — pure infrastructure phase. Use ROADMAP phase goal, success criteria, and codebase conventions to guide decisions.

Key constraints from STATE.md Pending Todos:
- Touch-point map: session.py _FILE_PATH_RE, router.py startswith("apps/") guard + /ui/context directory scan, useWorkflowSSE.ts parseDashboardPath + saveBuildRecord, workflowStore.ts appList→projectList, all dash:studio/*.md agent instruction files, CLAUDE.md path examples
- parseDashboardPath must handle both apps/ and projects/ prefixes for backward compat with existing KV Store records
- One atomic commit — partial rename breaks KV Store build record pipeline silently

</decisions>

<code_context>
## Existing Code Insights

Codebase context will be gathered during plan-phase research.

</code_context>

<specifics>
## Specific Ideas

No specific requirements — infrastructure phase. Refer to ROADMAP phase description and success criteria.

</specifics>

<deferred>
## Deferred Ideas

None — discuss phase skipped.

</deferred>

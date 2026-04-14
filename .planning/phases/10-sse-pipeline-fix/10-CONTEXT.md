# Phase 10: SSE Pipeline Fix - Context

**Gathered:** 2026-04-14
**Status:** Ready for planning
**Mode:** Auto-generated (discuss skipped — infrastructure phase)

<domain>
## Phase Boundary

Fix the SSE-to-pipeline step mapping so DAG icons animate correctly during real agent execution, extract the shared SSE event handler from DashboardsView/ThemesView into a reusable useWorkflowSSE hook, add step-transition auto-complete logic, and remove dead code (WorkflowRunner.tsx, InfoBubble.tsx, useElapsedTimer.ts).

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
All implementation choices are at Claude's discretion — infrastructure phase with clear requirements from ROADMAP and research. Key research findings to guide decisions:

- Root cause: `session.py` line ~213 scans free-form agent text for keywords like "Builder" — unreliable during real execution
- Fix approach: Either structured `tool_use` event detection (SUBAGENT_TO_STEP map) or frontend-side normalization of SSE events
- Shared hook: Extract `parseBubbleMessage`, `formatLogLine`, `handleSSEEvent` from both views into `useWorkflowSSE`
- Step transition: When a new step starts, auto-mark previous step as complete
- Dead code: WorkflowRunner.tsx, InfoBubble.tsx, useElapsedTimer.ts are all confirmed unreachable

</decisions>

<code_context>
## Existing Code Insights

Codebase context will be gathered during plan-phase research.

</code_context>

<specifics>
## Specific Ideas

No specific requirements — infrastructure phase. Refer to ROADMAP phase description, success criteria, and .planning/research/ findings.

</specifics>

<deferred>
## Deferred Ideas

None — infrastructure phase.

</deferred>

# Phase 37: Agent Communication Upgrade - Context

**Gathered:** 2026-04-16
**Status:** Ready for planning
**Mode:** Auto-generated (discuss skipped via autonomous workflow)

<domain>
## Phase Boundary

Chat bubbles in the pipeline runner show meaningful, human-readable agent actions — bash subprocess invocations and raw tool inputs are hidden, replaced by structured lifecycle events from SDK hooks that name the actual operation being performed.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
All implementation choices are at Claude's discretion — discuss phase was skipped per autonomous workflow. Use ROADMAP phase goal, success criteria, and codebase conventions to guide decisions.

Key constraints from STATE.md:
- SDK hooks (SubagentStart/Stop) are supplementary to keyword detection — keep keyword heuristics as fallback for Phase 37
- Phase 37 carries SDK integration risk: SubagentStop may not fire on abnormal exit — terminal cleanup pass in completeSession needed (mark any step still "running" as "complete" when workflow completes)
- canUseTool + PreToolUse hooks + async generator streaming mode interaction requires proof-of-concept test before designing full implementation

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

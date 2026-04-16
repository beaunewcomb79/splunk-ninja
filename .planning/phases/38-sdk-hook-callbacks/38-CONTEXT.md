# Phase 38: SDK Hook Callbacks - Context

**Gathered:** 2026-04-16
**Status:** Ready for planning
**Mode:** Auto-generated (infrastructure phase — discuss skipped)

<domain>
## Phase Boundary

Every SDK hook callback produces a structured HEC event with timing data, giving full visibility into tool execution duration and pipeline step duration. All 9 hooks: PreToolUse, PostToolUse, PostToolUseFailure, SubagentStart, SubagentStop, PreCompact, Stop, Notification, UserPromptSubmit.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
All implementation choices are at Claude's discretion — pure infrastructure phase. The spec at `agent-gateway/LOGGING_PLAN.md` contains full event schemas and implementation pseudocode. Key constraints:
- Hooks are additive — existing canUseTool Q&A, pipeline DAG, and chat bubbles must remain unchanged
- Per-tool timing: dict[str, float] keyed by tool_use_id, compute delta on post_tool_use
- Per-step timing: dict[str, float] keyed by agent_id, compute delta on subagent_stop
- Use asyncio.create_task() for fire-and-forget HEC writes — never block SSE delivery
- SubagentStop may not fire on abnormal exit — terminal cleanup needed

</decisions>

<code_context>
## Existing Code Insights

Codebase context will be gathered during plan-phase research.

</code_context>

<specifics>
## Specific Ideas

Refer to agent-gateway/LOGGING_PLAN.md for complete event catalog and field schemas.

</specifics>

<deferred>
## Deferred Ideas

None.

</deferred>

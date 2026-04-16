# Phase 39: Message Routing Expansion - Context

**Gathered:** 2026-04-16
**Status:** Ready for planning
**Mode:** Auto-generated (infrastructure phase — discuss skipped)

<domain>
## Phase Boundary

Every SDK message type that was previously silently discarded is now logged to HEC as a structured event — ThinkingBlock, ToolResultBlock, TaskStarted/Progress/Notification, RateLimitEvent, enhanced ResultMessage.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
All implementation choices are at Claude's discretion — pure infrastructure phase. Refer to agent-gateway/LOGGING_PLAN.md for complete event catalog. Key points:
- Expand _route_sdk_message to handle ThinkingBlock (imported but unused), ToolResultBlock, SystemMessage subtypes, RateLimitEvent
- Create _hec_write_message helper (same pattern as _hec_write_hook from Phase 38)
- Preview fields truncated to 500 chars
- TaskProgressMessage also enqueues SSE subagent_progress event (needed by Phase 42 UI)
- Verify SDK type imports: TaskStartedMessage, TaskProgressMessage, TaskNotificationMessage, RateLimitEvent

</decisions>

<code_context>
## Existing Code Insights

Codebase context will be gathered during plan-phase research.

</code_context>

<specifics>
## Specific Ideas

Refer to agent-gateway/LOGGING_PLAN.md sections: sourcetype=ninja:agent:message

</specifics>

<deferred>
## Deferred Ideas

None.

</deferred>

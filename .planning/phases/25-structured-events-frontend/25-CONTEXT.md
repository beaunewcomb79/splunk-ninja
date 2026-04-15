# Phase 25: Structured Events + Frontend - Context

**Gathered:** 2026-04-15
**Status:** Ready for planning
**Mode:** Auto-generated (fully autonomous)

<domain>
## Phase Boundary

Emit new structured SSE event types (agent_start, agent_complete, tool_start, tool_end) from _route_sdk_message. Update React useWorkflowSSE to handle them. Drive PipelineDAG from agent_start/agent_complete (remove heuristics). Show tool-level detail in ChatBubble. Add durations in AuditLog. Update QuestionForm answer format to dict.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
Key points:
- SDK messages already have typed structure — emit new SSE events from _route_sdk_message
- agent_start when Agent tool dispatched (already tracked in active_agents)
- agent_complete when UserMessage with ToolResultBlock pops active_agents
- tool_start/tool_end from pending_tools tracking
- Frontend: useWorkflowSSE handles new types, updates workflowStore
- PipelineDAG: agent_start/agent_complete drive step transitions — remove SUBAGENT_TO_STEP, SCRIPT_TO_STEP
- ChatBubble: show file path for Read/Write, SPL for Splunk queries
- AuditLog: tool_start timestamp → tool_end timestamp = duration_ms
- QuestionForm: answers as dict (question text → selected label)
- POST /ui/answer body already updated in Phase 23

</decisions>

<code_context>
## Existing Code Insights

Phase 23-24 delivered: SDK message routing, active_agents/pending_tools tracking, canUseTool Q&A, ClaudeSDKClient lifecycle. _route_sdk_message handles AssistantMessage (TextBlock, ToolUseBlock), UserMessage (ToolResultBlock), ResultMessage.

</code_context>

<specifics>
## Specific Ideas

- New SSE event types are ADDITIVE — existing React code ignores unknown types
- PipelineDAG can be updated incrementally — keep heuristics as fallback initially, then remove

</specifics>

<deferred>
## Deferred Ideas

- Extended thinking / ThinkingIndicator (v2.1)
- Model ID updates (Phase 26)

</deferred>

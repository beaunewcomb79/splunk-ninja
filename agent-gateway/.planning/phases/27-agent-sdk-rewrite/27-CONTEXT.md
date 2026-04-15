# Phase 27: Agent SDK Rewrite - Context

**Gathered:** 2026-04-15
**Status:** Ready for planning
**Mode:** Auto-generated (infrastructure — core rewrite)

<domain>
## Phase Boundary

Rewrite session.py _run_agent_task to use claude-agent-sdk (v0.1.59) with Python 3.11. Replace CLI subprocess with ClaudeSDKClient.query(). Wire canUseTool for Q&A, setting_sources for MCP, system_prompt from agent .md files. Gateway starts with python3.11.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
Verified SDK API (Python 3.11, claude-agent-sdk 0.1.59):

- `query(prompt=str, options=ClaudeAgentOptions)` → async iterator of typed messages
- `ClaudeAgentOptions` key fields:
  - `system_prompt: str` — load from command .md file via read_text()
  - `setting_sources: ["project"]` — auto-loads .mcp.json, CLAUDE.md
  - `permission_mode: "bypassPermissions"` — no interactive prompts
  - `can_use_tool: async (tool_name, tool_input, context) → PermissionResultAllow|Deny`
  - `hooks: {"PreToolUse": [HookMatcher(...)]}` — required for can_use_tool to fire
  - `cwd: str` — project root
  - `allowed_tools: list[str]` — tool allowlist
- Message types: AssistantMessage, UserMessage, SystemMessage, ResultMessage, StreamEvent
- AssistantMessage.content → list of TextBlock, ToolUseBlock, ThinkingBlock
- UserMessage.content → list of ToolResultBlock
- ResultMessage — terminal, has .subtype ("success"/"error"), .usage, .duration_ms
- ClaudeSDKClient: context manager with .query(), .interrupt(), .receive_response()
- Cancel: client.interrupt() + drain receive_response()
- SessionInfo.process → SessionInfo.sdk_task (asyncio.Task) + SessionInfo.client (ClaudeSDKClient)

</decisions>

<code_context>
## Existing Code Insights

session.py (~608 lines) has: _run_agent_task (subprocess), _stream_with_watchdog, _route_stream_json_line, _enqueue_event, format_sse, WorkflowSessionManager, SessionInfo. Keep SSE transport layer unchanged.

</code_context>

<specifics>
## Specific Ideas

- Keep _enqueue_event, format_sse, heartbeat, replay buffer unchanged
- Replace _stream_with_watchdog + _route_stream_json_line with _route_sdk_message
- Process message.content blocks: TextBlock → progress, ToolUseBlock → tool_use/question, ToolResultBlock → pop pending
- ResultMessage → complete/error

</specifics>

<deferred>
## Deferred Ideas

- New SSE event types (Phase 28 adds message formatting)

</deferred>

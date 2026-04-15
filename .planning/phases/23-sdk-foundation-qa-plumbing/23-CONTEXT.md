# Phase 23: SDK Foundation + Q&A Plumbing - Context

**Gathered:** 2026-04-15
**Status:** Ready for planning
**Mode:** Auto-generated (infrastructure phase — core architecture swap)

<domain>
## Phase Boundary

Replace the Claude CLI subprocess in session.py with the Agent SDK (claude-agent-sdk). Rewrite _run_agent_task to use ClaudeSDKClient. Wire canUseTool callback with asyncio.Future for Q&A. Load agent markdown files as system prompts. Wire MCP servers from .mcp.json via setting_sources. Enable streaming mode with PreToolUse hook.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
Key research findings guiding implementation:

- Install `claude-agent-sdk` package
- Replace `asyncio.create_subprocess_exec("claude", ...)` with `ClaudeSDKClient` + `query()`
- `setting_sources=["project"]` should auto-load .mcp.json and CLAUDE.md
- Agent .md files: load via `Path(".claude/agents/...").read_text()` as system_prompt
- Q&A: `canUseTool` callback suspends on `asyncio.Future`, `inject_answer()` resolves it
- MUST add `PreToolUse` hook returning `{"continue_": True}` — required for canUseTool to fire
- `session.process` field becomes `session.client` (ClaudeSDKClient)
- Keep `_enqueue_event`, `format_sse`, heartbeat, replay buffer — SSE transport unchanged
- New `_route_sdk_message()` replaces `_route_stream_json_line()` — handles typed SDK messages
- Self-learning preserved: agents can still Write to their own .md files

</decisions>

<code_context>
## Existing Code Insights

Key files: agent-gateway/src/ui/session.py (~608 lines), agent-gateway/src/main.py, agent-gateway/src/ui/router.py

</code_context>

<specifics>
## Specific Ideas

- Start with a single agent stage (Builder only) to prove the SDK works
- Verify Q&A roundtrip before wiring all 6 stages (that's Phase 24)
- Keep the interview endpoint (AsyncAnthropic direct call) unchanged — it works

</specifics>

<deferred>
## Deferred Ideas

- Multi-stage orchestration (Phase 24)
- New SSE event types (Phase 25)
- Model ID updates (Phase 26)

</deferred>

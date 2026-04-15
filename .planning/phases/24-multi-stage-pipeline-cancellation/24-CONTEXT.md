# Phase 24: Multi-Stage Pipeline + Cancellation - Context

**Gathered:** 2026-04-15
**Status:** Ready for planning
**Mode:** Auto-generated (infrastructure phase)

<domain>
## Phase Boundary

Extend the SDK foundation from Phase 23 to support the full 6-stage dashboard pipeline (Builder → Optimizer → Viz Tuner → Theme Builder → Validator → Deploy) as sequential client.query() calls. Add per-stage timeouts via asyncio.wait_for. Implement clean cancellation using client.interrupt() + drain pattern.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
Key research findings:
- Six stages execute as sequential `client.query()` calls within one `ClaudeSDKClient` context
- Each stage gets its own system prompt loaded from its agent .md file
- Per-stage timeout: Builder=300s, Optimizer=180s, Viz Tuner=120s, Theme Builder=120s, Validator=60s, Deploy=60s (adjustable)
- asyncio.wait_for wraps each query() call for timeout enforcement
- Cancel: client.interrupt() + drain ResultMessage — NOT process.terminate()
- Pipeline orchestration: the command .md file already orchestrates which agents run in order — the SDK handles this via the Agent tool
- Session.current_step updated as each stage starts

</decisions>

<code_context>
## Existing Code Insights

Phase 23 delivered: _run_agent_task using SDK query(), _route_sdk_message, canUseTool Q&A, _build_sdk_options with setting_sources. The current _run_agent_task handles a single query() call.

</code_context>

<specifics>
## Specific Ideas

- The command orchestrator (e.g., dash:studio:create.md) already tells Claude which subagents to invoke — the SDK's Agent tool spawns them
- We may NOT need explicit sequential Python calls if the orchestrator handles stage ordering
- Timeout + cancel is the main new capability

</specifics>

<deferred>
## Deferred Ideas

- New SSE event types (Phase 25)
- Model ID updates (Phase 26)

</deferred>

# Requirements: Splunk Ninja UI

**Defined:** 2026-04-15
**Core Value:** Users can execute any dashboard workflow from the Splunk web UI with real-time interactive feedback — no CLI required.

## v2.0 Requirements

### SDK Foundation

- [ ] **SDK-01**: Agent execution uses `claude-agent-sdk` ClaudeSDKClient instead of CLI subprocess — `_run_agent_task` rewritten
- [ ] **SDK-02**: Agent markdown files (`.claude/agents/*.md`) loaded as system prompts — self-learning loop preserved
- [ ] **SDK-03**: MCP servers from `.mcp.json` wired into SDK sessions via `setting_sources` or explicit config
- [ ] **SDK-04**: Q&A mechanism uses `canUseTool` callback with `asyncio.Future` gate — replaces stdin injection
- [ ] **SDK-05**: Streaming mode with dummy `PreToolUse` hook enabled — required for Q&A to work

### Pipeline Orchestration

- [ ] **SDK-06**: Six pipeline stages (Builder → Optimizer → Viz Tuner → Theme Builder → Validator → Deploy) execute as sequential `client.query()` calls within one ClaudeSDKClient context
- [ ] **SDK-07**: Per-stage timeout via `asyncio.wait_for` — prevents runaway agents
- [ ] **SDK-08**: Session cancellation uses `client.interrupt()` + drain pattern — replaces `process.terminate()`

### Structured Events

- [ ] **SDK-09**: New SSE event types emitted: `agent_start`, `agent_complete`, `tool_start`, `tool_end` — driven by SDK message types, not keyword heuristics
- [ ] **SDK-10**: Pipeline DAG step transitions driven by `agent_start`/`agent_complete` events — `SUBAGENT_TO_STEP` and `SCRIPT_TO_STEP` heuristics removed
- [ ] **SDK-11**: `POST /ui/answer` body changes from `{answer: string}` to `{answers: dict}` — React QuestionForm updated

### Frontend Enhancement

- [ ] **SDK-12**: `useWorkflowSSE` handles new event types (`agent_start`, `agent_complete`, `tool_start`, `tool_end`)
- [ ] **SDK-13**: ChatBubble shows tool-level detail (which file is being read/written, which SPL query is running)
- [ ] **SDK-14**: AuditLog shows tool call durations via `tool_start`/`tool_end` timestamps
- [ ] **SDK-15**: PipelineDAG uses `agent_start`/`agent_complete` as primary step transition signals — heuristic detection code removed

### Cleanup

- [ ] **SDK-16**: Deprecated model IDs updated to current (claude-opus-4-6, claude-sonnet-4-6)
- [ ] **SDK-17**: Dead subprocess code removed from session.py (stream-json parser, watchdog, stdin pipe)

## Out of Scope

| Feature | Reason |
|---------|--------|
| Extended thinking / ThinkingIndicator | Requires thinking budget config; defer to v2.1 after confirming it activates for pipeline agents |
| MCP-remote HTTP proxy | Agent SDK handles stdio MCP directly via setting_sources |
| Client SDK Tool Runner approach | Agent SDK preserves .mcp.json + .claude/agents/*.md ecosystem |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| SDK-01 | Phase 23 | Pending |
| SDK-02 | Phase 23 | Pending |
| SDK-03 | Phase 23 | Pending |
| SDK-04 | Phase 23 | Pending |
| SDK-05 | Phase 23 | Pending |
| SDK-06 | Phase 24 | Pending |
| SDK-07 | Phase 24 | Pending |
| SDK-08 | Phase 24 | Pending |
| SDK-09 | Phase 25 | Pending |
| SDK-10 | Phase 25 | Pending |
| SDK-11 | Phase 25 | Pending |
| SDK-12 | Phase 25 | Pending |
| SDK-13 | Phase 25 | Pending |
| SDK-14 | Phase 25 | Pending |
| SDK-15 | Phase 25 | Pending |
| SDK-16 | Phase 26 | Pending |
| SDK-17 | Phase 26 | Pending |

**Coverage:**
- v2.0 requirements: 17 total
- Mapped to phases: 17
- Unmapped: 0

---
*Requirements defined: 2026-04-15*

---
phase: 27-agent-sdk-rewrite
plan: 01
subsystem: ui
tags: [claude-agent-sdk, asyncio, sse, fastapi, session-management]

# Dependency graph
requires:
  - phase: 26-cleanup-validation
    provides: session.py with CLI subprocess runner and SSE event system
provides:
  - SDK-based _run_agent_task using ClaudeSDKClient async context manager
  - _resolve_system_prompt loading .claude/commands/ and .claude/agents/ .md files
  - _route_sdk_message routing AssistantMessage/ResultMessage to SSE events
  - Updated SessionInfo with sdk_task + client fields (process removed)
  - cancel_session via client.interrupt() + asyncio task cancel
affects: [27-02, ui-session, agent-execution, sse-streaming]

# Tech tracking
tech-stack:
  added: [claude-agent-sdk 0.1.59]
  patterns:
    - ClaudeSDKClient as async context manager replacing asyncio.create_subprocess_exec
    - receive_response() iteration (not query() — query() returns None)
    - _resolve_system_prompt constrains file reads to .claude/ directory (T-27-01)
    - setting_sources=["project"] auto-loads .mcp.json MCP servers

key-files:
  created: []
  modified:
    - agent-gateway/src/ui/session.py

key-decisions:
  - "Use receive_response() for message iteration, not query() — query() sends the prompt and returns None; the plan spec had this wrong"
  - "inject_answer stubbed for Plan 02 canUseTool gate; qa_event resume preserved for backward compat"
  - "setting_sources=['project'] wires .mcp.json automatically so MCP tools are available without explicit mcp_servers list"

patterns-established:
  - "SDK pattern: async with ClaudeSDKClient(options) as client: await client.query(prompt); async for msg in client.receive_response()"
  - "_resolve_system_prompt maps dash:studio:create -> .claude/commands/dash/studio/create.md"

requirements-completed: [SDK-20, SDK-21, SDK-22]

# Metrics
duration: 3min
completed: 2026-04-15
---

# Phase 27 Plan 01: Agent SDK Rewrite — session.py Summary

**ClaudeSDKClient replaces CLI subprocess in session.py: typed Python SDK messages routed to SSE, agent .md files loaded as system_prompt, MCP servers auto-wired via setting_sources**

## Performance

- **Duration:** 3 min
- **Started:** 2026-04-15T09:37:58Z
- **Completed:** 2026-04-15T09:41:22Z
- **Tasks:** 2 (1 implementation, 1 verification)
- **Files modified:** 1

## Accomplishments

- Eliminated fragile CLI subprocess management (asyncio.create_subprocess_exec, stdin/stdout pipes, stream-json line parser, 60s watchdog timeout)
- Replaced with ClaudeSDKClient async context manager + receive_response() typed message iteration
- Added _resolve_system_prompt to load .claude/commands/ or .claude/agents/ .md files as system_prompt for each session
- Preserved all public WorkflowSessionManager APIs and SSE event contracts unchanged
- Wired MCP servers automatically via setting_sources=["project"] loading .mcp.json

## Task Commits

1. **Task 1: Rewrite _run_agent_task and SessionInfo for SDK execution** — `10e3faa` (feat)
2. **Task 2: Verify SDK imports and session module loads cleanly** — verification only, no code changes

## Files Created/Modified

- `agent-gateway/src/ui/session.py` — Full rewrite of execution internals; imports, SessionInfo, _run_agent_task, _route_sdk_message, _resolve_system_prompt, _cleanup, create_session, cancel_session, inject_answer all updated

## Decisions Made

- Used `receive_response()` for message iteration instead of `query()` — the plan spec said `async for message in client.query(prompt)` but `query()` is a coroutine returning None (it just writes the prompt); `receive_response()` is the correct async iterator for typed messages
- inject_answer stubbed: removes process.stdin write, preserves qa_event.set() resume path for backward compatibility; Plan 02 will wire qa_future for canUseTool gate
- setting_sources=["project"] selected over explicit mcp_servers list — "project" source loads .mcp.json automatically, reducing config duplication

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed incorrect SDK iteration pattern in plan spec**
- **Found during:** Task 1 (implementation) — SDK introspection before writing
- **Issue:** Plan specified `async for message in client.query(prompt)` but `ClaudeSDKClient.query()` returns `None` (it sends the prompt); iterating over `None` would raise `TypeError: 'NoneType' object is not iterable`
- **Fix:** Used correct pattern: `await client.query(prompt)` then `async for message in client.receive_response()`
- **Files modified:** agent-gateway/src/ui/session.py
- **Verification:** Module imports cleanly; receive_response() is the documented async iterator for typed messages
- **Committed in:** 10e3faa (Task 1 commit)

---

**Total deviations:** 1 auto-fixed (Rule 1 - Bug in plan spec)
**Impact on plan:** Fix was essential for correctness — the plan's iteration pattern would have crashed at runtime. No scope creep.

## Issues Encountered

- Worktree (agent-ac99e75e) was created from commit 19363e0 which predates the ui/ module. Fast-forward merged from main before beginning implementation to get the current session.py and router.py in scope.

## Known Stubs

- `inject_answer` does not yet wire qa_future — sets qa_event only. Plan 02 wires the full canUseTool Future-based Q&A gate.

## Threat Flags

None — `_resolve_system_prompt` file reads are constrained to `.claude/commands/` and `.claude/agents/` (T-27-01 mitigated). No new uncovered threat surface introduced.

## Next Phase Readiness

- session.py uses ClaudeSDKClient; Plan 02 (canUseTool Q&A gate + inject_answer via qa_future) can build directly on qa_future field already in SessionInfo
- No subprocess code remains; all SSE event contracts preserved; router.py unchanged

---
*Phase: 27-agent-sdk-rewrite*
*Completed: 2026-04-15*

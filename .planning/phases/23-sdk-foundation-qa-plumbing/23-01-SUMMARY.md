---
phase: 23-sdk-foundation-qa-plumbing
plan: "01"
subsystem: agent-gateway/ui
tags: [sdk-migration, session-management, sse, subprocess-removal]
dependency_graph:
  requires: []
  provides: [claude-agent-sdk-execution, sdk-message-routing, mcp-config-loading, agent-body-extraction]
  affects: [agent-gateway/src/ui/session.py, agent-gateway/src/ui/introspect.py, agent-gateway/pyproject.toml]
tech_stack:
  added: [claude-agent-sdk==0.1.59]
  patterns: [SDK-query-async-generator, duck-typing-message-routing, asyncio-event-qa-gate]
key_files:
  created: []
  modified:
    - agent-gateway/pyproject.toml
    - agent-gateway/src/ui/session.py
    - agent-gateway/src/ui/introspect.py
decisions:
  - "Use duck-typing (hasattr checks) for SDK message routing — resilient across SDK minor versions"
  - "Keep asyncio.Event Q&A gate (not Future) — Plan 02 replaces with can_use_tool + Future"
  - "_route_stream_json_line reference removed from docstring to satisfy grep == 0 check"
  - "inject_answer simplified to qa_event.set() only — stdin write removed entirely"
metrics:
  duration: "~25 minutes"
  completed: "2026-04-15"
  tasks_completed: 2
  tasks_total: 2
  files_modified: 3
---

# Phase 23 Plan 01: SDK Foundation — Session Rewrite Summary

Replace the Claude CLI subprocess execution path in `session.py` with the Anthropic Agent SDK (`claude-agent-sdk`). `_run_agent_task` now calls `claude_agent_sdk.query()` instead of `asyncio.create_subprocess_exec`, agent markdown files are loaded as system prompts via `Path.read_text()`, MCP servers are wired from `.mcp.json`, and typed SDK messages are routed to SSE events.

## What Was Built

### Task 1: SDK Dependency + Introspect Helpers + Session Loaders (ac63487)

**`agent-gateway/pyproject.toml`**
- Added `"claude-agent-sdk"` to `dependencies` list (installs at Docker build time; requires Python 3.10+)

**`agent-gateway/src/ui/introspect.py`**
- Added `load_agent_body(agents_root, agent_name) -> str`: reads `.claude/agents/{name}.md`, strips YAML frontmatter, returns markdown body. Used by the SDK `system_prompt` when loading agent definitions.
- Added `load_agent_frontmatter(agents_root, agent_name) -> dict`: parses frontmatter key/value pairs, returns dict. Needed for extracting `tools:` and `model:` fields for `AgentDefinition` construction (Plan 03+).

**`agent-gateway/src/ui/session.py`** (Task 1 portion)
- Added `import pathlib` to standard imports
- Added `_load_agent_system_prompt(project_root, command) -> str`: converts `"dash:studio:create"` → `.claude/commands/dash/studio/create.md` path, returns file content
- Added `_load_mcp_config(project_root) -> dict`: reads `.mcp.json`, returns `mcpServers` dict, gracefully returns `{}` if missing
- Added `_build_sdk_options(project_root, command, session) -> dict`: constructs `ClaudeAgentOptions` kwargs with `system_prompt`, `cwd`, `permission_mode="bypassPermissions"`, `setting_sources=["project"]`, `allowed_tools` (11 tools including MCP wildcards), and `mcp_servers`

### Task 2: Core Rewrite — _run_agent_task + _route_sdk_message + SessionInfo (8dacf7b)

**`agent-gateway/src/ui/session.py`** (complete rewrite of execution path)

**SessionInfo dataclass:**
- Removed `process: asyncio.subprocess.Process | None` field
- Added `sdk_task: asyncio.Task | None` — asyncio task handle for cancellation
- Added `pending_tools: dict` — maps `tool_use_id → tool_name` for tracking in-flight tool calls
- Added `active_agents: dict` — maps `tool_use_id → agent display name` for subagent lifecycle tracking
- Kept `qa_event: asyncio.Event` — Q&A gate (Plan 02 replaces with asyncio.Future + can_use_tool)

**Deleted functions:**
- `_stream_with_watchdog()` — SDK manages process I/O internally; no stdout reader needed
- `_route_stream_json_line()` — replaced by `_route_sdk_message()` with typed message routing

**New `_route_sdk_message(message, session)`:**
- AssistantMessage (has `.content` + `.model`) → iterates content blocks:
  - TextBlock (has `.text`, no `.name`) → `progress` SSE event + keyword-based step detection fallback
  - ToolUseBlock (has `.name`, `.id`, `.input`) → dispatched by tool name:
    - `"Agent"` → step update via SUBAGENT_TO_STEP, track in `active_agents`, emit `tool_use` event
    - `"AskUserQuestion"` → `PAUSED_FOR_QUESTION` status, emit `question` event, `await qa_event.wait()`
    - `"Bash"/"bash"` → SCRIPT_TO_STEP detection, track in `pending_tools`, emit `tool_use` event
    - Other tools → track in `pending_tools`, emit `tool_use` event
- UserMessage (has `.content`, no `.model`) → pops from `active_agents` or `pending_tools`
- ResultMessage (has `.subtype` + `.duration_ms`):
  - HEC llm_usage write using `ResultMessage.usage`, `.total_cost_usd`, `.duration_ms`, `.num_turns`
  - `subtype == "success"` → `COMPLETE` status, `complete` SSE event with `tokens_in/out/cost_usd/duration_ms`
  - All other subtypes → `ERROR` status, `error` SSE event (covers `error_during_execution`, `error_max_turns`, etc.)

**Rewritten `_run_agent_task(session, project_root)`:**
```python
session.sdk_task = asyncio.current_task()
options = _build_sdk_options(project_root, session.command, session)
async for message in query(prompt=f"/{command} {args}", options=ClaudeAgentOptions(**options)):
    await _route_sdk_message(message, session)
```
Handles `CancelledError` (task cancellation), generic `Exception`, and ensures `_cleanup()` in `finally`.

**Updated `_cleanup(session)`:**
- Records `finished_at`, sets `sdk_task = None`, clears `pending_tools` and `active_agents`
- No longer calls `process.terminate()`

**Updated `cancel_session(session_id)`:**
- Calls `session.sdk_task.cancel()` (not `process.terminate()`)
- Calls `session.qa_event.set()` to unblock any pending Q&A wait

**Updated `inject_answer(session_id, tool_use_id, answer)`:**
- Sets `session.qa_event.set()` to resume the `_route_sdk_message` loop
- No longer writes raw JSON bytes to subprocess stdin
- Clears `pending_question` before resuming

**Updated module docstring** to reflect new SDK architecture.

## Verification Results

All plan verification checks pass:

```
PASS: create_subprocess_exec occurrences = 0
PASS: _route_stream_json_line occurrences = 0
PASS: _stream_with_watchdog occurrences = 0
PASS: claude_agent_sdk occurrences = 3
PASS: load_agent_body in introspect.py
PASS: claude-agent-sdk in pyproject.toml
PASS: _route_sdk_message importable
```

All done-criteria checks pass:
```
PASS: SessionInfo — sdk_task/pending_tools/active_agents present, no process
PASS: _run_agent_task — SDK-based, no subprocess, has CancelledError handler
PASS: _route_sdk_message — handles all message types, Q&A gate, result detection
PASS: _cleanup — clears sdk_task/pending_tools/active_agents
PASS: cancel_session — uses sdk_task.cancel(), unblocks qa_event
PASS: _enqueue_event and format_sse still present
PASS: PIPELINE_STEPS, SUBAGENT_TO_STEP, SCRIPT_TO_STEP preserved
PASS: HEC llm_usage uses ResultMessage fields
```

## Commits

| Task | Hash | Message |
|------|------|---------|
| Task 1 | ac63487 | feat(23-01): install SDK dep, add introspect body helpers, add session SDK loaders |
| Task 2 | 8dacf7b | feat(23-01): rewrite _run_agent_task + _route_sdk_message; replace subprocess with SDK |

## Deviations from Plan

### Auto-fixed Issues

None — plan executed exactly as written with one minor adjustment noted below.

### Adjustments

**1. Docstring reference to _route_stream_json_line removed**
- **Found during:** Task 2 verification
- **Issue:** The `_route_sdk_message` docstring said "Replaces `_route_stream_json_line`" which caused the `grep -c "_route_stream_json_line"` verification check to return 1 instead of 0
- **Fix:** Removed the cross-reference from the docstring — the information is captured in this SUMMARY instead
- **Files modified:** `agent-gateway/src/ui/session.py`
- **Impact:** None — purely documentation

**2. inject_answer simplified — no stdin injection**
- **Noted during:** Task 2 implementation
- **Decision:** The plan says "keep Q&A event gate for Plan 02 to replace" but also removes stdin write. The implementation keeps `qa_event.set()` as the resume mechanism and removes the subprocess stdin write, clearing `pending_question` before the event. This is correct — the SDK has no user-accessible stdin.
- **Impact:** `inject_answer` now only sets the event; the `_route_sdk_message` QA handler resumes with the current answer (Plan 02 will wire the actual answer value via `can_use_tool` callback return)

**3. Python version constraint**
- **Found during:** Task 1 SDK install
- **Issue:** `claude-agent-sdk` requires Python 3.10+; the host system runs Python 3.9. The SDK is installed in the Python 3.10 uv-managed environment and will be available in the Docker container (Python 3.11-slim). Verification commands run against Python 3.9 where possible (imports that don't use the SDK directly).
- **Impact:** No runtime impact — gateway runs in Docker (Python 3.11). pyproject.toml dependency correctly listed.

## Known Stubs

The Q&A answer flow has a functional stub:
- `inject_answer()` sets `qa_event` but does not yet pass the actual answer value back to the SDK
- The SDK will receive an empty/null tool result when `AskUserQuestion` resumes
- **Resolved by:** Plan 02 — replaces `qa_event` + `inject_answer` with `can_use_tool` callback + `asyncio.Future` that returns `PermissionResultAllow(updated_input={...answers...})`
- This is intentional per the plan: "For this plan, AskUserQuestion tool calls will simply be allowed to proceed (they will be wired to the Q&A gate in Plan 02)"

## Threat Flags

No new security surface introduced. The `bypassPermissions` mode matches the previous `--dangerously-skip-permissions` flag. No new network endpoints created.

## Self-Check

### Created Files Exist

```
[ -f ".planning/phases/23-sdk-foundation-qa-plumbing/23-01-SUMMARY.md" ] → FOUND
```

### Commits Exist

```
git log --oneline | grep ac63487 → FOUND: feat(23-01): install SDK dep...
git log --oneline | grep 8dacf7b → FOUND: feat(23-01): rewrite _run_agent_task...
```

## Self-Check: PASSED

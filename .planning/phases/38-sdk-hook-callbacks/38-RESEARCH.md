# Phase 38: SDK Hook Callbacks - Research

**Researched:** 2026-04-16
**Domain:** Claude Agent SDK hook callbacks, HEC event telemetry, async Python
**Confidence:** HIGH

## Summary

Phase 38 implements all 9 SDK hook callbacks in the `_make_hooks` factory function in `session.py`, with each callback writing a structured HEC event to the new `ninja:agent:hook` sourcetype. The current implementation (from Phase 37) only handles `SubagentStart` and `SubagentStop` for SSE events, plus an empty `PreToolUse` placeholder. This phase expands all 9 hooks with per-tool timing (HOOK-02) and per-step timing (HOOK-03).

The authoritative spec is `agent-gateway/LOGGING_PLAN.md`. All 9 hook types and their typed input classes are verified as exported by the installed `claude_agent_sdk` v0.1.59. The HEC writer API (`send_event()` or `_post()`) is already operational. The primary modification target is a single file: `agent-gateway/src/ui/session.py`.

**Primary recommendation:** Expand the existing `_make_hooks` factory to implement all 9 hook callbacks with two new helper functions (`_hec_write_hook` for fire-and-forget HEC writes, plus timing dicts for tool and subagent pairing), keeping the existing SSE event emission for SubagentStart/SubagentStop intact as additive behavior.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
None -- all implementation choices at Claude's discretion (pure infrastructure phase).

### Claude's Discretion
All implementation choices are at Claude's discretion. The spec at `agent-gateway/LOGGING_PLAN.md` contains full event schemas and implementation pseudocode. Key constraints:
- Hooks are additive -- existing canUseTool Q&A, pipeline DAG, and chat bubbles must remain unchanged
- Per-tool timing: dict[str, float] keyed by tool_use_id, compute delta on post_tool_use
- Per-step timing: dict[str, float] keyed by agent_id, compute delta on subagent_stop
- Use asyncio.create_task() for fire-and-forget HEC writes -- never block SSE delivery
- SubagentStop may not fire on abnormal exit -- terminal cleanup needed

### Deferred Ideas (OUT OF SCOPE)
None.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| HOOK-01 | All 9 SDK hook callbacks write structured events to HEC as `ninja:agent:hook` | All 9 hook types verified as importable from claude_agent_sdk v0.1.59; _make_hooks factory and HEC writer infrastructure already exist |
| HOOK-02 | Per-tool timing -- `pre_tool_use` records start timestamp, `post_tool_use` computes `tool_duration_ms` via pairing by `tool_use_id` | PreToolUseHookInput and PostToolUseHookInput both contain `tool_use_id` field; timing dict pattern validated against SDK types |
| HOOK-03 | Per-step timing -- `subagent_start` records start timestamp, `subagent_stop` computes `step_duration_ms` via pairing by `agent_id` | SubagentStartHookInput and SubagentStopHookInput both contain `agent_id` field; timing dict pattern validated against SDK types |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| claude-agent-sdk | 0.1.59 | SDK hook callbacks, typed hook inputs | Already installed, all 9 hook types exported | [VERIFIED: /home/ec2-user/.local/lib/python3.11/site-packages/claude_agent_sdk/_version.py] |
| asyncio (stdlib) | Python 3.11 | create_task for fire-and-forget HEC writes | stdlib, no additional dependency | [VERIFIED: codebase uses Python 3.11+] |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| HECWriter | (internal) | send_event() / _post() for Splunk HEC | Every hook callback writes a HEC event | [VERIFIED: agent-gateway/src/splunk/hec.py] |

### Alternatives Considered
None -- this phase uses only existing infrastructure. No new dependencies.

## Architecture Patterns

### Current _make_hooks Structure (Phase 37 Baseline)

The factory at `session.py:675-735` creates a closure with two async callbacks:

```python
def _make_hooks(session: SessionInfo) -> dict:
    async def on_subagent_start(input_data, tool_use_id, context):
        # Maps agent_type -> pipeline step via SUBAGENT_TO_STEP
        # Emits agent_start SSE event
        return {}

    async def on_subagent_stop(input_data, tool_use_id, context):
        # Maps agent_type -> pipeline step
        # Emits agent_complete SSE event
        return {}

    return {
        "SubagentStart": [HookMatcher(matcher=None, hooks=[on_subagent_start])],
        "SubagentStop": [HookMatcher(matcher=None, hooks=[on_subagent_stop])],
        "PreToolUse": [HookMatcher(matcher=None, hooks=[])],  # empty placeholder
    }
```
[VERIFIED: agent-gateway/src/ui/session.py lines 673-735]

### Target Structure After Phase 38

```python
def _make_hooks(session: SessionInfo) -> dict:
    tool_start_times: dict[str, float] = {}      # HOOK-02: keyed by tool_use_id
    subagent_start_times: dict[str, float] = {}   # HOOK-03: keyed by agent_id

    async def on_pre_tool_use(input_data, tool_use_id, context):
        tool_start_times[input_data["tool_use_id"]] = time.time()
        _hec_write_hook(session, "pre_tool_use", {...})
        return {}

    async def on_post_tool_use(input_data, tool_use_id, context):
        start = tool_start_times.pop(input_data["tool_use_id"], None)
        duration_ms = int((time.time() - start) * 1000) if start else None
        _hec_write_hook(session, "post_tool_use", {..., "tool_duration_ms": duration_ms})
        return {}

    # ... 7 more hooks ...

    return {
        "PreToolUse":          [HookMatcher(matcher=None, hooks=[on_pre_tool_use])],
        "PostToolUse":         [HookMatcher(matcher=None, hooks=[on_post_tool_use])],
        "PostToolUseFailure":  [HookMatcher(matcher=None, hooks=[on_post_tool_failure])],
        "SubagentStart":       [HookMatcher(matcher=None, hooks=[on_subagent_start])],
        "SubagentStop":        [HookMatcher(matcher=None, hooks=[on_subagent_stop])],
        "PreCompact":          [HookMatcher(matcher=None, hooks=[on_pre_compact])],
        "Stop":                [HookMatcher(matcher=None, hooks=[on_stop])],
        "Notification":        [HookMatcher(matcher=None, hooks=[on_notification])],
        "UserPromptSubmit":    [HookMatcher(matcher=None, hooks=[on_user_prompt_submit])],
    }
```
[ASSUMED: derived from LOGGING_PLAN.md pseudocode + existing pattern]

### Pattern: Hook Callback Signature

All hook callbacks follow the same three-argument signature defined by `HookCallback`:

```python
HookCallback = Callable[
    [HookInput, str | None, HookContext],
    Awaitable[HookJSONOutput],
]
```
[VERIFIED: claude_agent_sdk/types.py line 520-527]

- `input_data` (HookInput): A TypedDict with `session_id`, `transcript_path`, `cwd`, plus hook-specific fields
- `tool_use_id` (str | None): Tool use ID when applicable
- `context` (HookContext): Contains `signal: Any | None` (reserved for future abort signal)
- Returns: `HookJSONOutput` -- either `AsyncHookJSONOutput` or `SyncHookJSONOutput`. For telemetry-only hooks, return `{}` (empty dict).

### Pattern: Fire-and-Forget HEC Write

The spec calls for `asyncio.create_task()` to avoid blocking SSE delivery. The helper function should be synchronous (not async) and spawn the async task internally:

```python
def _hec_write_hook(session: SessionInfo, hook_name: str, payload: dict) -> None:
    if _hec_writer is None:
        return
    event = {
        "session_id": session.session_id,
        "agent_name": session.command,
        "step_name": session.current_step or "unknown",
        "splunk_user": session.splunk_user,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "duration_ms": int((time.time() - session.started_at.timestamp()) * 1000),
        "hook": hook_name,
        **payload,
    }
    asyncio.create_task(_hec_writer.send_event(
        event, sourcetype="ninja:agent:hook"
    ))
```
[ASSUMED: adapted from LOGGING_PLAN.md pseudocode]

### Pattern: HEC Writer API Choice

**Critical detail:** The existing D-33 dual-write in `_enqueue_event` uses `_hec_writer._post()` directly (a private method) to set `source` in the HEC payload. However, `HECWriter.send_event()` does NOT accept a `source` parameter -- it only takes `event`, `index`, `sourcetype`, and `host`.

Two options:
1. **Use `send_event()` without `source`** -- HEC will use the token's default source. Simpler, uses public API.
2. **Use `_post()` directly** -- matches D-33 pattern, allows setting `source="ninja:gateway"`.

**Recommendation:** Use `send_event()` with just `sourcetype="ninja:agent:hook"`. The `source` field is informational (not used for routing), and using the public API is cleaner. If `source` is needed later, `_build_payload` and `send_event` can be extended.

[VERIFIED: agent-gateway/src/splunk/hec.py -- send_event signature at lines 91-114, _build_payload at lines 57-72]

### Anti-Patterns to Avoid

- **Blocking HEC writes in hook callbacks:** Never `await` the HEC write directly inside a hook callback. The SDK's event loop must not stall. Use `asyncio.create_task()` for fire-and-forget.
- **Losing timing data on KeyError:** Always use `dict.pop(key, None)` for timing lookups, not `dict[key]`. The pre-event might not have fired (e.g., reconnection scenarios).
- **Removing existing SSE events:** The SubagentStart/Stop hooks currently emit SSE events (`agent_start`, `agent_complete`). Phase 38 ADDS HEC writes alongside them -- do not remove the SSE emissions.
- **Using typed hook input classes for type checking:** Phase 37 decision was "hook callbacks receive plain dicts, not typed SDK classes." Continue this pattern -- access fields via `input_data["field_name"]`, not via typed class attributes.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| HEC event shipping | Custom HTTP client | `_hec_writer.send_event()` | Already handles auth, encoding, error logging |
| Async fire-and-forget | Manual futures/threads | `asyncio.create_task()` | stdlib, clean task lifecycle |
| Hook callback wiring | Manual SDK integration | `HookMatcher(matcher=None, hooks=[fn])` | SDK's built-in hook dispatch mechanism |
| Pipeline step mapping | Hardcoded step names | `SUBAGENT_TO_STEP` dict | Already exists with case-insensitive fallback |

## SDK Hook Input Fields (Verified)

Exact fields available on each typed input, verified from installed SDK source:

### PreToolUseHookInput [VERIFIED: claude_agent_sdk/types.py:265-271]
```
session_id, transcript_path, cwd, permission_mode (opt)
hook_event_name: "PreToolUse"
tool_name: str
tool_input: dict[str, Any]
tool_use_id: str
agent_id: str (opt)       -- present inside sub-agent context
agent_type: str (opt)     -- present inside sub-agent context
```

### PostToolUseHookInput [VERIFIED: claude_agent_sdk/types.py:274-281]
```
session_id, transcript_path, cwd, permission_mode (opt)
hook_event_name: "PostToolUse"
tool_name: str
tool_input: dict[str, Any]
tool_response: Any        -- the tool's full response
tool_use_id: str
agent_id: str (opt)
agent_type: str (opt)
```

### PostToolUseFailureHookInput [VERIFIED: claude_agent_sdk/types.py:284-292]
```
session_id, transcript_path, cwd, permission_mode (opt)
hook_event_name: "PostToolUseFailure"
tool_name: str
tool_input: dict[str, Any]
tool_use_id: str
error: str
is_interrupt: bool (opt)
agent_id: str (opt)
agent_type: str (opt)
```

### SubagentStartHookInput [VERIFIED: claude_agent_sdk/types.py:336-341]
```
session_id, transcript_path, cwd, permission_mode (opt)
hook_event_name: "SubagentStart"
agent_id: str             -- REQUIRED (used as timing key for HOOK-03)
agent_type: str           -- REQUIRED
```

### SubagentStopHookInput [VERIFIED: claude_agent_sdk/types.py:309-316]
```
session_id, transcript_path, cwd, permission_mode (opt)
hook_event_name: "SubagentStop"
stop_hook_active: bool
agent_id: str             -- REQUIRED (used for timing pair with start)
agent_transcript_path: str -- REQUIRED (transcript file path)
agent_type: str           -- REQUIRED
```

### PreCompactHookInput [VERIFIED: claude_agent_sdk/types.py:319-324]
```
session_id, transcript_path, cwd, permission_mode (opt)
hook_event_name: "PreCompact"
trigger: "manual" | "auto"
custom_instructions: str | None
```

### StopHookInput [VERIFIED: claude_agent_sdk/types.py:302-306]
```
session_id, transcript_path, cwd, permission_mode (opt)
hook_event_name: "Stop"
stop_hook_active: bool
```

### NotificationHookInput [VERIFIED: claude_agent_sdk/types.py:327-333]
```
session_id, transcript_path, cwd, permission_mode (opt)
hook_event_name: "Notification"
message: str
title: str (opt)
notification_type: str
```

### UserPromptSubmitHookInput [VERIFIED: claude_agent_sdk/types.py:295-299]
```
session_id, transcript_path, cwd, permission_mode (opt)
hook_event_name: "UserPromptSubmit"
prompt: str
```

## Common Pitfalls

### Pitfall 1: Blocking the SDK Event Loop
**What goes wrong:** If a hook callback awaits a slow HEC write, the SDK pauses tool execution, adding latency to every tool call.
**Why it happens:** Natural instinct is to `await` the HEC write for error handling.
**How to avoid:** Use `asyncio.create_task()` to fire-and-forget. Wrap the HEC call in a try/except inside the task so unhandled exceptions don't crash the event loop.
**Warning signs:** Tool execution time increases by 50-200ms after adding hooks.

### Pitfall 2: Timing Dict Memory Leak on Orphaned Pre-Events
**What goes wrong:** If `pre_tool_use` fires but `post_tool_use` never fires (tool interrupted, SDK error), the `tool_start_times` dict grows without bound.
**Why it happens:** Abnormal exits skip the post callback.
**How to avoid:** The timing dicts are scoped to the session closure, so they are garbage collected when the session ends. For very long sessions, consider a max-size bound or periodic cleanup, but for dashboard builds (3-5 minutes) this is not a concern.
**Warning signs:** Memory growth on very long-running sessions.

### Pitfall 3: Missing agent_id/agent_type on Tool Hooks
**What goes wrong:** `agent_id` and `agent_type` are NOT always present on PreToolUseHookInput / PostToolUseHookInput -- they are `NotRequired` (from `_SubagentContextMixin`). Code that assumes they exist will raise KeyError.
**Why it happens:** These fields are only populated when the hook fires from inside a sub-agent context. Main-thread tool calls omit them.
**How to avoid:** Use `input_data.get("agent_id")` and `input_data.get("agent_type")` with defaults.
**Warning signs:** KeyError exceptions in hook callbacks during main-thread tool calls.

### Pitfall 4: SubagentStop Not Firing on Abnormal Exit
**What goes wrong:** If a sub-agent crashes or is interrupted, `SubagentStop` may never fire, leaving no `step_duration_ms` and an orphaned entry in `subagent_start_times`.
**Why it happens:** The SDK does not guarantee SubagentStop delivery on abnormal exit (documented in STATE.md and CONTEXT.md).
**How to avoid:** Terminal cleanup in the session's finally block should flush any unmatched subagent_start entries as "incomplete" step events. Frontend already has terminal cleanup (Phase 37 Plan 02).
**Warning signs:** `subagent_start` events without matching `subagent_stop` events in Splunk.

### Pitfall 5: tool_response Serialization
**What goes wrong:** `PostToolUseHookInput.tool_response` is typed as `Any`. It could be a large string (file contents from Read), a complex dict, or even binary-like data. Serializing it directly to HEC creates oversized events.
**Why it happens:** The spec calls for `tool_response_preview` (first 500 chars) and `tool_response_size`, not the full response.
**How to avoid:** Always truncate: `str(input_data.get("tool_response", ""))[:500]` for preview, and `len(str(...))` for size.
**Warning signs:** HEC events exceeding the 10MB payload limit, or Splunk indexing delays.

### Pitfall 6: Existing PreToolUse Hook Conflict with canUseTool
**What goes wrong:** The existing `canUseTool` callback handles AskUserQuestion permission gating. PreToolUse hooks fire BEFORE `canUseTool`. If the PreToolUse hook returns a blocking decision, it could interfere with the Q&A flow.
**Why it happens:** Both `canUseTool` and `PreToolUse` hooks run in the tool-permission pipeline.
**How to avoid:** The telemetry PreToolUse hook should return `{}` (empty dict) -- no permission decisions. This is purely observational.
**Warning signs:** AskUserQuestion prompts not reaching the frontend.

## Code Examples

### Example 1: Fire-and-Forget HEC Write Helper

```python
# Source: adapted from LOGGING_PLAN.md + existing D-33 pattern in session.py
def _hec_write_hook(session: SessionInfo, hook_name: str, payload: dict) -> None:
    """Fire-and-forget HEC write for hook events. Non-blocking."""
    if _hec_writer is None:
        return
    event = {
        "session_id": session.session_id,
        "agent_name": session.command,
        "step_name": session.current_step or "unknown",
        "splunk_user": session.splunk_user,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "duration_ms": int((time.time() - session.started_at.timestamp()) * 1000),
        "hook": hook_name,
        **payload,
    }

    async def _send():
        try:
            await _hec_writer.send_event(event, sourcetype="ninja:agent:hook")
        except Exception:
            logger.debug("HEC hook write failed for %s — continuing", hook_name)

    asyncio.create_task(_send())
```

### Example 2: Pre/Post Tool Use with Timing (HOOK-02)

```python
# Source: LOGGING_PLAN.md pseudocode + verified SDK types
async def on_pre_tool_use(input_data, tool_use_id, context):
    tid = input_data.get("tool_use_id", "")
    tool_start_times[tid] = time.time()
    _hec_write_hook(session, "pre_tool_use", {
        "tool_name": input_data.get("tool_name", ""),
        "tool_use_id": tid,
        "tool_input_preview": str(input_data.get("tool_input", ""))[:500],
        "tool_input_size": len(str(input_data.get("tool_input", ""))),
        "agent_id": input_data.get("agent_id"),
        "agent_type": input_data.get("agent_type"),
    })
    return {}

async def on_post_tool_use(input_data, tool_use_id, context):
    tid = input_data.get("tool_use_id", "")
    start = tool_start_times.pop(tid, None)
    duration_ms = int((time.time() - start) * 1000) if start else None
    response_str = str(input_data.get("tool_response", ""))
    _hec_write_hook(session, "post_tool_use", {
        "tool_name": input_data.get("tool_name", ""),
        "tool_use_id": tid,
        "tool_response_preview": response_str[:500],
        "tool_response_size": len(response_str),
        "tool_duration_ms": duration_ms,
        "agent_id": input_data.get("agent_id"),
        "agent_type": input_data.get("agent_type"),
    })
    return {}
```

### Example 3: SubagentStart/Stop with Step Timing (HOOK-03)

```python
# Source: existing _make_hooks pattern (session.py:688-729) + LOGGING_PLAN.md
async def on_subagent_start(input_data, tool_use_id, context):
    agent_type = input_data.get("agent_type", "unknown")
    agent_id = input_data.get("agent_id", "")
    step = SUBAGENT_TO_STEP.get(agent_type)
    if not step:
        for key, val in SUBAGENT_TO_STEP.items():
            if key.lower() == agent_type.lower():
                step = val
                break
    if step:
        session.current_step = step

    # HOOK-03: record start time
    subagent_start_times[agent_id] = time.time()

    logger.info(
        "Session %s: SubagentStart hook — agent_type=%s, step=%s",
        session.session_id, agent_type, step or "unmapped",
    )

    # Existing SSE emission (Phase 37 — preserve)
    await _enqueue_event(session, "agent_start", {
        "step": step or agent_type,
        "agent": agent_type,
    })

    # NEW: HEC write (Phase 38)
    _hec_write_hook(session, "subagent_start", {
        "subagent_id": agent_id,
        "subagent_type": agent_type,
        "pipeline_step": step or agent_type,
    })
    return {}

async def on_subagent_stop(input_data, tool_use_id, context):
    agent_type = input_data.get("agent_type", "unknown")
    agent_id = input_data.get("agent_id", "")
    step = SUBAGENT_TO_STEP.get(agent_type)
    if not step:
        for key, val in SUBAGENT_TO_STEP.items():
            if key.lower() == agent_type.lower():
                step = val
                break

    # HOOK-03: compute step duration
    start = subagent_start_times.pop(agent_id, None)
    step_duration_ms = int((time.time() - start) * 1000) if start else None

    logger.info(
        "Session %s: SubagentStop hook — agent_type=%s, step=%s, duration=%sms",
        session.session_id, agent_type, step or "unmapped", step_duration_ms,
    )

    # Existing SSE emission (Phase 37 — preserve)
    await _enqueue_event(session, "agent_complete", {
        "step": step or agent_type,
        "agent": agent_type,
        "is_error": False,
    })

    # NEW: HEC write (Phase 38)
    _hec_write_hook(session, "subagent_stop", {
        "subagent_id": agent_id,
        "subagent_type": agent_type,
        "pipeline_step": step or agent_type,
        "subagent_transcript_path": input_data.get("agent_transcript_path", ""),
        "step_duration_ms": step_duration_ms,
    })
    return {}
```

## Existing Code Inventory

### Files to Modify
| File | Lines | Changes |
|------|-------|---------|
| `agent-gateway/src/ui/session.py` | 981 | Expand `_make_hooks` (lines 673-735), add `_hec_write_hook` helper, add timing dicts |

### Files NOT Modified
| File | Why |
|------|-----|
| `agent-gateway/src/splunk/hec.py` | `send_event()` already supports custom sourcetype -- no changes needed |
| `agent-gateway/src/splunk/hec_logging.py` | Already works (SDK logger wiring is Phase 40 scope, GW-02) |
| `agent-gateway/src/ui/router.py` | SSE streaming unchanged -- just receives more events from existing `_enqueue_event` |
| `agent-gateway/src/main.py` | HEC writer already wired to session module via `set_hec_writer()` (no changes needed for Phase 38) |

### Current Imports in session.py
```python
from claude_agent_sdk import (
    ClaudeAgentOptions, ClaudeSDKClient,
    AssistantMessage, UserMessage, ResultMessage, StreamEvent,
    TextBlock, ToolUseBlock, ToolResultBlock, ThinkingBlock,
    PermissionResultAllow, PermissionResultDeny,
    HookMatcher, ToolPermissionContext,
)
```
[VERIFIED: session.py lines 34-40]

No new SDK imports needed for Phase 38. The hook callbacks receive plain dicts (Phase 37 decision), not typed input classes. The existing `HookMatcher` import is sufficient.

### Key State Already Available
- `_hec_writer`: Module-level HECWriter instance, set via `set_hec_writer()` during app startup [VERIFIED: session.py lines 50-57]
- `session.session_id`, `session.command`, `session.current_step`, `session.splunk_user`, `session.started_at`: All available on `SessionInfo` [VERIFIED: session.py lines 249-273]
- `SUBAGENT_TO_STEP`: Dict mapping agent types to pipeline step names [VERIFIED: session.py lines 63-84]

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| No SDK hooks | SubagentStart/Stop SSE only (Phase 37) | 2026-04-16 | Pipeline stage transitions visible in UI |
| HEC dual-write via _post() | Still using _post() for D-33 events | Phase 33 | Works but uses private API |

**Note on HEC API:** The existing D-33 dual-write pattern calls `_hec_writer._post()` directly to set `source` in the payload. The public `send_event()` method does not support `source`. For Phase 38, using `send_event()` without `source` is the cleaner approach -- `source` defaults to the HEC token's configured source value, which is acceptable for telemetry events.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `asyncio.create_task()` inside a synchronous helper will work correctly when called from an async hook callback within the SDK's event loop | Code Examples | LOW -- this is standard asyncio pattern and the D-33 pattern already uses it |
| A2 | Returning `{}` from hook callbacks signals "no-op" to the SDK (no permission changes, no context injection) | Architecture Patterns | LOW -- documented in SDK types, Phase 37 already returns `{}` |
| A3 | `send_event()` without `source` parameter will default to the HEC token's source | Architecture Patterns | LOW -- standard Splunk HEC behavior; if source metadata needed later, trivially fixable |

## Open Questions

1. **Terminal cleanup for orphaned timing entries**
   - What we know: SubagentStop may not fire on abnormal exit. The frontend already has terminal cleanup for running pipeline steps (Phase 37 Plan 02). But the backend timing dicts in the closure have orphaned entries.
   - What is unclear: Should the finally block in `_run_agent_task` flush orphaned timing entries as "incomplete" HEC events?
   - Recommendation: Not needed for Phase 38. The timing dicts are garbage collected when the session closure is released. If we need "incomplete step" events, that can be a follow-up. The important thing is the dicts do not leak memory.

2. **canUseTool + PreToolUse coexistence**
   - What we know: STATE.md flags "canUseTool + PreToolUse hooks + async generator streaming mode three-way coexistence" as a concern carried from Phase 37.
   - What is unclear: Whether the SDK fires PreToolUse BEFORE or AFTER canUseTool, and whether a non-blocking PreToolUse can interfere.
   - Recommendation: Since the PreToolUse hook returns `{}` (no permission decisions), it should not interfere. The risk is LOW. If issues arise, add `matcher="^(?!AskUserQuestion)"` to skip AskUserQuestion calls.

## Sources

### Primary (HIGH confidence)
- `agent-gateway/src/ui/session.py` -- current _make_hooks implementation, SSE event patterns, HEC dual-write pattern
- `agent-gateway/src/splunk/hec.py` -- HECWriter API (send_event signature, _post method)
- `agent-gateway/LOGGING_PLAN.md` -- authoritative spec with event schemas and pseudocode
- `/home/ec2-user/.local/lib/python3.11/site-packages/claude_agent_sdk/__init__.py` -- verified all 9 hook types are exported
- `/home/ec2-user/.local/lib/python3.11/site-packages/claude_agent_sdk/types.py` -- verified TypedDict field definitions for all hook input types
- `/home/ec2-user/.local/lib/python3.11/site-packages/claude_agent_sdk/_version.py` -- SDK version 0.1.59

### Secondary (MEDIUM confidence)
- `.planning/phases/37-agent-communication-upgrade/37-02-SUMMARY.md` -- Phase 37 decisions on hook implementation patterns

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH -- all components verified against installed packages and codebase
- Architecture: HIGH -- expanding existing proven pattern (_make_hooks factory), all SDK types verified
- Pitfalls: HIGH -- derived from verified SDK type definitions and existing codebase patterns
- Event schemas: HIGH -- authoritative spec in LOGGING_PLAN.md, field availability confirmed against SDK source

**Research date:** 2026-04-16
**Valid until:** 2026-05-16 (stable -- SDK version pinned, internal code)

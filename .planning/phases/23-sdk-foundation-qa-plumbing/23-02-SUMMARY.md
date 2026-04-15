---
phase: 23-sdk-foundation-qa-plumbing
plan: "02"
subsystem: agent-gateway/ui
tags: [sdk-migration, qa-mechanism, asyncio-future, can-use-tool, sse]
dependency_graph:
  requires: [23-01]
  provides: [sdk-qa-roundtrip, can-use-tool-callback, asyncio-future-gate, answer-dict-api]
  affects: [agent-gateway/src/ui/session.py, agent-gateway/src/ui/router.py]
tech_stack:
  added: []
  patterns: [asyncio-Future-qa-gate, canUseTool-callback-suspension, PreToolUse-dummy-hook, backward-compat-answer-api]
key_files:
  created: []
  modified:
    - agent-gateway/src/ui/session.py
    - agent-gateway/src/ui/router.py
decisions:
  - "canUseTool callback uses asyncio.get_event_loop().create_future() — Future carries answers dict as result value"
  - "_dummy_hook registered as PreToolUse hook via HookMatcher(matcher=None) — required for SDK to keep stream open"
  - "inject_answer resolves qa_future.set_result(answers) — callback clears pending_question after await"
  - "AnswerRequest keeps answer: str | None for backward compat — wrapped as {_single: answer} on injection"
  - "canUseTool callback signature verified against SDK: (tool_name: str, tool_input: dict, context: ToolPermissionContext)"
  - "PermissionResultDeny(message=str) used on CancelledError — not PermissionResultDeny(reason=str)"
metrics:
  duration: "~20 minutes"
  completed: "2026-04-15"
  tasks_completed: 2
  tasks_total: 2
  files_modified: 2
---

# Phase 23 Plan 02: Q&A Mechanism — asyncio.Future Gate Summary

Wire the Q&A interaction mechanism through the Agent SDK's `canUseTool` callback using an `asyncio.Future` gate. Replaces the stub `qa_event.set()` from Plan 01 with a full round-trip: SDK pauses on `AskUserQuestion` → `question` SSE event → user posts answers via `POST /ui/answer` → `Future.set_result(answers)` → SDK resumes with `PermissionResultAllow(updated_input={questions, answers})`.

## What Was Built

### Task 1: canUseTool callback + PreToolUse hook + qa_future in session.py (6316202)

**`agent-gateway/src/ui/session.py`**

**SessionInfo dataclass:**
- Removed: `qa_event: asyncio.Event` (asyncio.Event carries no value; was a stub from Plan 01)
- Added: `qa_future: asyncio.Future | None = None` — Future resolved with answers dict by `inject_answer`

**New `_dummy_hook(input_data, tool_use_id, context) -> dict`:**
- Registered as `PreToolUse` hook via `HookMatcher(matcher=None, hooks=[_dummy_hook])`
- Returns `{"continue_": True}` to keep the SDK stream open so `canUseTool` fires
- This is a documented SDK requirement (Pitfall 1): without it, the stream closes before the permission callback is invoked

**New `_make_qa_handler(session) -> async callable`:**
- Factory returning the `canUseTool` callback closure that captures `session`
- Callback signature: `(tool_name: str, tool_input: dict, context: ToolPermissionContext)`
- For non-AskUserQuestion tools: returns `PermissionResultAllow()` immediately (no suspension)
- For AskUserQuestion:
  1. Sets `session.status = PAUSED_FOR_QUESTION`
  2. Creates `session.qa_future = loop.create_future()`
  3. Stores `session.pending_question = {tool_use_id, questions}`
  4. Emits `question` SSE event with `tool_use_id` and `questions` list
  5. `await session.qa_future` — blocks SDK execution until user answers
  6. On `CancelledError`: returns `PermissionResultDeny(message="Session cancelled")`
  7. On resolution: resets status to RUNNING, clears `pending_question`, returns `PermissionResultAllow(updated_input={questions, answers})`

**Updated `_build_sdk_options()`:**
- Added `"can_use_tool": _make_qa_handler(session)` to options dict
- Added `"hooks": {"PreToolUse": [HookMatcher(matcher=None, hooks=[_dummy_hook])]}` to options dict
- Imports `HookMatcher` from `claude_agent_sdk` locally (avoids top-level import failure when SDK unavailable)

**Removed from `_route_sdk_message()`:**
- Entire `elif tool_name == "AskUserQuestion"` branch removed — Q&A is now fully handled by `canUseTool` callback before the tool_use message appears in the stream

**Updated `cancel_session()`:**
- Removed: `if not session.qa_event.is_set(): session.qa_event.set()`
- Added: `if session.qa_future and not session.qa_future.done(): session.qa_future.cancel()`

**Updated `inject_answer()`:**
- Signature changed from `answer: str` to `answers: dict[str, str]`
- No longer clears `pending_question` (callback handles that after `await qa_future` returns)
- No `qa_event.set()` — resolves `session.qa_future.set_result(answers)` instead
- Docstring updated to reflect Future-based mechanism

### Task 2: AnswerRequest model + answer endpoint in router.py (1794635)

**`agent-gateway/src/ui/router.py`**

**Updated `AnswerRequest` model:**
```python
class AnswerRequest(BaseModel):
    tool_use_id: str
    answers: dict[str, str] | None = None   # NEW: question text -> answer label (SDK-04)
    answer: str | None = None               # DEPRECATED: single string (backward compat)
```

**Updated `answer_question` endpoint:**
- Resolves which format caller used: `answers` dict (new) or `answer` string (old)
- Old `answer` string wrapped as `{"_single": answer}` for injection
- Raises HTTP 400 if neither field is provided
- Passes `answers_dict` to `inject_answer` (now accepts `dict[str, str]`)
- Docstring updated: "Resolves the canUseTool asyncio.Future, which resumes the SDK's agent loop"

**Updated `cancel_workflow` docstring:**
- Changed from "SIGTERM" / "subprocess" language to "SDK asyncio task cancellation"
- Notes that pending Q&A Future is also cancelled

## Verification Results

All plan verification checks pass:

```
1. qa_event in session.py = 0: PASS (0)
2. qa_future in session.py >= 3: PASS (8)
3. _make_qa_handler in session.py >= 2: PASS (3)
4. _dummy_hook in session.py >= 2: PASS (2)
5. can_use_tool in session.py >= 1: PASS (5)
6. answers dict in router.py >= 1: PASS (7)
7. process.stdin in session.py = 0: PASS (0)
8. AnswerRequest(tool_use_id='x', answers={'q':'a'}): PASS
```

All done-criteria checks pass:
```
PASS: SessionInfo.qa_future present, qa_event absent
PASS: _dummy_hook is async, registered as PreToolUse hook
PASS: _make_qa_handler returns async callable
PASS: _build_sdk_options includes can_use_tool and hooks
PASS: AskUserQuestion removed from _route_sdk_message
PASS: cancel_session cancels qa_future
PASS: inject_answer signature has answers: dict[str, str], not answer: str
PASS: AnswerRequest has answers field, backward compat answer field
PASS: answer_question endpoint passes answers dict to inject_answer
```

## Commits

| Task | Hash | Message |
|------|------|---------|
| Task 1 | 6316202 | feat(23-02): add canUseTool Q&A callback, PreToolUse hook, replace qa_event with qa_future |
| Task 2 | 1794635 | feat(23-02): update AnswerRequest to accept answers dict; update answer endpoint |

## Deviations from Plan

### Auto-fixed Issues

None.

### Adjustments

**1. SDK callback signature verified against installed SDK (not assumed from research)**
- **Found during:** Task 1 pre-implementation inspection
- **Issue:** Research showed hook signature as `(input_data, tool_use_id, context)`. Actual SDK `CanUseTool` type is `Callable[[str, dict, ToolPermissionContext], Awaitable[...]]` — three positional args where first is `tool_name` (str), not a hook input object.
- **Fix:** Used actual SDK signature `(tool_name, tool_input, context)` for `_qa_callback`; used `(input_data, tool_use_id, context)` for `_dummy_hook` (which matches the HookMatcher hook contract)
- **Impact:** Correct — the two callbacks have different signatures because `can_use_tool` and `hooks` use different callback types in the SDK

**2. PermissionResultDeny keyword argument is `message=`, not `reason=`**
- **Found during:** Task 1 — plan showed `PermissionResultDeny(reason="Session cancelled")`
- **Fix:** Used `PermissionResultDeny(message="Session cancelled")` matching actual SDK signature
- **Files modified:** `agent-gateway/src/ui/session.py`

**3. `_dummy_hook` placed after `_build_sdk_options` in file**
- **Found during:** Task 1 implementation
- **Issue:** Plan step ordering put `_dummy_hook` before `_build_sdk_options` but the function is referenced inside `_build_sdk_options`. Python functions can reference later-defined names at call time (not definition time), so ordering doesn't matter for correctness. Placed both helper functions (`_dummy_hook`, `_make_qa_handler`) after `_build_sdk_options` to keep SDK option builders together.
- **Impact:** None — works correctly regardless of order in file

## Known Stubs

None. The Q&A round-trip is fully wired:
- `canUseTool` callback suspends on `asyncio.Future`
- `inject_answer` resolves the Future with the answers dict
- SDK receives `PermissionResultAllow(updated_input={questions, answers})`

## Threat Flags

No new security surface. The answers dict values are free-text strings from authenticated users — same trust model as the prior single-answer string (T-23-05: accepted per threat register). Session state validation (T-23-07: PAUSED_FOR_QUESTION check) is present in `inject_answer`.

## Self-Check

### Created Files Exist

```
[ -f ".planning/phases/23-sdk-foundation-qa-plumbing/23-02-SUMMARY.md" ] → FOUND
```

### Commits Exist

```
git log --oneline | grep 6316202 → FOUND: feat(23-02): add canUseTool Q&A callback...
git log --oneline | grep 1794635 → FOUND: feat(23-02): update AnswerRequest...
```

## Self-Check: PASSED

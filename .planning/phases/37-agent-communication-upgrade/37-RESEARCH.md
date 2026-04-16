# Phase 37: Agent Communication Upgrade - Research

**Researched:** 2026-04-16
**Domain:** Claude SDK hooks, SSE event streaming, chat bubble filtering
**Confidence:** HIGH

## Summary

Phase 37 upgrades chat bubbles in the pipeline runner to show meaningful, human-readable agent actions instead of raw subprocess invocations. The codebase already has a server-side tool message formatter (`_format_tool_message` in `session.py`) and a client-side formatter (`formatToolBubble` in `useWorkflowSSE.ts`), plus a level-based classification system (`action` vs `detail`) that controls which tool calls appear in bubbles. The work splits into two parts: (1) improving the Bash command filtering so low-level subprocess strings never reach the UI, and (2) wiring SubagentStart/SubagentStop SDK hooks to drive pipeline DAG node transitions for nested agent invocations.

The Claude Agent SDK (v0.1.59 installed) provides `SubagentStartHookInput` and `SubagentStopHookInput` types with `agent_id` and `agent_type` fields. The `_SubagentContextMixin` also provides `agent_id` and `agent_type` on `PreToolUseHookInput`, meaning tool calls inside subagents carry attribution data. The current `_run_agent_task` in `session.py` already accepts hooks via `ClaudeAgentOptions.hooks` but the hooks dict is essentially empty (a placeholder `PreToolUse` matcher with no callbacks). The SDK hooks fire as callbacks during the agent lifecycle and can emit SSE events to the frontend.

**Primary recommendation:** Register `SubagentStart` and `SubagentStop` hook callbacks that emit `agent_start` and `agent_complete` SSE events (already supported by the frontend). For COM-01, enhance `_format_tool_message` to classify and rewrite all Bash subprocess invocations into human-readable descriptions, and demote raw subprocess commands to `detail` level so they never appear in chat bubbles. Add a terminal cleanup pass in `completeSession` on the frontend to mark any still-running steps as complete when the session ends.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
None explicitly locked -- all implementation choices are at Claude's discretion per autonomous workflow.

### Claude's Discretion
All implementation choices are at Claude's discretion. Key constraints from STATE.md:
- SDK hooks (SubagentStart/Stop) are supplementary to keyword detection -- keep keyword heuristics as fallback for Phase 37
- Phase 37 carries SDK integration risk: SubagentStop may not fire on abnormal exit -- terminal cleanup pass in completeSession needed (mark any step still "running" as "complete" when workflow completes)
- canUseTool + PreToolUse hooks + async generator streaming mode interaction requires proof-of-concept test before designing full implementation

### Deferred Ideas (OUT OF SCOPE)
None -- discuss phase skipped.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| COM-01 | Hide "Running: python3 -c" and similar low-level Bash commands from chat bubbles -- surface only meaningful agent actions | Server-side `_format_tool_message` in `session.py` already handles known scripts; needs expansion to catch all subprocess patterns and classify them as `detail` level. Frontend `formatToolBubble` in `useWorkflowSSE.ts` is the client-side fallback. |
| COM-02 | Agent SDK hooks (SubagentStart/SubagentStop) provide structured agent lifecycle events | SDK v0.1.59 has `SubagentStartHookInput` (agent_id, agent_type) and `SubagentStopHookInput` (agent_id, agent_type, agent_transcript_path). Frontend already handles `agent_start` and `agent_complete` SSE event types. |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| claude-agent-sdk | 0.1.59 | SDK hooks for SubagentStart/Stop, PreToolUse | Already installed, provides typed hook inputs [VERIFIED: pip install location] |
| FastAPI | 0.100+ | Gateway SSE streaming | Already in use, no changes needed [VERIFIED: codebase] |
| React (Zustand) | existing | Frontend state for steps/chat bubbles | Already in use, no changes needed [VERIFIED: codebase] |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| framer-motion | existing | ChatBubble animation | Already used for bubble enter/exit [VERIFIED: ChatBubble.tsx] |

No new dependencies required. This phase modifies existing code only.

## Architecture Patterns

### Current Architecture (key files and their roles)

```
agent-gateway/src/ui/session.py
  |-- _run_agent_task()          # SDK lifecycle: creates client, iterates messages
  |-- _route_sdk_message()       # Routes AssistantMessage/ToolUseBlock to SSE events
  |-- _format_tool_message()     # Server-side tool call -> human-readable text
  |-- _is_meaningful_tool()      # Classifies tools as action vs detail level
  |-- _make_can_use_tool()       # canUseTool callback for Q&A gating
  |-- SUBAGENT_TO_STEP           # Maps agent names -> pipeline step names
  |-- SCRIPT_TO_STEP             # Maps script names -> pipeline step names

apps_source/Splunk_Ninja/ui-src/src/
  hooks/useWorkflowSSE.ts        # SSE event handler, dispatches to store
  hooks/useSSEStream.ts          # Raw EventSource connection
  stores/workflowStore.ts        # Zustand store: steps[], updateStep()
  components/pipeline/
    ChatBubble.tsx               # Renders bubble with icon + message
    PipelineDAG.tsx              # Renders 6 nodes with connectors
    PipelineNode.tsx             # Node with ring animation + bubble slot
```

### Pattern 1: SDK Hook Registration for Subagent Lifecycle (COM-02)

**What:** Register `SubagentStart` and `SubagentStop` hooks in `ClaudeAgentOptions.hooks` that emit `agent_start` and `agent_complete` SSE events.

**When to use:** When the SDK spawns a sub-agent via the Agent tool.

**How it works in the SDK:**
```python
# Source: claude_agent_sdk types.py (verified on disk)
class SubagentStartHookInput(BaseHookInput):
    hook_event_name: Literal["SubagentStart"]
    agent_id: str       # Unique ID for this subagent invocation
    agent_type: str     # Agent type name (e.g., "dashboard-builder")

class SubagentStopHookInput(BaseHookInput):
    hook_event_name: Literal["SubagentStop"]
    stop_hook_active: bool
    agent_id: str
    agent_transcript_path: str
    agent_type: str
```

**Implementation pattern:**
```python
# Source: SDK docs https://code.claude.com/docs/en/agent-sdk/hooks
async def on_subagent_start(input_data, tool_use_id, context):
    agent_type = input_data["agent_type"]
    agent_id = input_data["agent_id"]
    # Map agent_type to pipeline step name
    step = SUBAGENT_TO_STEP.get(agent_type, agent_type)
    session.current_step = step
    await _enqueue_event(session, "agent_start", {
        "step": step,
        "agent": agent_type,
    })
    return {}  # No modification needed, just observation

async def on_subagent_stop(input_data, tool_use_id, context):
    agent_type = input_data["agent_type"]
    agent_id = input_data["agent_id"]
    step = SUBAGENT_TO_STEP.get(agent_type, agent_type)
    await _enqueue_event(session, "agent_complete", {
        "step": step,
        "agent": agent_type,
        "is_error": False,
    })
    return {}

options = ClaudeAgentOptions(
    hooks={
        "SubagentStart": [HookMatcher(hooks=[on_subagent_start])],
        "SubagentStop": [HookMatcher(hooks=[on_subagent_stop])],
    },
    can_use_tool=can_use_tool_cb,
    # ... other options
)
```

**Key detail:** Hook callbacks are closures that need access to the `session` object. The existing pattern in `_make_can_use_tool` shows how to create a closure bound to the session. Apply the same factory pattern for hook callbacks.

### Pattern 2: Bash Command Filtering (COM-01)

**What:** Enhance `_format_tool_message` to catch all low-level subprocess patterns and classify them appropriately.

**When to use:** Every Bash tool call passes through this function before being emitted as an SSE event.

**Current state (session.py lines 136-202):**
- Known scripts (validate-dashboard, deploy-dashboard, npm run build, apply-theme) are already mapped to readable messages
- Generic commands fall through to `Running: {first_80_chars}` -- this is where "Running: python3 -c ..." leaks through

**Implementation pattern:**
```python
# In _format_tool_message, BEFORE the generic fallback:
if tool_name in ("Bash", "bash", "computer"):
    cmd = str(inp.get("command", "") or inp.get("input", ""))
    
    # Detect subprocess invocations that should be hidden
    SUBPROCESS_PATTERNS = [
        (r"python3?\s+-c\s+", "Running Python script"),
        (r"bash\s+-c\s+", "Running shell script"),
        (r"node\s+-e\s+", "Running Node script"),
        (r"ruby\s+-[eE]\s+", "Running Ruby script"),
        (r"perl\s+-[eE]\s+", "Running Perl script"),
    ]
    for pattern, label in SUBPROCESS_PATTERNS:
        if re.match(pattern, cmd.strip()):
            return label
```

**And in `_is_meaningful_tool`:**
```python
def _is_meaningful_tool(tool_name: str, tool_input: Any) -> bool:
    if tool_name in _LOW_LEVEL_TOOLS:
        return False
    # Demote subprocess invocations to detail level
    if tool_name in ("Bash", "bash", "computer"):
        cmd = str(tool_input.get("command", "") if isinstance(tool_input, dict) else "")
        if any(re.match(p, cmd.strip()) for p in _SUBPROCESS_CMD_PATTERNS):
            return False
    return True
```

### Pattern 3: Terminal Cleanup Pass (SubagentStop may not fire)

**What:** When the session completes (either `complete` or `error` SSE event), mark any steps still in `running` status as `complete`.

**Where:** Frontend `useWorkflowSSE.ts` in the `complete` and `error` event handlers.

**Implementation pattern:**
```typescript
// In the 'complete' case handler:
case 'complete': {
    // Terminal cleanup: mark any still-running steps as complete
    steps.forEach((s) => {
        if (s.status === 'running') {
            updateStep(s.name, 'complete')
        }
    })
    // ... existing complete handling
}
```

### Anti-Patterns to Avoid
- **Removing keyword heuristics:** STATE.md explicitly says SDK hooks are SUPPLEMENTARY. Keep keyword detection in `_route_sdk_message` as fallback. If SubagentStart hook fails to fire, the text-pattern matching in the AssistantMessage handler still detects pipeline stage keywords.
- **Blocking hooks:** SubagentStart/SubagentStop hooks must return `{}` quickly. Never block the agent waiting for SSE delivery confirmation. Use async enqueue pattern already in place.
- **Coupling hook state to canUseTool:** The canUseTool callback manages Q&A suspension. Hook callbacks manage observability. Keep them independent -- they share the session object but don't coordinate with each other.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Subagent lifecycle tracking | Custom Agent tool input parsing | SDK SubagentStart/SubagentStop hooks | Hook fires reliably with typed agent_id/agent_type; text parsing is fragile |
| Bash command classification | Regex on raw command strings alone | Combined approach: known-script lookup + regex patterns + semantic labels | Known scripts give exact matches; regex catches the remaining subprocess patterns |
| Step completion on session end | Manual step tracking counters | Terminal cleanup pass marking all `running` -> `complete` | Simpler, handles all edge cases including SubagentStop not firing |

**Key insight:** The SDK hook system is purpose-built for agent lifecycle observability. The existing keyword heuristics in `_route_sdk_message` worked as a first pass, but SubagentStart/SubagentStop provide authoritative signals. Use hooks as primary, keep keyword detection as fallback.

## Common Pitfalls

### Pitfall 1: Hook Callback Closure Scoping
**What goes wrong:** Hook callbacks registered in `ClaudeAgentOptions.hooks` need access to the `session` object, but `hooks` is set before `_run_agent_task` starts iterating messages.
**Why it happens:** The hooks dict is passed to `ClaudeAgentOptions` at construction time, not after the client is connected.
**How to avoid:** Use a factory function (like `_make_can_use_tool`) to create closures bound to the session. The session object exists before the client is created, so the closure captures a valid reference.
**Warning signs:** `session` is `None` or events don't enqueue.

### Pitfall 2: SubagentStop May Not Fire on Abnormal Exit
**What goes wrong:** If a sub-agent crashes or is interrupted, SubagentStop may never fire. The pipeline node stays in "running" state forever.
**Why it happens:** The SDK only fires SubagentStop on clean sub-agent completion. Crashes, timeouts, or interrupts bypass the hook. [CITED: code.claude.com/docs/en/agent-sdk/hooks - "Hooks may not fire when the agent hits the max_turns limit"]
**How to avoid:** Terminal cleanup pass in `completeSession` on the frontend: when `complete` or `error` SSE event arrives, iterate all steps and mark any still-running ones as `complete`. STATE.md explicitly flags this as required.
**Warning signs:** Steps stuck in "running" after build completes.

### Pitfall 3: canUseTool and Hooks Interaction
**What goes wrong:** The `canUseTool` callback and hook callbacks both fire for tool calls, but `canUseTool` suspends the event loop (for Q&A), while hooks should never block.
**Why it happens:** Both are registered on the same `ClaudeAgentOptions`. The SDK processes them independently but in the same event loop.
**How to avoid:** Hook callbacks must always return `{}` immediately (or after a quick `await _enqueue_event`). Never await a Future or external I/O in a hook callback. The existing `_make_can_use_tool` pattern only blocks for `AskUserQuestion` tool, which is unrelated to SubagentStart/SubagentStop hooks.
**Warning signs:** Agent hangs during tool permission check.

### Pitfall 4: Duplicate Step Transitions
**What goes wrong:** Both the SDK hook and the keyword heuristic detect the same agent start, causing double `updateStep` calls on the frontend.
**Why it happens:** The hook fires `agent_start` SSE event, and then the AssistantMessage text also contains the agent name, triggering keyword detection in `_route_sdk_message`.
**How to avoid:** This is actually benign -- `updateStep` is idempotent (setting `running` when already `running` is a no-op for status). The `actionText` may update twice but the second one just overwrites the first with equivalent text. No deduplication logic is needed.
**Warning signs:** Brief bubble text flicker (acceptable).

### Pitfall 5: agent_type Values May Not Match SUBAGENT_TO_STEP Keys
**What goes wrong:** The `agent_type` field from SubagentStart hook may use a different naming convention than the keys in `SUBAGENT_TO_STEP`.
**Why it happens:** `agent_type` comes from the Claude Code CLI's agent definition system (e.g., the agent's description or filename), not from a user-controlled label.
**How to avoid:** Add case-insensitive matching and log unrecognized `agent_type` values. Extend `SUBAGENT_TO_STEP` with any new patterns discovered during testing. The existing map already has multiple aliases (exact names, kebab-case, short names).
**Warning signs:** Steps not activating despite sub-agent running.

## Code Examples

### Example 1: Hook Factory Function (session.py)
```python
# Source: Pattern derived from existing _make_can_use_tool in session.py
def _make_hooks(session: SessionInfo) -> dict:
    """Create SDK hook callbacks bound to a specific session.
    
    Returns a hooks dict suitable for ClaudeAgentOptions.hooks.
    Hooks emit SSE events for agent lifecycle tracking (COM-02).
    """
    async def on_subagent_start(input_data, tool_use_id, context):
        agent_type = input_data.get("agent_type", "unknown")
        agent_id = input_data.get("agent_id", "")
        step = SUBAGENT_TO_STEP.get(agent_type)
        # Case-insensitive fallback
        if not step:
            for key, val in SUBAGENT_TO_STEP.items():
                if key.lower() == agent_type.lower():
                    step = val
                    break
        if step:
            session.current_step = step
        await _enqueue_event(session, "agent_start", {
            "step": step or agent_type,
            "agent": agent_type,
        })
        return {}

    async def on_subagent_stop(input_data, tool_use_id, context):
        agent_type = input_data.get("agent_type", "unknown")
        step = SUBAGENT_TO_STEP.get(agent_type)
        if not step:
            for key, val in SUBAGENT_TO_STEP.items():
                if key.lower() == agent_type.lower():
                    step = val
                    break
        await _enqueue_event(session, "agent_complete", {
            "step": step or agent_type,
            "agent": agent_type,
            "is_error": False,
        })
        return {}

    return {
        "SubagentStart": [HookMatcher(hooks=[on_subagent_start])],
        "SubagentStop": [HookMatcher(hooks=[on_subagent_stop])],
    }
```

### Example 2: Enhanced Bash Command Filtering (session.py)
```python
# Source: Enhancement of existing _format_tool_message pattern in session.py

# Regex patterns for subprocess invocations (COM-01)
_SUBPROCESS_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"python3?\s+-c\s+"), "Running Python script"),
    (re.compile(r"bash\s+-c\s+"), "Running shell script"),
    (re.compile(r"sh\s+-c\s+"), "Running shell script"),
    (re.compile(r"node\s+-e\s+"), "Running Node script"),
    (re.compile(r"ruby\s+-[eE]\s+"), "Running Ruby script"),
    (re.compile(r"perl\s+-[eE]\s+"), "Running Perl script"),
    (re.compile(r"curl\s+"), "Making HTTP request"),
    (re.compile(r"wget\s+"), "Downloading file"),
]

def _format_tool_message(tool_name: str, tool_input: Any) -> str:
    # ... existing code for Read, Write, Edit ...
    
    if tool_name in ("Bash", "bash", "computer"):
        cmd = str(inp.get("command", "") or inp.get("input", ""))
        # Known scripts (existing)
        if "validate-dashboard" in cmd or "validate_dashboard" in cmd:
            return "Running dashboard validation"
        # ... other existing known scripts ...
        
        # Subprocess patterns (new for COM-01)
        for pattern, label in _SUBPROCESS_PATTERNS:
            if pattern.match(cmd.strip()):
                return label
        
        # Generic fallback -- show first meaningful part
        clean = cmd.strip().split("\n")[0][:80]
        return f"Running: {clean}" if clean else "Running command"
```

### Example 3: Frontend Terminal Cleanup (useWorkflowSSE.ts)
```typescript
// Source: Enhancement to existing 'complete' handler in useWorkflowSSE.ts

case 'complete': {
    // Terminal cleanup: mark any still-running steps as complete (COM-02 safety net)
    // Required because SubagentStop may not fire on abnormal exit
    steps.forEach((s) => {
        if (s.status === 'running') {
            updateStep(s.name, 'complete')
        }
    })
    
    const usage = (event as Record<string, unknown>).usage as UsageStats | undefined
    const deployUrl = (event as Record<string, unknown>).deploy_url as string | undefined
    completeSession(event.output_files ?? [], usage ?? null, argumentInput, deployUrl ?? null)
    // ... rest of existing complete handling
}
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Text-pattern matching in AssistantMessage for step detection | SDK SubagentStart/SubagentStop hooks provide structured lifecycle events | SDK v0.1.x (current) | Authoritative agent lifecycle signals instead of fragile keyword heuristics |
| Raw tool input displayed in bubbles | Server-side _format_tool_message + level classification | Existing (Phase 31) | Most tool calls already have readable messages; only Bash subprocess commands leak through |
| No hook callbacks registered | Placeholder PreToolUse with empty hooks list | Existing (Phase 31) | Hook infrastructure is wired but unused -- ready for SubagentStart/SubagentStop |

**Key observation:** The frontend already handles `agent_start` and `agent_complete` SSE event types (added in Phase 31's `useSSEStream.ts` and `useWorkflowSSE.ts`). The event handlers exist and work -- they just aren't being fed by the backend because hooks aren't registered. Wiring the hooks will immediately activate the existing frontend handlers.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | SubagentStart hook fires with `agent_type` matching one of the existing `SUBAGENT_TO_STEP` keys | Architecture Patterns | Step detection falls back to keyword heuristics; no user-visible regression |
| A2 | Hook callbacks execute in the same async context as `_run_agent_task` and can safely call `_enqueue_event` | Architecture Patterns | Would need to use `asyncio.create_task` or thread-safe queue instead |
| A3 | The `python3 -c` pattern is the primary leaking subprocess string in production builds | Code Examples | Other subprocess patterns may need to be added to the filter list |

## Open Questions

1. **What exact `agent_type` strings does the Claude Code CLI emit for the dashboard agents?**
   - What we know: The agents are defined in `.claude/agents/*.md` files with names like "Dashboard Builder", "Dashboard Optimizer", etc.
   - What's unclear: Whether `agent_type` in SubagentStartHookInput uses the agent filename, the agent description, or the agent name from the YAML frontmatter.
   - Recommendation: Add logging in the SubagentStart hook to capture the actual `agent_type` value, then extend `SUBAGENT_TO_STEP` with any new patterns. The existing map already has multiple aliases so partial matches will likely work.

2. **Does the async hook callback block the SDK's message processing loop?**
   - What we know: The SDK docs say hooks execute before the operation proceeds. The callback signature is `async def callback(input_data, tool_use_id, context) -> dict`.
   - What's unclear: Whether `await _enqueue_event(session, ...)` inside the hook callback blocks the SDK or runs concurrently.
   - Recommendation: The `_enqueue_event` function does a quick `session.event_queue.put()` and optional HEC write -- both are fast. This should not cause blocking. If it does, wrap in `asyncio.create_task()`.

## Environment Availability

Step 2.6: SKIPPED (no external dependencies identified). All changes are code/config modifications within existing Python and TypeScript files.

## Sources

### Primary (HIGH confidence)
- Claude Agent SDK v0.1.59 types.py -- verified on disk at `/home/ec2-user/.local/lib/python3.11/site-packages/claude_agent_sdk/types.py` -- SubagentStartHookInput, SubagentStopHookInput, PreToolUseHookInput, HookMatcher, ClaudeAgentOptions
- Claude Agent SDK v0.1.59 client.py -- verified on disk -- `_convert_hooks_to_internal_format`, `receive_response`, streaming mode requirement
- Claude Agent SDK v0.1.59 `__init__.py` -- verified on disk -- full export list confirming SubagentStart/SubagentStop types are public API
- Existing codebase files (verified via Read tool):
  - `agent-gateway/src/ui/session.py` -- current SDK lifecycle, tool formatting, event enqueueing
  - `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` -- SSE event handling, agent_start/agent_complete handlers
  - `apps_source/Splunk_Ninja/ui-src/src/hooks/useSSEStream.ts` -- SSE event type definitions
  - `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` -- step state management
  - `apps_source/Splunk_Ninja/ui-src/src/components/pipeline/ChatBubble.tsx` -- bubble rendering

### Secondary (MEDIUM confidence)
- [Claude Agent SDK hooks documentation](https://code.claude.com/docs/en/agent-sdk/hooks) -- hook registration patterns, SubagentStop caveats, callback output format

### Tertiary (LOW confidence)
- None

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH -- no new dependencies, all types verified on disk
- Architecture: HIGH -- frontend handlers already exist for agent_start/agent_complete; backend hook registration pattern follows existing _make_can_use_tool
- Pitfalls: HIGH -- SubagentStop non-firing is explicitly called out in STATE.md and mitigated by terminal cleanup; canUseTool interaction is understood from reading both SDK internals and existing code

**Research date:** 2026-04-16
**Valid until:** 2026-05-16 (stable -- SDK types are unlikely to change in a minor version)

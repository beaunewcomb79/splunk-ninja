# Feature Research

**Domain:** Agent SDK Migration — real-time tool-level pipeline UX
**Researched:** 2026-04-13
**Confidence:** HIGH (Agent SDK docs inspected directly, existing codebase fully read)

---

## Context

This research covers the **v2.0 Agent SDK Migration** milestone. The current architecture runs the
Claude CLI as a subprocess and heuristically parses its stdout stream-json to detect pipeline
stages. The v2.0 goal is to replace that subprocess with the Anthropic Agent SDK (`claude-agent-sdk`)
so the gateway has first-class, typed access to every tool invocation.

**What exists in v1.5:**

- `WorkflowSessionManager` — spawns `claude -p /command --output-format stream-json` as a
  subprocess via `asyncio.create_subprocess_exec`
- `_route_stream_json_line()` — parses raw stdout JSON: `assistant/text` → progress events,
  `assistant/tool_use` → keyword-scanned for step names, `result` → complete/error
- `PIPELINE_STEPS`, `SUBAGENT_TO_STEP`, `SCRIPT_TO_STEP` — keyword heuristic dictionaries
  used to map CLI output to pipeline stage names
- `format_sse()` + `_enqueue_event()` — SSE framing and dual-write to HEC
- React: `workflowStore` with `StepState.actionText`, `AgentLogEntry` (type: progress/tool_use)
- React: `useWorkflowSSE` — handles `progress`, `tool_use`, `question`, `heartbeat`,
  `complete`, `error` SSE event types
- React: `PipelineDAG` — 6-node animated DAG driven by `StepState.status` (idle/running/complete/error)
- React: `AuditLog` — per-agent accordion showing timestamped progress/tool_use entries

**Current pain points:**

1. **Heuristic step detection is brittle.** Stage transitions are guessed from text content
   and tool input strings. A minor change to Claude's narration text can silently break
   step assignment. The regex/dictionary approach works ~80% of the time.

2. **No sub-tool visibility.** Users see "Builder started" but not "Builder → Read
   apps/Splunk_Ninja/dashboards/foo.json" or "Builder → Bash: python3 validate-dashboard.py".
   The tool_use event carries truncated `input[:200]` but no semantic classification.

3. **1-3 second subprocess startup overhead per workflow.** Each `claude` CLI invocation
   must cold-start the Node.js process, parse CLAUDE.md, and initialize MCP connections
   before the first token arrives.

4. **Subagent attribution is unreliable.** The stream-json format embeds subagent output
   inside the parent's stream with loose contextual signals. `SUBAGENT_TO_STEP` maps
   display names to pipeline stages only when the subagent name appears in tool input fields
   named `subagent_type`, `agent_type`, `command_name`, or `name` — four guesses.

5. **No thinking stream.** Extended thinking content blocks (`ThinkingBlock`) are silently
   dropped. Users have no visibility into the agent's reasoning steps.

**What the Agent SDK provides:**

The `claude-agent-sdk` Python package (`pip install claude-agent-sdk`) replaces the subprocess
with an `async for message in query(...)` iterator that emits typed Python dataclasses:

| SDK Type | When Emitted | Key Fields |
|----------|-------------|-----------|
| `AssistantMessage` | Each model response turn | `content: list[ContentBlock]`, `usage`, `parent_tool_use_id` |
| `UserMessage` | Each user/tool_result turn | `content`, `tool_use_result` |
| `SystemMessage` | Session init + metadata | `subtype`, `data` |
| `ResultMessage` | Workflow completion | `result`, `is_error`, `duration_ms`, `total_cost_usd`, `usage`, `session_id`, `num_turns` |
| `TaskStartedMessage` (SystemMessage subtype) | Background task begins | `task_id`, `description`, `task_type` (`local_bash`/`local_agent`/`remote_agent`) |
| `TaskProgressMessage` (SystemMessage subtype) | Background task tick | `task_id`, `last_tool_name`, `usage` |
| `TaskNotificationMessage` (SystemMessage subtype) | Background task ends | `task_id`, `status` (`completed`/`failed`/`stopped`), `summary` |

Each `AssistantMessage.content` is a list of typed `ContentBlock` objects:

| Block Type | Key Fields | UX Relevance |
|-----------|-----------|-------------|
| `TextBlock` | `text: str` | Agent narrative text → chat bubble content |
| `ThinkingBlock` | `thinking: str`, `signature: str` | Extended thinking stream → new "Thinking..." UI state |
| `ToolUseBlock` | `id: str`, `name: str`, `input: dict` | Tool invocation → structured tool_start event |
| `ToolResultBlock` | `tool_use_id: str`, `content`, `is_error` | Tool result → structured tool_end event |

Hooks provide synchronous interception at key lifecycle points:

| Hook | Trigger | UX Relevance |
|------|---------|-------------|
| `PreToolUse` | Before each tool executes | Emit `tool_start` SSE event with full typed input |
| `PostToolUse` | After each tool completes | Emit `tool_end` SSE event with timing + result summary |
| `PostToolUseFailure` | Tool execution failed | Emit `tool_error` SSE event for audit log |
| `SubagentStart` | Subagent spawned | Emit `agent_start` SSE event with exact agent name |
| `SubagentStop` | Subagent completed | Emit `agent_complete` SSE event |
| `Stop` | Agent execution ends | Finalize session |
| `Notification` | Agent status message | Agent-reported status updates |

Subagent messages carry `parent_tool_use_id` — a precise, reliable signal for which subagent
(pipeline stage) a message belongs to. This replaces all five keyword heuristic dictionaries.

---

## Feature Landscape

### Table Stakes (Users Expect These)

Features the migration must preserve or surpass — regression on these is unacceptable.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| Accurate pipeline step transitions | v1.5 already provides this (heuristically). Users have built a mental model around Builder → Optimizer → Viz Tuner → Theme Builder → Validator → Deploy stage progression. A regression to "step never changes" or "wrong step lights up" destroys trust. | MEDIUM | Replace SUBAGENT_TO_STEP keyword lookup with `parent_tool_use_id` tracking. When `SubagentStart` fires, record `{tool_use_id: agent_name}`. All subsequent messages with matching `parent_tool_use_id` belong to that stage. Zero guesswork. |
| Real-time chat bubble messages | v1.5: chat bubbles show truncated progress text below running pipeline nodes. Users rely on these to know the agent is alive. | LOW | `AssistantMessage` → `TextBlock` → same `progress` SSE event as today. Parsing is simpler (no JSON unwrapping). |
| Per-agent audit log entries | v1.5: accordion shows timestamped tool_use and progress entries per stage. Used during debugging to confirm "Validator ran and passed". | LOW | `PreToolUse` hook → `tool_start` → append to audit log for current stage. `PostToolUse` hook → `tool_end` → append timing. Richer than today (has tool name, input fields, duration). |
| Q&A pause/resume | v1.5: `AskUserQuestion` tool suspends the pipeline, React renders `QuestionForm`, user answers via POST /ui/answer, pipeline resumes. | MEDIUM | `AskUserQuestion` is a built-in Agent SDK tool. Its `PreToolUse` hook fires like any other tool. The gateway intercepts it, emits a `question` SSE event, suspends the stream, and waits for the `/ui/answer` REST call to inject the result back via `PostToolUse` response injection or resume mechanism. |
| SSE heartbeat to prevent proxy timeout | GW-05: 15-second heartbeat events keep the stream alive through Splunk's HTTP proxy layer. | LOW | No change needed — the SSE framing layer (`format_sse`, `_enqueue_event`) is unchanged. Heartbeat logic in the `event_generator()` coroutine is unaffected. |
| Last-Event-ID reconnect replay | GW-08: on browser reconnect, client sends Last-Event-ID header, server replays buffered events. | LOW | No change. The 500-event deque replay buffer and `get_events_after()` are in the SSE transport layer, which is untouched. |
| Abort/cancel workflow | v1.5: POST /ui/cancel/{session_id} terminates the subprocess with SIGTERM. | MEDIUM | Agent SDK sessions use async generators. Cancellation is via the generator's `aclose()` method or by raising `GeneratorExit` from the controlling coroutine. `WorkflowSessionManager.cancel_session()` needs to store a reference to the running generator and call `aclose()`. |

### Differentiators (New Capabilities Unlocked by Agent SDK)

Features that are impossible with the subprocess/heuristic approach but become straightforward
with the Agent SDK's typed event stream.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| Accurate per-stage step detection via `parent_tool_use_id` | Today's SUBAGENT_TO_STEP dictionary has 4 field-name guesses and can be broken by Claude changing its narration style. With `parent_tool_use_id`, step attribution is structurally exact: the SDK tells you which subagent a message belongs to. Zero keyword scanning needed. | LOW | On `SubagentStart` hook: record `subagent_registry[tool_use_id] = agent_name`. On every subsequent message: check `message.parent_tool_use_id` against the registry. This replaces `SUBAGENT_TO_STEP`, `SCRIPT_TO_STEP`, and the `_route_stream_json_line()` text scanner entirely. |
| Tool-level detail in chat bubbles ("Reading dashboard JSON...") | Today bubbles show truncated Claude narrative text ("I will now run the validator..."). With `PreToolUse` hooks, the gateway knows exactly which tool is firing and with what input before Claude narrates it. Chat bubbles can show "Reading apps/Splunk_Ninja/dashboards/foo.json" or "Running: python3 validate-dashboard.py" as live operational status. | MEDIUM | New `tool_start` SSE event (see schema below). React: `parseBubbleMessage()` extended to handle `tool_start` type. Tool name + key input field (file_path, command[:80]) → human-readable label. Lucide icon per tool type: `FileText` for Read, `Terminal` for Bash, `Globe` for WebSearch, `Wrench` for generic. |
| Tool timing per audit log entry | Today audit entries have timestamps but no duration. How long did the Bash validation step take? Was there a slow SPL query? Currently unknowable. `PreToolUse` + `PostToolUse` hooks provide exact tool_use_id correlation, so duration = PostToolUse_ts - PreToolUse_ts. | LOW | `tool_end` SSE event includes `duration_ms`. React `AgentLogEntry` type gains `duration_ms?: number` field. AuditLog renders it as a gray badge: "234ms". HEC dual-write includes duration for the Activity dashboard. |
| "Thinking..." visual state for extended thinking | When Claude uses extended thinking (`ThinkingBlock`), users see the agent silent for several seconds with no feedback. The stream is not frozen — thinking is happening — but the UI shows nothing. With SDK message iteration, `ThinkingBlock` content is available as a distinct block type. | MEDIUM | New `thinking` SSE event with `preview: string` (first 100 chars of `ThinkingBlock.thinking`). React: new `ThinkingIndicator` component — a pulsing brain/sparkle icon with italic preview text, rendered in the ChatBubble area below the running pipeline node. Not in audit log (too noisy); only in the live bubble. |
| Zero subprocess startup latency | CLI subprocess requires Node.js cold start + CLAUDE.md parse + MCP connection negotiation = 1-3 seconds before first token. With the Agent SDK running in-process, the Python coroutine starts immediately. Agent SDK loads agent markdown files as system prompts synchronously at session creation. | LOW (infra) | The `_run_agent_task` coroutine is replaced with `_run_agent_sdk_task` that calls `async for msg in query(...)`. No subprocess. First SSE event arrives within ~200ms (first API response latency only). |
| Per-session context caching | Today each CLI subprocess reinitializes from scratch. The Agent SDK supports `resume: session_id` to reuse a session with its context window, and the Anthropic API supports prompt caching for stable system prompts. Multiple workflow runs targeting the same app can reuse cached MCP metadata. | MEDIUM | `SessionInfo` stores `sdk_session_id: str | None`. On `ResultMessage`, record the SDK session ID. Subsequent runs for same command can pass `resume=` to warm-start. Prompt caching via `cache_control` markers in system prompts reduces token costs for the large CLAUDE.md. |
| Structured token usage per stage | Today token usage is extracted from the CLI's final `result` event as a lump sum. With `AssistantMessage.usage` (per-turn) and `ResultMessage.model_usage` (per-model breakdown), the HEC Activity dashboard can show tokens per pipeline stage, not just per run. | MEDIUM | `PostToolUse` hook and `AssistantMessage` handler both emit `token_usage` sub-events. HEC writes include `stage_name`, `input_tokens`, `output_tokens`, `cache_read_input_tokens`. Activity dashboard gains a "Token Usage by Stage" time chart. |
| Agent markdown files as system prompts (self-learning preserved) | Today `.claude/agents/*.md` files are parsed via YAML frontmatter introspection (`load_agents()`) for the `/ui/agents` display endpoint. The Agent SDK accepts `AgentDefinition(prompt=...)` where the prompt is the full markdown file content — the same file that the CLI already uses as the agent's system prompt. Self-learning (CLAUDE.md anti-pattern lessons, agent-specific lessons) is preserved because the same file is read by both the CLI and the SDK. | LOW | `_load_agent_markdown(agent_name)` reads `.claude/agents/{agent_name}.md` → `AgentDefinition(description=..., prompt=full_content, tools=[...])`. Validated against existing agents at gateway startup. Graceful fallback: if a markdown file cannot be parsed, skip that subagent definition and log a warning. |

### Anti-Features (Commonly Requested, Often Problematic)

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| Full thinking stream in audit log | "Show me everything Claude reasoned about — complete transparency." | ThinkingBlock content can be 2-5KB per turn. A 6-stage pipeline generates 12-30 thinking blocks, adding 60-150KB to the SSE stream per run. The audit log is already long; adding full reasoning text makes it unreadable. Most of the thinking is intermediate hedging ("I should check if this index exists before...") that is less informative than the resulting tool call. | Show only the first 100 characters of each ThinkingBlock as a preview in the live ChatBubble ("Thinking: checking whether index wineventlog..."). Do not include thinking content in the audit log or HEC events. Add a "Show full thinking" expandable in the audit log only if the run resulted in an error (debugging value). |
| Replace SSE with WebSocket now that we have structured events | "WebSocket is bidirectional — we could push and receive on the same connection." | SSE works. The current architecture uses SSE for server→browser push and REST POST for browser→server (answers, cancel, deploy). This separation is intentional (simpler proxy behavior, works with Splunk's HTTP layer, Last-Event-ID replay is native). Switching to WebSocket requires a new protocol adapter, a different auth model, and re-testing all edge cases. No user-facing feature requires WebSocket. | Keep SSE for events. Add richer event types (`tool_start`, `tool_end`, `thinking`) to the existing SSE schema. The bidirectional need (answers) is already served by `/ui/answer/{id}` REST POST. |
| Show raw tool inputs in chat bubbles | "Let me see the full SPL query Claude is running." | Full SPL queries can be 200-500 characters. Displaying them raw in 120px chat bubbles creates horizontal overflow, unreadable truncation, and exposes internal implementation details (base search IDs, chain names) that are meaningless to users. | Show a human-readable label derived from the tool name and key input field: "Testing SPL query on index=wineventlog" (extract `index=X` from the query). Full inputs are in the expandable audit log for users who want to inspect. |
| Parallel pipeline DAG (fork/join) | "If Optimizer and Viz Tuner don't depend on each other, run them in parallel." | The existing pipeline is sequential because each stage transforms the dashboard JSON and the next stage reads that output. Optimizer changes data source IDs that Viz Tuner reads. Viz Tuner changes option structures that Theme Builder reads. True parallelism requires a merge/diff step that adds complexity without demonstrated time savings (stages are fast, LLM API latency dominates). | Keep the sequential DAG. Use Agent SDK session resumption to reduce cold-start time instead. The perceived speedup from parallel stages is smaller than eliminating the 1-3s subprocess startup. |
| Per-tool approval dialogs in the browser | "Let me approve each file write before it happens — security." | The existing `AskUserQuestion` mechanism handles high-level user decisions ("which theme?", "deploy to which app?"). Per-tool approval for every Read/Write/Bash call (potentially 30-50 per workflow) would require a new modal for each operation, creating an approval fatigue experience that slows down a workflow users want to be fast and autonomous. | Use `PreToolUse` hooks for server-side validation (block writes outside `apps/` directory, block Bash commands that don't match known patterns). Surface these as warning events in the audit log, not browser approval dialogs. |

---

## SSE Event Schema (v2.0)

The v2.0 schema extends the existing event types. Existing consumers of `progress`, `tool_use`,
`question`, `heartbeat`, `complete`, and `error` continue to work without changes.

### Existing Events (unchanged shape)

```typescript
// Already handled by useWorkflowSSE — no changes needed on the React side

type ProgressEvent = {
  id: number
  type: 'progress'
  session_id: string
  ts: number          // Unix timestamp (float)
  step: string        // Pipeline stage name e.g. "Builder"
  message: string     // Agent narrative text
}

type ToolUseEvent = {
  id: number
  type: 'tool_use'    // DEPRECATED in v2.0 — replaced by tool_start/tool_end
  session_id: string
  ts: number
  step: string
  tool: string        // Tool name e.g. "Read", "Bash"
  input: string       // Truncated tool input string (200 chars)
}

type QuestionEvent = {
  id: number
  type: 'question'
  session_id: string
  ts: number
  tool_use_id: string
  questions: Array<{
    question: string
    header: string
    multiSelect: boolean
    options: Array<{ label: string; description?: string }>
  }>
}

type HeartbeatEvent = {
  id: number
  type: 'heartbeat'
  session_id: string
  ts: number
}

type CompleteEvent = {
  id: number
  type: 'complete'
  session_id: string
  ts: number
  step: string | null
  output_files: string[]
  result: string       // Agent's final result text
}

type ErrorEvent = {
  id: number
  type: 'error'
  session_id: string
  ts: number
  step: string | null
  message: string
}
```

### New Events (v2.0 additions)

```typescript
// Emitted by PreToolUse hook — fired before every tool execution
type ToolStartEvent = {
  id: number
  type: 'tool_start'
  session_id: string
  ts: number
  step: string          // Pipeline stage name (from parent_tool_use_id registry)
  tool_use_id: string   // Correlates with matching tool_end event
  tool: string          // Exact SDK tool name: "Read", "Write", "Edit", "Bash", "Glob",
                        //   "Grep", "WebSearch", "WebFetch", "AskUserQuestion", "Agent",
                        //   "mcp__splunk-mcp__run_query" etc.
  label: string         // Human-readable summary: "Reading apps/.../foo.json"
                        // or "Running: python3 validate-dashboard.py"
  input_summary: dict   // Relevant input fields (not full input):
                        //   Read: { file_path: string }
                        //   Bash: { command: string (first 80 chars) }
                        //   WebSearch: { query: string }
                        //   mcp__*__run_query: { search: string (first 80 chars) }
}

// Emitted by PostToolUse hook — fired after every tool completes
type ToolEndEvent = {
  id: number
  type: 'tool_end'
  session_id: string
  ts: number
  step: string
  tool_use_id: string   // Matches the tool_start event
  tool: string
  duration_ms: number   // PostToolUse ts - PreToolUse ts
  is_error: boolean     // True if tool returned an error result
  result_summary: string // First 120 chars of tool result, or error message
}

// Emitted by PreToolUse hook when tool_name == "Agent" (subagent dispatch)
type AgentStartEvent = {
  id: number
  type: 'agent_start'
  session_id: string
  ts: number
  step: string               // Pipeline stage name
  agent_tool_use_id: string  // tool_use_id of the Agent tool call
  agent_name: string         // e.g. "Dashboard Builder", "Theme Builder"
}

// Emitted by SubagentStop hook
type AgentCompleteEvent = {
  id: number
  type: 'agent_complete'
  session_id: string
  ts: number
  step: string
  agent_tool_use_id: string
  agent_name: string
  duration_ms: number
}

// Emitted when AssistantMessage contains a ThinkingBlock
type ThinkingEvent = {
  id: number
  type: 'thinking'
  session_id: string
  ts: number
  step: string
  preview: string    // First 100 chars of ThinkingBlock.thinking
                     // Truncated with "..." if longer
}
```

### Event Type → UI Component Mapping

| SSE Event Type | Pipeline DAG | Chat Bubble | Audit Log | Log Terminal |
|----------------|-------------|------------|----------|-------------|
| `progress` | Step → running | Shows message text | progress entry | [agent] message |
| `tool_start` (new) | Step stays running | Shows `label` field | tool entry with icon | [agent] [tool] label |
| `tool_end` (new) | No change | Clears if no pending tools | Updates entry with duration badge | — |
| `agent_start` (new) | Node activates (icon spin) | "Starting [agent_name]..." | agent_start entry | [system] agent started |
| `agent_complete` (new) | Node → complete | "Done" flash | agent_complete entry | [system] agent done |
| `thinking` (new) | No change | Shows italic "Thinking: [preview]..." | — (too noisy) | — |
| `question` | Pause indicator | "Needs input" | question entry | [system] question |
| `heartbeat` | No change | No change | — | — |
| `complete` | All done state | — | — | [system] complete |
| `error` | Node → error | Error text | error entry | [system] error |

---

## Pipeline DAG Changes Required

### Current State (v1.5)
The DAG has 6 hardcoded nodes (Builder, Optimizer, Viz Tuner, Theme Builder, Validator, Deploy).
Step status is driven by heuristic detection in `useWorkflowSSE`. Chat bubbles show the last
`progress` or `tool_use` event message for the running node.

### v2.0 Changes

**1. ChatBubble gets tool icon badges**

The `ChatBubble` component currently renders plain text. With `tool_start` events, it can show:
```
┌─────────────────────────┐
│ 🔨 Builder              │
│                         │
│  [📄] Reading schema    │
│  reference.md...        │
└─────────────────────────┘
```

A small icon (Lucide `FileText` for Read, `Terminal` for Bash, `Globe` for WebSearch,
`Database` for MCP queries) precedes the `label` text. The icon disappears when `tool_end`
arrives and the bubble reverts to narrative text.

**2. Thinking indicator replaces blank wait**

When a `thinking` event arrives with no concurrent `tool_start`, the bubble shows:
```
┌─────────────────────────┐
│ 🏗️ Builder              │
│                         │
│  ✨ Thinking: checking  │
│  whether wineventlog    │
│  index exists...        │
└─────────────────────────┘
```

Use italic text and a `Loader2` icon (not the spinner — avoid visual conflict with node's
running spinner). Fade out on next `progress` or `tool_start` event.

**3. Step transitions are event-driven (no auto-complete heuristic)**

`useWorkflowSSE` currently infers step-complete by detecting when a *different* step starts
(PIP-03 auto-complete). With `agent_complete` events, step transitions are explicit:

```
agent_start { step: "Builder" } → Builder node: running
agent_complete { step: "Builder" } → Builder node: complete
agent_start { step: "Optimizer" } → Optimizer node: running
```

The PIP-03 fallback auto-complete logic remains as a safety net for cases where
`agent_complete` is not emitted (e.g., Validator and Deploy which run as Bash tools, not
subagents). For those stages, `tool_end` with the script name pattern drives completion.

**4. Audit log entry types extended**

`AgentLogEntry` gains new entry types:

```typescript
export interface AgentLogEntry {
  ts: number
  type: 'progress' | 'tool_use' | 'tool_start' | 'tool_end' | 'thinking'
  message: string
  tool?: string           // For tool_start/tool_end entries
  duration_ms?: number    // For tool_end entries
  is_error?: boolean      // For tool_end entries that had errors
}
```

Audit log rendering changes:
- `tool_start` entries: tool icon badge + label text (no duration yet)
- `tool_end` entries: update the matching `tool_start` entry in-place (add duration badge,
  red tint if `is_error`) — requires correlating by `tool_use_id`
- `thinking` entries: not shown in audit log (reserved for live bubble only)

---

## Gateway Backend Changes Required

### New: `_run_agent_sdk_task` (replaces `_run_agent_task`)

```python
async def _run_agent_sdk_task(session: SessionInfo, project_root: str) -> None:
    """
    Agent SDK lifecycle for one workflow session.

    Replaces _run_agent_task (subprocess). Iterates the SDK message stream,
    routes typed messages to SSE events, and handles Q&A suspension.
    """
    from claude_agent_sdk import query, ClaudeAgentOptions, AgentDefinition, HookMatcher

    # Build AgentDefinition for each Ninja pipeline agent from markdown files
    agents = _load_ninja_agents(project_root)

    # Subagent-to-step registry: tool_use_id → agent_name (set on SubagentStart)
    subagent_registry: dict[str, str] = {}

    # Tool timing: tool_use_id → start_ts (set on PreToolUse)
    tool_start_times: dict[str, float] = {}

    async def on_pre_tool(input_data, tool_use_id, context):
        """PreToolUse hook — fires before every tool execution."""
        tool_name = input_data.get("tool_name", "")
        tool_input = input_data.get("tool_input", {})

        # Resolve pipeline stage for this tool call
        parent_id = input_data.get("parent_tool_use_id")
        step = subagent_registry.get(parent_id, session.current_step or "system")

        tool_start_times[tool_use_id] = time.time()

        if tool_name == "AskUserQuestion":
            # Handled specially — pause, wait for answer
            session.status = WorkflowStatus.PAUSED_FOR_QUESTION
            session.pending_question = {
                "tool_use_id": tool_use_id,
                "questions": tool_input.get("questions", []),
            }
            session.qa_event.clear()
            await _enqueue_event(session, "question", {
                "tool_use_id": tool_use_id,
                "questions": tool_input.get("questions", []),
            })
            await session.qa_event.wait()
        elif tool_name in ("Agent", "Task"):
            # Subagent dispatch — emit agent_start, register in registry
            agent_name = tool_input.get("subagent_type", tool_input.get("agent_type", "unknown"))
            mapped_step = SUBAGENT_TO_STEP.get(agent_name, agent_name)
            subagent_registry[tool_use_id] = mapped_step
            session.current_step = mapped_step
            await _enqueue_event(session, "agent_start", {
                "step": mapped_step,
                "agent_tool_use_id": tool_use_id,
                "agent_name": agent_name,
            })
        else:
            # Regular tool — emit tool_start
            label = _make_tool_label(tool_name, tool_input)
            await _enqueue_event(session, "tool_start", {
                "step": step,
                "tool_use_id": tool_use_id,
                "tool": tool_name,
                "label": label,
                "input_summary": _extract_input_summary(tool_name, tool_input),
            })

        return {}

    async def on_post_tool(input_data, tool_use_id, context):
        """PostToolUse hook — fires after each tool completes."""
        tool_name = input_data.get("tool_name", "")
        tool_output = input_data.get("tool_output", "")
        parent_id = input_data.get("parent_tool_use_id")
        step = subagent_registry.get(parent_id, session.current_step or "system")

        start_ts = tool_start_times.pop(tool_use_id, time.time())
        duration_ms = int((time.time() - start_ts) * 1000)

        if tool_name not in ("Agent", "Task", "AskUserQuestion"):
            await _enqueue_event(session, "tool_end", {
                "step": step,
                "tool_use_id": tool_use_id,
                "tool": tool_name,
                "duration_ms": duration_ms,
                "is_error": False,
                "result_summary": str(tool_output)[:120],
            })

        # Script-based step detection (Validator, Deploy run as Bash, not subagents)
        if tool_name == "Bash":
            cmd = str(input_data.get("tool_input", {}).get("command", ""))
            for pattern, stage_name in SCRIPT_TO_STEP.items():
                if pattern in cmd:
                    session.current_step = stage_name
                    break

        return {}

    async def on_subagent_stop(input_data, tool_use_id, context):
        """SubagentStop hook — fires when a subagent completes."""
        agent_id = input_data.get("agent_id", "")
        step = subagent_registry.get(tool_use_id, session.current_step or "system")
        await _enqueue_event(session, "agent_complete", {
            "step": step,
            "agent_tool_use_id": tool_use_id,
            "agent_name": step,
            "duration_ms": 0,  # TODO: calculate from agent_start ts
        })
        return {}

    options = ClaudeAgentOptions(
        setting_sources=["project"],  # loads CLAUDE.md, .claude/agents/, slash commands
        allowed_tools=["Read", "Write", "Edit", "Bash", "Glob", "Grep",
                       "WebSearch", "WebFetch", "AskUserQuestion", "Agent"],
        agents=agents,
        permission_mode="acceptEdits",
        hooks={
            "PreToolUse": [HookMatcher(hooks=[on_pre_tool])],
            "PostToolUse": [HookMatcher(hooks=[on_post_tool])],
            "SubagentStop": [HookMatcher(hooks=[on_subagent_stop])],
        },
    )

    try:
        async for message in query(
            prompt=f"/{session.command} {session.arguments}",
            options=options,
            cwd=project_root,
        ):
            await _route_sdk_message(message, session)

    except asyncio.CancelledError:
        session.status = WorkflowStatus.CANCELLED
        await _enqueue_event(session, "error", {"message": "cancelled"})
    except Exception as exc:
        session.status = WorkflowStatus.ERROR
        session.error_message = str(exc)
        await _enqueue_event(session, "error", {"message": str(exc)})
    finally:
        _cleanup(session)
```

### New: `_route_sdk_message` (replaces `_route_stream_json_line`)

```python
async def _route_sdk_message(message: Any, session: SessionInfo) -> None:
    """Route one SDK message to the appropriate SSE event type."""
    from claude_agent_sdk import AssistantMessage, ResultMessage, SystemMessage
    from claude_agent_sdk import TextBlock, ThinkingBlock, ToolUseBlock

    if isinstance(message, AssistantMessage):
        for block in message.content:
            if isinstance(block, TextBlock) and block.text:
                await _enqueue_event(session, "progress", {
                    "step": session.current_step,
                    "message": block.text,
                })
            elif isinstance(block, ThinkingBlock) and block.thinking:
                preview = block.thinking[:100]
                if len(block.thinking) > 100:
                    preview += "..."
                await _enqueue_event(session, "thinking", {
                    "step": session.current_step,
                    "preview": preview,
                })
            # ToolUseBlock and ToolResultBlock are handled by hooks (PreToolUse/PostToolUse)

    elif isinstance(message, ResultMessage):
        if message.is_error:
            session.status = WorkflowStatus.ERROR
            session.error_message = message.result or "Agent reported an error"
            await _enqueue_event(session, "error", {
                "message": session.error_message,
                "step": session.current_step,
            })
        else:
            from re import findall
            session.output_files = findall(
                r"apps/[^\s]+/dashboards/[^\s]+\.(?:json|xml)", message.result or ""
            )
            session.status = WorkflowStatus.COMPLETE
            await _enqueue_event(session, "complete", {
                "output_files": session.output_files,
                "result": message.result or "",
                "step": session.current_step,
            })
            # Emit token usage to HEC (richer than before: per-model breakdown)
            if message.usage and _hec_writer is not None:
                await _emit_token_usage_hec(session, message)
```

---

## Feature Dependencies

```
tool_start event
    └──requires──> PreToolUse hook registration in _run_agent_sdk_task
    └──requires──> _make_tool_label() helper (new utility function)
    └──feeds──> ChatBubble tool icon display (new behavior in existing component)
    └──feeds──> AuditLog tool_start entries (new AgentLogEntry.type value)
    └──feeds──> HEC tool_start events for Activity dashboard

tool_end event
    └──requires──> PostToolUse hook + tool_start_times dict
    └──correlates with tool_start via tool_use_id
    └──feeds──> AuditLog in-place duration update
    └──feeds──> HEC tool_end events (duration_ms field)

agent_start event
    └──requires──> PreToolUse hook detecting tool_name == "Agent"
    └──feeds──> PipelineDAG step transition (replaces heuristic auto-complete)
    └──feeds──> subagent_registry for parent_tool_use_id tracking

agent_complete event
    └──requires──> SubagentStop hook
    └──feeds──> PipelineDAG step → complete transition (explicit, not inferred)
    └──requires──> agent_start (for duration calculation)

thinking event
    └──requires──> _route_sdk_message detecting ThinkingBlock
    └──feeds──> ChatBubble ThinkingIndicator component (new)
    └──requires──> extended thinking enabled in model options

per_tool_use_id tracking (subagent_registry)
    └──eliminates──> SUBAGENT_TO_STEP dictionary keyword lookup
    └──eliminates──> SCRIPT_TO_STEP partial replacement (kept for Bash scripts only)
    └──eliminates──> text-scan step detection in _route_stream_json_line
    └──makes accurate──> all "step" fields in SSE events

ThinkingIndicator component (new React component)
    └──requires──> thinking SSE event type in useWorkflowSSE
    └──renders in──> ChatBubble when type == 'thinking' and no active tool_start
    └──conflicts with──> tool icon display (only one shown at a time, tool_start takes priority)
```

### Dependency Notes

- **`parent_tool_use_id` is the architectural key.** Every SSE event's `step` field becomes
  accurate because we track `{tool_use_id: agent_name}` in `subagent_registry`. All new
  features (tool_start, tool_end, agent_start, agent_complete) depend on this registry
  being populated before the `step` field can be set correctly.

- **Hooks fire in the `asyncio` event loop.** Because `on_pre_tool` and `on_post_tool` are
  async functions and `_enqueue_event` is async, they fit naturally into the existing asyncio
  architecture. No thread-to-asyncio bridges needed (unlike some external hook implementations).

- **Q&A suspension changes from stdin injection to generator suspension.** The current
  `inject_answer()` writes a JSON line to the subprocess's stdin pipe. With the Agent SDK,
  the `PreToolUse` hook for `AskUserQuestion` must suspend the async generator and wait.
  The `qa_event: asyncio.Event` pattern from `SessionInfo` is reused — the hook awaits the
  event, the `inject_answer()` REST handler sets the event with the answer. The answer is then
  returned from the hook as `hookSpecificOutput.updatedInput` to be passed back to the tool.

- **`thinking` event requires extended thinking to be enabled.** ThinkingBlock content is only
  emitted when the model uses extended thinking (Claude claude-sonnet-4-6 3.7 with `thinking` budget
  token). If the model does not use extended thinking, the `thinking` SSE event is never emitted
  and the ThinkingIndicator never renders. This is graceful degradation — the indicator is
  additive, not required.

- **`AuditLog` tool_start/tool_end correlation.** Tool entries in the audit log need to be
  updated in-place when `tool_end` arrives (add duration badge). This requires the
  `AgentLogEntry` to store `tool_use_id` so the React store can find and update the entry.
  The current `appendAgentLog` action must be joined by an `updateAgentLogEntry(stepName,
  tool_use_id, updates)` action in `workflowStore`.

---

## MVP Definition

### Launch With (v2.0 Phase 1 — Backend)

The gateway migration must be complete and functionally equivalent before any UI changes land.

- [ ] `_run_agent_sdk_task` — replaces subprocess with Agent SDK `query()` async generator
- [ ] `_route_sdk_message` — typed AssistantMessage/ResultMessage routing (replaces
  `_route_stream_json_line`)
- [ ] `PreToolUse` hook — emits `tool_start` and `agent_start` events, handles
  `AskUserQuestion` Q&A suspension via `qa_event`
- [ ] `PostToolUse` hook — emits `tool_end` with `duration_ms`
- [ ] `SubagentStop` hook — emits `agent_complete`
- [ ] `subagent_registry` — `tool_use_id → step_name` mapping replaces SUBAGENT_TO_STEP
- [ ] `_load_ninja_agents()` — reads `.claude/agents/*.md` as `AgentDefinition` prompts
- [ ] `WorkflowSessionManager.cancel_session()` updated — `aclose()` instead of `process.terminate()`
- [ ] All existing SSE event types preserved (`progress`, `tool_use`, `question`,
  `heartbeat`, `complete`, `error`) — no React changes required for parity

### Launch With (v2.0 Phase 2 — UI Enhancement)

New event types wired into the React frontend.

- [ ] `useWorkflowSSE` extended — handles `tool_start`, `tool_end`, `agent_start`,
  `agent_complete`, `thinking` event types
- [ ] `workflowStore` extended — `AgentLogEntry` gains `tool_use_id`, `duration_ms`;
  new `updateAgentLogEntry` action for tool_end in-place update
- [ ] `ChatBubble` extended — tool icon + label for `tool_start` events; `ThinkingIndicator`
  for `thinking` events; existing text rendering for `progress` events
- [ ] `AuditLog` extended — `tool_start` entries with tool icon; duration badge on `tool_end`
- [ ] `PipelineDAG` updated — `agent_start`/`agent_complete` drive step transitions explicitly
  (PIP-03 auto-complete becomes a fallback, not the primary driver)

### Add After Validation (v2.1)

- [ ] Token usage per pipeline stage in HEC + Activity dashboard "Tokens by Stage" panel
- [ ] Agent SDK session resumption for context caching across sequential runs
- [ ] `ThinkingIndicator` receives first 100-char preview (requires extended thinking enabled)
- [ ] `tool_start` events for MCP tools (mcp__splunk-mcp__run_query) shown with Database icon
  and "Testing SPL: index=X | stats count..." label

### Future Consideration (v2.2+)

- [ ] "Show full thinking" expandable in audit log on error runs — debugging aid
- [ ] Per-stage token cost display in pipeline node tooltips
- [ ] Agent SDK parallel subagent execution (fork/join DAG) — requires architectural redesign
  of the sequential pipeline assumption

---

## Feature Prioritization Matrix

| Feature | User Value | Implementation Cost | Priority |
|---------|------------|---------------------|----------|
| Accurate step detection via parent_tool_use_id | HIGH | LOW | P1 |
| tool_start event (gateway + SSE) | HIGH | MEDIUM | P1 |
| tool_end with duration_ms | MEDIUM | LOW | P1 |
| agent_start / agent_complete events | HIGH | MEDIUM | P1 |
| Q&A suspension via PreToolUse hook | HIGH | MEDIUM | P1 |
| Cancel via generator aclose() | HIGH | LOW | P1 |
| Agent markdown as system prompts | HIGH | LOW | P1 |
| ChatBubble tool icon + label | MEDIUM | LOW | P2 |
| AuditLog duration badges | MEDIUM | LOW | P2 |
| PipelineDAG explicit step transitions | MEDIUM | LOW | P2 |
| thinking event + ThinkingIndicator | MEDIUM | MEDIUM | P2 |
| Per-stage token usage in HEC | LOW | MEDIUM | P2 |
| Session resumption / context cache | MEDIUM | MEDIUM | P3 |
| Full thinking in audit log (error only) | LOW | LOW | P3 |
| Per-stage token cost in node tooltips | LOW | MEDIUM | P3 |

**Priority key:**
- P1: Required for v2.0 — parity with v1.5 + accurate step detection
- P2: Clear UX improvement enabled by Agent SDK, add in v2.0 Phase 2
- P3: Nice to have, defer to v2.1+

---

## Sources

- [Claude Agent SDK overview](https://code.claude.com/docs/en/agent-sdk/overview) — SDK
  capabilities, message types, subagents, hooks; confirmed via WebFetch 2026-04-13
- [Claude Agent SDK Python reference](https://code.claude.com/docs/en/agent-sdk/python) —
  Complete message type definitions: `AssistantMessage`, `ResultMessage`, `SystemMessage`,
  `TaskStartedMessage`, `TaskProgressMessage`, `TaskNotificationMessage`, `StreamEvent`,
  `RateLimitEvent`, content block types; confirmed via WebFetch 2026-04-13
- [Claude Agent SDK Hooks reference](https://code.claude.com/docs/en/agent-sdk/hooks) — Full
  hook event list, `HookMatcher`, callback function signatures, `PreToolUse`/`PostToolUse`
  input shapes, async output for non-blocking logging; confirmed via WebFetch 2026-04-13
- [Claude Agent SDK Subagents](https://code.claude.com/docs/en/agent-sdk/subagents) —
  `parent_tool_use_id` field, `AgentDefinition`, subagent invocation via `"Agent"` tool_name,
  `SubagentStart`/`SubagentStop` hooks; confirmed via WebFetch 2026-04-13
- Direct codebase inspection: `agent-gateway/src/ui/session.py` (subprocess lifecycle,
  `_route_stream_json_line`, keyword heuristics), `workflowStore.ts`, `useWorkflowSSE.ts`,
  `PipelineDAG.tsx`, `AuditLog.tsx`, `ChatBubble.tsx` — confirmed current pain points and
  extension points

---

*Feature research for: Splunk Ninja UI v2.0 Agent SDK Migration*
*Researched: 2026-04-13*

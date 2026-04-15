# Architecture Research

**Domain:** Agent SDK Migration — FastAPI gateway subprocess replacement
**Researched:** 2026-04-13
**Confidence:** HIGH (official SDK docs verified + live source code analysis)

---

## Existing Architecture (What Gets Replaced)

### session.py Subprocess Flow

```
POST /ui/run
    │
    ▼
WorkflowSessionManager.create_session(command, arguments)
    │  asyncio.Lock() enforces single session
    │  asyncio.create_task(_run_agent_task(session, project_root))
    ▼
_run_agent_task()
    │
    │  asyncio.create_subprocess_exec(
    │    "claude", "-p", "/<command> <args>",
    │    "--verbose", "--output-format", "stream-json",
    │    "--dangerously-skip-permissions",
    │    cwd=project_root,
    │    stdout=PIPE, stdin=PIPE, stderr=PIPE
    │  )
    ▼
_stream_with_watchdog(session.process.stdout, timeout=60)
    │  yields decoded lines from stdout
    │  raises asyncio.TimeoutError after 60s silence
    ▼
_route_stream_json_line(data: dict, session)
    │
    ├── data["type"] == "assistant"
    │     content[].type == "text"     → "progress" SSE event
    │                                     keyword scan for step name
    │     content[].type == "tool_use"
    │       tool_name == "AskUserQuestion"
    │         → "question" SSE event
    │         → session.qa_event.clear()
    │         → await session.qa_event.wait()   ← blocks readline loop
    │       other tools → "tool_use" SSE event
    │                      SUBAGENT_TO_STEP lookup for step detection
    │                      SCRIPT_TO_STEP lookup for Bash calls
    │
    └── data["type"] == "result"
          is_error=True  → "error" SSE event
          is_error=False → "complete" SSE event
                           extract output_files with regex

inject_answer(session_id, tool_use_id, answer)
    │  writes tool_result JSON to session.process.stdin
    │  session.qa_event.set()    ← resumes readline loop
    ▼
```

### What Works / What Hurts

| Mechanism | Status | Problem |
|-----------|--------|---------|
| Single-session lifecycle | Works | No changes needed |
| `asyncio.create_task` for background execution | Works | No changes needed |
| `_stream_with_watchdog` | Works but fragile | Raw process I/O management, 60s heuristic timeout |
| `_route_stream_json_line` keyword heuristics | Works but inaccurate | Step detection via text scanning produces false positives |
| `inject_answer` → subprocess stdin write | Works but brittle | Writing raw JSON bytes to stdin is undocumented protocol |
| `session.qa_event` asyncio.Event gate | Works | Replaced by SDK's `can_use_tool` callback suspension |
| `_FILE_PATH_RE` output file extraction | Works | Preserved unchanged |
| HEC dual-write in `_enqueue_event` | Works | Unchanged |

---

## Target Architecture (After Migration)

### SDK Query as Drop-in for Subprocess

```
POST /ui/run
    │
    ▼
WorkflowSessionManager.create_session(command, arguments)   (unchanged interface)
    │  asyncio.create_task(_run_agent_task(session, project_root))
    ▼
_run_agent_task()   (REWRITTEN)
    │
    │  system_prompt = _load_agent_system_prompt(project_root, session.command)
    │  subagents    = _load_subagent_definitions(project_root)
    │  mcp_config   = _load_mcp_config(project_root)
    │
    │  options = ClaudeAgentOptions(
    │    system_prompt=system_prompt,
    │    cwd=project_root,
    │    allowed_tools=["Bash","Read","Write","Edit","Glob","Grep",
    │                   "Agent","AskUserQuestion"],
    │    permission_mode="bypassPermissions",
    │    can_use_tool=_make_qa_handler(session),
    │    hooks={"PreToolUse": [HookMatcher(matcher=None, hooks=[_dummy_hook])]},
    │    agents=subagents,
    │    mcp_servers=mcp_config,
    │  )
    │
    │  async for message in query(
    │      prompt=f"/{session.command} {session.arguments}",
    │      options=options
    │  ):
    ▼
_route_sdk_message(message, session)   (NEW — replaces _route_stream_json_line)
    │
    ├── isinstance(AssistantMessage)
    │     isinstance(TextBlock)   → "progress" SSE event
    │                                step from parent_tool_use_id (not keyword scan)
    │     isinstance(ToolUseBlock)
    │       block.name == "Agent"   → "agent_start" SSE event
    │                                  session.current_step updated from subagent name
    │       other tools             → "tool_start" SSE event
    │                                  session.pending_tools[block.id] = block.name
    │
    ├── isinstance(UserMessage)
    │     isinstance(ToolResultBlock) → "tool_end" SSE event
    │                                    pop from session.pending_tools
    │
    └── isinstance(ResultMessage)
          is_error=True  → "error" SSE event
          is_error=False → "complete" SSE event (enriched: tokens, cost, duration_ms)

_make_qa_handler(session) → async can_use_tool callback
    │  fires when SDK calls AskUserQuestion
    │
    │  session.status = PAUSED_FOR_QUESTION
    │  session.qa_future = asyncio.Future()
    │  _enqueue_event(session, "question", {...})
    │  answer = await session.qa_future    ← blocks SDK loop
    │  session.status = RUNNING
    │  return PermissionResultAllow(updated_input={questions, answers})

inject_answer(session_id, tool_use_id, answer)   (SIMPLIFIED)
    │  session.qa_future.set_result(answer_dict)
    ▼
SDK loop resumes, Claude receives answers
```

---

## Component Mapping: Old → New

### What Gets Deleted

| Old Component | Reason |
|---------------|--------|
| `_stream_with_watchdog()` | SDK manages process I/O and its own timeout |
| `_route_stream_json_line()` | Replaced by `_route_sdk_message()` |
| `session.process: asyncio.subprocess.Process` | No subprocess handle; SDK owns the process |
| `session.qa_event: asyncio.Event` | Replaced by `session.qa_future: asyncio.Future` |
| `SUBAGENT_TO_STEP` keyword dict (heuristic half) | Step detection now uses `parent_tool_use_id` |
| `SCRIPT_TO_STEP` keyword dict | Bash tool calls have `block.name == "Bash"` — no pattern matching needed |
| Raw JSON stdin write in `inject_answer` | Replaced by `session.qa_future.set_result()` |

### What Gets Added to `session.py`

| New Component | Purpose |
|---------------|---------|
| `_route_sdk_message(message, session)` | Routes typed SDK messages to SSE events |
| `_make_qa_handler(session)` | Factory returning `can_use_tool` callback for SDK options |
| `_dummy_hook()` | Required SDK workaround to keep stream open for `can_use_tool` |
| `_load_agent_system_prompt(project_root, command)` | Reads `.claude/agents/*.md` body as system prompt |
| `_load_subagent_definitions(project_root)` | Builds `dict[str, AgentDefinition]` from markdown files |
| `_load_mcp_config(project_root)` | Reads `.mcp.json` for MCP server config |
| `session.qa_future: asyncio.Future | None` | Replaces qa_event for SDK suspension |
| `session.sdk_task: asyncio.Task | None` | Task handle for cancellation |
| `session.pending_tools: dict[str, str]` | Maps `tool_use_id → tool_name` for `tool_end` events |

### What Is Unchanged

| Component | Notes |
|-----------|-------|
| `WorkflowSessionManager` (interface) | `create_session()`, `cancel_session()`, `inject_answer()`, `get_session()`, `get_active_session()`, `get_events_after()` — same signatures |
| `SessionInfo` (most fields) | `session_id`, `command`, `arguments`, `started_at`, `status`, `event_queue`, `event_buffer`, `event_counter`, `pending_question`, `finished_at`, `output_files`, `error_message`, `current_step`, `splunk_user` |
| `_enqueue_event()` | Unchanged — HEC dual-write, event construction, buffering |
| `format_sse()` | Unchanged — RFC 8895 SSE framing |
| `_cleanup()` | Minor: clear `sdk_task` instead of terminating `process` |
| `router.py` | All endpoints unchanged except `/ui/answer` body type evolves |
| `introspect.py` | Unchanged — also extended to extract markdown body for `system_prompt` |
| `interview.py` | Unchanged — direct AsyncAnthropic call |
| `main.py` | Minor: remove `asyncio.subprocess` import; add `claude_agent_sdk` import |

---

## New SSE Event Schema

The SDK provides structured lifecycle events that eliminate heuristic step detection. New event types are added; existing types are preserved for backward compatibility.

### Existing Event Types (Preserved, May Gain Fields)

| Event Type | Shape Change |
|------------|-------------|
| `progress` | Gains `agent: str | null` field — which subagent emitted the text |
| `tool_use` | **Renamed** to `tool_start` (new name); old `tool_use` name kept as alias during transition |
| `question` | Unchanged |
| `complete` | Gains `tokens_in`, `tokens_out`, `cost_usd`, `duration_ms` from `ResultMessage` |
| `error` | Unchanged |
| `heartbeat` | Unchanged |

### New Event Types

```typescript
// agent_start — a named subagent began executing (Agent tool invoked)
{
  id: number,
  type: "agent_start",
  session_id: string,
  ts: number,
  step: string,          // canonical pipeline step name
  agent: string,         // subagent name, e.g. "Dashboard Builder"
  tool_use_id: string,   // Agent tool invocation ID (parent_tool_use_id for child msgs)
}

// agent_complete — a named subagent finished (ToolResultBlock for Agent tool)
{
  id: number,
  type: "agent_complete",
  session_id: string,
  ts: number,
  step: string,
  agent: string,
  tool_use_id: string,
  summary: string,       // first 200 chars of agent result
}

// tool_start — a tool invocation began
{
  id: number,
  type: "tool_start",
  session_id: string,
  ts: number,
  step: string | null,
  tool: string,           // "Bash", "Read", "Write", etc.
  input: string,          // str(block.input)[:200]
  tool_use_id: string,
  parent_tool_use_id: string | null,   // which subagent owns this tool call
}

// tool_end — a tool invocation completed
{
  id: number,
  type: "tool_end",
  session_id: string,
  ts: number,
  step: string | null,
  tool: string,
  tool_use_id: string,
  output: string,         // str(result_content)[:200]
  is_error: boolean,
}
```

### React Frontend Impact

The `useWorkflowSSE` hook must handle the new event types. The PipelineDAG can now transition nodes based on `agent_start` / `agent_complete` events with zero heuristics.

| Old heuristic | New deterministic source |
|---------------|--------------------------|
| `step` keyword in `progress.message` | `agent_start.step` (from `SUBAGENT_TO_STEP[block.input.subagent_type]`) |
| Script name in `tool_use.input` | `tool_start.tool == "Bash"` + `tool_start.step` already set |
| Tool name in `tool_use.tool` | `tool_start.tool` — same field, always accurate |

---

## Key SDK Mechanics (Verified from Official Docs)

### Agent SDK Architecture

The Agent SDK (`claude-agent-sdk`, pip installable) is a programmatic wrapper around the Claude Code CLI — it spawns the CLI internally, not the raw Anthropic Messages API. This means:

- The same `.claude/agents/*.md` agent files the CLI reads are available to the SDK
- `setting_sources=["project"]` tells the SDK to load `.mcp.json`, `CLAUDE.md`, and `.claude/agents/*.md` automatically — this is the path of least resistance
- The SDK emits typed Python objects; the raw subprocess stdout is not accessible to the caller

### can_use_tool + PreToolUse Hook Requirement

**Critical:** In Python, `can_use_tool` requires a `PreToolUse` hook returning `{"continue_": True}` to keep the stream open. Without this hook, the stream closes before the callback fires. This is a confirmed SDK quirk, not optional.

```python
async def _dummy_hook(input_data, tool_use_id, context):
    return {"continue_": True}

options = ClaudeAgentOptions(
    can_use_tool=_qa_handler,
    hooks={"PreToolUse": [HookMatcher(matcher=None, hooks=[_dummy_hook])]},
)
```

### AskUserQuestion Answer Format

When `can_use_tool` is called for `AskUserQuestion`, the `input_data` contains:

```json
{
  "questions": [
    {
      "question": "Which index should I use?",
      "header": "Index",
      "options": [{"label": "main", "description": "Main index"}, ...],
      "multiSelect": false
    }
  ]
}
```

The callback must return `PermissionResultAllow` with:

```python
PermissionResultAllow(updated_input={
    "questions": input_data["questions"],   # pass through original
    "answers": {
        "Which index should I use?": "main",   # question.text → selected label
    }
})
```

This is **different** from the current `inject_answer` which takes a single `answer: str`. The `POST /ui/answer` endpoint body must evolve: `answer: str` → `answers: dict[str, str]`. This is the only breaking change to the REST API.

### Subagent Attribution via parent_tool_use_id

Messages emitted from within a subagent's execution have `message.parent_tool_use_id` set to the `id` of the `Agent` tool_use block that spawned the subagent. This allows:

1. Accurate step attribution: map `parent_tool_use_id → subagent name` via `session.active_agents: dict[str, str]` (key: tool_use_id, value: agent name)
2. Structured `agent_complete` events when a `ToolResultBlock` with `tool_use_id` matching a known Agent invocation arrives in a `UserMessage`

### Agent Definitions from Markdown Files

The programmatic `agents={}` parameter in `ClaudeAgentOptions` accepts `AgentDefinition` objects with `description`, `prompt`, `tools`, and `model`. These map directly to the YAML frontmatter + body of `.claude/agents/*.md` files.

The existing `introspect.py` parser already extracts the frontmatter. It needs a one-line extension to also return the body (everything after the closing `---`):

```python
fm_match = re.match(r"^---\n(.*?)\n---\n(.*)", content, re.DOTALL)
frontmatter_text, body = fm_match.group(1), fm_match.group(2).strip()
```

The `body` becomes `AgentDefinition.prompt`. The markdown `tools:` list in frontmatter (multi-line YAML array) becomes `AgentDefinition.tools`. The `model:` value becomes `AgentDefinition.model`.

**Important:** When `setting_sources=["project"]` is set, the SDK loads `.claude/agents/*.md` files automatically. Programmatically passing `agents={}` takes precedence over filesystem-based agents with the same name. Either approach works — setting_sources is simpler; explicit `agents={}` gives more control.

### Cancellation

The `ClaudeSDKClient.interrupt()` method handles mid-stream cancellation for the stateful client. For the `query()` function (which the migration uses), cancellation is via `asyncio.Task.cancel()`:

```python
# In _run_agent_task: store task reference
session.sdk_task = asyncio.current_task()

# In cancel_session():
if session.sdk_task and not session.sdk_task.done():
    session.sdk_task.cancel()
# Also resolve any pending Q&A future to unblock can_use_tool
if session.qa_future and not session.qa_future.done():
    session.qa_future.cancel()
```

---

## Data Flow: Complete Session Lifecycle

### Happy Path

```
POST /ui/run { command: "dash:studio:create", arguments: "...", splunk_user: "admin" }
    │
    ▼
create_session() → session = SessionInfo(session_id=uuid, ...)
asyncio.create_task(_run_agent_task(session, project_root))
→ returns { session_id, status: "running" }

─── background task ──────────────────────────────────────────────────
_run_agent_task:
  1. Load system_prompt from command → agent markdown mapping
  2. Load subagent definitions from .claude/agents/*.md
  3. Build ClaudeAgentOptions with can_use_tool=_make_qa_handler(session)
  4. call query(prompt="/<command> <args>", options=options)

  SDK emits AssistantMessage { content: [ToolUseBlock(name="Agent", input={subagent_type: "Dashboard Builder", ...})], ... }
    → _route_sdk_message → "agent_start" event { step: "Builder", agent: "Dashboard Builder", tool_use_id: "tu_xxx" }
    → session.current_step = "Builder"
    → session.active_agents["tu_xxx"] = "Dashboard Builder"

  SDK emits AssistantMessage { parent_tool_use_id: "tu_xxx", content: [ToolUseBlock(name="Bash", ...)] }
    → _route_sdk_message → "tool_start" event { step: "Builder", tool: "Bash", tool_use_id: "tu_yyy" }
    → session.pending_tools["tu_yyy"] = "Bash"

  SDK emits UserMessage { content: [ToolResultBlock(tool_use_id: "tu_yyy", content: "...output...")] }
    → _route_sdk_message → "tool_end" event { tool: "Bash", tool_use_id: "tu_yyy", output: "...", is_error: false }
    → pop session.pending_tools["tu_yyy"]

  ... more tool_start/tool_end cycles ...

  SDK emits UserMessage { content: [ToolResultBlock(tool_use_id: "tu_xxx", content: "...agent result...")] }
    → "tu_xxx" found in session.active_agents → "agent_complete" event { step: "Builder", agent: "Dashboard Builder" }
    → pop session.active_agents["tu_xxx"]

  ... more agent_start/agent_complete cycles (Optimizer, Viz Tuner, Theme Builder, Validator) ...

  SDK emits ResultMessage { is_error: false, result: "...", total_cost_usd: 0.12, duration_ms: 45000, usage: {...} }
    → _route_sdk_message → "complete" event { output_files: [...], tokens_in: ..., tokens_out: ..., cost_usd: ..., duration_ms: ... }
    → session.status = COMPLETE

─── client SSE stream ────────────────────────────────────────────────
GET /ui/stream/{session_id}
    event_generator() awaits event_queue.get()
    yields format_sse(event) for each event above
    terminates when event.type == "complete" or "error"
```

### Q&A Suspension/Resume

```
SDK calls AskUserQuestion tool
    │
    ▼
can_use_tool callback fires (inside SDK's async generator, blocks the loop)
    │  session.status = PAUSED_FOR_QUESTION
    │  session.qa_future = asyncio.Future()
    │  await _enqueue_event(session, "question", { questions: [...] })
    │  answer_dict = await session.qa_future     ← SDK loop suspended here
    ▼
SSE "question" event → React UI → question overlay shown

User submits answers
POST /ui/answer/{session_id} { tool_use_id: "...", answers: {"Q?": "Option A"} }
    │
    ▼
inject_answer() → session.qa_future.set_result(answers)

can_use_tool callback resumes
    │  session.status = RUNNING
    │  return PermissionResultAllow(updated_input={ questions, answers })
    ▼
SDK passes answers to Claude → agent loop continues
```

---

## Recommended File Structure After Migration

```
agent-gateway/src/ui/
├── session.py              # REWRITTEN — SDK query, typed event routing
│   ├── WorkflowSessionManager    # unchanged public interface
│   ├── SessionInfo               # process field removed, qa_future/sdk_task/pending_tools added
│   ├── _run_agent_task()         # now calls claude_agent_sdk.query()
│   ├── _route_sdk_message()      # NEW — typed message → SSE event routing
│   ├── _make_qa_handler()        # NEW — factory for can_use_tool callback
│   ├── _dummy_hook()             # NEW — required SDK PreToolUse workaround
│   ├── _load_agent_system_prompt()  # NEW — reads markdown body
│   ├── _load_subagent_definitions() # NEW — builds AgentDefinition dict
│   ├── _load_mcp_config()           # NEW — reads .mcp.json
│   ├── _enqueue_event()          # unchanged
│   ├── format_sse()              # unchanged
│   └── _cleanup()                # minor: clear sdk_task not process
│
├── router.py               # MINOR CHANGE — /ui/answer body type change
├── introspect.py           # MINOR CHANGE — also return markdown body
├── interview.py            # UNCHANGED
└── __init__.py             # UNCHANGED
```

---

## Architectural Patterns

### Pattern 1: asyncio.Future as Q&A Bridge

**What:** Use `asyncio.Future` to bridge the HTTP answer endpoint and the SDK `can_use_tool` async callback. The callback `await`s the future; the route handler resolves it.

**When to use:** Any time the SDK suspends execution waiting for external input. The Future is the correct primitive — it is awaitable, cancellable, and works with asyncio.Task cancellation.

**Trade-offs:** Cleaner than the old `asyncio.Event` + stdin write pattern. The Future is owned by the session and cancelled automatically when `cancel_session()` runs.

### Pattern 2: parent_tool_use_id for Step Attribution

**What:** Build `session.active_agents: dict[str, str]` mapping `Agent tool_use_id → subagent name`. Messages with `parent_tool_use_id` are attributed to the corresponding pipeline step without any text scanning.

**When to use:** Every `_route_sdk_message` call for step attribution. Replace all of `SUBAGENT_TO_STEP` text scanning.

**Trade-offs:** Requires tracking active_agents in session state. More code but 100% accurate — no false positives from an agent mentioning another agent's name in text.

### Pattern 3: setting_sources=["project"] for MCP + Agent Auto-Load

**What:** Set `setting_sources=["project"]` in `ClaudeAgentOptions`. The SDK reads `.mcp.json`, `CLAUDE.md`, and `.claude/agents/*.md` automatically. No manual MCP config loading required.

**When to use:** Simplest integration path. Use when the project-level configuration is already correct and no runtime overrides are needed.

**Trade-offs:** Gives up control over which agent files are loaded. Programmatic `agents={}` overrides filesystem-based agents of the same name — can mix both approaches.

---

## Anti-Patterns

### Anti-Pattern 1: Reusing _route_stream_json_line with SDK Output

**What people do:** Try to parse SDK output as stream-json to avoid rewriting the routing logic.

**Why it's wrong:** The SDK wraps the CLI process; its stdout is not exposed to the caller. The SDK provides typed Python dataclasses via `async for message in query(...)`. There is no stream-json bytestream to parse.

**Do this instead:** Delete `_route_stream_json_line` entirely. Write `_route_sdk_message` that uses `isinstance` checks on typed SDK objects.

### Anti-Pattern 2: Preserving the stdin inject_answer Mechanism

**What people do:** Keep `session.process`, keep `session.qa_event`, and write tool_result JSON to some stdin equivalent.

**Why it's wrong:** The SDK has no user-accessible stdin. The SDK manages its internal process I/O. Attempting to replicate the subprocess stdin protocol against the SDK will corrupt agent state.

**Do this instead:** Use `can_use_tool` callback. It naturally suspends the SDK's agent loop and resumes it when the async coroutine returns `PermissionResultAllow`. Bridge to HTTP via `asyncio.Future`.

### Anti-Pattern 3: Conflating System Prompt with the Slash Command Prompt

**What people do:** `system_prompt=f"/{session.command} {session.arguments}"` — passing the invocation as the system prompt.

**Why it's wrong:** The system prompt sets the agent's identity and rules (loaded from the markdown file). The slash command invocation is the user-turn `prompt` argument. Conflating them means Claude has no persistent instruction set beyond one command.

**Do this instead:** `system_prompt` = markdown file body, `prompt` = `f"/{session.command} {session.arguments}"`.

### Anti-Pattern 4: Skipping the dummy PreToolUse Hook

**What people do:** Set `can_use_tool` without the `PreToolUse` hook, observe that Q&A works in simple test cases, deploy to production.

**Why it's wrong:** The SDK closes the stream before the `can_use_tool` callback fires unless a `PreToolUse` hook with `{"continue_": True}` is registered. This is documented SDK behavior. Omitting it causes intermittent Q&A failures that are hard to reproduce.

**Do this instead:** Always include the dummy hook when using `can_use_tool`:
```python
hooks={"PreToolUse": [HookMatcher(matcher=None, hooks=[_dummy_hook])]}
```

### Anti-Pattern 5: Blocking the FastAPI Event Loop in _run_agent_task

**What people do:** Call `async for message in query(...)` directly in the route handler.

**Why it's wrong:** Dashboard builds take 60-300 seconds. Awaiting completion in the route handler blocks the event loop from servicing SSE events to the client.

**Do this instead:** Preserve the existing `asyncio.create_task(_run_agent_task(...))` pattern. The background task runs concurrently with the SSE generator.

### Anti-Pattern 6: Passing answer as str Instead of dict[str, str]

**What people do:** Keep `AnswerRequest.answer: str` and pass the raw string as a single answer to all questions.

**Why it's wrong:** The SDK's AskUserQuestion `updated_input` must include an `answers: dict` mapping each question's text to the selected option label. A bare string is not valid — the SDK passes it to Claude as-is and Claude will be confused by malformed input.

**Do this instead:** Update `AnswerRequest` to `answers: dict[str, str]` and update the React frontend to POST a dict. The `can_use_tool` callback returns `PermissionResultAllow(updated_input={"questions": [...], "answers": answer_dict})`.

---

## Breaking Changes Summary

| Surface | Old | New | Impact |
|---------|-----|-----|--------|
| `POST /ui/answer` body | `{ tool_use_id: str, answer: str }` | `{ tool_use_id: str, answers: dict[str, str] }` | React QuestionForm must send `answers` dict |
| SSE event type `tool_use` | `{ type: "tool_use", tool: str, input: str, step: str }` | Preserved as alias; new canonical name is `tool_start` | Frontend handles both during transition |
| SSE `complete` event | `{ output_files, result, step }` | Gains `tokens_in, tokens_out, cost_usd, duration_ms` | Additive — frontend ignores unknown fields |
| Session cancellation | `session.process.terminate()` | `session.sdk_task.cancel()` | Internal only — no external API change |

---

## Integration Points

### MCP Configuration

The existing Splunk MCP servers configured in `.mcp.json` at the project root must be available to the SDK. Two options:

1. **Automatic (recommended):** `setting_sources=["project"]` — SDK reads `.mcp.json` automatically. No code change required.
2. **Explicit:** Read `.mcp.json`, pass `mcp_servers=config["mcpServers"]` to `ClaudeAgentOptions`. More control but requires keeping in sync with `.mcp.json`.

### Agent Markdown → AgentDefinition Mapping

The command-to-agent mapping must be defined. The current code uses `SUBAGENT_TO_STEP` to map agent display names to pipeline steps. For the SDK, the `agents={}` dict keys become the subagent names Claude can invoke. These keys must match what the `.claude/commands/dash/studio/*.md` command files instruct Claude to invoke.

The command files reference agent names like "Dashboard Builder", "Dashboard Optimizer", etc. The `agents={}` dict must use these same names as keys:

```python
agents = {
    "Dashboard Builder":   AgentDefinition(prompt=builder_body, tools=[...], model="opus"),
    "Dashboard Optimizer": AgentDefinition(prompt=optimizer_body, tools=[...], model="sonnet"),
    "Dashboard Viz Tuner": AgentDefinition(prompt=tuner_body, tools=[...], model="sonnet"),
    "Theme Builder":       AgentDefinition(prompt=theme_body, tools=[...], model="sonnet"),
    "Dashboard Validator": AgentDefinition(prompt=validator_body, tools=[...]),
    "Dashboard Deploy":    AgentDefinition(prompt=deploy_body, tools=[...]),
}
```

### System Prompt for the Orchestrator Agent

When the user runs `dash:studio:create`, the top-level Claude instance needs a system prompt. The command file (`.claude/commands/dash/studio/create.md`) contains orchestration instructions. Two options:

1. Load `create.md` as the system_prompt — it tells Claude to invoke subagents in the correct order.
2. Load a dedicated orchestrator agent markdown (if one exists or is created).

The existing create.md is the most natural choice for the top-level system prompt since it already describes the full pipeline orchestration.

---

## Sources

- Claude Agent SDK Python reference: https://code.claude.com/docs/en/agent-sdk/python (HIGH confidence)
- Claude Agent SDK overview: https://code.claude.com/docs/en/agent-sdk/overview (HIGH confidence)
- Subagents guide: https://code.claude.com/docs/en/agent-sdk/subagents (HIGH confidence)
- Handle user input / AskUserQuestion: https://code.claude.com/docs/en/agent-sdk/user-input (HIGH confidence)
- claude-agent-sdk-python types.py: https://github.com/anthropics/claude-agent-sdk-python/blob/main/src/claude_agent_sdk/types.py (HIGH confidence)
- claude-agent-sdk-python streaming_mode.py: https://github.com/anthropics/claude-agent-sdk-python/blob/main/examples/streaming_mode.py (HIGH confidence)
- Live source analysis: agent-gateway/src/ui/session.py, router.py, main.py, introspect.py (HIGH confidence)

---
*Architecture research for: v2.0 Agent SDK Migration — replacing CLI subprocess with claude-agent-sdk*
*Researched: 2026-04-13*

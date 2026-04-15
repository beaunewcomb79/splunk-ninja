# Stack Research

**Domain:** Anthropic Agent SDK Migration — replacing Claude CLI subprocess in Python FastAPI gateway
**Researched:** 2026-04-13
**Confidence:** HIGH — verified against installed package (anthropic==0.86.0) and live official docs

---

## Critical Clarification: Two Distinct Agent SDKs

Anthropic ships two separate SDK surfaces. Understanding the difference is the entire decision:

| SDK | pip package | Underneath | Best For |
|-----|------------|------------|----------|
| **Client SDK — Tool Runner** | `anthropic` (already installed 0.86.0) | Direct REST API to `api.anthropic.com` | Custom tool definitions, SSE-level event access, async Python tools |
| **Agent SDK** | `claude-agent-sdk` (separate install) | Wraps Claude Code CLI as subprocess | Reusing built-in Read/Write/Bash/Glob tools without implementing them |

**Recommendation for this project: Client SDK Tool Runner** (`client.beta.messages.tool_runner`) via the existing `anthropic==0.86.0` package.

The Agent SDK (`claude-agent-sdk`) still spawns a CLI subprocess internally — it replaces `subprocess("claude")` with a Python API over the same subprocess. It does NOT eliminate subprocess overhead. It also gives less granular event access (harder to forward individual streaming events to SSE). The Client SDK Tool Runner is a true Python-native async API loop and is already available without installing anything new.

---

## Recommended Stack

### Core Technologies

| Technology | Version | Purpose | Why Recommended |
|------------|---------|---------|-----------------|
| `anthropic` | 0.86.0 (installed) | Client SDK with beta Tool Runner + streaming | Already installed; `beta_async_tool` decorator, `client.beta.messages.tool_runner(stream=True)`, and `BetaAsyncStreamingToolRunner` all confirmed present in 0.86.0 via direct inspection |
| `anthropic.beta_async_tool` | (part of 0.86.0) | Decorator to convert async Python functions into typed tool schemas | Inspects type hints and docstring Args sections automatically — no manual JSON schema dict; `@beta_async_tool` is the async variant; `@beta_tool` for sync |
| `client.beta.messages.tool_runner(stream=True)` | (part of 0.86.0) | Agentic loop: executes tools, manages conversation state | Returns `BetaAsyncStreamingToolRunner` — an async iterable where each turn yields a `BetaAsyncMessageStream`; eliminates the manual `while stop_reason == "tool_use"` loop |
| FastAPI + Uvicorn | 0.100+ / 0.23+ (existing) | ASGI gateway framework | No change required |
| `pathlib.Path.read_text()` | stdlib | Load agent markdown files as system prompts | Plain file read — no SDK magic needed; the file content becomes the `system=` string |
| `asyncio` | stdlib | Task management, queue-based SSE dispatch | Existing `session.py` architecture stays intact; replace `asyncio.create_subprocess_exec` block with runner |

### Supporting Libraries

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `anthropic[mcp]` | 0.86.0 (optional) | MCP integration helpers (`async_mcp_tool`) for in-process MCP client connections | Install when connecting to Splunk MCP via the helper API; requires `pip install mcp` separately; Python 3.10+ (gateway is 3.11 — compatible) |
| `claude-agent-sdk` | latest (not installed) | Alternative — Claude Code as a library with built-in Read/Write/Bash/Glob | Only if you want to reuse built-in file/shell tools without implementing them as Python functions. Not recommended here — subprocess overhead remains, less SSE control |

### Development Tools

| Tool | Purpose | Notes |
|------|---------|-------|
| `ANTHROPIC_LOG=debug` | Full stack traces when tools throw exceptions | SDK routes to Python `logging` module — integrates with existing `logging.basicConfig` in gateway |
| `pytest-asyncio` | Test async tool functions and runner loops | Already in `pyproject.toml` as dev dependency |

---

## Key API Patterns (Verified Against anthropic 0.86.0)

### 1. Tool Definition with `@beta_async_tool`

```python
from anthropic import beta_async_tool
from pathlib import Path
import asyncio

@beta_async_tool
async def read_file(path: str) -> str:
    """Read a file from the project directory.

    Args:
        path: Absolute or project-relative file path to read.
    """
    return Path(path).read_text(encoding="utf-8")


@beta_async_tool
async def run_bash(command: str, description: str = "") -> str:
    """Execute a shell command in the project root.

    Args:
        command: The bash command to run.
        description: Human-readable label for SSE progress events.
    """
    proc = await asyncio.create_subprocess_shell(
        command,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        cwd=project_root,
    )
    stdout, _ = await proc.communicate()
    return stdout.decode("utf-8", errors="replace")


@beta_async_tool
async def splunk_query(spl: str, earliest: str = "-15m", latest: str = "now") -> str:
    """Run a Splunk SPL search and return results as JSON.

    Args:
        spl: The SPL search string.
        earliest: Earliest time bound (default -15m).
        latest: Latest time bound (default now).
    """
    results = await splunk_client.run_query(spl, earliest=earliest, latest=latest)
    return json.dumps(results)
```

The decorator inspects type hints (`str`, `int`, etc.) and the docstring Args section to generate a JSON schema. No manual `input_schema` dict needed.

### 2. System Prompt from Markdown File

```python
from pathlib import Path

def load_system_prompt(agent_name: str, project_root: str) -> str:
    """Load agent markdown file as system prompt.

    Preserves the self-learning loop: when /fix-studio-dashboard updates
    the markdown files, the next run picks up the changes automatically.
    """
    agents_dir = Path(project_root) / ".claude" / "agents"
    path = agents_dir / f"{agent_name}.md"
    return path.read_text(encoding="utf-8")

# Usage:
system_prompt = load_system_prompt("dashboard-builder", project_root)
```

No SDK magic — plain file read. The markdown content becomes the `system=` string. This preserves the existing self-learning loop (the `/fix` command updates agent markdown files; next run picks up the changes).

### 3. Async Tool Runner with Streaming (Core Replacement for subprocess)

```python
from anthropic import AsyncAnthropic

client = AsyncAnthropic(api_key=settings.anthropic.api_key)

system_prompt = load_system_prompt("dashboard-builder", project_root)

runner = client.beta.messages.tool_runner(
    model="claude-opus-4-6",
    max_tokens=8096,
    system=system_prompt,
    tools=[read_file, run_bash, splunk_query, write_file],
    messages=[{"role": "user", "content": user_prompt}],
    stream=True,  # returns BetaAsyncStreamingToolRunner
)

# runner is an async iterable of BetaAsyncMessageStream (one per tool loop turn)
async for message_stream in runner:
    # message_stream is a BetaAsyncMessageStream for this turn
    async for event in message_stream:
        # Forward raw streaming events to SSE queue
        await _process_streaming_event(event, session)
    # get accumulated message for turn-level introspection
    message = await message_stream.get_final_message()

# Get final accumulated message after all turns:
final_message = runner.until_done()
```

### 4. Structured Lifecycle Events from Streaming

This replaces the current regex-based keyword heuristics in `_route_stream_json_line`:

```python
from anthropic.types.beta import (
    BetaRawContentBlockStartEvent,
    BetaRawContentBlockDeltaEvent,
    BetaRawMessageStartEvent,
    BetaRawMessageStopEvent,
)

async def _process_streaming_event(event, session: SessionInfo) -> None:
    if not hasattr(event, "type"):
        return

    if event.type == "content_block_start":
        block = event.content_block
        if block.type == "tool_use":
            # Real structured tool_start — no keyword guessing
            step = _tool_name_to_step(block.name)
            if step:
                session.current_step = step
            await _enqueue_event(session, "tool_start", {
                "tool": block.name,
                "tool_use_id": block.id,
                "step": session.current_step,
            })
        elif block.type == "text":
            pass  # text deltas come via content_block_delta

    elif event.type == "content_block_delta":
        delta = event.delta
        if delta.type == "text_delta":
            await _enqueue_event(session, "progress", {
                "message": delta.text,
                "step": session.current_step,
            })
        elif delta.type == "input_json_delta":
            # Tool input is being streamed — optional: forward for live tool previews
            pass

    elif event.type == "message_stop":
        # Turn complete — check stop_reason on final message
        pass
```

### 5. MCP Server Integration

The Client SDK's `tool_runner` accepts **URL-type** MCP servers only (HTTP/SSE endpoints). The existing `.mcp.json` uses `npx mcp-remote` as a stdio proxy to Splunk REST. Two options:

**Option A — Pre-launch mcp-remote proxy, connect via URL:**
```python
from anthropic.types.beta import BetaRequestMCPServerURLDefinitionParam

mcp_servers = [
    BetaRequestMCPServerURLDefinitionParam(
        name="splunk",
        type="url",
        url="http://localhost:3100/sse",   # pre-launched mcp-remote HTTP endpoint
        authorization_token=None,          # proxy handles auth
    )
]

runner = client.beta.messages.tool_runner(
    model="claude-opus-4-6",
    max_tokens=8096,
    system=system_prompt,
    tools=[read_file, run_bash],           # local Python tools
    mcp_servers=mcp_servers,              # MCP tools (server-side)
    messages=[{"role": "user", "content": prompt}],
    stream=True,
)
```

**Option B — Implement Splunk queries directly as `@beta_async_tool` functions (recommended):**
Skip MCP entirely for Splunk access. The gateway already has `SplunkClient` — wrap its methods as tools directly:

```python
@beta_async_tool
async def splunk_run_query(spl: str, earliest: str = "-15m") -> str:
    """Run a Splunk SPL query and return JSON results.

    Args:
        spl: The SPL search to execute.
        earliest: Earliest time bound in Splunk time format.
    """
    results = await splunk_client.run_query(spl, earliest=earliest)
    return json.dumps(results, indent=2)
```

Option B is simpler (no proxy process to manage), faster (no serialization overhead), and uses the existing `SplunkClient` that's already authenticated and wired into the gateway.

### 6. Cancel / Abort Pattern

```python
# In SessionInfo, replace asyncio.subprocess.Process with a runner reference:
@dataclass
class SessionInfo:
    ...
    runner: Any | None = None  # BetaAsyncStreamingToolRunner
    _runner_task: asyncio.Task | None = None

# In cancel_session:
async def cancel_session(session_id: str) -> None:
    session = self.get_session(session_id)
    if session and session._runner_task:
        session._runner_task.cancel()
        try:
            await session._runner_task
        except asyncio.CancelledError:
            pass
    session.status = WorkflowStatus.CANCELLED
    await _enqueue_event(session, "error", {"message": "cancelled"})
```

### 7. Model Configuration

Update `settings.anthropic.model` from legacy values to current IDs:

```python
# In config.py — replace whatever is current:
class AnthropicConfig(BaseSettings):
    api_key: str = Field(..., env="ANTHROPIC_API_KEY")
    model: str = Field(default="claude-opus-4-6", env="ANTHROPIC_MODEL")
    #                          ^^^^^^^^^^^^^^^^^ was likely claude-3-5-sonnet-20241022
```

---

## Installation

```bash
# No new packages required — anthropic 0.86.0 has all needed APIs.
# Update pyproject.toml version floor:
# Change: "anthropic>=0.40" → "anthropic>=0.86"

# OPTIONAL: MCP helpers (not required for Option B above)
pip install "anthropic[mcp]"   # also installs 'mcp' package; Python 3.10+ only

# NOT recommended (subprocess overhead remains):
# pip install claude-agent-sdk
```

Update `pyproject.toml`:
```toml
dependencies = [
    "anthropic>=0.86",  # was >=0.40; tool_runner confirmed present in 0.86.0
    ...
]
```

---

## Current Model IDs (Verified April 2026)

| Model API ID | Use Case | Context | Cost |
|--------------|----------|---------|------|
| `claude-opus-4-6` | Complex agentic tasks, dashboard building (recommended default) | 1M tokens | $5 / $25 per MTok in/out |
| `claude-sonnet-4-6` | Balance of speed and intelligence, per-agent use | 1M tokens | $3 / $15 per MTok in/out |
| `claude-haiku-4-5-20251001` | Fast lightweight tasks (interview endpoint) | 200k tokens | $1 / $5 per MTok in/out |

All three support tool use, streaming, and extended thinking. The old IDs (`claude-3-5-sonnet-20241022`, `claude-3-opus-20240229`) are deprecated — `claude-3-haiku-20240307` retires April 19, 2026.

---

## Alternatives Considered

| Recommended | Alternative | When to Use Alternative |
|-------------|-------------|-------------------------|
| `@beta_async_tool` + `tool_runner` (Client SDK) | `claude-agent-sdk` `query()` (Agent SDK) | Only if you want built-in Read/Write/Bash/Glob without implementing them. Subprocess overhead remains; less SSE control. |
| `tool_runner(stream=True)` | Manual tool loop (`while stop_reason == "tool_use"`) | When you need human-in-the-loop approval gates mid-turn (the runner does not support pausing mid-turn for user input without custom wrapper) |
| Implement Splunk queries as `@beta_async_tool` functions (Option B) | URL-based MCP via `mcp_servers=` (Option A) | Option A when you want to reuse the exact same Splunk MCP tool signatures that the CLI agents currently use, or when the MCP server is already running and proxied |
| `asyncio.Task.cancel()` for abort | `process.terminate()` (current) | Current approach no longer applies — no subprocess |

---

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| `claude-agent-sdk` `query()` for the main workflow runner | Still spawns CLI subprocess internally — same problem as current architecture, different Python API surface | `anthropic.beta_async_tool` + `client.beta.messages.tool_runner(stream=True)` |
| `@beta_tool` (sync decorator) | Gateway is fully async; sync tools block the uvicorn event loop | `@beta_async_tool` for all tool definitions |
| `client.messages.create(stream=True)` (non-beta) | Not the beta namespace — does not have `tool_runner`; you'd implement the loop manually | `client.beta.messages.tool_runner(stream=True)` |
| Deprecated model IDs (`claude-3-5-sonnet-20241022`, `claude-3-haiku-20240307`) | Deprecated as of 2025-2026; `claude-3-haiku-20240307` retires April 19, 2026 | `claude-opus-4-6`, `claude-sonnet-4-6`, `claude-haiku-4-5-20251001` |
| Stdio-type MCP servers in Client SDK `tool_runner` | `mcp_servers=` parameter only accepts `BetaRequestMCPServerURLDefinitionParam` (type="url") — confirmed in source | Pre-launch mcp-remote as HTTP proxy (Option A) or implement tools directly in Python (Option B, recommended) |
| `runner.until_done()` for streaming SSE | Blocks until all turns complete — defeats SSE streaming | Iterate `async for message_stream in runner:` and `async for event in message_stream:` |

---

## Version Compatibility

| Package | Version | Notes |
|---------|---------|-------|
| `anthropic` | 0.86.0 | `beta_async_tool`, `beta.messages.tool_runner`, `BetaAsyncStreamingToolRunner`, `BetaRequestMCPServerURLDefinitionParam` confirmed present via package inspection |
| `anthropic[mcp]` | 0.86.0 | Requires `pip install mcp` (separate); Python 3.10+ — gateway is 3.11, compatible |
| Python | 3.11 (gateway) | `asyncio.wait_for` used in existing code (memory note: `asyncio.timeout` available in 3.11 but wait_for is safe for 3.9 compat if ever needed) |
| FastAPI | 0.100+ | No compatibility issues with anthropic beta APIs |
| `claude-agent-sdk` | latest | Requires Python 3.10+; separate install; NOT recommended for this migration |

---

## Sources

- Official Anthropic docs (live, April 2026): [Tool Runner](https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-runner) — `@beta_tool`/`@beta_async_tool` decorator, `tool_runner()` usage, streaming pattern with `stream=True`, `BetaAsyncStreamingToolRunner` iteration — HIGH confidence
- Official Anthropic docs (live, April 2026): [Define Tools / Implement Tool Use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/implement-tool-use) — tool schema format, `input_examples`, `tool_choice` options — HIGH confidence
- Official Anthropic docs (live, April 2026): [Models Overview](https://platform.claude.com/docs/en/about-claude/models/overview) — current model API IDs (`claude-opus-4-6`, `claude-sonnet-4-6`, `claude-haiku-4-5-20251001`) and deprecation dates — HIGH confidence
- Official Claude Agent SDK docs (live, April 2026): [Agent SDK Overview](https://code.claude.com/docs/en/agent-sdk/overview) — `claude-agent-sdk` package details, `query()` / `ClaudeAgentOptions`, confirms subprocess internals, MCP server config for Agent SDK — HIGH confidence
- Official Claude Agent SDK docs (live, April 2026): [Python API Reference](https://code.claude.com/docs/en/agent-sdk/python) — `ClaudeAgentOptions` fields, message types, session management — HIGH confidence
- Direct package inspection: `anthropic==0.86.0` installed at `/home/ec2-user/.local/lib/python3.9/site-packages/anthropic/` — confirmed `beta_async_tool`, `beta.messages.tool_runner` signature, `BetaAsyncStreamingToolRunner`, `BetaAsyncToolRunner`, `BetaRequestMCPServerURLDefinitionParam` (URL-only, no stdio) — HIGH confidence
- Project source: `agent-gateway/src/ui/session.py` — current subprocess architecture, event types, `SessionInfo` dataclass — used to define replacement patterns

---

*Stack research for: v2.0 Agent SDK Migration — replacing Claude CLI subprocess with Anthropic Client SDK Tool Runner*
*Researched: 2026-04-13*

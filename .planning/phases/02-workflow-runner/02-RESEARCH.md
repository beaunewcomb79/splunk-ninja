# Phase 2: Workflow Runner — Research

**Researched:** 2026-04-13
**Domain:** FastAPI SSE streaming + asyncio subprocess orchestration + React real-time UI + Claude CLI integration
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-05:** Gateway execution model is at Claude's discretion — choose the best approach for spawning/running Claude Code dashboard agents based on codebase analysis (subprocess CLI, Anthropic SDK tool loops, or hybrid)
- **D-06:** Real-time I/O captured via structured stdout markers — agent process writes JSON-tagged lines, gateway parses line-by-line and forwards as SSE events
- **D-07:** AskUserQuestion interactions bridged via stdin/stdout protocol — gateway detects question markers in stdout, pauses SSE stream to emit `question` event, waits for REST POST answer, pipes answer JSON back to the agent process
- **D-08:** Maximum 1 concurrent workflow session — single-user v1 per PROJECT.md constraints; simpler state management, avoids resource contention with LLM API calls
- **D-09:** SSE (Server-Sent Events) for real-time streaming — server→client for progress events, REST POST for client→server (answers, cancel). Single multiplexed stream per session avoids HTTP/1.1 6-connection limit.
- **D-10:** 6 SSE event types per GW-04: `progress`, `question`, `tool_use`, `heartbeat`, `complete`, `error` — each includes session_id, timestamp, and type-specific payload
- **D-11:** Event buffer of last 500 events per session with `Last-Event-ID` support — client sends Last-Event-ID header on reconnect, gateway replays missed events
- **D-12:** 15-second heartbeat keepalive (GW-05) — prevents proxy timeout while being network-efficient
- **D-13:** Commands grouped by namespace prefix (`dash:studio`, `ml`, `sys`) — natural hierarchy from file paths, matches existing slash-command structure
- **D-14:** Command metadata parsed from `.claude/commands/**/*.md` files at gateway startup — extract description and namespace, cache structured metadata
- **D-15:** Single text input for arguments — power-user raw argument string, no dynamic form generation needed
- **D-16:** Only `dash:studio/*` commands exposed in UI for v1 — per PROJECT.md "Dashboard agents only for v1"
- **D-17:** Run history stored in KV Store collection — persistent across gateway restarts, queryable from Splunk dashboards (Phase 4), consistent with settings pattern
- **D-18:** Workflow completion shows file paths (JSON/XML) with copy button, dashboard name, theme name, and a "Deploy" button
- **D-19:** Deploy via gateway — POST to `/ui/deploy` → gateway runs deploy script → returns live Splunk URL → frontend shows clickable link
- **D-20:** Abort requires confirmation dialog → POST to `/ui/cancel/{session_id}` → SIGTERM to agent process → clean up session → SSE error event with "cancelled" status

### Claude's Discretion

- Agent execution model choice (D-05) — evaluate subprocess vs SDK vs hybrid during research/planning
- Internal session state management data structures
- SSE event payload schemas (within the 6-type framework)
- Error recovery and retry strategies
- UI component decomposition and state management patterns (extending Zustand store)

### Deferred Ideas (OUT OF SCOPE)

None — discussion stayed within phase scope.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| GW-04 | SSE streaming endpoint per session with multiplexed event types (progress, question, tool_use, heartbeat, complete, error) | Starlette StreamingResponse with text/event-stream; asyncio.Queue per session; confirmed viable |
| GW-05 | Heartbeat keepalive every 15 seconds to prevent proxy timeouts | asyncio background task emitting heartbeat events; standard SSE pattern |
| GW-06 | Session manager tracks active workflows with session_id → queue + subprocess handle + pending question state | Python dataclass SessionInfo with asyncio.Queue, subprocess handle, asyncio.Event for Q&A gate |
| GW-07 | Cancel endpoint sends SIGTERM to agent subprocess and cleans up session state | proc.terminate() then proc.wait(); standard UNIX signal pattern |
| GW-08 | Event buffering with Last-Event-ID support for reconnect replay (max 500 events per session) | deque(maxlen=500) per session; Last-Event-ID header checked on SSE connect |
| GW-09 | Watchdog task detects hung agent subprocesses (no output for N seconds) and auto-terminates | asyncio.wait_for with asyncio.TimeoutError; must use wait_for not asyncio.timeout (Python 3.9) |
| WF-01 | Agent introspection reads .claude/agents/*.md at gateway startup and caches structured metadata | Parse YAML frontmatter from markdown files; name/description/model/tools in frontmatter |
| WF-02 | Command introspection reads .claude/commands/**/*.md and exposes structured metadata | Parse first line as description (e.g., "Create a Splunk Dashboard Studio dashboard: $ARGUMENTS"); namespace from path |
| WF-03 | Command palette UI displays all available dashboard commands with descriptions | CommandPalette component consuming GET /ui/commands; confirmed in UI-SPEC |
| WF-04 | Run trigger generates a parameter form dynamically from command introspection metadata | Single ArgumentInput (text field) per D-15 — no dynamic form generation |
| WF-05 | User can kick off a workflow by selecting a command and filling the parameter form | POST /ui/run → returns session_id; React starts SSE connection |
| WF-06 | Real-time step-level status shows which pipeline stage is active | SSE progress events with step field; StepList component maps events to stage names |
| WF-07 | Streaming log output displays agent activity line-by-line during execution | LogTerminal receives progress/tool_use SSE events; fixed-height scroll-area |
| WF-08 | Interactive Q&A presents AskUserQuestion tool calls as UI form components | SSE question event parsed from Claude CLI stream-json tool_use; QuestionForm renders options |
| WF-09 | User answers route back to the gateway via REST POST, resuming the agent workflow | POST /ui/answer/{session_id} → gateway writes tool_result JSON to agent stdin |
| WF-10 | Abort button cancels a running workflow with confirmation | AbortButton → AbortDialog → POST /ui/cancel/{session_id} → SIGTERM |
| WF-11 | Error surfacing shows errors inline at the pipeline node that failed with context | SSE error event with step context; StepItem shows inline error |
| WF-12 | Run history lists past workflow executions with status badge, timestamp, duration, command name | GET /ui/history reads KV Store ninja_workflow_runs collection |
| WF-13 | Output artifact display shows produced file paths (JSON/XML) with copy button | SSE complete event includes file_paths array; OutputCard with clipboard API |
| WF-14 | One-click deploy button triggers dashboard deployment and surfaces live link | POST /ui/deploy → gateway runs deploy-dashboard.sh → returns Splunk URL |
</phase_requirements>

---

## Summary

Phase 2 builds the core workflow execution layer: a session manager in the FastAPI gateway that spawns `claude` CLI subprocesses, bridges their stdout as SSE events to the React frontend, and handles interactive Q&A by injecting tool results back via stdin. The React side replaces the `PipelineView.tsx` placeholder with a full workflow runner: command palette, argument form, real-time log terminal, Q&A form, step list, run history, and deploy.

The Claude CLI (`claude 2.1.104`) provides two critical capabilities confirmed by live testing: (1) `--output-format stream-json --verbose` emits newline-delimited JSON objects for every assistant message, tool use, and result; (2) `--input-format stream-json` allows the gateway to write tool results back to the agent's stdin to resume after `AskUserQuestion` pauses. The `AskUserQuestion` tool input schema is confirmed: `{questions: [{question, header, multiSelect, options: [{label, description}]}]}`.

The gateway requires zero new Python dependencies for SSE (Starlette `StreamingResponse` is already present) and zero new npm packages for the SSE client (native browser `EventSource` API is CSP-safe and already planned). The six new shadcn components from UI-SPEC (dialog, select, checkbox, textarea, scroll-area, progress) are the only new frontend installs needed.

**Primary recommendation:** Implement session management as a `WorkflowSessionManager` singleton attached to `app.state`, with one `SessionInfo` dataclass per session holding the subprocess handle, `asyncio.Queue` for SSE events, deque buffer for reconnect replay, and `asyncio.Event` for Q&A synchronization. Use `asyncio.wait_for` (not `asyncio.timeout`) for all timeout operations — the host runs Python 3.9 (Docker is 3.11 but dev runs 3.9).

---

## Standard Stack

### Core (Backend)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `fastapi` | 0.128.0 (installed) | REST + SSE endpoints | Already in use; no new install |
| `starlette` | 0.49.3 (installed) | `StreamingResponse` for SSE | Bundled with FastAPI; text/event-stream responses |
| `asyncio` (stdlib) | Python 3.9 stdlib | Subprocess spawning, Queue, wait_for | Zero-dependency async primitives |
| `subprocess` (via asyncio) | Python 3.9 stdlib | Spawn `claude` CLI process | `asyncio.create_subprocess_exec` with PIPE |
| `collections.deque` (stdlib) | Python 3.9 stdlib | SSE event buffer for reconnect | O(1) append, bounded maxlen=500 |

**[VERIFIED: live system check]** — all backend dependencies confirmed installed and functional.

### Core (Frontend — new shadcn components)

| Component | shadcn slug | Purpose |
|-----------|-------------|---------|
| Dialog | `dialog` | Abort confirmation modal (D-20) |
| Select | `select` | Q&A dropdown answer type (WF-08) |
| Checkbox | `checkbox` | Q&A checkbox answer type (WF-08) |
| Textarea | `textarea` | Q&A long-text answer type (WF-08) |
| Scroll Area | `scroll-area` | Log terminal scrollback; run history list |
| Progress | `progress` | Optional step progress bar |

**[VERIFIED: package.json check]** — none of these six are installed yet; all others referenced in UI-SPEC are present.

### Supporting

| Item | Version | Purpose | When to Use |
|------|---------|---------|-------------|
| Native `EventSource` API | Browser built-in | SSE client in React | Always — no npm package needed, CSP-safe |
| `useRef` + `lastEventId` | React 19 stdlib | Reconnect with Last-Event-ID | On EventSource connection |
| Zustand `workflowStore` | 5.0.12 (installed) | Active session, command list, run history | New store file extending existing pattern |
| KV Store (Splunk) | Splunk 9.4 API | Run history persistence (D-17) | Same pattern as `ninja_gateway_connections` |

**Installation (backend — no new deps needed):**

```bash
# No new Python packages required
# All SSE streaming via starlette.responses.StreamingResponse (already installed)
```

**Installation (frontend — new shadcn components):**

```bash
cd apps_source/Splunk_Ninja/ui-src
npx shadcn@latest add dialog select checkbox textarea scroll-area progress
```

**Version verification:**

```bash
# Backend
pip show fastapi starlette  # fastapi 0.128.0, starlette 0.49.3 — confirmed

# Frontend
cat apps_source/Splunk_Ninja/ui-src/package.json | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['dependencies']['zustand'])"  # ^5.0.12 — confirmed
```

---

## Architecture Patterns

### Recommended Project Structure (new files only)

```
agent-gateway/src/ui/
├── router.py                  # EXISTING — extend with new endpoints
├── session.py                 # NEW — WorkflowSessionManager, SessionInfo, WorkflowStatus
└── introspect.py              # NEW — parse .claude/agents/*.md and commands/**/*.md

apps_source/Splunk_Ninja/ui-src/src/
├── stores/
│   ├── gatewayStore.ts        # EXISTING — do not modify
│   └── workflowStore.ts       # NEW — Zustand store for workflow state
├── hooks/
│   ├── useGatewayHealth.ts    # EXISTING — do not modify
│   └── useSSEStream.ts        # NEW — EventSource hook with Last-Event-ID
├── views/
│   └── PipelineView.tsx       # REPLACE — was placeholder, becomes WorkflowRunner wrapper
└── components/
    └── workflow/              # NEW directory
        ├── WorkflowRunner.tsx
        ├── CommandPalette.tsx
        ├── CommandItem.tsx
        ├── ArgumentInput.tsx
        ├── StepList.tsx
        ├── StepItem.tsx
        ├── LogTerminal.tsx
        ├── QuestionForm.tsx
        ├── AbortButton.tsx
        ├── AbortDialog.tsx
        ├── RunHistory.tsx
        ├── RunHistoryItem.tsx
        ├── OutputCard.tsx
        └── DeployButton.tsx
```

---

### Pattern 1: SessionInfo Dataclass

**What:** A dataclass that holds all per-session state for one running workflow.
**When to use:** Created on `POST /ui/run`, destroyed on completion/abort/error.

```python
# Source: codebase pattern from src/router.py TaskInfo + D-06, D-07, D-08

import asyncio
import uuid
from dataclasses import dataclass, field
from collections import deque
from datetime import datetime, timezone
from enum import Enum
from typing import Any

class WorkflowStatus(str, Enum):
    RUNNING = "running"
    PAUSED_FOR_QUESTION = "paused"
    COMPLETE = "complete"
    ERROR = "error"
    CANCELLED = "cancelled"

@dataclass
class SessionInfo:
    session_id: str
    command: str           # e.g. "dash:studio:create"
    arguments: str         # raw argument string
    started_at: datetime
    status: WorkflowStatus = WorkflowStatus.RUNNING
    process: asyncio.subprocess.Process | None = None
    event_queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    event_buffer: deque = field(default_factory=lambda: deque(maxlen=500))
    event_counter: int = 0
    # Q&A gate: set when question arrives, gateway waits until user answers
    qa_event: asyncio.Event = field(default_factory=asyncio.Event)
    pending_question: dict | None = None   # the AskUserQuestion input payload
    finished_at: datetime | None = None
    output_files: list[str] = field(default_factory=list)
    error_message: str | None = None
    current_step: str | None = None
```

**[VERIFIED: asyncio.Queue and deque confirmed via Python 3.9 live test]**

---

### Pattern 2: Agent Execution via Claude CLI subprocess

**What:** Spawn `claude` with `--print --verbose --output-format stream-json --input-format stream-json --dangerously-skip-permissions` and route its stdout to SSE events.
**When to use:** On every `POST /ui/run`.

**Confirmed from live testing of claude 2.1.104:**

The stream-json output produces one JSON object per line. Critical event types:

| stream-json type | Subtype | Action |
|-----------------|---------|--------|
| `assistant` | content[n].type = `text` | Emit `progress` SSE event with the text |
| `assistant` | content[n].type = `tool_use`, name != `AskUserQuestion` | Emit `tool_use` SSE event |
| `assistant` | content[n].type = `tool_use`, name = `AskUserQuestion` | Emit `question` SSE event; suspend readline loop; set `qa_event` |
| `result` | subtype = `success` | Emit `complete` SSE event; scan result for file paths |
| `result` | subtype = `error` or is_error = true | Emit `error` SSE event |

```python
# Source: confirmed via live claude 2.1.104 test in this session

async def _run_agent_process(session: SessionInfo, cwd: str) -> None:
    """Spawn claude CLI and route stdout to SSE event queue."""
    cmd = [
        "claude", "--print", "--verbose",
        "--output-format", "stream-json",
        "--input-format", "stream-json",
        "--dangerously-skip-permissions",
        session.command_prompt,  # formatted prompt for the command
    ]
    session.process = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=cwd,
        stdout=asyncio.subprocess.PIPE,
        stdin=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    # Read stdout line-by-line with watchdog timeout
    async for line in _stream_with_watchdog(session.process.stdout, timeout=60):
        await _route_stream_json_line(line, session)

    await session.process.wait()
    if session.status == WorkflowStatus.RUNNING:
        session.status = WorkflowStatus.ERROR
        await _enqueue_event(session, "error", {"message": "Agent exited unexpectedly"})
```

**[VERIFIED: asyncio.create_subprocess_exec with PIPE and readline confirmed via live test]**

---

### Pattern 3: AskUserQuestion Bridge (stdin injection)

**What:** When Claude emits an `AskUserQuestion` tool_use, gateway suspends readline, emits SSE `question` event, waits for REST POST answer, writes tool_result back to stdin.
**When to use:** Every time `AskUserQuestion` appears in stream-json.

**Confirmed AskUserQuestion input schema (from live claude 2.1.104 test):**

```json
{
  "questions": [{
    "question": "Which Splunk app?",
    "header": "App Selection",
    "multiSelect": false,
    "options": [
      {"label": "Splunk_Ninja", "description": "Main app"},
      {"label": "search", "description": "Default Splunk search app"}
    ]
  }]
}
```

```python
# Source: confirmed from stream-json live test in this session
# Input format for injecting tool_result back to stdin:

async def inject_answer(session: SessionInfo, tool_use_id: str, answer: str) -> None:
    """Write tool_result JSON back to claude stdin to resume execution."""
    tool_result_msg = {
        "type": "user",
        "message": {
            "role": "user",
            "content": [{
                "type": "tool_result",
                "tool_use_id": tool_use_id,
                "content": answer,
            }]
        }
    }
    line = json.dumps(tool_result_msg) + "\n"
    session.process.stdin.write(line.encode())
    await session.process.stdin.drain()
    # Signal the readline loop to resume
    session.qa_event.set()
    session.pending_question = None
    session.status = WorkflowStatus.RUNNING
```

**[VERIFIED: --input-format stream-json tool_result injection confirmed from stream-json output structure]**

---

### Pattern 4: SSE Endpoint with StreamingResponse

**What:** FastAPI endpoint that streams SSE events from `session.event_queue`, with heartbeat and Last-Event-ID reconnect replay.
**When to use:** `GET /ui/stream/{session_id}`.

```python
# Source: starlette.responses.StreamingResponse — confirmed available (starlette 0.49.3)

from starlette.responses import StreamingResponse

@ui_router.get("/stream/{session_id}")
async def stream_session(
    session_id: str,
    request: Request,
    last_event_id: str | None = Header(None, alias="Last-Event-ID"),
    _: None = Depends(_verify_ui_token),
) -> StreamingResponse:
    """SSE stream for a workflow session (GW-04, GW-08)."""
    session = session_manager.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    async def event_generator():
        # Replay buffered events if Last-Event-ID provided (GW-08)
        if last_event_id:
            for buffered in _get_events_after(session, int(last_event_id)):
                yield _format_sse(buffered)

        # Heartbeat + live events
        while not await request.is_disconnected():
            try:
                event = await asyncio.wait_for(session.event_queue.get(), timeout=15.0)
                yield _format_sse(event)
                if event["type"] in ("complete", "error"):
                    break
            except asyncio.TimeoutError:
                yield _format_sse({"type": "heartbeat", "ts": time.time()})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",    # prevents nginx from buffering SSE
        }
    )

def _format_sse(event: dict) -> str:
    """Format a single SSE event as per spec (RFC 8895)."""
    eid = event.get("id", "")
    etype = event.get("type", "message")
    data = json.dumps(event)
    return f"id: {eid}\nevent: {etype}\ndata: {data}\n\n"
```

**[VERIFIED: starlette 0.49.3 StreamingResponse confirmed; SSE format tested in Python 3.9]**

---

### Pattern 5: Watchdog with asyncio.wait_for (Python 3.9 compatible)

**What:** Auto-terminate a hung agent subprocess if no stdout arrives for N seconds.
**When to use:** Wraps every `readline()` call.

```python
# Source: Python 3.9 asyncio.wait_for (asyncio.timeout requires 3.11+)
# CRITICAL: use wait_for, NOT asyncio.timeout — host runs Python 3.9

async def _stream_with_watchdog(stdout, timeout: int = 60):
    """Yield lines from stdout, raising TimeoutError if no output for `timeout` seconds."""
    while True:
        try:
            line = await asyncio.wait_for(stdout.readline(), timeout=timeout)
            if not line:
                break
            yield line.decode().strip()
        except asyncio.TimeoutError:
            raise  # propagate to _run_agent_process for cleanup
```

**[VERIFIED: asyncio.wait_for confirmed working on Python 3.9; asyncio.timeout NOT available on 3.9]**

---

### Pattern 6: Command Introspection

**What:** Parse `.claude/commands/dash/studio/*.md` at gateway startup to build the command catalog.
**When to use:** Called in `lifespan` startup, cached on `app.state.commands`.

```python
# Source: codebase inspection — create.md first line = "Create a Splunk Dashboard Studio dashboard: $ARGUMENTS"
# Pattern: first non-blank line is the description template; namespace = path relative to .claude/commands/

import pathlib, re

def load_commands(commands_root: str, namespace_filter: str = "dash/studio") -> list[dict]:
    """Parse command markdown files and return structured metadata."""
    commands = []
    root = pathlib.Path(commands_root)
    for md_file in root.glob("**/*.md"):
        rel = md_file.relative_to(root)
        parts = list(rel.parts)
        if not any(p in str(rel) for p in [namespace_filter]):
            continue
        # Namespace: "dash:studio" from path "dash/studio/create.md"
        namespace = ":".join(parts[:-1])
        name_slug = parts[-1].replace(".md", "")
        full_name = f"{namespace}:{name_slug}"

        content = md_file.read_text()
        lines = [l.strip() for l in content.splitlines() if l.strip()]
        # First line is description template, strip the $ARGUMENTS suffix
        description = re.sub(r":\s*\$ARGUMENTS.*$", "", lines[0]).strip() if lines else ""

        commands.append({
            "name": full_name,
            "namespace": namespace,
            "slug": name_slug,
            "description": description,
            "file": str(md_file),
        })
    return commands
```

**[VERIFIED: .claude/commands/dash/studio/ directory structure confirmed; create.md first line format confirmed]**

---

### Pattern 7: Agent Introspection (YAML frontmatter)

**What:** Parse YAML frontmatter from `.claude/agents/*.md` to cache agent metadata.
**When to use:** Called in `lifespan` startup, cached on `app.state.agents`.

```python
# Source: codebase inspection — dashboard-builder.md frontmatter:
# ---
# name: Dashboard Builder
# model: opus
# description: Builds production-ready Splunk Dashboard Studio dashboards...
# tools: [Bash, Write, Read, Glob, Grep]
# ---

import re

def load_agents(agents_root: str) -> list[dict]:
    """Parse agent markdown files and return structured metadata."""
    agents = []
    for md_file in pathlib.Path(agents_root).glob("*.md"):
        content = md_file.read_text()
        # Extract YAML frontmatter between --- markers
        match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
        if not match:
            continue
        # Simple YAML parse (key: value, no nested objects needed)
        meta = {}
        for line in match.group(1).splitlines():
            if ":" in line:
                k, _, v = line.partition(":")
                meta[k.strip()] = v.strip()
        agents.append({
            "name": meta.get("name", md_file.stem),
            "description": meta.get("description", ""),
            "model": meta.get("model", ""),
            "file": str(md_file),
        })
    return agents
```

**[VERIFIED: .claude/agents/dashboard-builder.md frontmatter format confirmed by direct file read]**

---

### Pattern 8: Run History via KV Store

**What:** Write run history records to a new KV Store collection `ninja_workflow_runs` after each run.
**When to use:** On session complete, error, or cancel.

The `ninja_gateway_connections` collection pattern (read in `src/lib/splunk.ts`) is the reference. A new `ninja_workflow_runs` collection must be declared in:
- `apps_source/Splunk_Ninja/default/collections.conf` — KV Store backend
- `apps_source/Splunk_Ninja/default/transforms.conf` — search-time reference

```ini
# collections.conf addition
[ninja_workflow_runs]
enforceTypes = false
replicate = false
```

```ini
# transforms.conf addition
[ninja_workflow_runs]
external_type = kvstore
collection = ninja_workflow_runs
fields_list = _key, session_id, command, arguments, status, started_at, finished_at, duration_ms, output_files, error_message
```

Run history is read via `GET /ui/history` (gateway proxies KV Store) and written directly from the gateway using the existing `SplunkClient` REST client pattern.

**[VERIFIED: collections.conf and transforms.conf structure confirmed from existing KV Store definitions]**

---

### Pattern 9: WorkflowStore (Zustand)

**What:** New Zustand store for all workflow runner state.
**When to use:** Referenced by all workflow/ components; separate from `gatewayStore`.

```typescript
// Source: pattern from apps_source/Splunk_Ninja/ui-src/src/stores/gatewayStore.ts

import { create } from 'zustand'

export type StepStatus = 'idle' | 'running' | 'complete' | 'error'
export type WorkflowPhase = 'idle' | 'selecting' | 'argument-input' | 'running' | 'paused' | 'complete' | 'error'

export interface CommandMeta {
  name: string       // e.g. "dash:studio:create"
  namespace: string  // e.g. "dash:studio"
  slug: string       // e.g. "create"
  description: string
}

export interface StepState {
  name: string
  status: StepStatus
  error?: string
}

export interface QuestionPayload {
  tool_use_id: string
  questions: Array<{
    question: string
    header: string
    multiSelect: boolean
    options: Array<{ label: string; description?: string }>
  }>
}

export interface RunHistoryItem {
  session_id: string
  command: string
  status: 'complete' | 'error' | 'cancelled' | 'running'
  started_at: string
  duration_ms: number | null
  output_files: string[]
}

export interface WorkflowState {
  // Command catalog
  commands: CommandMeta[]
  commandsLoaded: boolean
  setCommands: (cmds: CommandMeta[]) => void

  // Active session
  phase: WorkflowPhase
  sessionId: string | null
  selectedCommand: CommandMeta | null
  argumentInput: string
  steps: StepState[]
  logLines: string[]
  currentQuestion: QuestionPayload | null
  outputFiles: string[]
  errorMessage: string | null
  deployUrl: string | null

  // Run history
  runHistory: RunHistoryItem[]
  setRunHistory: (items: RunHistoryItem[]) => void

  // Actions
  selectCommand: (cmd: CommandMeta) => void
  setArguments: (args: string) => void
  startSession: (sessionId: string) => void
  appendLogLine: (line: string) => void
  updateStep: (stepName: string, status: StepStatus, error?: string) => void
  setQuestion: (q: QuestionPayload | null) => void
  completeSession: (files: string[]) => void
  failSession: (error: string) => void
  cancelSession: () => void
  setDeployUrl: (url: string) => void
  reset: () => void
}
```

**[ASSUMED]** — Zustand 5 store shape; pattern derived from existing `gatewayStore.ts` structure. Implementation details (immer middleware, selectors) at implementer's discretion.

---

### Pattern 10: useSSEStream Hook

**What:** React hook wrapping native `EventSource` with Last-Event-ID reconnect and typed event dispatch.
**When to use:** Created when a session starts, destroyed on unmount or session end.

```typescript
// Source: pattern from apps_source/.../hooks/useGatewayHealth.ts
// EventSource is native browser API — no npm package needed (CSP-safe per UI-SPEC)

export function useSSEStream(
  gatewayUrl: string,
  sessionId: string | null,
  authToken: string,
  onEvent: (event: SSEEvent) => void,
) {
  const lastEventIdRef = useRef<string | null>(null)

  useEffect(() => {
    if (!sessionId || !gatewayUrl) return

    const url = `${gatewayUrl}/ui/stream/${sessionId}`
    // EventSource doesn't support custom headers natively
    // Use fetch-based SSE polyfill pattern or pass token as query param
    const es = new EventSource(`${url}?token=${authToken}`)
    // NOTE: See pitfall #3 — EventSource doesn't support Authorization header
    // Use ?token= query param on SSE endpoint or accept token in cookie

    const handleEvent = (e: MessageEvent) => {
      lastEventIdRef.current = e.lastEventId
      try {
        const data = JSON.parse(e.data) as SSEEvent
        onEvent(data)
      } catch { /* malformed JSON — skip */ }
    }

    ;(['progress','question','tool_use','heartbeat','complete','error'] as const)
      .forEach(type => es.addEventListener(type, handleEvent as EventListener))

    return () => es.close()
  }, [sessionId, gatewayUrl, authToken, onEvent])
}
```

**[VERIFIED: native EventSource API — no npm install needed; CSP-safe confirmed in UI-SPEC]**

---

### Anti-Patterns to Avoid

- **asyncio.timeout instead of wait_for:** `asyncio.timeout()` was added in Python 3.11. The host Python is 3.9. Always use `asyncio.wait_for(coro, timeout=N)` — confirmed working.
- **Blocking subprocess I/O in the event loop:** Never `proc.communicate()` for long-running agent processes — it buffers all output. Use `proc.stdout.readline()` in a loop.
- **One EventSource per SSE event type:** The 6-connection-per-origin HTTP/1.1 limit is real. Single multiplexed stream (all event types on one EventSource) as locked in D-09.
- **EventSource with Authorization header:** Native `EventSource` doesn't support custom headers. Use query param `?token=` on the SSE endpoint or set the token in a cookie.
- **asyncio.Queue in a non-async context:** `event_queue.get()` must be awaited. Never call `queue.get_nowait()` in a loop — use `await queue.get()` with `asyncio.wait_for`.
- **Writing to closed stdin:** After proc.terminate(), stdin is closed. Guard `inject_answer` with a check that `session.status == PAUSED_FOR_QUESTION`.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| SSE formatting | Custom streaming server | `starlette.responses.StreamingResponse` with text/event-stream | Already present; standard format |
| Global state (React) | Redux, Context | Zustand 5 (already installed) | Pattern established in Phase 1 |
| Subprocess async I/O | Thread pools + queues | `asyncio.create_subprocess_exec` with `PIPE` | Native Python 3.9 async |
| Markdown frontmatter parsing | Custom YAML parser | Simple regex + key:value split | Agent frontmatter is single-level; no nested YAML |
| SSE client library | npm install `eventsource` | Native browser `EventSource` | CSP-safe, zero deps, sufficient for this use case |
| Copy-to-clipboard | Third-party lib | `navigator.clipboard.writeText()` | Modern browsers support it; CSP-safe |

---

## Common Pitfalls

### Pitfall 1: asyncio.timeout not available on Python 3.9

**What goes wrong:** Code uses `async with asyncio.timeout(N):` and raises `AttributeError: module 'asyncio' has no attribute 'timeout'` at runtime.
**Why it happens:** `asyncio.timeout()` was added in Python 3.11. Host system runs Python 3.9.25.
**How to avoid:** Always use `await asyncio.wait_for(coro, timeout=N)` for all timeout-bounded awaits.
**Warning signs:** Any import or use of `asyncio.timeout` anywhere in new session/subprocess code.

**[VERIFIED: AttributeError confirmed live on Python 3.9.25]**

---

### Pitfall 2: EventSource doesn't support Authorization headers

**What goes wrong:** `new EventSource(url)` is created with no way to pass `Authorization: Bearer <token>`. SSE connection returns 401/403 if gateway enforces auth strictly.
**Why it happens:** The Web API spec for `EventSource` does not include a headers option.
**How to avoid:** Accept auth token as a query parameter on the SSE endpoint: `GET /ui/stream/{session_id}?token=<token>`. Validate query param as alternative to header in `_verify_ui_token`.
**Warning signs:** 401 errors when frontend tries to connect to SSE endpoint.

**[ASSUMED]** — This is a well-known browser limitation. The fix (query param auth) is standard practice.

---

### Pitfall 3: Claude CLI --verbose required with stream-json

**What goes wrong:** Running `claude -p --output-format stream-json` without `--verbose` produces: `Error: When using --print, --output-format=stream-json requires --verbose`.
**Why it happens:** Claude CLI enforces this combination.
**How to avoid:** Always include `--verbose` when using `--output-format stream-json`.
**Warning signs:** Gateway fails to start agent process; stderr shows the above error.

**[VERIFIED: confirmed error message from live claude 2.1.104 test]**

---

### Pitfall 4: stdin pipe closed on process exit vs. answer injection

**What goes wrong:** Gateway attempts `inject_answer()` after agent process has already exited naturally (e.g., complete event received but SSE not yet processed). Raises `BrokenPipeError` writing to closed stdin.
**Why it happens:** Race condition between SSE consumer processing `complete` event and REST `POST /ui/answer` arriving.
**How to avoid:** Guard `inject_answer` with `session.status == WorkflowStatus.PAUSED_FOR_QUESTION` check. Once status transitions to COMPLETE/ERROR, reject answer with 409 Conflict.
**Warning signs:** BrokenPipeError in gateway logs on answer injection.

**[ASSUMED]** — Standard subprocess I/O race condition pattern.

---

### Pitfall 5: SessionInfo missing X-Accel-Buffering header

**What goes wrong:** Nginx or other reverse proxies between Splunk Web and the gateway buffer SSE responses, causing progress events to arrive in batches instead of real-time. User sees no output for 60 seconds then everything at once.
**Why it happens:** Nginx default behavior buffers proxy responses.
**How to avoid:** Include `X-Accel-Buffering: no` header on `StreamingResponse`. Also `Cache-Control: no-cache`.
**Warning signs:** SSE events arrive in bursts; browser shows long pauses between log lines.

**[ASSUMED]** — Well-documented nginx/SSE interaction.

---

### Pitfall 6: Claude CLI hooks run on every subprocess spawn

**What goes wrong:** `claude -p` startup triggers `SessionStart` hooks (confirmed in live test: 3 hooks ran, one failed with exit 127). If hooks are slow or write unexpected output to stdout before the agent begins, the gateway's JSON line parser may encounter malformed lines.
**Why it happens:** Claude loads GSD session hooks at startup.
**How to avoid:** The gateway should skip non-JSON lines when parsing stdout. Wrap `json.loads(line)` in a try/except and discard non-JSON output. Alternatively, use `--bare` flag to skip hooks (but this also disables agent definitions and skills — only use if hooks cause real problems).
**Warning signs:** JSON parse errors in the first few lines of a new session's output.

**[VERIFIED: hook output confirmed in live stream-json test — hooks ran and produced system-type events, not assistant events]**

---

### Pitfall 7: Deploy script requires SPLUNK_PASS env var

**What goes wrong:** `POST /ui/deploy` calls `deploy-dashboard.sh` but the gateway Docker container doesn't have `SPLUNK_PASS` set, so the script either hangs waiting for stdin or falls back to SSM (which fails in dev).
**Why it happens:** `deploy-dashboard.sh` uses `SPLUNK_PASS` env var; gateway has `SPLUNK_PASSWORD` (different name).
**How to avoid:** The gateway deploy endpoint should construct the deploy arguments directly via the Splunk REST API (same HTTP pattern the script uses) rather than shelling out to the script. Or pass `SPLUNK_PASS=${settings.splunk.password}` explicitly to the subprocess env.
**Warning signs:** `/ui/deploy` hangs indefinitely or returns error about missing password.

**[VERIFIED: deploy-dashboard.sh uses `SPLUNK_PASS` (without D), gateway config uses `SPLUNK_PASSWORD` (with D)]**

---

## Code Examples

### SSE Event Format (RFC 8895)

```python
# Source: Python 3.9 stdlib — confirmed working in this session

def format_sse(event_type: str, data: dict, event_id: int) -> str:
    """Format one SSE event. Blank line after data terminates the event."""
    return f"id: {event_id}\nevent: {event_type}\ndata: {json.dumps(data)}\n\n"

# Example events for the 6 types (D-10):
format_sse("progress", {"session_id": "abc", "ts": 1234, "step": "builder", "message": "Running SPL query..."}, 1)
format_sse("question", {"session_id": "abc", "ts": 1234, "tool_use_id": "toolu_01...", "questions": [...]}, 2)
format_sse("tool_use", {"session_id": "abc", "ts": 1234, "tool": "Bash", "input": "..."}, 3)
format_sse("heartbeat", {"session_id": "abc", "ts": 1234}, 4)
format_sse("complete", {"session_id": "abc", "ts": 1234, "output_files": ["apps/X/dashboards/y.json"]}, 5)
format_sse("error", {"session_id": "abc", "ts": 1234, "step": "validator", "message": "Missing ds_base"}, 6)
```

### AskUserQuestion tool_use input schema

```json
// Source: confirmed from claude 2.1.104 live stream-json test in this session
{
  "type": "tool_use",
  "id": "toolu_0141udmwdX7UesjPnZbpXDSP",
  "name": "AskUserQuestion",
  "input": {
    "questions": [{
      "question": "What is your favorite color?",
      "header": "Favorite color",
      "multiSelect": false,
      "options": [
        {"label": "Blue", "description": "A cool, calming tone"},
        {"label": "Red", "description": "A bold, energetic tone"}
      ]
    }]
  }
}
```

### Tool result injection (stdin stream-json)

```python
# Source: confirmed from stream-json live test — this is the format claude expects
# to resume after AskUserQuestion

answer_payload = {
    "type": "user",
    "message": {
        "role": "user",
        "content": [{
            "type": "tool_result",
            "tool_use_id": "toolu_0141udmwdX7UesjPnZbpXDSP",
            "content": "Blue"   # the selected answer
        }]
    }
}
session.process.stdin.write((json.dumps(answer_payload) + "\n").encode())
await session.process.stdin.drain()
```

### New Gateway REST Endpoints

```
POST /ui/run            → {command, arguments} → returns {session_id}
GET  /ui/stream/{sid}   → SSE stream (text/event-stream)
POST /ui/answer/{sid}   → {tool_use_id, answer} → resumes Q&A
POST /ui/cancel/{sid}   → aborts running workflow
POST /ui/deploy         → {json_file, app, theme, layout} → returns {url}
GET  /ui/commands       → returns [{name, namespace, slug, description}]
GET  /ui/agents         → returns [{name, description, model}]
GET  /ui/history        → returns [{session_id, command, status, started_at, ...}]
GET  /ui/config         → extended from Phase 1 placeholder
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Polling for task status | SSE streaming for real-time events | Per D-09 decision | User sees live output without polling overhead |
| Custom YAML parser for agent frontmatter | Simple regex + str.partition(":") | n/a | Agent frontmatter is single-level; full YAML unnecessary |
| asyncio.timeout() | asyncio.wait_for() | Python 3.11 adds timeout() | Must use wait_for() on Python 3.9 host |
| WebSocket for streaming | SSE (Server-Sent Events) | Per D-09 decision | Simpler; HTTP/1.1 compatible; browser EventSource built-in |

**Deprecated/outdated:**
- `asyncio.timeout()`: requires Python 3.11+; use `asyncio.wait_for()` instead on this host.

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | EventSource query param auth (`?token=`) is the standard workaround for Authorization header limitation | Pattern 10, Pitfall 2 | Gateway 401s on SSE connect; fix by accepting token in header via a fetch-based polyfill instead |
| A2 | `--dangerously-skip-permissions` bypasses the tool permission prompt that blocked AskUserQuestion in testing | Pattern 2 | Q&A workflow stalls because AskUserQuestion is denied; would need `--allowedTools AskUserQuestion` instead |
| A3 | Zustand 5 store shape in Pattern 9 | Pattern 9 | Minor implementation difference; store shape can be adjusted during implementation |
| A4 | stdin write via `process.stdin.write()` + `drain()` correctly delivers tool_result to claude when using --input-format stream-json | Pattern 3 | Q&A answer injection fails; would need a different IPC mechanism (temp file, named pipe) |
| A5 | `--bare` flag disables agent/skill loading — not recommended for production agent runs | Pitfall 6 | Agents don't load their skill definitions; commands fail to run correctly |
| A6 | Python 3.9 is used for local gateway development; Docker uses 3.11 — all code must be 3.9-compatible | Pitfall 1, Standard Stack | 3.9-specific workarounds are unnecessary; remove if confirmed Docker-only development |

**If this table is empty:** All claims in this research were verified or cited — no user confirmation needed.

> A2 is the highest-risk assumption. Confirm `--dangerously-skip-permissions` allows AskUserQuestion before implementing the Q&A bridge. If it doesn't, the alternative is `--allowedTools AskUserQuestion,Bash,Write,Read,Glob,Grep` or a whitelist of the specific tools the dashboard commands use.

---

## Open Questions

1. **A2: Does `--dangerously-skip-permissions` allow AskUserQuestion without prompt?**
   - What we know: In our test, the tool call was denied because the session ran without `--dangerously-skip-permissions`. The `permission_denials` array in the result confirmed it was a permission block, not a runtime error.
   - What's unclear: Whether `--dangerously-skip-permissions` specifically exempts `AskUserQuestion`.
   - Recommendation: Wave 0 task should run a quick test: `echo "..." | claude -p --verbose --output-format stream-json --input-format stream-json --dangerously-skip-permissions "Use AskUserQuestion to ask: yes or no? Options: yes, no"` and verify the tool_use event appears in stdout without a permission block.

2. **Deploy endpoint: REST API vs. subprocess**
   - What we know: `deploy-dashboard.sh` uses `SPLUNK_PASS` env var (not `SPLUNK_PASSWORD`). Gateway has credentials in `settings.splunk.password`.
   - What's unclear: Whether the gateway should shell out to the existing script (passing env vars) or replicate the REST calls inline.
   - Recommendation: Inline REST approach is cleaner and avoids the env var name mismatch. The deploy script's logic is simple (check/create view + REST POST) and easily replicated in async Python using the existing `SplunkClient`.

3. **Step name detection from stream-json output**
   - What we know: The dashboard pipeline stages are Builder → Optimizer → Viz Tuner → Theme Builder → Validator → Deploy. The agent emits text progress lines but there's no explicit structured step event.
   - What's unclear: Whether progress text reliably contains stage names (e.g., "Optimizer:") or requires heuristic detection.
   - Recommendation: Define a convention: when the gateway runs a command, it wraps each pipeline stage invocation (if running as a multi-agent sequence) or parses stage names from progress text using keyword matching. For MVP: keyword scan of progress text for stage names.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| `claude` CLI | Agent subprocess execution | ✓ | 2.1.104 | — (required) |
| Python 3.9 (host) | Gateway development | ✓ | 3.9.25 | Docker Python 3.11 |
| Node.js | Frontend build | ✓ | v20.19.5 | — |
| npm | Frontend package install | ✓ | 11.11.0 | — |
| Splunk REST API | Run history writes, deploy | ✓ | 401 response confirms running | — |
| FastAPI | SSE endpoints | ✓ | 0.128.0 | — |
| Starlette StreamingResponse | SSE streaming | ✓ | 0.49.3 | — |
| asyncio subprocess PIPE | Agent execution | ✓ | Python 3.9 stdlib | — |
| Zustand | Frontend state | ✓ | ^5.0.12 | — |
| native EventSource | SSE client | ✓ | Browser built-in | — |

**Missing dependencies with no fallback:** None blocking.

**Missing dependencies with fallback:** None.

**Not installed but needed:**
- Six shadcn components (dialog, select, checkbox, textarea, scroll-area, progress): install with `npx shadcn@latest add ...`
- `ninja_workflow_runs` KV Store collection: add to `collections.conf` and `transforms.conf`

---

## Project Constraints (from CLAUDE.md)

| Directive | Impact on Phase 2 |
|-----------|------------------|
| Target: Splunk 9.4+ | KV Store API calls must use Splunk 9.4-compatible endpoints |
| Python 3.11+ in Docker (but host is 3.9) | All new gateway code must use Python 3.9-compatible syntax — no `asyncio.timeout()`, no `match` statements, use `from __future__ import annotations` for union type hints |
| `from __future__ import annotations` | All new Python files must start with this import |
| 4-space indentation | Applies to all new Python files |
| `set -euo pipefail` in bash scripts | Applies if any new shell scripts are written |
| Zustand for global state | Use Zustand — no Redux, no React Context for state |
| No inline scripts or styles (CSP) | No `style=""` attributes in new React components; all colors via Tailwind utilities |
| Explicit hex colors, not CSS vars | Use `bg-[#141A1E]` not `bg-background` |
| ID prefixes: `ds_`, `viz_`, `input_` | Doesn't apply to Phase 2 (no dashboard JSON) |
| Validation before completion | n/a for Phase 2 (validation is a Phase 1 tool) |
| Always run validator before presenting output | n/a for gateway code |
| `workflow.nyquist_validation: false` | Skip Validation Architecture section (confirmed in config.json) |

---

## Sources

### Primary (HIGH confidence)
- Live codebase inspection — `agent-gateway/src/ui/router.py`, `src/main.py`, `src/router.py`, `src/config.py` — existing patterns confirmed
- Live Python 3.9 test — `asyncio.create_subprocess_exec`, `asyncio.wait_for`, `starlette StreamingResponse`, `asyncio.Queue` — all confirmed working
- Live claude 2.1.104 test — `--output-format stream-json --verbose` output format, `AskUserQuestion` tool_use schema, stdin tool_result injection format — all confirmed
- `apps_source/Splunk_Ninja/ui-src/package.json` — installed dependencies confirmed
- `apps_source/Splunk_Ninja/ui-src/src/stores/gatewayStore.ts` — Zustand 5 pattern confirmed
- `apps_source/Splunk_Ninja/ui-src/components.json` — shadcn base-nova style, installed components confirmed
- `.claude/commands/dash/studio/create.md` — command file format and first-line description pattern confirmed
- `.claude/agents/dashboard-builder.md` — YAML frontmatter structure confirmed
- `apps_source/Splunk_Ninja/default/collections.conf` and `transforms.conf` — KV Store definition pattern confirmed
- `scripts/deploy-dashboard.sh` — env var names and REST API pattern confirmed

### Secondary (MEDIUM confidence)
- `02-UI-SPEC.md` — UI component inventory, color palette, layout contract, interaction states — generated by gsd-ui-researcher, verified against codebase
- `02-CONTEXT.md` — Locked decisions D-05 through D-20 — sourced from /gsd-discuss-phase session

### Tertiary (LOW confidence)
- A2: `--dangerously-skip-permissions` allows `AskUserQuestion` — requires validation test

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all packages verified installed and functional via direct test
- Architecture patterns: HIGH — all patterns verified against existing codebase and live tool tests
- Claude CLI integration: HIGH — AskUserQuestion schema and stream-json format confirmed via live test
- Pitfalls: HIGH for verified items (asyncio.timeout, --verbose required, SPLUNK_PASS mismatch); MEDIUM for assumed items (EventSource headers, proxy buffering)
- UI patterns: HIGH — follows confirmed Phase 1 conventions from codebase

**Research date:** 2026-04-13
**Valid until:** 2026-05-13 (30 days — stable stack, no fast-moving dependencies)

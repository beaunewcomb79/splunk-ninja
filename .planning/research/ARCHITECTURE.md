# Architecture Patterns

**Domain:** React UI + real-time agent gateway for Splunk app
**Researched:** 2026-04-12
**Overall confidence:** HIGH (Claude SDK docs from official source, FastAPI SSE from official docs, Splunk patterns from community-verified gists and dev.splunk.com)

---

## Recommended Architecture

### Single Extended Gateway — Not a Separate Service

**Verdict:** Extend the existing FastAPI gateway (`agent-gateway/`) to also serve UI API routes. Do NOT deploy a separate service.

**Rationale:**

The existing gateway already has the proven plumbing: `HookRouter`, `TaskInfo` tracking, `SplunkClient`, `HECWriter`, bearer token auth, and Pydantic validation. Adding UI routes to the same FastAPI app costs nothing architecturally and avoids operating two Docker containers, two CORS configurations, two token secrets, and two deployment scripts.

The separation concern — "agents and UI may run on different servers" — is already solved by network topology, not by splitting the Python process. The Splunk app's React frontend calls the gateway over HTTPS regardless of whether it is one service or two.

Add a new router prefix `/ui/` to `main.py`. The ML webhook routes stay under `/hooks/`. Agent execution stays unchanged.

---

## Component Boundaries

| Component | Responsibility | Communicates With | Location |
|-----------|---------------|-------------------|----------|
| **React SPA** | Workflow runner UI, pipeline viewer, theme carousel, question forms | Gateway API via HTTPS | `apps_source/Splunk_Ninja/appserver/static/ui/` |
| **Splunk XML View** | Entry point, mounts React bundle, provides Splunk session context | Splunk Web (serves static JS) | `apps_source/Splunk_Ninja/default/data/ui/views/control_plane.xml` |
| **Gateway API — UI Routes** | Receive workflow commands from React, stream status via SSE, serve agent/command introspection, forward `AskUserQuestion` to pending answer queues | React SPA (SSE + REST), Claude SDK (subprocess), HEC | `agent-gateway/src/ui/` (new router) |
| **Gateway API — ML Routes** | Existing webhook dispatch (unchanged) | Splunk alert actions | `agent-gateway/src/main.py` (existing) |
| **Session Manager** | Track active workflow sessions: session_id → asyncio.Queue, Claude subprocess handle, pending question state | UI Routes layer, asyncio event loop | `agent-gateway/src/ui/session.py` (new) |
| **Agent Executor** | Launch Claude Code subprocess for a command, intercept `AskUserQuestion` tool calls, stream progress events to session queue | Session Manager, Claude Agent SDK | `agent-gateway/src/ui/executor.py` (new) |
| **Introspection Reader** | Parse `.claude/agents/*.md` and `.claude/commands/**/*.md` from filesystem at startup; expose as structured JSON | UI Routes (served to React) | `agent-gateway/src/ui/introspect.py` (new) |
| **HEC Event Writer** | Write agent execution events to `index=ninja_ui_logs` | Splunk HEC (existing) | `agent-gateway/src/splunk/hec.py` (existing, reused) |
| **Splunk_Ninja App** | Hosts React pages, existing dashboards, KV Store, alert actions | Splunk Web, Gateway API | `apps_source/Splunk_Ninja/` |

---

## Data Flow

### Workflow Execution (Primary Path)

```
User (Browser)
  |
  | 1. POST /ui/workflow/start
  |    { command: "/dash:studio:create", args: "KPI dashboard for web traffic" }
  |    Authorization: Bearer <GATEWAY_TOKEN>
  v
Gateway — UI Router
  |
  | 2. Create session_id (UUID)
  |    Create asyncio.Queue for this session
  |    Store in SessionManager
  |    Return { session_id: "abc-123" }
  v
Agent Executor (asyncio.create_task)
  |
  | 3. Launch Claude Code subprocess via claude_agent_sdk.query()
  |    prompt = build_prompt(command, args)
  |    options = ClaudeAgentOptions(can_use_tool=question_handler)
  |    
  | 4. Intercept tool calls in can_use_tool callback:
  |    - AskUserQuestion  → pause, enqueue { type: "question", payload: {...} } to session queue
  |                         await answer_event (asyncio.Event)
  |    - Bash/Write/Edit  → auto-allow, enqueue { type: "tool_use", tool: "Bash", ... }
  |
  | 5. Stream Claude output events:
  |    Each SDK message → { type: "progress", content: "..." } → session queue
  |    Completion → { type: "complete", result: "..." } → session queue
  |    Error → { type: "error", message: "..." } → session queue
  v
Session Queue (asyncio.Queue per session_id)

User (Browser)
  |
  | 6. GET /ui/workflow/{session_id}/stream  (EventSource / SSE)
  |    Accept: text/event-stream
  v
Gateway — SSE Endpoint
  |
  | 7. async generator drains session queue, yields SSE events:
  |    data: {"type":"progress","step":"planning","content":"Discovering indexes..."}
  |    data: {"type":"question","id":"q1","questions":[...]}
  |    data: {"type":"tool_use","tool":"Bash","description":"Testing SPL query"}
  |    data: {"type":"heartbeat"}   (every 15s, built-in FastAPI SSE keep-alive)
  |    data: {"type":"complete","result":"Dashboard deployed to Splunk_Ninja"}
  v
React SPA
  |
  | 8. On type=question: render form component from question schema
  |    On type=progress: update pipeline animation
  |    On type=tool_use: show info bubble on pipeline node
  |    On type=complete: show success state

User fills form and submits answer:
  | 9. POST /ui/workflow/{session_id}/answer
  |    { question_id: "q1", answers: { "Which app?": "Splunk_Ninja" } }
  v
Gateway — Answer Endpoint
  |
  | 10. Retrieve pending question from SessionManager
  |     Call answer_event.set() with user answers
  |     Agent Executor's can_use_tool callback returns PermissionResultAllow({ answers })
  |     Claude continues execution
```

### Agent Introspection (Startup + On-Demand)

```
Gateway startup
  |
  | 1. IntrospectionReader scans filesystem:
  |    .claude/agents/*.md  → agent definitions (name, description, capabilities)
  |    .claude/commands/**/*.md → command definitions (name, args, description)
  |
  | 2. Parses YAML frontmatter or H1/H2 headers for structured metadata
  |    Falls back to first paragraph as description
  |
  | 3. Caches as dict in app.state.capabilities
  v
GET /ui/capabilities
  |
  Returns:
  {
    agents: [{ name, description, file }],
    commands: [{ name, path, description, args }]
  }
  |
  v
React SPA renders command palette, pipeline viewer labels, info bubbles
```

### Heartbeat Flow

```
Gateway
  | Every 15s → enqueue { type: "heartbeat", ts: ... } to ALL active session queues
  v
React SSE consumer
  | On heartbeat: confirm gateway alive, reset reconnect backoff counter
  | On missed heartbeat (>30s): SSE EventSource auto-reconnects with Last-Event-ID
  v
GET /ui/workflow/{session_id}/stream?lastEventId=<id>
  | Gateway replays events since lastEventId from session event log
  | (append-only list alongside queue, max 500 events retained per session)
```

---

## SSE vs WebSocket Decision

**Use SSE (Server-Sent Events). Specifically: `sse-starlette` library.**

The communication is 95% server-to-client: progress events, question prompts, tool use notifications, heartbeats. The only client-to-server messages are workflow start (REST POST) and question answers (REST POST). These do not need the bidirectional channel WebSocket provides.

SSE advantages for this use case:
- Standard HTTP — works through Splunk's web proxy, load balancers, and self-signed cert bypass without special handling
- Browser `EventSource` API has built-in reconnection with `Last-Event-ID` header (automatic resume)
- FastAPI's SSE support is first-class via `sse-starlette` (install: `pip install sse-starlette`)
- No upgrade handshake — lower time-to-first-byte for animated pipeline start
- SSE is already the transport MCP uses internally — consistency with existing tooling

WebSocket would be required if: bi-directional streaming were needed (it is not), or if browser compatibility with EventSource were a concern (it is not — all modern browsers support it natively).

**Implementation pattern:**

```python
from sse_starlette.sse import EventSourceResponse
import asyncio

@router.get("/workflow/{session_id}/stream")
async def stream_workflow(session_id: str, request: Request):
    session = session_manager.get(session_id)

    async def event_generator():
        last_id = int(request.headers.get("Last-Event-ID", 0))
        # Replay missed events
        for event in session.event_log[last_id:]:
            yield {"id": str(event.id), "event": event.type, "data": event.json()}

        # Stream new events
        while True:
            if await request.is_disconnected():
                break
            try:
                event = await asyncio.wait_for(session.queue.get(), timeout=15.0)
                session.event_log.append(event)
                yield {"id": str(event.id), "event": event.type, "data": event.json()}
                if event.type in ("complete", "error"):
                    break
            except asyncio.TimeoutError:
                yield {"event": "heartbeat", "data": "{}"}

    return EventSourceResponse(event_generator())
```

---

## AskUserQuestion — Claude SDK Integration

**How it works (confirmed from official docs, HIGH confidence):**

The Claude Agent SDK's `query()` function accepts a `can_use_tool` async callback. When Claude calls the `AskUserQuestion` tool, the callback fires with `tool_name == "AskUserQuestion"` and an `input` dict containing a `questions` array. Each question has `question` (text), `header` (short label), `options` (2-4 choices with label + description), and `multiSelect` (bool).

The callback must return a `PermissionResultAllow` (Python) or `{ behavior: "allow", updatedInput }` (TypeScript) with an `answers` dict mapping question text to selected option label.

**Execution is paused** while the callback awaits a response. This is the natural suspension point for surfacing a UI form.

**Gateway implementation pattern for routing questions to the UI:**

```python
async def make_question_handler(session: Session):
    async def can_use_tool(tool_name: str, input_data: dict, context) -> PermissionResult:
        if tool_name == "AskUserQuestion":
            question_id = str(uuid4())
            # Enqueue the question as an SSE event
            await session.queue.put(UIEvent(
                type="question",
                id=question_id,
                payload=input_data  # contains questions array
            ))
            # Block agent execution until UI answers
            answer_event = asyncio.Event()
            session.pending_question = PendingQuestion(
                id=question_id,
                event=answer_event,
                input_data=input_data
            )
            await answer_event.wait()
            # answers were stored by the /answer endpoint
            return PermissionResultAllow(updated_input=session.pending_question.answered_input)

        # Auto-allow file reads and writes during agent execution
        if tool_name in ("Read", "Glob", "Grep"):
            return PermissionResultAllow(updated_input=input_data)

        # Notify UI of tool use (for pipeline animation info bubbles)
        await session.queue.put(UIEvent(type="tool_use", tool=tool_name, input=input_data))
        return PermissionResultAllow(updated_input=input_data)

    return can_use_tool
```

**Critical constraint (confirmed from official docs):** Python SDK requires a `PreToolUse` hook returning `{"continue_": True}` to keep the stream open for `can_use_tool`. Without it, the stream closes before the permission callback fires.

**Question schema the React UI receives:**
```json
{
  "type": "question",
  "id": "q-uuid",
  "payload": {
    "questions": [
      {
        "question": "Which Splunk app should this go in?",
        "header": "App",
        "options": [
          { "label": "Splunk_Ninja", "description": "The main ops app" },
          { "label": "Create new", "description": "Scaffold a new app" }
        ],
        "multiSelect": false
      }
    ]
  }
}
```

React renders this as a form. The user selects options and submits. React POSTs to `/ui/workflow/{session_id}/answer`, which resolves the `asyncio.Event` and resumes the agent.

---

## Agent Introspection — Parsing .claude/ Definitions

**What to parse:**

- `.claude/agents/*.md` — agent definitions with `name`, `description`, purpose, capabilities
- `.claude/commands/dash/studio/*.md` — command definitions (first line is the prompt template, remaining is the command spec)

**Parsing strategy:**

Agent `.md` files are unstructured prose but follow a consistent pattern: agent name is derivable from filename, the first paragraph after the H1 is the description, and bullet sections reveal capabilities. Parse with regex at startup — no external parsing library needed.

Command `.md` files start with a one-line description as line 1 (before the `##` sections). Parse this as the command's purpose.

**Introspection endpoint response:**
```json
{
  "agents": [
    { "name": "dashboard-builder", "description": "...", "file": "dashboard-builder.md" },
    { "name": "theme-builder", "description": "...", "file": "theme-builder.md" }
  ],
  "commands": [
    { "name": "/dash:studio:create", "path": "dash/studio/create.md",
      "description": "Build a Dashboard Studio dashboard from natural language",
      "args": ["description", "--theme", "--layout", "--name", "--skip-planning"] },
    { "name": "/dash:studio:optimize", "path": "dash/studio/optimize.md",
      "description": "Consolidate searches, remove orphans, rename IDs" }
  ],
  "pipeline": [
    "dashboard-builder",
    "dashboard-optimizer",
    "dashboard-viz-tuner",
    "theme-builder",
    "design-consultant",
    "dashboard-validator"
  ]
}
```

The `pipeline` array is the hardcoded build sequence (order is fixed by dependency). The React pipeline viewer renders nodes from this array, not from a dynamic discovery.

**When to refresh:** At gateway startup and on `POST /ui/capabilities/refresh` (for development hot-reload). In production, restart the gateway to pick up new agent definitions.

---

## Long-Running Session Lifecycle

### Session State Machine

```
created → running → awaiting_answer → running → ... → complete | error | timed_out
```

### Timeout Strategy

| Stage | Timeout | Action |
|-------|---------|--------|
| Session creation to first SSE connect | 60s | Mark session `abandoned`, release queue |
| Agent execution (total) | 1800s (30 min) | Kill Claude subprocess, enqueue error event |
| Awaiting answer from UI | 300s (5 min) | Auto-deny question with "User did not respond", agent continues or fails gracefully |
| SSE connection idle (no events) | FastAPI SSE keep-alive every 15s | No timeout — heartbeat prevents proxy disconnection |
| Session retention after completion | 3600s (1h) | Evict session from memory |

### Reconnection

The SSE `EventSource` browser API automatically reconnects on disconnect (within ~3s default, browser-managed). On reconnect, it sends the `Last-Event-ID` header containing the ID of the last received event. The gateway replays all events from the session's append-only event log since that ID. This makes transient disconnects invisible to the user.

Sessions must not be garbage-collected while a workflow is running (even if the SSE connection is temporarily broken). The session's `connected_at` timestamp is refreshed on each SSE reconnect; eviction only occurs after `session_timeout` post-completion.

### State Persistence

Sessions are in-memory only (like the existing `HookRouter._tasks`). This is acceptable because:
- Single-user control plane (v1 scope constraint)
- Single Docker container (no multi-process coordination needed)
- Sessions are short-lived workflows (minutes, not hours)
- Loss of state on gateway restart is acceptable (user re-triggers the command)

If multi-user or HA is required in a future milestone, add Redis as the session store and event log backend (same pattern as existing recommendations for HookRouter at scale).

---

## Splunk App React Page Architecture

### Serving Mechanism

Splunk apps serve React pages through the existing Classic Dashboard XML view mechanism. This is the established, supported pattern for Splunk 9.x.

**Directory layout:**
```
apps_source/Splunk_Ninja/
  appserver/
    static/
      ui/
        src/           React source
        dist/
          bundle.js    Webpack output
          bundle.css
  default/
    data/
      ui/
        views/
          control_plane.xml   Entry point view
```

**Entry point XML view:**
```xml
<dashboard version="1.1" script="ui/dist/bundle.js" stylesheet="ui/dist/bundle.css">
  <label>Control Plane</label>
  <row>
    <panel>
      <html>
        <div id="splunk-ninja-root"></div>
      </html>
    </panel>
  </row>
</dashboard>
```

Splunk Web serves `appserver/static/` under `/static/app/Splunk_Ninja/`. The `script` attribute path is relative to `appserver/static/`. The React bundle mounts to `#splunk-ninja-root`.

### CSP and External API Calls

Splunk 9.4 enforces Content Security Policy. The React SPA makes fetch/EventSource calls to the external Gateway API (different host/port). This violates the default `connect-src 'self'` CSP.

**Two viable approaches:**

**Option A: Splunk Web as Reverse Proxy (Recommended)**

Splunk's custom REST endpoint mechanism (`restmap.conf` + `web.conf`) can expose a proxy endpoint at `/en-US/splunkd/__raw/servicesNS/nobody/Splunk_Ninja/ninja_gateway/...` that forwards to the external gateway. The React app calls Splunk Web (same origin), Splunk Web proxies to the gateway.

Advantages: No CSP exceptions needed, Splunk session cookie auth works naturally (no separate gateway token exposure in browser), works through any proxy in front of Splunk Web.

Disadvantages: Adds latency, SSE proxy support requires the Splunk web server to forward streaming responses — this is not guaranteed by Splunk's Python REST handler infrastructure. SSE through the proxy may require chunked transfer encoding support which older Python handlers break.

**Option B: Direct Gateway Calls with web.conf CSP Exception (Simpler)**

Add to `apps_source/Splunk_Ninja/default/web.conf` (or `local/web.conf` on the Splunk server):
```ini
[settings]
# Allow React SPA to connect to the gateway
content_security_policy_header = default-src 'self'; connect-src 'self' https://<GATEWAY_HOST>:8443; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'
```

The React app holds the gateway token in app state (read from the setup page stored in KV Store), sends `Authorization: Bearer <token>` on each request.

Advantages: SSE works reliably (direct connection, no proxy buffering), simpler implementation, latency is lower.

Disadvantages: Gateway token visible in browser memory, requires CSP customization on Splunk server, gateway must have CORS configured for the Splunk Web origin.

**Recommendation: Option B for v1** because SSE proxy support through Splunk's Python REST handlers is uncertain (LOW confidence that it forwards streaming responses), and the gateway token is already a shared secret in this single-user deployment. Add CORS to the FastAPI gateway:

```python
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://<SPLUNK_HOST>:8000"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)
```

### Client-Side Routing

The React SPA is a single-page app mounted in one Splunk view. Use `HashRouter` (not `BrowserRouter`) for client-side routing. `BrowserRouter` would require Splunk's web server to handle arbitrary paths under the view URL, which it cannot. Hash-based routes (`#/workflow`, `#/themes`, `#/logs`) are transparent to Splunk Web.

### Token Distribution to React

The setup page stores the gateway URL and bearer token in Splunk KV Store. On React load, the app fetches its own config from Splunk's REST API using the session cookie:
```
GET /servicesNS/nobody/Splunk_Ninja/storage/collections/data/ninja_config/gateway_settings
```
This returns `{ gateway_url, gateway_token }` without exposing secrets in the static bundle.

---

## New Gateway API Routes Summary

All new routes under `/ui/` prefix, gated by the existing `verify_token` dependency:

| Method | Route | Purpose |
|--------|-------|---------|
| GET | `/ui/capabilities` | Return parsed agent + command definitions |
| POST | `/ui/workflow/start` | Start a workflow session, return session_id |
| GET | `/ui/workflow/{session_id}/stream` | SSE stream of progress events |
| POST | `/ui/workflow/{session_id}/answer` | Submit answer to pending AskUserQuestion |
| POST | `/ui/workflow/{session_id}/cancel` | Abort the running agent subprocess |
| GET | `/ui/workflow/{session_id}/status` | Poll-based status (fallback if SSE unavailable) |
| GET | `/ui/sessions` | List active and recent sessions |
| GET | `/ui/themes` | List available theme JSON files from `themes/` |
| GET | `/ui/themes/{name}` | Return a specific theme's JSON |

---

## Patterns to Follow

### Pattern 1: Per-Session Queue with Event Log

Each session gets an `asyncio.Queue` for live streaming and an append-only list as the event log for SSE replay. The queue is ephemeral; the log enables reconnection.

```python
@dataclass
class Session:
    session_id: str
    command: str
    queue: asyncio.Queue
    event_log: list[UIEvent]
    status: str  # created | running | awaiting_answer | complete | error
    pending_question: PendingQuestion | None
    created_at: datetime
    completed_at: datetime | None
```

### Pattern 2: Event ID Monotonic Counter per Session

Each event gets a session-scoped integer ID (0, 1, 2...). This is sent as SSE `id:` field. On reconnect, `Last-Event-ID` tells the server exactly where to resume. No external state needed.

### Pattern 3: Structured SSE Event Types

Define an enum of event types that the React client switches on:

| SSE event type | Payload | UI reaction |
|----------------|---------|-------------|
| `progress` | `{ step, content, agent }` | Animate pipeline node, show log line |
| `question` | `{ id, questions[] }` | Pause animation, render form overlay |
| `tool_use` | `{ tool, description }` | Show info bubble on active pipeline node |
| `complete` | `{ result, output_files[] }` | Show success state, link to deployed dashboard |
| `error` | `{ message, step }` | Show error state with message |
| `heartbeat` | `{}` | Reset client-side dead timer |

### Pattern 4: Introspection at Startup, Serve Static

Parse `.claude/agents/*.md` and `.claude/commands/**/*.md` once at gateway startup. Cache in `app.state.capabilities`. The `/ui/capabilities` endpoint serves this cache. This avoids filesystem reads on every API call and prevents the UI from diverging when agent files are being edited.

---

## Anti-Patterns to Avoid

### Anti-Pattern 1: Polling for Agent Status from React

Using `setInterval` + `GET /tasks/{task_id}` to check agent progress is explicitly excluded by the project requirements. It creates "stutter" in the animated pipeline and misses transient tool-use events. Use SSE.

### Anti-Pattern 2: Blocking the FastAPI Event Loop During Agent Execution

The Claude Agent SDK's Python `query()` is an async generator. Run it directly in the asyncio event loop (it yields control). Do NOT wrap in `asyncio.to_thread()` — the `can_use_tool` callback needs to access asyncio primitives (`asyncio.Event`, `asyncio.Queue`) which cannot cross thread boundaries.

Contrast with the existing `_run_tool_loop` in `BaseModule` — that uses the synchronous Anthropic tool runner (which is CPU-bound ML work) inside `asyncio.to_thread`. The new Agent SDK `query()` for dashboard commands is async-native and must stay on the event loop.

### Anti-Pattern 3: Hardcoding Command Definitions in React

Do not maintain a list of commands or agents in the React bundle. The bundle has no knowledge of what agents exist. It reads `/ui/capabilities` on mount and renders the pipeline viewer from that data. This is the sustainability guarantee: adding a new agent requires only dropping a `.md` file in `.claude/agents/`.

### Anti-Pattern 4: Sharing a Single Session Queue Across Reconnects

Do not reset the queue on reconnect. The queue is write-only from the executor perspective; the consumer (SSE generator) drains it. If the SSE connection drops and reconnects, replay from the event log (not from the queue). The queue is live-events-only; the log is the persistent record.

### Anti-Pattern 5: BrowserRouter Inside a Splunk XML View

Splunk Web controls the URL. `BrowserRouter` navigation pushes history entries that conflict with Splunk's own navigation model and causes 404s on manual refresh. Use `HashRouter` exclusively.

### Anti-Pattern 6: Serving the Gateway Token in the Webpack Bundle

Never put `GATEWAY_URL` or `GATEWAY_TOKEN` in environment variables baked into the webpack bundle (`.env` at build time). These become visible in the browser's JS source. Fetch configuration from Splunk KV Store at runtime using the Splunk session cookie.

---

## Scalability Considerations

| Concern | Single-user v1 | Future multi-user |
|---------|----------------|-------------------|
| Session storage | In-memory dict (simple) | Redis hash + TTL |
| SSE fan-out | One connection per session | Redis pub/sub per session_id |
| Agent concurrency | Existing semaphore (max 3 ML + N UI sessions) | Separate semaphore for UI sessions |
| Event log retention | In-memory list, max 500 events | Redis list with LTRIM |
| Gateway scaling | Single uvicorn process | Multiple workers + Redis |

---

## Suggested Build Order (Dependencies)

1. **Gateway Session Manager + SSE endpoint** (`session.py`, `/ui/workflow/` routes)
   - No dependencies on React or agent execution
   - Test with a mock event producer
   - Establishes the streaming contract the rest depends on

2. **Agent Executor** (`executor.py`, Claude Agent SDK integration)
   - Depends on Session Manager (needs queue reference)
   - Test with a simple `echo` command before wiring full Claude agent
   - This is the highest-risk component (AskUserQuestion interception)

3. **Introspection Reader** (`introspect.py`, `/ui/capabilities`)
   - Independent of sessions and execution
   - Parse `.claude/agents/*.md` and `.claude/commands/**/*.md`
   - Can be built in parallel with steps 1-2

4. **Setup Page + KV Store Config** (Splunk XML view, REST endpoint for config)
   - Gateway URL and token stored/retrieved from KV Store
   - Must exist before React can be configured

5. **React SPA Skeleton** (Webpack config, `#splunk-ninja-root` mount, routing)
   - Depends on steps 1-4 (needs SSE endpoint to connect to, capabilities to render)
   - Build routing structure and empty page shells first

6. **Workflow Runner UI** (command form, SSE consumer, pipeline animator)
   - Depends on all gateway routes being live
   - Core value feature — build before visual polish

7. **AskUserQuestion Form Components**
   - Depends on Workflow Runner (needs SSE question events to render)
   - Multiple-choice and multi-select components driven by question schema

8. **Theme Carousel + Preview**
   - Depends on `/ui/themes` endpoint (step 1 prerequisite: add themes route)
   - Independent of agent execution

9. **HEC Logging Pipeline + Activity Dashboard**
   - Reuses existing `HECWriter` — lowest risk
   - Can be built at any point after step 2

---

## Sources

- Claude Agent SDK — user input + AskUserQuestion: https://code.claude.com/docs/en/agent-sdk/user-input (HIGH confidence — official docs)
- SSE with FastAPI: https://fastapi.tiangolo.com/tutorial/server-sent-events/ (HIGH confidence — official docs)
- `sse-starlette` library: https://github.com/sysid/sse-starlette (MEDIUM confidence — well-established community library)
- SSE vs WebSocket comparison: https://potapov.me/en/make/websocket-sse-longpolling-realtime and https://jetbi.com/blog/streaming-architecture-2026-beyond-websockets (MEDIUM confidence — multiple sources agree)
- Splunk React app pattern: https://gist.github.com/JoseMiralles/c2e9c0d2007e18fcc21776dd7f8239cc (MEDIUM confidence — community gist, widely referenced)
- Splunk custom REST endpoints: https://dev.splunk.com/enterprise/docs/devtools/customrestendpoints (HIGH confidence — official Splunk developer portal)
- SSE EventSource reconnect with Last-Event-ID: https://singhajit.com/server-sent-events-explained/ (MEDIUM confidence — consistent with HTML spec behavior)
- FastAPI asyncio Queue SSE fan-out: https://medium.com/@Rachita_B/implementing-sse-server-side-events-using-fastapi-3b2d6768249e (MEDIUM confidence — consistent with FastAPI patterns)

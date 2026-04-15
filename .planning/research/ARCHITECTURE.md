# Architecture Research

**Domain:** Ninja AI Interview — intercept layer between CreateForm and /ui/run pipeline
**Researched:** 2026-04-13
**Confidence:** HIGH — all findings from direct code inspection of session.py, ui/router.py, DashboardsView.tsx, workflowStore.ts, useWorkflowSSE.ts, useSSEStream.ts, CreateForm.tsx

---

## Existing Architecture (What We Are Integrating Into)

### Session Lifecycle (Current)

```
CreateForm.handleRun()
    │
    ├─ POST /ui/run  { command, arguments, splunk_user }
    │       │
    │       └─ WorkflowSessionManager.create_session(command, arguments)
    │               │
    │               ├─ Enforces single-session (409 if one already active)
    │               └─ asyncio.create_task(_run_agent_task(session))
    │                       │
    │                       └─ claude CLI subprocess  (prompt = "/<command> <arguments>")
    │                               │
    │                               └─ stdout stream-json → _route_stream_json_line
    │
    └─ GET /ui/stream/{session_id}?token=...   ← EventSource opened by useSSEStream
            │
            └─ event_generator() yields format_sse(event)
                    │
                    ├─ progress     → updateStep / appendLogLine
                    ├─ question     → setQuestion (pauses loop via qa_event.wait())
                    ├─ tool_use     → updateStep / appendLogLine
                    ├─ heartbeat    → keepalive (no-op in UI)
                    ├─ complete     → completeSession(output_files)
                    └─ error        → failSession(message)
```

### DashboardsView State Machine (Current)

```
pageState:  'grid'  ──onSelect──►  'form'  ──handleRun──►  'running'
                                     ▲                           │
                                     └────── reset() ────────────┘
```

- `pageState` is local `useState` in `DashboardsView` (not in workflowStore)
- `phase` in workflowStore tracks execution state: `idle | running | paused | complete | error`
- During `'running'`: the form is rendered with `blur-sm brightness-50 pointer-events-none`; the running overlay is `absolute inset-0 z-20`
- The form stays mounted in DOM throughout the running state — this is deliberate (form state preserved)

### WorkflowSessionManager Constraints

- **Single active session**: `_session` is one slot. A second `create_session()` while one is RUNNING or PAUSED_FOR_QUESTION raises HTTP 409.
- **Session ID is the SSE key**: stream URL is `/ui/stream/{session_id}`. The same manager holds the session until explicitly cleaned.
- **Q&A gate**: `AskUserQuestion` tool use causes `_run_agent_task` to block on `await session.qa_event.wait()`. `inject_answer()` writes the tool_result to subprocess stdin and calls `session.qa_event.set()` to resume.
- **Terminal states vacate the slot**: Once a session reaches COMPLETE, ERROR, or CANCELLED, `get_active_session()` returns None. The next `create_session()` succeeds.

### SessionInfo Fields (Relevant to v1.5 Extension)

```python
@dataclass
class SessionInfo:
    session_id: str
    command: str         # e.g. "dash:studio:create" or "__interview__"
    arguments: str       # raw args string
    status: WorkflowStatus  # RUNNING | PAUSED_FOR_QUESTION | COMPLETE | ERROR | CANCELLED
    process: asyncio.subprocess.Process | None
    event_queue: asyncio.Queue
    event_buffer: deque          # maxlen=500, replay on reconnect
    event_counter: int
    qa_event: asyncio.Event      # cleared on question, set on answer
    pending_question: dict | None
    finished_at: datetime | None
    output_files: list[str]
    error_message: str | None
    current_step: str | None
    splunk_user: str
```

---

## Recommended Interview Architecture

### Core Decision: Separate /ui/interview Endpoint, Same WorkflowSessionManager Slot

The interview runs a different subprocess (a lightweight refinement agent prompt, not a `/dash:studio:create` command). It needs its own session with its own SSE stream.

The correct integration point is a new `/ui/interview` endpoint that calls `WorkflowSessionManager.create_session()` with `mode="interview"` and a specially constructed prompt. The single-session enforcement is preserved: the interview session occupies the one slot. Once it reaches COMPLETE and vacates, the build `POST /ui/run` succeeds immediately.

**Why not reuse /ui/run for interview:**
1. The `/ui/run` endpoint validates the command name against the introspected command catalog (T-02-08). An interview is not a slash command — there is no `.claude/commands/interview.md`.
2. The `_run_agent_task` builds the prompt as `/<command> <arguments>`. For the interview we need a direct prompt to a refinement agent, not a slash command invocation.
3. The interview's terminal event is `interview_complete` with a structured payload (`refined_prompt`, `understanding`) — distinct from the build pipeline's `complete` event with `output_files`. Reusing the same stream type forces the UI to infer which mode is active from event content.

**Why not a separate InterviewSessionManager:**
A second manager would allow an interview and a build to run simultaneously (if the UI allows it). This creates an edge case where two Claude subprocesses run concurrently consuming resources. The single-slot invariant in `WorkflowSessionManager` correctly serializes them. The interview completes, then the build starts — a clean serial handoff.

### Minimal Extension to SessionInfo

```python
# agent-gateway/src/ui/session.py

from typing import Literal

@dataclass
class SessionInfo:
    ...existing fields unchanged...
    mode: Literal["build", "interview"] = "build"   # NEW
```

The `mode` field determines behavior only in the terminal `result` handler inside `_route_stream_json_line`:

```python
elif msg_type == "result":
    if session.mode == "interview":
        # Parse structured output from refinement agent result text
        # Emit interview_complete event instead of complete
        refined = _extract_refined_prompt(data.get("result", ""))
        session.status = WorkflowStatus.COMPLETE
        await _enqueue_event(session, "interview_complete", {
            "refined_prompt": refined["prompt"],
            "understanding": refined["understanding"],
        })
    else:
        # Existing build path — unchanged
        result_text = data.get("result", "")
        session.output_files = _FILE_PATH_RE.findall(result_text)
        session.status = WorkflowStatus.COMPLETE
        await _enqueue_event(session, "complete", {
            "output_files": session.output_files,
            "result": result_text,
            "step": session.current_step,
        })
```

All non-terminal event routing (`progress`, `question`, `tool_use`) is mode-agnostic and flows through the same code path unchanged. The interview's `AskUserQuestion` tool uses the same `qa_event` gate mechanism.

### Updated DashboardsView State Machine

```
pageState:  'grid'  ──onSelect──►  'form'  ──"Review with Ninja"──►  'interviewing'  (NEW)
                                     │                                      │
                                     │ "Build Directly"                     │ interview_complete
                                     │                                      ▼
                                     └────────────────────────────────►  'running'
                                                                            │
                                                                            └─ POST /ui/run (refined prompt)
```

`pageState` gains a fourth value: `'interviewing'`.

During `'interviewing'` the form is blurred and dimmed (same `blur-sm brightness-50 pointer-events-none` pattern as `'running'`). The `NinjaInterviewOverlay` component renders as the `absolute inset-0 z-20` overlay.

The `CreateForm` gains a second action button alongside the existing "Build Dashboard": "Review with Ninja" as the primary CTA, "Build Directly" as a secondary text link. `onRun` prop is preserved for the direct path; a new `onInterview` prop handles the interview path.

---

## System Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                         Browser (Splunk Web)                         │
├─────────────────────────────────────────────────────────────────────┤
│   DashboardsView  (pageState: grid / form / interviewing / running)  │
│                                                                       │
│  ┌── form ────────────────────────────────────────────────────────┐  │
│  │ CreateForm                                                      │  │
│  │   "Review with Ninja" → handleInterviewStart()                 │  │
│  │   "Build Directly"   → handleBuild()                           │  │
│  └────────────────────────────────────────────────────────────────┘  │
│                                                                       │
│  ┌── interviewing overlay (absolute inset-0 z-20) ────────────────┐  │
│  │ NinjaInterviewOverlay                                           │  │
│  │   UnderstandingCard  (streams progress events)                  │  │
│  │   ClarifyingQuestionPanel  (renders question events)            │  │
│  │   RefinedPromptCard  (shown on interview_complete event)        │  │
│  │     "Build Dashboard" → handleBuild(refinedPrompt)             │  │
│  └────────────────────────────────────────────────────────────────┘  │
│                                                                       │
│  ┌── running overlay (absolute inset-0 z-20) ─────────────────────┐  │
│  │ PipelineDAG / QuestionForm / LogPanel / AbortButton / OutputCard│  │
│  └────────────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────────┤
│  workflowStore (Zustand)     interviewStore (Zustand — NEW)          │
│  phase / sessionId / steps   phase / sessionId / refinedPrompt       │
│  logLines / currentQuestion  understanding / currentQuestion         │
├─────────────────────────────────────────────────────────────────────┤
│  useWorkflowSSE              useInterviewSSE  (NEW)                  │
│  → workflowStore             → interviewStore                        │
└──────────────────────────────────┬──────────────────────────────────┘
                                   │ REST + SSE
┌─────────────────────────────────────────────────────────────────────┐
│  FastAPI Gateway (port 8443)                                         │
│                                                                       │
│  EXISTING (unchanged):                                                │
│    POST /ui/run                → WorkflowSessionManager.create_session(mode="build")   │
│    GET  /ui/stream/{id}        → SSE build events                    │
│    POST /ui/answer/{id}        → inject_answer()                     │
│    POST /ui/cancel/{id}        → cancel_session()                    │
│                                                                       │
│  NEW:                                                                 │
│    POST /ui/interview          → WorkflowSessionManager.create_session(mode="interview") │
│    GET  /ui/interview-stream/{id}  → SSE interview events            │
│    POST /ui/interview/{id}/answer  → inject_answer() (same impl)     │
│    POST /ui/interview/{id}/cancel  → cancel_session() (same impl)    │
│                                                                       │
│  WorkflowSessionManager (one instance, one slot, serves both modes)  │
│  SessionInfo: adds mode: Literal["build","interview"]                 │
│  _route_stream_json_line: branches on mode at result handler         │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Component Boundaries

### New Gateway Changes

| Component | Change | File |
|-----------|--------|------|
| `SessionInfo` | Add `mode: Literal["build","interview"] = "build"` field | `agent-gateway/src/ui/session.py` |
| `_route_stream_json_line` | Branch at `msg_type == "result"` on `session.mode`; emit `interview_complete` when `mode="interview"` | `agent-gateway/src/ui/session.py` |
| `WorkflowSessionManager.create_session()` | Accept optional `mode` parameter, store on `SessionInfo` | `agent-gateway/src/ui/session.py` |
| `InterviewRequest` model | `{ prompt, app, theme, splunk_user }` — note: not a `command` string | `agent-gateway/src/ui/router.py` |
| `POST /ui/interview` | Constructs the refinement agent prompt, calls `create_session(mode="interview")`, returns `{ session_id, status }` | `agent-gateway/src/ui/router.py` |
| `GET /ui/interview-stream/{session_id}` | Same `event_generator()` pattern as `/ui/stream/{id}` — reuse the same generator function | `agent-gateway/src/ui/router.py` |
| `POST /ui/interview/{session_id}/answer` | Calls `inject_answer()` — identical to existing answer endpoint | `agent-gateway/src/ui/router.py` |
| `POST /ui/interview/{session_id}/cancel` | Calls `cancel_session()` — identical to existing cancel endpoint | `agent-gateway/src/ui/router.py` |

The `/ui/interview-stream/{id}` and `/ui/stream/{id}` endpoints can share the same `event_generator()` generator function (extracted into a helper). The only difference between them is which session ID they look up — both use `WorkflowSessionManager.get_session()`.

### New React Components

| Component | Responsibility | File |
|-----------|---------------|------|
| `NinjaInterviewOverlay` | Container; renders hero illustration + three sub-panels based on interview phase; shows abort button | `src/components/interview/NinjaInterviewOverlay.tsx` |
| `UnderstandingCard` | Streams and displays the agent's structured parse of the prompt (data source intent, metrics, layout); driven by `progress` events | `src/components/interview/UnderstandingCard.tsx` |
| `ClarifyingQuestionPanel` | Renders clarifying questions as button options + free-text fallback; shown on `question` event; posts answers to `/ui/interview/{id}/answer` | `src/components/interview/ClarifyingQuestionPanel.tsx` |
| `RefinedPromptCard` | Editable textarea pre-filled with `refined_prompt` from `interview_complete` event; "Build Dashboard" button calls `handleBuild(refinedPrompt)` | `src/components/interview/RefinedPromptCard.tsx` |
| `useInterviewSSE` | Hook subscribing to `/ui/interview-stream/{session_id}`; routes interview-specific events into `interviewStore` | `src/hooks/useInterviewSSE.ts` |

### New Store: interviewStore

```typescript
// src/stores/interviewStore.ts

type InterviewPhase = 'idle' | 'streaming' | 'questioning' | 'approving' | 'cancelled'

interface InterviewState {
  phase: InterviewPhase
  sessionId: string | null
  understanding: string        // accumulated progress text
  currentQuestion: QuestionPayload | null
  refinedPrompt: string | null

  // Actions
  startInterview: (sessionId: string) => void
  appendUnderstanding: (text: string) => void
  setQuestion: (q: QuestionPayload | null) => void
  setRefinedPrompt: (prompt: string, understanding: string) => void
  cancelInterview: () => void
  reset: () => void
}
```

**Why a separate store rather than extending workflowStore:**
The interview state has a different shape (no pipeline steps, no per-agent logs, no output files). It is ephemeral — discarded completely when the build starts. Extending `workflowStore` would require conditional rendering based on which "mode" the store is in. A separate store keeps both stores single-purpose and avoids adding dead fields to the session state during the build phase.

---

## SSE Event Types: Interview Stream

The interview session emits the following events over `/ui/interview-stream/{id}`:

| Event Type | When | Payload |
|------------|------|---------|
| `progress` | Agent composing understanding card | `message: string` |
| `question` | Agent needs clarification | `tool_use_id: string, questions: QuestionPayload[]` (same structure as existing Q&A) |
| `interview_complete` | Agent finished refinement | `refined_prompt: string, understanding: string` |
| `error` | Agent failed or timed out | `message: string` |
| `heartbeat` | 15s keepalive | (same as existing) |

`interview_complete` is a new event type. It is emitted only from `mode="interview"` sessions. The `useInterviewSSE` hook handles it and calls `interviewStore.setRefinedPrompt(refined_prompt, understanding)`, transitioning the interview phase to `'approving'`. The `NinjaInterviewOverlay` then shows `RefinedPromptCard`.

The existing `useSSEStream` hook is reused unchanged inside `useInterviewSSE` — the only difference is the URL (`/ui/interview-stream/{id}` vs `/ui/stream/{id}`) and the event dispatch target (`interviewStore` vs `workflowStore`).

---

## Data Flow: Full Interview + Build Sequence

```
User fills CreateForm (prompt text, app, theme selections)
    │
    └─ clicks "Review with Ninja"
            │
            └─ DashboardsView.handleInterviewStart(prompt, app, theme)
                    │
                    ├─ interviewStore.startInterview(sessionId) [after POST response]
                    ├─ setPageState('interviewing')
                    └─ POST /ui/interview { prompt, app, theme, splunk_user }
                            │
                            └─ Gateway: WorkflowSessionManager.create_session(
                                            command="__interview__",
                                            arguments=<constructed refinement prompt>,
                                            mode="interview"
                                        )
                                    │
                                    └─ claude CLI subprocess spawned with refinement prompt
                                            │
                                            ├─ SSE: progress events
                                            │       └─ useInterviewSSE → interviewStore.appendUnderstanding()
                                            │               └─ UnderstandingCard streams in
                                            │
                                            ├─ SSE: question event (optional)
                                            │       └─ useInterviewSSE → interviewStore.setQuestion()
                                            │               └─ ClarifyingQuestionPanel shown
                                            │                       │
                                            │                       └─ User answers
                                            │                               └─ POST /ui/interview/{id}/answer
                                            │                                       └─ inject_answer() resumes subprocess
                                            │
                                            └─ SSE: interview_complete { refined_prompt, understanding }
                                                    │
                                                    └─ interviewStore.setRefinedPrompt(refined_prompt)
                                                            └─ phase → 'approving'
                                                                    └─ RefinedPromptCard shown (editable)
                                                                            │
                                                                            └─ User clicks "Build Dashboard"
                                                                                    │
                                                                                    └─ handleBuild(editedRefinedPrompt)
                                                                                            │
                                                                                            ├─ interviewStore.reset()
                                                                                            ├─ setPageState('running')
                                                                                            └─ POST /ui/run {
                                                                                                 command: 'dash:studio:create',
                                                                                                 arguments: editedRefinedPrompt
                                                                                                   + ' --app X --theme Y',
                                                                                                 splunk_user
                                                                                               }
                                                                                                    │
                                                                                                    └─ Existing pipeline SSE + DAG
```

---

## State Transitions: DashboardsView

```typescript
// pageState: 'grid' | 'form' | 'interviewing' | 'running'

// Existing paths (preserved):
onSelect(command)   → setPageState('form')
handleBuild(args)   → POST /ui/run → setPageState('running')
reset()             → setPageState('form')

// New paths:
handleInterviewStart(prompt, app, theme) → POST /ui/interview → setPageState('interviewing')
handleBuild(refinedPrompt)               → POST /ui/run       → setPageState('running')
handleInterviewCancel()                  → POST /ui/interview/{id}/cancel
                                         → interviewStore.reset()
                                         → setPageState('form')

// Interview complete → build:
// Triggered by RefinedPromptCard "Build Dashboard" button
// interviewStore session is already COMPLETE (vacated slot) before POST /ui/run
```

---

## Gateway: Interview Prompt Construction

The `/ui/interview` endpoint does not invoke a slash command. It constructs a direct prompt for a lightweight refinement agent and passes it to `create_session` as the `arguments` string with a dummy `command`:

```python
class InterviewRequest(BaseModel):
    prompt: str         # user's raw description
    app: str = ""       # selected app (for context)
    theme: str = ""     # selected theme (for context)
    splunk_user: str = ""

@ui_router.post("/ui/interview", dependencies=[Depends(_verify_ui_token)])
async def start_interview(body: InterviewRequest, request: Request) -> dict:
    manager = request.app.state.session_manager

    refinement_prompt = _build_interview_prompt(body.prompt, body.app, body.theme)

    session = await manager.create_session(
        command="__interview__",
        arguments=refinement_prompt,
        mode="interview",
        splunk_user=body.splunk_user,
    )
    return {"session_id": session.session_id, "status": session.status.value}
```

The `command` validation in `POST /ui/run` checks the command against `app.state.commands`. The `/ui/interview` endpoint bypasses this validation entirely (it does not call `/ui/run`). The `__interview__` sentinel never touches the command catalog.

`_run_agent_task` builds the subprocess prompt as `f"/{session.command} {session.arguments}"`. For interview sessions this produces `/__interview__ <refinement_prompt>`, which is not a valid slash command. The claude CLI in `-p` mode with `--output-format stream-json` will treat this as a plain message to the default agent — the refinement prompt is the full instruction.

Alternatively: the interview agent can be defined as a proper subagent in `.claude/agents/interview-agent.md` and invoked with the `--agent` flag or via a lightweight slash command. Either works; the key constraint is that `_run_agent_task` constructs the prompt as a string passed to `-p`, so the agent's instructions must be embedded in that string or referenced via an existing mechanism the CLI accepts.

---

## Architectural Patterns

### Pattern 1: Mode Flag on SessionInfo (Minimal Surface Area)

**What:** Add a single `mode` field to `SessionInfo`. All session management logic (Q&A gate, watchdog, cleanup, cancellation, SSE stream, event buffer) is shared between build and interview sessions. Only the terminal event handling branches.

**When to use:** When two session types share 95% of their lifecycle and differ only at the terminal output.

**Trade-offs:** Session manager is slightly more complex. The benefit is that all proven reliability features (watchdog, replay buffer, heartbeat, Q&A gate) apply to interview sessions with zero additional code.

### Pattern 2: Overlay-on-Blur (Reused Pattern)

**What:** During `'interviewing'`, the form renders with `blur-sm brightness-50 pointer-events-none`. The `NinjaInterviewOverlay` renders as `absolute inset-0 z-20`. This is the exact same pattern used during `'running'`.

**When to use:** Whenever a modal workflow runs over a form that should remain mounted (preserving its state for when the workflow ends or is cancelled).

**Trade-offs:** The form's prompt text, app selection, and theme selection are preserved in-memory during the interview. When the user approves the refined prompt, `handleBuild` uses the original app and theme selections to reconstruct the final `--app` and `--theme` flags appended to the refined prompt.

### Pattern 3: Separate Stores for Separate Lifecycles

**What:** `interviewStore` is a distinct Zustand store from `workflowStore`. Interview state is reset by `interviewStore.reset()` independently of build session state.

**When to use:** When two state domains have different shapes and different reset conditions. Mixing them into one store requires mode-conditional fields that are permanently dead during the other mode.

**Trade-offs:** Two stores to reason about. However, the strict handoff (`interviewStore.reset()` → `startSession()` in workflowStore) ensures only one store is "active" at a time. The stores are never simultaneously non-idle.

---

## Anti-Patterns

### Anti-Pattern 1: Reusing /ui/run for the interview

**What people do:** Pass a special `command: "__interview__"` or `command: "dash:studio:interview"` to the existing `/ui/run` endpoint.

**Why it's wrong:** `/ui/run` validates command names against the introspected command catalog (T-02-08). An interview is not a slash command cataloged from `.claude/commands/`. Adding a fake entry to the catalog pollutes the command grid. Skipping the validation for special sentinels creates a code path that bypasses a security control.

**Do this instead:** A dedicated `/ui/interview` endpoint that never touches the command catalog. It constructs the refinement prompt directly and calls `create_session(mode="interview")`.

### Anti-Pattern 2: Storing refined prompt in workflowStore before the build starts

**What people do:** Add `refinedPrompt: string | null` to workflowStore, set it from `useInterviewSSE`, then read it back in `handleBuild`.

**Why it's wrong:** `workflowStore.reset()` clears all session state. If the user triggers reset between `interviewStore.setRefinedPrompt()` and `handleBuild()` (a timing edge case), the refined prompt is lost and the build fires with an empty arguments string. The refined prompt should travel as a direct parameter, not as shared state that can be wiped.

**Do this instead:** Pass the refined prompt as a function parameter: `handleBuild(refinedPrompt: string)`. Capture the value from `interviewStore` inside the `RefinedPromptCard` click handler before calling `interviewStore.reset()`.

### Anti-Pattern 3: Opening two EventSources simultaneously

**What people do:** Leave the interview SSE stream open while opening the build SSE stream, resulting in two active EventSource connections.

**Why it's wrong:** `useSSEStream` opens an EventSource when `sessionId !== null`. If `interviewStore.sessionId` and `workflowStore.sessionId` are both non-null at the same render, two streams are open. Events from the lingering interview stream may dispatch into the wrong handler. The interview session has already reached COMPLETE by the time the build starts — its SSE stream will emit nothing new — but the open connection wastes resources and creates confusion.

**Do this instead:** `interviewStore.reset()` nulls `interviewStore.sessionId` before `workflowStore.startSession(buildSessionId)` is called. React batches both state updates; only the build stream is open after the next render.

### Anti-Pattern 4: Re-implementing the Q&A gate for the interview

**What people do:** Build a new answer submission mechanism for interview clarifying questions, separate from the existing `POST /ui/answer/{id}` endpoint.

**Why it's wrong:** The Q&A gate in `_run_agent_task` (the `qa_event.asyncio.Event` mechanism) works the same for interview and build sessions. The `ClarifyingQuestionPanel` can post answers to `/ui/interview/{id}/answer` which routes to the same `inject_answer()` implementation. There is no reason to duplicate this.

**Do this instead:** The `/ui/interview/{id}/answer` endpoint calls `manager.inject_answer()`. The `ClarifyingQuestionPanel` is essentially the same as the existing `QuestionForm` component, just rendered inside `NinjaInterviewOverlay` instead of the running overlay.

---

## Integration Points Summary

### Gateway

| File | Change |
|------|--------|
| `agent-gateway/src/ui/session.py` | Add `mode: Literal["build","interview"] = "build"` to `SessionInfo`; branch at result handler; accept `mode` in `create_session()` |
| `agent-gateway/src/ui/router.py` | Add `InterviewRequest` model; add `POST /ui/interview`, `GET /ui/interview-stream/{id}`, `POST /ui/interview/{id}/answer`, `POST /ui/interview/{id}/cancel`; extract shared `event_generator` helper |
| `agent-gateway/src/main.py` | No changes — session manager is reused, lifespan unchanged |

### React

| File | Change |
|------|--------|
| `src/stores/interviewStore.ts` | NEW — interview phase, session ID, understanding text, question, refined prompt |
| `src/hooks/useInterviewSSE.ts` | NEW — subscribes to interview stream, routes events to interviewStore |
| `src/components/interview/NinjaInterviewOverlay.tsx` | NEW — container with hero illustration + three sub-panels |
| `src/components/interview/UnderstandingCard.tsx` | NEW — streams progress text from interview agent |
| `src/components/interview/ClarifyingQuestionPanel.tsx` | NEW — renders questions, posts answers (same pattern as QuestionForm) |
| `src/components/interview/RefinedPromptCard.tsx` | NEW — editable refined prompt + "Build Dashboard" button |
| `src/views/DashboardsView.tsx` | MODIFIED — add `'interviewing'` to `pageState` union; add `handleInterviewStart`, `handleInterviewCancel`, `handleBuild`; wire `useInterviewSSE`; render `NinjaInterviewOverlay` when `pageState === 'interviewing'` |
| `src/components/dashboard/forms/CreateForm.tsx` | MODIFIED — add `onInterview` prop; add "Review with Ninja" primary button and "Build Directly" secondary link |

### Unchanged

| File | Why Unchanged |
|------|--------------|
| `src/hooks/useWorkflowSSE.ts` | Build pipeline SSE handling is untouched |
| `src/hooks/useSSEStream.ts` | Reused inside `useInterviewSSE` — accepts any `gatewayUrl` + `sessionId` |
| `src/stores/workflowStore.ts` | No new fields needed for interview; `startSession()` is called after interview completes |
| `src/components/pipeline/PipelineDAG.tsx` | Build pipeline overlay unchanged |
| `src/components/workflow/QuestionForm.tsx` | Mid-run Q&A unchanged; `ClarifyingQuestionPanel` is a sibling, not a replacement |
| `agent-gateway/src/ui/introspect.py` | Interview is not a command; no catalog entry needed |

---

## Scaling Considerations

Single-user, single-session control plane. The interview adds one more possible concurrent Claude subprocess (if interview + build could overlap — they cannot, by design). No scaling changes needed. The `MAX_CONCURRENT_AGENTS` semaphore in `HookRouter` governs ML alert agents, not UI workflow sessions.

---

*Architecture research for: Splunk Ninja UI v1.5 — Ninja AI Interview intercept layer*
*Researched: 2026-04-13*

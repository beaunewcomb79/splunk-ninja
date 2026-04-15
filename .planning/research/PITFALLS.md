# Pitfalls Research

**Domain:** Pre-execution AI interview overlay inserted between form submission and build pipeline — SSE lifecycle, subprocess management, SVG rendering in Splunk Web, state handoff
**Researched:** 2026-04-14
**Confidence:** HIGH for gateway/session patterns (verified against live session.py, router.py, useSSEStream.ts, DashboardsView.tsx); MEDIUM for SVG/illustration rendering in Splunk Web (Mako template is full-page, not iframe — changes the constraint profile significantly); LOW for subprocess lifecycle edge cases at the OS level (inferred from existing watchdog + SIGTERM patterns)

---

## Critical Pitfalls

---

### Pitfall 1: Two Concurrent EventSource Connections After Interview → Build Transition

**What goes wrong:**
When the interview session completes and the build session starts, there is a window where two `EventSource` connections are open simultaneously — one for the completed interview session and one for the new build session. Both deliver events to the same `handleSSEEvent` callback in `useWorkflowSSE`. Events from the lingering interview stream (stale `complete` or residual `heartbeat` events from the buffer replay) are processed as if they came from the build session. `completeSession()` is called prematurely. The pipeline DAG transitions to "complete" before the Builder even starts.

**Why it happens:**
`useSSEStream` opens a new `EventSource` when `sessionId` changes. The cleanup for the old connection runs in the same `useEffect` return function — but only on the *next render*. If `setSessionId(buildSessionId)` and `startSession(buildSessionId)` fire in the same synchronous React event, the old `EventSource.close()` has not yet run. Meanwhile, the gateway's 500-event replay buffer for the interview session immediately replays the `complete` event to any reconnecting client, and the now-open build `EventSource` gets it.

**How to avoid:**
The gateway already scopes replay to a specific `session_id` path: `GET /ui/stream/{session_id}`. As long as the frontend uses a different URL for the build session, the interview stream's replay never reaches the build handler. The actual danger is keeping a stale `EventSource` reference. Ensure `sessionId` in Zustand is the single mutable reference; `useSSEStream` depends on it, so its cleanup fires atomically. Do not store `sessionId` in local component state in the interview overlay — use `workflowStore.sessionId` only. Call `startSession(buildId)` once and let the hook's dependency change close the old stream. Add a smoke test: after interview completes and build starts, verify exactly one `EventSource` in browser Network tab.

**Warning signs:**
- `phase === 'complete'` immediately after build session starts (before any progress events)
- Pipeline DAG shows all steps idle then suddenly complete with no intermediate `running` states
- Two `/ui/stream/` URLs active simultaneously in Network tab

**Phase to address:**
Phase 1 (gateway interview endpoint) — design the two-session handoff protocol before writing a line of React.

---

### Pitfall 2: Interview Subprocess Left Alive After User Closes the Overlay

**What goes wrong:**
The user opens the interview overlay, answers one question, then clicks "X" or navigates away. The frontend closes the `EventSource` and unmounts the overlay. But the gateway's `WorkflowSessionManager` still holds an active `SessionInfo` with a live `claude` subprocess. The subprocess runs to completion (or times out at 60 seconds), consuming CPU and Claude API tokens. If the user immediately clicks "Create Dashboard" again, the gateway returns HTTP 409 ("Session already active") and the build cannot start.

**Why it happens:**
The interview overlay's `onClose` handler calls no cleanup API. The `EventSource` closes (client-side), but the server-side subprocess runs independently. The existing watchdog timeout is 60 seconds — a user can easily return and try to start the build within that window.

**How to avoid:**
Add a `useEffect` cleanup in the interview overlay that calls `POST /ui/cancel/{sessionId}` if the session is still active when the component unmounts. This is the same pattern used by the existing `AbortButton`. The gateway's `cancel_session()` already handles SIGTERM + status transition correctly. Do not rely on the watchdog to clean up abandoned interview sessions — 60 seconds is too long for a UX that expects the user to transition to the build pipeline immediately.

```typescript
useEffect(() => {
  return () => {
    if (interviewSessionId && interviewPhase === 'running') {
      fetch(`${gatewayUrl}/ui/cancel/${interviewSessionId}`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${authToken}` },
      }).catch(() => {})
    }
  }
}, [interviewSessionId, interviewPhase, gatewayUrl, authToken])
```

**Warning signs:**
- HTTP 409 returned by `/ui/run` immediately after closing the interview overlay
- `ps aux` on the gateway server shows multiple `claude` processes after repeated overlay open/close cycles
- Activity dashboard shows sessions stuck in `running` status with no events for 30+ seconds

**Phase to address:**
Phase 1 (interview overlay component) — add the cleanup `useEffect` before adding any other feature to the overlay.

---

### Pitfall 3: Gateway's Single-Session Lock Blocks the Build If the Interview Session Completes Without Being Cleared

**What goes wrong:**
`WorkflowSessionManager` enforces at most one active session via `get_active_session()`. A session is "active" if its status is `RUNNING` or `PAUSED_FOR_QUESTION`. When the interview session completes (`COMPLETE`), its status transitions out of active — good. But there is a brief race: the `complete` SSE event is sent to the client, the frontend calls `startSession(buildId)` and immediately calls `POST /ui/run` for the build. If the Python event loop has not yet processed the session's status update to `COMPLETE` (because `_run_agent_task` finishes asynchronously), the lock check in `create_session()` may see the interview session still as `RUNNING` and return 409.

**Why it happens:**
`create_session()` acquires `_lock`, calls `get_active_session()`, and checks the status synchronously. The `_run_agent_task` coroutine sets `session.status = WorkflowStatus.COMPLETE` inside its own event loop turn. If the frontend fires `POST /ui/run` before Python processes that turn, the 409 is returned spuriously.

**How to avoid:**
Add a short client-side delay (250ms) between receiving the interview `complete` SSE event and firing `POST /ui/run` for the build. This is not busy-polling — it is a single `setTimeout` to allow the event loop to settle. Alternatively, expose a `POST /ui/interview/complete` endpoint that explicitly clears the interview session reference before returning, and have the frontend call it synchronously before starting the build. The explicit endpoint is cleaner but requires more gateway code.

For the simpler fix: a 250ms delay in the `useEffect` that watches for `interviewPhase === 'complete'` before calling `onBuildReady(refinedPrompt)` is sufficient.

**Warning signs:**
- Intermittent HTTP 409 when transitioning from interview to build (not 100% reproducible)
- The race is more likely on slow machines or when the Claude subprocess returns quickly (e.g., a one-question interview)
- Works in dev but fails occasionally in the Splunk Web embedded context (slower JS event loop)

**Phase to address:**
Phase 1 (gateway interview endpoint + Phase 2 frontend transition logic) — document the 250ms delay as intentional in code comments, not a TODO.

---

### Pitfall 4: SVG Illustration Assets Block if Loaded via Absolute URLs That Violate Splunk's CSP

**What goes wrong:**
The Ninja hero illustration is referenced via an absolute URL (e.g., `https://cdn.example.com/ninja-hero.svg` or even `http://localhost:3000/assets/ninja.svg`). Splunk Web enforces a Content Security Policy that blocks `img-src` for external origins and `data:` URIs for scripts. The illustration silently fails to load. The overlay renders with a broken image or empty space where the hero should appear.

**Why it happens:**
The Mako template (`control_plane.html`) serves the React app as a full-page view, not inside an iframe. Splunk Web's CSP applies to the entire page. Any asset that is not served from the same origin (the Splunk Web server at `:8000`) or from the gateway (which is a different host) will be blocked.

**How to avoid:**
Bundle the SVG directly as a React component (inline SVG). Do not reference it via `<img src="...">` unless the URL is relative to the Splunk app's static assets directory. The correct path for a static asset is:
```
/static/app/Splunk_Ninja/ui/assets/ninja-hero.svg
```
But the safest approach is to inline the SVG as a JSX component — no network request, no CSP issue, tree-shakeable, and animatable via CSS/Framer Motion. Build the illustration as `NinjaHero.tsx` that exports a React component rendering the SVG inline.

**Warning signs:**
- Browser console shows `Refused to load image ... violates Content Security Policy`
- `<img>` element renders with broken icon in the overlay
- Asset loads fine in local dev (Vite dev server, no Splunk CSP) but not in the built Splunk app

**Phase to address:**
Phase 2 (illustration asset) — inline the SVG from the start; do not use `<img src>` with any external or data URI.

---

### Pitfall 5: Interview Agent Asks Questions One at a Time — Users Experience a 10-Second Interrogation

**What goes wrong:**
The interview agent makes multiple sequential `AskUserQuestion` tool calls: one for "What data source?", pause for answer, one for "What KPIs?", pause for answer, one for "What time range?", pause for answer. Each round-trip takes 3-8 seconds (LLM inference + SSE delivery). A 3-question interview takes 20+ seconds of total wall-clock time in which the user is waiting for the next question to appear. Users who expected the AI to "review and ask" perceive this as broken or unusually slow.

**Why it happens:**
The agent prompt does not explicitly instruct batch questioning. Claude naturally asks follow-ups sequentially, as it would in a conversation. Without an instruction to batch, it mirrors human conversational patterns.

**How to avoid:**
The interview agent's system prompt must include explicit instructions:

> "Ask all clarifying questions in a single `AskUserQuestion` call. Do not make multiple sequential tool calls — gather all questions you need to ask, then call `AskUserQuestion` exactly once with the complete array of questions (maximum 4 items). If the user's description is complete, do not ask any questions — return the refined prompt directly."

The existing `QuestionForm` in the frontend supports multi-question arrays in a single `question` SSE event. The gateway does not need changes — the agent just needs the right prompt constraint.

**Warning signs:**
- SSE stream shows multiple sequential `question` events (multiple `tool_use_id` values for `AskUserQuestion`)
- Interview overlay appears to reload a new question form after the user submits an answer
- Total interview time exceeds 15 seconds for a 3-question set

**Phase to address:**
Phase 1 (interview agent definition in `.claude/agents/`) — write the agent prompt constraint before any testing.

---

### Pitfall 6: State Machine Mismatch — Interview Overlay Uses `phase` From workflowStore, Which Is Reset When Build Starts

**What goes wrong:**
The interview overlay reads `phase` from `workflowStore` to determine if it should show "waiting for answer" vs. "processing". When `startSession(buildSessionId)` is called to begin the build, `workflowStore.startSession()` resets `phase` to `'running'` and clears `currentQuestion`. If the interview overlay is still mounted (waiting for the "confirm" click), it abruptly loses its state — the "Your prompt has been refined" card disappears and the overlay shows a blank running state.

**Why it happens:**
`workflowStore` is a single-session store. It does not have separate namespaces for an interview session vs. a build session. Calling `startSession()` for the build clobbers the interview phase state.

**How to avoid:**
Keep interview state in a separate, local store or component state — do not use `workflowStore` for the interview session. The interview overlay should manage its own:
- `interviewSessionId: string | null`
- `interviewPhase: 'idle' | 'running' | 'paused' | 'complete' | 'error'`
- `interviewQuestion: QuestionPayload | null`
- `refinedPrompt: string | null`

Only call `workflowStore.startSession()` when the user clicks "Build Dashboard" on the approval card. The `useSSEStream` hook for the interview should accept its own `sessionId` prop — do not rely on `workflowStore.sessionId` during the interview phase. This mirrors the guidance in `DashboardsView.tsx` comments (Pitfall 3 in the existing research — "do NOT use workflowStore.selectCommand").

**Warning signs:**
- Interview overlay disappears or resets when the build session starts
- `currentQuestion` in workflowStore is null after the user clicks "Build Dashboard"
- `workflowStore.phase` transitions to `'running'` while the interview overlay is still showing the refined prompt

**Phase to address:**
Phase 2 (interview overlay state design) — define the local state shape before writing any overlay rendering logic.

---

### Pitfall 7: The "Refined Prompt" Returned by the Interview Agent Is Not Machine-Parseable

**What goes wrong:**
The interview agent returns a result that includes the refined prompt embedded in narrative text: "Based on your answers, here is the refined prompt: *[prompt]*. Good luck with your dashboard!" The frontend needs to extract the refined prompt cleanly to populate the approval card's editable textarea. Regex parsing of agent narrative text is brittle — any variation in the agent's phrasing breaks extraction.

**Why it happens:**
Without a structured output contract, Claude returns human-readable narrative by default. The frontend must then parse this narrative to extract the actual refined prompt.

**How to avoid:**
The interview agent must return the refined prompt in a structured format. Two options:

Option A (recommended): Instruct the agent to call a `ReturnRefinedPrompt` tool at the end of the interview. The tool input is `{ "refined_prompt": "..." }`. The gateway captures this tool call from the `stream-json` output and writes a custom SSE event `{ type: "refined_prompt", prompt: "..." }`. The frontend listens for this event type.

Option B: Instruct the agent to emit a clearly delimited marker in its final text output: `REFINED_PROMPT_START\n[prompt]\nREFINED_PROMPT_END`. The frontend parses between the markers. This is fragile but requires zero gateway changes.

Option A is more work but eliminates the parsing problem entirely. The gateway's `_route_stream_json_line` function already handles custom tool names — add `ReturnRefinedPrompt` to the routing logic alongside `AskUserQuestion`.

**Warning signs:**
- Approval card shows the full agent narrative instead of just the refined prompt
- Approval card textarea is empty because the regex failed to extract
- Agent occasionally includes extra sentences after the marker and the regex includes them

**Phase to address:**
Phase 1 (interview agent definition + gateway routing) — define the structured output contract before any frontend work.

---

## Technical Debt Patterns

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Reuse `workflowStore.phase` for interview state | No new state to manage | `startSession()` for build clobbers interview state; overlay disappears mid-review | Never — separate state is required |
| Parse refined prompt with regex from agent narrative | No gateway changes needed | Brittle; breaks on any phrasing variation; requires re-testing after every agent prompt edit | Only in a throwaway prototype |
| Skip `POST /ui/cancel` on overlay unmount | Less code | Abandoned interview subprocesses block subsequent builds with HTTP 409 | Never — the cleanup useEffect is 5 lines |
| 60-second watchdog to clean up abandoned interview sessions | Zero frontend changes | 60-second gap where the user gets 409 if they try to start the build | Only if the interview session is designed to be short-lived (<5s) |
| Inline SVG via `<img src>` pointing to gateway URL | Simpler than a JSX component | Blocked by Splunk Web CSP in production; works in dev, fails silently in prod | Never — inline JSX SVG is the only safe approach |

---

## Integration Gotchas

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| Two SSE sessions in sequence | Hold `sessionId` in local state so cleanup doesn't fire on Zustand update | Store only the build `sessionId` in `workflowStore`; hold interview `sessionId` in component state; `useSSEStream` for interview is a separate hook instance |
| Gateway `WorkflowSessionManager` single-session lock | Fire `POST /ui/run` (build) immediately on interview `complete` event | Add 250ms delay or explicit session-clear endpoint before starting the build session |
| SVG illustration + Splunk Web CSP | Reference illustration via `<img src="/static/app/...">` | Export the SVG as a React component (inline JSX); zero network requests, zero CSP issues |
| `ReturnRefinedPrompt` tool + gateway routing | Forget to add the tool name to `_route_stream_json_line` handling | Add it explicitly alongside `AskUserQuestion` in `session.py` |
| Interview agent `AskUserQuestion` tool use | Session enters `PAUSED_FOR_QUESTION` state; existing Q&A gate in `session.py` blocks the subprocess readline loop as designed — this is correct behavior for the interview phase | No change needed to gateway Q&A mechanics; interview questions flow through the same `inject_answer` endpoint |

---

## Performance Traps

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| Interview subprocess starts before user has reviewed the form | Claude tokens consumed; user may cancel immediately after; cost waste | Gate `POST /ui/run` (interview) behind the "Review with Ninja" button click — never auto-start | Every premature mount of the interview overlay |
| SVG illustration re-renders inside Framer Motion AnimatePresence | Hero illustration flickers on every phase transition in the overlay | Extract `NinjaHero` outside AnimatePresence scope; animate only the surrounding layout | Visible at 60fps Framer Motion spring animations |
| Interview SSE stream left open after overlay close | Gateway receives no `cancel` call; subprocess runs 60s; HEC gets spurious `error` event at timeout | `useEffect` cleanup calls `POST /ui/cancel` | Every abandoned interview session |
| `useSSEStream` for interview shares `onEvent` callback reference with build stream | `handleSSEEvent` in `useWorkflowSSE` updates `workflowStore.steps` from interview events | Interview hook must use a separate, interview-specific event handler that updates local state only | Every interview SSE event during the interview phase |

---

## UX Pitfalls

| Pitfall | User Impact | Better Approach |
|---------|-------------|-----------------|
| No escape from the interview — "X" button absent | User feels trapped; only way out is browser back | Always show an "X" in the overlay; confirm with "Cancel interview?" dialog; clean up the session on dismiss |
| Interview overlay appears over a blurred form but the blur doesn't reset after "Back" | User returns to the form view but the background stays blurred | `blur-sm brightness-50` class is applied only when `pageState === 'running'`; confirm that dismissing the interview resets `pageState` to `'form'` |
| Approval card shows raw agent narrative, not just the refined prompt | User is confused about what the AI produced | Structured output contract (`ReturnRefinedPrompt` tool or delimiter) is mandatory |
| "Build Dashboard" on the approval card doesn't clearly indicate a second network call will happen | User clicks "Build" and sees a spinner — no indication what's happening | Show explicit loading text: "Sending to Builder..." during the 250ms delay + `/ui/run` call |
| Interview asks the same questions as the form (app, theme, layout) | User answered these in the form; being asked again feels broken | The interview agent prompt must receive the already-selected `app`, `theme`, and `layout` in its context; do not ask about fields already filled |

---

## "Looks Done But Isn't" Checklist

- [ ] **Interview session cleanup:** Close the interview overlay mid-interview, then immediately click "Create Dashboard" — the build starts without a 409 error.
- [ ] **Single EventSource:** After interview completes and build starts, the browser Network tab shows exactly one open `/ui/stream/` connection.
- [ ] **Batch questions:** The interview agent fires exactly one `question` SSE event (with up to 4 items in the array) — not multiple sequential `question` events.
- [ ] **Structured refined prompt:** The approval card's textarea shows only the refined prompt text — not agent narrative around it.
- [ ] **SVG illustration in built app:** The Ninja hero illustration renders in the Splunk Web production build (not just Vite dev server) — verify in browser at `http://splunk:8000/app/Splunk_Ninja/control_plane`.
- [ ] **Interview state isolation:** After the interview overlay transitions to "build running", the approval card does not flash or disappear — the build's `startSession()` call does not affect the interview overlay's local state.
- [ ] **No 409 race condition:** Run the interview 10 times in rapid succession (fast completions) — zero 409 errors when transitioning to build.
- [ ] **Form fields not re-asked:** The interview agent never asks "which app?" or "which theme?" when those fields were already selected in the wizard.

---

## Recovery Strategies

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| Two concurrent EventSource connections | LOW | Ensure `useSSEStream` for interview is instantiated with interview-specific `sessionId`; build `sessionId` only goes to `workflowStore`; one hook instance per session |
| Subprocess left alive after overlay close | LOW | Add 5-line cleanup `useEffect` to interview overlay; test by checking `ps` after close |
| Single-session lock 409 on fast transitions | LOW | Add 250ms `setTimeout` in the interview→build transition handler |
| Structured refined prompt not parsed | MEDIUM | Implement `ReturnRefinedPrompt` tool in gateway `_route_stream_json_line`; add `refined_prompt` SSE event type to frontend SSE type union |
| SVG loads via `<img>` and breaks in Splunk Web | LOW | Convert to inline JSX component; copy SVG markup into a `.tsx` file; remove the `<img>` |
| Interview state clobbered by `workflowStore.startSession()` | MEDIUM | Move all interview phase state to local component state or a dedicated `interviewStore`; audit all `useWorkflowStore()` calls in the overlay |

---

## Pitfall-to-Phase Mapping

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| Dual EventSource on interview→build transition | Phase 1 (session lifecycle design) | Network tab shows one active stream at all times |
| Subprocess left alive on overlay close | Phase 1 (interview overlay component) | POST `/ui/cancel` fires on unmount; `get_active_session()` returns None immediately after |
| 409 race on fast interview→build sequence | Phase 1 (gateway) + Phase 2 (frontend transition) | 10 rapid interview→build cycles, zero 409 errors |
| SVG illustration blocked by Splunk CSP | Phase 2 (illustration asset) | Illustration renders in production Splunk Web build |
| Agent asks questions one at a time | Phase 1 (agent prompt definition) | SSE stream contains exactly one `question` event per interview |
| Interview state clobbered by build `startSession()` | Phase 2 (interview overlay state design) | Approval card stable after build begins |
| Unstructured refined prompt return | Phase 1 (agent prompt + gateway routing) | Approval card textarea contains only the prompt, no narrative |

---

## Sources

- Live codebase: `agent-gateway/src/ui/session.py` — `WorkflowSessionManager._lock`, `get_active_session()`, `_run_agent_task`, 60s watchdog, `_cleanup()`, `PAUSED_FOR_QUESTION` state gate
- Live codebase: `agent-gateway/src/ui/router.py` — `/ui/stream/{session_id}` replay buffer, `/ui/cancel/{session_id}` SIGTERM, 409 conflict handling
- Live codebase: `apps_source/Splunk_Ninja/ui-src/src/hooks/useSSEStream.ts` — EventSource lifecycle, `useEffect` dependency on `sessionId`
- Live codebase: `apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` — existing overlay pattern (blur + absolute positioned div), `selectedCommand` in local state pattern, abort handler
- Live codebase: `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` — `startSession()` reset behavior, single-session state model
- Live codebase: `apps_source/Splunk_Ninja/appserver/template/control_plane.html` — full-page Mako template (not iframe); CSP applies at Splunk Web page level
- Existing PITFALLS.md (v1.4) — Pitfall 3: interview + build session confusion (Option A recommendation: separate sessions), Pitfall 6: stale SSE reference after session transition

---
*Pitfalls research for: v1.5 Ninja AI Interview overlay — pre-build interview, two-session SSE lifecycle, SVG illustration, gateway subprocess, state handoff to build pipeline*
*Researched: 2026-04-14*

# Domain Pitfalls

**Domain:** React UI embedded in Splunk Enterprise app, real-time agent orchestration via Gateway API
**Researched:** 2026-04-12 (v1.0); updated 2026-04-13 (v1.2 additions)
**Confidence:** MEDIUM — Core pitfalls verified via community sources, official docs, and GitHub issues. Some Splunk-specific behaviors are LOW confidence where only community reports exist.

---

## Critical Pitfalls

Mistakes that cause rewrites, deployment failures, or invisible breakage in production.

---

### Pitfall 1: AMD/RequireJS War with Webpack (Splunk Module System)

**What goes wrong:** Splunk Web runs RequireJS (AMD) at the page level. When a Webpack-bundled React app also runs on that page, the two module loaders fight for control. Errors manifest as `ReferenceError: __WEBPACK_EXTERNAL_MODULE_splunkjs_mvc_utils__ is not defined` or `Module name 'splunkjs/mvc/utils' has not been loaded yet for context`. Marking SplunkJS modules as `externals` in webpack causes them to be referenced before RequireJS has loaded them, crashing silently.

**Why it happens:** RequireJS intercepts `define()` globally. Webpack bundles ship with their own `__webpack_require__` that assumes synchronous module resolution. The two systems are architecturally incompatible at the global scope.

**Consequences:** The React app either fails to mount entirely, or mounts but cannot access any SplunkJS SDK functions (token system, search managers). Error messages appear only in the browser console, not in Splunk logs, making them invisible to ops teams.

**Prevention:**
- Output the Webpack bundle as UMD format (`output.libraryTarget: 'umd'`) and load it inside a RequireJS `require([...], function() { ... })` wrapper in the Splunk HTML page. This ensures RequireJS loads first, then hands off to the React entrypoint.
- Alternatively, isolate the React page completely: serve it as a standalone page via `appserver/static/` with no RequireJS involvement. Use the Splunk REST API (`/splunkd/`) for backend calls rather than SplunkJS SDK objects.
- Do NOT use `@splunk/create` (Splunk UI Toolkit) unless you are on the supported enterprise version — it has its own webpack config that may not apply to vanilla Enterprise 9.4.
- Never include `@splunk/react-ui` more than once in the bundle — Webpack aliases must deduplicate it.

**Warning signs:**
- Browser console: `define is not a function` or `require is not defined`
- React app mounts but SplunkJS calls return undefined
- Webpack build succeeds but page renders blank

**Phase:** Phase 1 (React page scaffolding). Address before any feature work.

---

### Pitfall 2: Splunk's Content Security Policy Blocks Inline Scripts and External WebSocket Origins

**What goes wrong:** Splunk 9.x sets a `Content-Security-Policy` header on all pages it serves. By default, `script-src` does not allow `'unsafe-inline'` or arbitrary external `connect-src` origins. React build tools (CRA, Vite) often inject small inline scripts into `index.html`. CSS-in-JS libraries (styled-components, Emotion) inject inline `<style>` tags at runtime. Any of these will be silently blocked by CSP without an obvious error in Splunk logs.

The Gateway API (on a separate host/port) is a cross-origin `connect-src` target. Without explicit CSP allowance, WebSocket and SSE connections to the gateway will be blocked by the browser, with the error appearing only in the browser's Network tab.

**Why it happens:** Splunk controls `web.conf` and its CSP headers. App developers do not control response headers from Splunk Web — they can only influence via `web.conf` settings that Splunk exposes, which are limited.

**Consequences:** Complete failure to connect to the Gateway API. Invisible failures if developers only test on localhost (no proxy, no CSP enforcement).

**Prevention:**
- Eliminate all inline scripts from the React build. Configure Webpack to extract the runtime chunk into a separate `.js` file (`runtimeChunk: false` or inject via external `<script>` tag).
- Avoid CSS-in-JS libraries that inject inline styles. Use CSS Modules or external `.css` files instead. Three.js and Framer Motion do not inject inline styles by default — confirm this for any UI library added.
- Add gateway host to Splunk's allowed `connect-src` via `web.conf` `[settings]` section (`xFrameOptionsHeader`, or override via a Splunk app's `appserver/templates/` page that sets its own meta CSP tag).
- Test against a real Splunk instance — not a dev server — from Phase 1. CSP issues are invisible until the app is served from Splunk Web.

**Warning signs:**
- Browser console: `Refused to connect to 'wss://gateway:8443' because it violates the Content Security Policy`
- Styles from a library fail to apply (inline styles blocked)
- App works on dev server but not inside Splunk

**Phase:** Phase 1 (scaffolding/deployment setup). CSP must be resolved before SSE/WebSocket work begins.

---

### Pitfall 3: SSE Connection Exhausted by HTTP/1.1 Browser Limit (6 per origin)

**What goes wrong:** Browser HTTP/1.1 enforces a maximum of 6 concurrent connections per origin. SSE (`EventSource`) holds one connection open indefinitely per stream. If the React app opens more than one SSE stream (e.g., one for workflow status and one for heartbeat), or if a user has the app open in multiple browser tabs, connections pile up and new SSE connections are silently queued or dropped. This is a `Won't fix` in both Chrome and Firefox.

**Why it happens:** SSE is built on long-lived HTTP connections. HTTP/1.1 per-origin connection pooling caps this at 6.

**Consequences:** In a multi-tab scenario (common for Splunk power users), the second tab's agent stream never connects. The UI shows "connecting" indefinitely. The agent continues running on the server; status is simply invisible to the browser.

**Prevention:**
- Use a single shared SSE connection per page and multiplex all event types over it via `event:` type tags. The server sends `event: workflow_status`, `event: heartbeat`, `event: agent_log` on one stream; the React client routes by type.
- If the Gateway API runs on a different origin (not `splunk:8000`), HTTP/2 removes this limit (default 100 streams per connection). Configure Nginx in front of the gateway with HTTP/2 enabled.
- Add a `Last-Event-ID` to every event and implement server-side reconnect replay so reconnecting tabs get missed events.
- Alternatively, use WebSocket (single persistent connection, full-duplex, no per-origin limit) instead of SSE if the browser/proxy environment supports it reliably.

**Warning signs:**
- Opening a second browser tab causes the first or second to stop showing updates
- SSE connection count in browser Network tab reaches 6 total across all tabs
- Heartbeat events stop arriving without any reconnection attempt

**Phase:** Phase 2 (real-time streaming). Design the event multiplexing protocol before implementing.

---

### Pitfall 4: Proxy/Load Balancer Kills SSE and WebSocket Connections at 60s

**What goes wrong:** Enterprise Splunk deployments almost always sit behind Nginx, HAProxy, or a corporate proxy. Default `proxy_read_timeout` in Nginx is 60 seconds. A Claude Code agent task runs 5-30 minutes. The proxy closes the connection mid-stream at 60s; the browser auto-reconnects but the in-flight task context is lost. The gateway continues executing the agent; the UI shows "reconnecting..." forever because the reconnect hits a new SSE stream with no buffered history.

**Why it happens:** Proxies treat connections with no upstream data as idle. If the agent produces no output for 60+ seconds (e.g., waiting for a Claude API response), the proxy times out.

**Consequences:** Users see workflows silently disconnect. The agent continues consuming Claude API credits while the UI shows no progress. Manual recovery (re-querying task status) requires a separate polling endpoint that many implementations don't add until after this bites them.

**Prevention:**
- Send a keepalive comment (`\n: ping\n\n` for SSE, or a `{"type":"ping"}` message for WebSocket) every 15-30 seconds from the gateway, even when the agent produces no output.
- Document required Nginx config for the gateway: `proxy_read_timeout 1800; proxy_send_timeout 1800; proxy_connect_timeout 75;` and `proxy_http_version 1.1; proxy_set_header Upgrade $http_upgrade; proxy_set_header Connection "upgrade";` for WebSocket.
- Implement server-side event buffering with `id:` fields so browser reconnect via `Last-Event-ID` replays the last N events.
- Add a polling fallback endpoint (`GET /tasks/{id}/status`) so the UI can recover task state after a reconnect.

**Warning signs:**
- SSE streams work on localhost but drop after exactly 60s in deployed environment
- Agent task shows "running" in gateway but UI shows "disconnected"
- Nginx error logs show upstream closed connection

**Phase:** Phase 2 (streaming implementation) and Phase 4 (deployment/ops hardening).

---

### Pitfall 5: Claude Code Agent Subprocess Hangs Without Output, Blocking Gateway Event Loop

**What goes wrong:** Claude Code runs as a subprocess (`claude --output-format stream-json`). Known bugs in the Claude Code SDK (documented in GitHub issues #25629, #25979, #18666) cause the subprocess to hang indefinitely when: the stdin is not explicitly connected, the API streaming connection stalls, or the subprocess initialization handshake times out. The FastAPI gateway, running async, becomes blocked waiting for output from a subprocess that will never produce it.

**Why it happens:** The Claude Code subprocess relies on stdin/stdout pipes and has documented edge cases where it enters a wait state without raising an error or timing out. The FastAPI async loop is blocked at `await process.stdout.readline()` forever.

**Consequences:** One hung agent task can block all concurrent slots if the gateway uses a semaphore without a timeout. The gateway appears responsive (health endpoint returns 200) but no new agent tasks complete.

**Prevention:**
- Always wrap subprocess reads with `asyncio.wait_for(..., timeout=N)`. For Claude Code tasks, N should be at minimum 1800 seconds (30 minutes) per task, but individual subprocess reads should have a shorter timeout (e.g., 120s) to detect hangs.
- Run agent subprocesses in a separate process pool (not the asyncio event loop thread) using `asyncio.create_subprocess_exec` with explicit `stdin=PIPE, stdout=PIPE, stderr=PIPE`.
- Implement a watchdog: a background task that tracks last-activity timestamp per running task and sends SIGTERM to hung subprocesses after N minutes of silence.
- Pass `--dangerously-skip-permissions` only in controlled environments; permission prompts that block stdin will cause the same hang.

**Warning signs:**
- Gateway `GET /tasks/{id}` returns `status: running` indefinitely past expected completion time
- No new events appear on the SSE stream for the task
- `ps aux` on the gateway host shows `claude` processes consuming 0% CPU but alive

**Phase:** Phase 2 (gateway agent execution). Build the watchdog from day one, not after the first production hang.

---

### Pitfall 6: Translating CLI Question-Answer Loops to Web UI — Blocking the Wrong Thing

**What goes wrong:** Claude Code agents ask clarifying questions interactively (e.g., "Which theme do you want?"). In the CLI, this blocks the session until the user responds. In a web UI, the naive translation is to display the question and wait for a response — but the waiting happens inside the agent subprocess, which holds the semaphore slot. While one user is slow to answer, no other agent can start. Worse, if the browser tab is closed or the SSE connection drops while a question is pending, the agent hangs forever waiting for stdin that will never come.

**Why it happens:** CLI workflows assume a stateful, synchronous session. The web model is stateless and interrupt-prone.

**Consequences:** Concurrent capacity collapses to 1 effective agent (semaphore exhausted by pending questions). If the gateway restarts, all pending question state is lost and agents are orphaned.

**Prevention:**
- Do not route agent questions through the subprocess stdin pipe. Instead: when the agent emits a question event, the gateway saves the question to task state and responds immediately to stdin with a sentinel (`__PAUSE__`) or pauses the subprocess via SIGSTOP. The SSE stream delivers the question to the UI.
- Implement a dedicated `POST /tasks/{id}/answer` endpoint that resumes the subprocess with the answer injected to stdin.
- Set an answer timeout (e.g., 10 minutes). If no answer arrives, default to the agent's suggested default value or abort the task.
- Design agent prompts to include sensible defaults so the UI can auto-answer low-stakes questions.

**Warning signs:**
- Gateway semaphore is always at max concurrency even during low traffic
- Agent tasks take 10+ minutes even for simple commands
- Browser tab close causes agent to hang indefinitely

**Phase:** Phase 3 (interactive workflow runner). This is the architectural crux of the CLI-to-web translation.

---

## v1.2 Pitfalls: Smart Forms, Live Pipeline, and Themes Restructuring

The following pitfalls are specific to the v1.2 milestone features: fixing SSE-to-pipeline step mapping, replacing the generic CommandForm with per-command smart forms, and restructuring the Themes page to move the carousel into Browse.

---

### Pitfall 15: SSE Step Detection Fails Because Agent Text Is Freeform, Not Structured

**What goes wrong:** The current `_route_stream_json_line` in `session.py` detects pipeline stage transitions by scanning `text_content` for step name keywords (`"Builder"`, `"Optimizer"`, etc.). The Claude agent's actual output during a real run does not reliably contain these exact strings at step boundaries. The agent may say "Running the dashboard builder agent now..." but the capitalization, phrasing, or ordering differs from the hardcoded keyword list. Result: `session.current_step` stays `None` or lags by several events, and `event.step` is never populated in the SSE event. The pipeline DAG nodes never transition to `running` during real execution — they stay `idle` the entire run.

**Why it happens:** The keyword-scan approach was prototyped against expected text patterns but was not validated against actual `stream-json` output from a real multi-agent workflow. The agent prompts do not guarantee structured step-boundary markers in their text output.

**Consequences:** The pipeline DAG — the core visual feature of v1.2 — shows all nodes as idle during real execution. Chat bubbles never appear. The whole animation system appears broken even though SSE events are flowing.

**Prevention:**
- Do not rely on free-text keyword scanning for step detection. Instead, emit explicit step-boundary events from the agent subprocess. Options in order of preference:
  1. Use the Claude CLI `--output-format stream-json` `tool_use` events: when the agent calls a tool with a recognizable name (e.g., `mcp__splunk-mcp__run_query`), infer the current step from the tool namespace.
  2. Add a lightweight `[STEP: Builder]` sentinel pattern to each agent's system prompt and have `session.py` match this pattern specifically, not general text.
  3. Parse the `assistant` message's text for a consistent prefix that the agents already emit (e.g., `"## Dashboard Builder"` headings) — verify against actual output before committing.
- Validate the step detection logic against captured `stream-json` output from a real agent run before building the UI animation layer on top of it.
- Add a debug endpoint (`GET /ui/stream/{session_id}/replay`) that dumps the raw event buffer so step detection can be diagnosed without running a full workflow.

**Warning signs:**
- `event.step` is `null` on all incoming SSE events
- PipelineDAG nodes never leave `idle` status
- `session.current_step` is always `None` in gateway logs

**Phase:** Phase 1 of v1.2 (SSE-to-pipeline fix). This must be solved before any pipeline animation work — it is the root cause of the bug described in the PROJECT.md active requirements.

---

### Pitfall 16: Smart Form Args Are Concatenated as a String, Causing Agent Parsing Failures

**What goes wrong:** The existing `CommandForm` assembles structured field values (app dropdown, theme dropdown, index dropdown) into a flat string like `"--app Splunk_Ninja --theme ocean-breeze --index main"`. When a smart form adds more fields (dashboard name, description, source type) and these are concatenated in an ad-hoc way, the resulting string has inconsistent quoting, ordering, or format. The Claude agent's prompt parser (which expects natural language or a specific argument format) misinterprets the concatenated string and either ignores fields, errors out, or produces output using wrong parameters.

**Why it happens:** The gateway sends `arguments` as a single string (`POST /ui/run body.arguments`). There is no structured schema for what that string contains — the agent command markdown file defines the expected format but the UI assembles the string manually. When each smart form component decides its own serialization format, inconsistencies accumulate.

**Consequences:** Users fill in a smart form with 5 fields, click Run, and the agent ignores 3 of them because the argument string was malformed. This is invisible — no error is raised; the agent just doesn't see those arguments.

**Prevention:**
- Define a canonical argument string format per command in the command markdown file (or a separate `args-schema.json`). The smart form must serialize to that exact format.
- For `dash:studio:create`, the agent expects a natural language description as its primary argument. Structured fields (app, theme) should be appended as `--flag value` suffixes — confirm this against the actual command markdown before implementing.
- Build a `buildArgString(fields: Record<string, string>): string` utility function shared by all smart forms. This centralizes serialization and makes it testable.
- Test the assembled argument string by running the command manually via the gateway CLI before wiring it to the UI.

**Warning signs:**
- Agent produces output for a different app than selected in the form
- Theme is not applied even when selected in the dropdown
- Agent asks clarifying questions about parameters that were already filled in the form

**Phase:** Phase 2 of v1.2 (smart form implementation). Define the argument contract before building any form UI.

---

### Pitfall 17: Per-Command Form Component Routing Causes Stale State When Switching Commands

**What goes wrong:** The v1.2 plan replaces the generic `CommandForm` with per-command smart form components (e.g., `CreateForm`, `UpdateForm`, `DeployForm`). The view's page state machine transitions to `'form'` and renders the appropriate component based on `selectedCommand.slug`. If the user navigates back to the command grid and selects a different command, the previously rendered form component may have stale local state (filled-in fields, validation errors, focus position) from the prior selection. When the same slug is re-selected, React may reuse the component instance via the reconciler (since the key hasn't changed), restoring the stale state.

**Why it happens:** React component identity is determined by type and position in the tree, not by semantic "which command is selected". Without an explicit `key` prop tied to the command identity, the same component type used for two different invocations will be considered the same instance.

**Consequences:** User selects "Create", fills in fields, goes back, selects "Create" again, and sees their previous input — confusing if they intended to start fresh. If the user selects a different command that renders the same component type (e.g., both "Create" and "Update" share a `DashboardOperationForm`), the second form opens with the first command's values pre-filled.

**Prevention:**
- Always pass `key={selectedCommand.name}` to the smart form component. This forces React to unmount and remount the component on every command selection, guaranteeing fresh state.
- In `DashboardsView`, the pattern is: `{pageState === 'form' && selectedCommand && <SmartFormRouter command={selectedCommand} key={selectedCommand.name} onBack={...} onRun={...} />}`. The `key` is non-negotiable.
- Also call `reset()` from `workflowStore` when transitioning back from `'form'` to `'grid'` to prevent workflow state contamination.

**Warning signs:**
- Form shows previous command's values after navigating back and selecting a new command
- Validation errors from a prior form submission appear on a fresh form
- `console.log` shows the same component mounting without unmounting between command selections

**Phase:** Phase 2 of v1.2 (smart form routing). Add the `key` prop in the initial routing implementation, not as a later fix.

---

### Pitfall 18: Shared workflowStore `argumentInput` Contaminated Across Views

**What goes wrong:** Both `DashboardsView` and `ThemesView` call `setArguments(args)` into the single shared `workflowStore`. The store's `argumentInput` field is global state. If the user runs a workflow in `ThemesView` (e.g., `dash:studio:theme`), then navigates to `DashboardsView`, and the previous `argumentInput` is still set (e.g., from the theme form), the run history save will log incorrect arguments for the new workflow. Worse, if the form pre-populates from `argumentInput`, it will show stale values from the other view.

**Why it happens:** `workflowStore` was designed for a single workflow context. Sharing it across two independent views that each have their own command selection and argument flow creates cross-contamination.

**Consequences:** Run history entries show wrong arguments for commands. Forms occasionally pre-populate with arguments from the previous view's run. The audit log is misleading.

**Prevention:**
- Call `reset()` when navigating to a new view (via the view's mount `useEffect`). The `DashboardsView` and `ThemesView` each own their page state machine in local state — `argumentInput` in the global store should be set only at `handleRun` time, not earlier.
- Keep `selectedCommand` in each view's local state (as it currently is in both views — do not lift it into the store). The store only needs `argumentInput` at the moment the workflow starts, not as a persistent pre-form value.
- Consider adding a `currentViewId` field to the store and only reading `argumentInput` when `currentViewId` matches — though the simpler fix (reset on mount) is preferable.

**Warning signs:**
- Run history shows theme command arguments for a dashboard command entry
- Navigating between views causes form fields to flash briefly with stale content
- `workflowStore.argumentInput` is non-empty when no workflow is running and no form is open

**Phase:** Phase 2 of v1.2 (smart form implementation). Validate store reset behavior in integration tests that navigate between views.

---

### Pitfall 19: SSE `step` Field Missing on Complete/Error Events — Last Node Never Turns Green

**What goes wrong:** The `complete` and `error` SSE events are generated from the `result` type in `_route_stream_json_line`. These events are enqueued with `{"output_files": [...], "result": "..."}` as payload — the `step` field is not included. In the view's SSE handler, the `case 'complete'` branch calls `completeSession(event.output_files ?? [])` and optionally `updateStep(event.step, 'complete')` — but `event.step` is `undefined` on completion events, so the final node (Deploy or Validator) never transitions to `'complete'` status. The pipeline DAG ends with the last node stuck in `'running'` even after the workflow finishes.

**Why it happens:** The `complete` event is generated at the gateway level from the `result` stream-json type, not from an agent text event that goes through step detection. The `session.current_step` at completion time may be `"Deploy"` or whatever the last detected step was, but that value is not attached to the completion event.

**Consequences:** The pipeline DAG shows the last node as spinning indefinitely after the workflow completes. The green completion ring never appears. The user thinks the workflow is still running even though the OutputCard shows results.

**Prevention:**
- Include `session.current_step` in the `complete` event payload: `{"output_files": [...], "result": "...", "step": session.current_step}`. One line change in `_route_stream_json_line`.
- Also include step in the `error` event so the errored node turns red.
- In the frontend handler, after `completeSession()`, call `updateStep(PIPELINE_STEPS.last, 'complete')` as a fallback if `event.step` is missing — mark the last known running step as complete.
- Add a test: capture a real workflow's SSE stream and assert that the final `complete` event has a non-null `step` field.

**Warning signs:**
- Workflow outputs appear in OutputCard but the pipeline node remains in `running` status
- `workflowStore.steps` shows all nodes as `'idle'` or one stuck at `'running'` after `phase === 'complete'`
- No `updateStep(..., 'complete')` call executes in the browser's `case 'complete'` handler

**Phase:** Phase 1 of v1.2 (SSE-to-pipeline fix). Fix alongside Pitfall 15 — they are complementary issues in the same event routing path.

---

### Pitfall 20: Carousel Component Moved to ThemesView Browse State Still Subscribes to workflowStore

**What goes wrong:** The current `ThemeScrollStrip` / `CarouselInline` components source their data from `useWorkflowStore((s) => s.themeList)`. When the carousel is refactored to live inside the Browse state of `ThemesView`, the components still read from the global store. If `workflowStore.reset()` is called during a session transition (e.g., user aborts a theme workflow), `themeList` is cleared in the store, and the carousel goes blank — not because themes changed, but because a workflow action flushed unrelated state.

**Why it happens:** `themeList` was co-located in `workflowStore` for convenience during v1.0. It is not workflow state — it is static reference data. Mixing reference data with transient workflow state in one store creates unintended coupling between `reset()` and the carousel's data source.

**Consequences:** After aborting a workflow, the user navigates to the Browse state and sees an empty carousel. A page refresh restores it. The bug is subtle and reproducible only through specific navigation sequences.

**Prevention:**
- Move `themeList` (and `appList`, `indexList`) out of `workflowStore` into a separate `resourceStore` or `contextStore`. These are fetched once on app load and never affected by workflow lifecycle events.
- Alternatively, ensure `workflowStore.reset()` does NOT clear `themeList`, `appList`, or `indexList`. These fields should be excluded from the reset action — they are populated once by `useThemeList()` and `useEffect` context fetches, not by session lifecycle.
- Current `reset()` in `workflowStore.ts` does not touch `themeList` / `appList` / `indexList` (they are omitted from the reset `set()`). Verify this remains true if the reset implementation is touched during v1.2 work.

**Warning signs:**
- Carousel goes blank after aborting a workflow without navigating away
- `workflowStore.themeList.length === 0` immediately after `reset()` is called
- Carousel repopulates only after page reload

**Phase:** Phase 3 of v1.2 (Themes page restructuring). Audit store reset coverage before moving the carousel.

---

### Pitfall 21: Duplicated SSE Handler Logic Across DashboardsView and ThemesView Drifts Out of Sync

**What goes wrong:** `DashboardsView.tsx` and `ThemesView.tsx` each contain identical copies of `parseBubbleMessage()`, `formatLogLine()`, and the `handleSSEEvent` callback. When v1.2 modifies the event handling (e.g., new `audit` event type for the audit log, changed step detection logic), one view is updated and the other is missed. The two views then exhibit different behavior for the same event types — `DashboardsView` shows audit entries while `ThemesView` silently drops them.

**Why it happens:** The views were built in parallel and duplicated the handler inline rather than extracting a shared hook. The duplication is acknowledged in the codebase but was acceptable for v1.1. v1.2 adds a third dimension (audit log) that makes the duplication costly.

**Consequences:** Silent feature divergence: users running theme workflows get less debugging information than users running dashboard workflows. Bugs fixed in one view reappear in the other. Adding a new event type requires changes in two places, which is reliably forgotten.

**Prevention:**
- Extract a `useWorkflowSSE({ gatewayUrl, sessionId, authToken, selectedCommand, sessionStartedAt, argumentInput })` custom hook that encapsulates the entire SSE handler, including `parseBubbleMessage`, `formatLogLine`, `appendLogLine`, `updateStep`, `setQuestion`, `completeSession`, `failSession`, and `saveRunHistory` calls.
- Both `DashboardsView` and `ThemesView` call this single hook. The hook owns all event routing logic.
- This refactor should happen at the start of v1.2 Phase 1 before adding the audit log event type — adding new event handling to a duplicated codebase creates a maintenance trap.

**Warning signs:**
- `parseBubbleMessage` exists in two or more `.tsx` files with minor differences
- A bug fix to the SSE handler in `DashboardsView` is not mirrored in `ThemesView`
- Searching for `case 'progress':` in the codebase returns hits in multiple view files

**Phase:** Phase 1 of v1.2 (SSE-to-pipeline fix / audit log design). Extract the hook before adding new event types.

---

### Pitfall 22: Smart Form "Required Field" Validation Blocks Run but Doesn't Communicate Why

**What goes wrong:** The generic `CommandForm` disables the Run button when `args.trim() === ''`. Smart forms with multiple fields (description, app, index, theme) may have a richer required-field contract: some commands require description OR app name, others require all three. If the smart form disables Run without displaying which field is missing, users are confused by an inert button with no explanation. This is especially likely for `dash:studio:create` where the description is the primary input but app and index are optional — a new user fills in app and index but leaves description blank, and the button stays disabled with no feedback.

**Why it happens:** Copying the existing `isDisabled = args.trim() === ''` pattern into a smart form with multiple fields produces a gate that is hard to reason about from the user's perspective.

**Consequences:** Users experience unexplained friction at the form submission step. Support burden increases. Trust in the UI decreases.

**Prevention:**
- Use inline validation messages below each required field: `<p className="text-destructive text-[12px]">Description is required</p>` rendered conditionally when the field is touched and empty.
- Define a `validate(): string[]` function per smart form that returns an array of error messages. The Run button is disabled when `validate().length > 0`, and each error message is displayed beside its field.
- For `dash:studio:create` specifically: only `description` is required. `app`, `theme`, and `index` are optional (Claude uses defaults or asks interactively). Document this clearly in placeholder text.

**Warning signs:**
- Run button is disabled but no error text explains why
- Users report "the form doesn't work" without being able to identify the missing field
- QA finds the button is disabled when all fields appear filled

**Phase:** Phase 2 of v1.2 (smart form implementation). Design the validation messaging before writing form components.

---

### Pitfall 23: AnimatePresence `mode="wait"` Causes Carousel to Disappear During State Transition

**What goes wrong:** `ThemesView` uses `<AnimatePresence mode="wait">` to animate between `browse`, `form`, and `running` states. `mode="wait"` means the exiting component fully completes its exit animation before the entering component begins. The `ThemeScrollStrip` (carousel) is part of the `browse` state. When the user clicks a command card (transitioning `browse` → `form`), the carousel plays its exit animation (scale down, fade out). During this 200ms window, a slow machine or a re-render loop can cause the carousel to flicker or lose scroll position. On transition back (`form` → `browse`), the carousel re-enters from its initial state — scroll position is reset to 0, losing the user's place.

**Why it happens:** `AnimatePresence mode="wait"` unmounts the exiting component completely. Scroll state on a `div` is attached to the DOM node — when the node is unmounted and remounted, scroll resets. The `selectedThemeIndex` state in `ThemesView` is preserved (it's in React state, not the DOM), but the scroll position of `ThemeScrollStrip`'s inner `div` is lost.

**Consequences:** Users browsing themes, clicking a command, then pressing Back find themselves back at theme index 0. On a theme library with 13 themes, this is annoying. The carousel's scroll position is a lightweight UX detail but one that users notice repeatedly.

**Prevention:**
- Lift the carousel out of the `AnimatePresence` scope. Render it persistently at the top of `ThemesView`, outside the animated state machine. Animate only the command grid and form sections. Use CSS visibility or opacity to hide the carousel when in `form` or `running` state rather than unmounting it.
- Alternatively, store `scrollLeft` position in React state (`useRef` + `onScroll` handler) and restore it via `scrollTo` in the carousel's `useEffect` when it re-mounts.
- `selectedThemeIndex` is already in React state and survives unmount/remount, so the selected theme is preserved — only the scroll position needs explicit preservation.

**Warning signs:**
- Pressing Back from the command form returns the user to theme index 0
- Carousel briefly shows a blank flash during the `browse` → `form` transition
- `ThemeScrollStrip` renders twice per Back navigation (visible in React DevTools)

**Phase:** Phase 3 of v1.2 (Themes page restructuring). Design the persistent carousel layout before implementing the state machine restructure.

---

### Pitfall 24: Gateway `/ui/context` Fetch Happens on Every View Mount — Races With Form Render

**What goes wrong:** Both `DashboardsView` and `ThemesView` fetch `/ui/context` (for app and index lists) via `useEffect` on mount, guarded by `gwStatus !== 'connected'`. Smart forms that render immediately when a command is selected (before the context fetch completes) show empty dropdowns momentarily. If the user clicks "Run" quickly before the fetch resolves, the assembled argument string is missing `--app` and `--index` values.

**Why it happens:** The context fetch is async and takes up to the 10-second `AbortSignal.timeout`. The smart form renders as soon as the user selects a command, which can happen before the context fetch resolves (especially on slow networks or after gateway cold start).

**Consequences:** User sees empty dropdowns in the smart form, selects nothing, runs the workflow, and the agent must ask clarifying questions that the form was supposed to answer. The UX benefit of smart forms is partially negated.

**Prevention:**
- Move the context fetch to app initialization (in `main.tsx` or a top-level `AppShell` effect), not to individual view mounts. Store results in `workflowStore` (as currently done via `setAppList`/`setIndexList`). Views read from the store — which is already populated by the time the user navigates to them.
- Add a loading state to dropdowns: `{appList.length === 0 ? <Skeleton /> : <Select>...}`. Users see a shimmer while context loads, rather than an empty dropdown that might be mistaken for "no apps available".
- Cache the context response with a short TTL (5 minutes) so navigating between views doesn't trigger redundant fetches.

**Warning signs:**
- App dropdown shows empty immediately after selecting a command, then populates 1-2 seconds later
- Running a command immediately after selecting it (before lists load) results in no `--app` in the argument string
- Network tab shows `/ui/context` being fetched multiple times on the same page load

**Phase:** Phase 2 of v1.2 (smart form implementation). Fix the fetch timing before building smart form dropdowns.

---

## Moderate Pitfalls

---

### Pitfall 7: Three.js WebGL Resource Leaks on React Component Unmount

**What goes wrong:** Three.js geometries, materials, and textures are GPU-allocated resources that JavaScript's garbage collector does not automatically release. When the React component hosting a Three.js canvas unmounts (e.g., user navigates away from the pipeline view), the WebGL context and all its resources remain allocated. In a Splunk app where users navigate between views frequently, this accumulates and eventually crashes the browser tab with out-of-GPU-memory errors or causes a WebGL context loss.

**Why it happens:** React's component lifecycle does not know about Three.js objects. `react-three-fiber` addresses some of this, but GLTF models, procedurally created geometries, and dynamically created materials still require explicit `.dispose()` calls.

**Consequences:** Browser tab becomes slow, then stops rendering Three.js, then crashes. Reproducible after navigating in and out of the pipeline view 5-10 times. Difficult to reproduce in short test sessions.

**Prevention:**
- Call `.dispose()` on all geometries, materials, and textures in React component cleanup (`useEffect` return function or `useThree` cleanup).
- Use `react-three-fiber`'s `useFrame` with a frame counter to detect when the component is about to unmount rather than relying on React lifecycle alone.
- Do not create new `BufferGeometry` or `Material` instances on every render. Create once (outside the render loop), reference in the component.
- Limit Three.js to one scene: the animated pipeline view. Do not embed Three.js in every agent card or KPI panel.
- Add a `prefers-reduced-motion` check: if set, replace Three.js animations with a static SVG fallback — this also sidesteps the WebGL resource problem for accessibility-constrained users.

**Warning signs:**
- Browser tab memory grows monotonically in Chrome DevTools (Memory tab)
- Console: `WebGL: CONTEXT_LOST_WEBGL: loseContext: context lost`
- Three.js renders stop updating after several navigation cycles

**Phase:** Phase 4 (animated pipeline viewer). Write a disposal test before any GLTF/geometry work.

---

### Pitfall 8: Framer Motion Drops Frames on Simultaneous Enterprise Dashboard Panels

**What goes wrong:** Framer Motion's animation system runs through React's reconciler. When 10+ agent cards animate simultaneously (entering, progress updating, completing), each animation triggers a React re-render. On moderate hardware (typical enterprise workstation, not a developer MacBook Pro), this drops below 30fps and creates visual jitter on the pipeline view.

**Why it happens:** Framer Motion uses layout animations (`layoutId`) that require measuring DOM elements between frames. Multiple simultaneous layout animations compound this cost.

**Consequences:** The pipeline view feels sluggish. Enterprise users on aging hardware (common in IT ops teams) get a worse experience than on developer hardware where the feature was built.

**Prevention:**
- Use CSS transitions for simple enter/exit animations (opacity, transform). Reserve Framer Motion for complex gesture-driven or layout-shift animations only.
- Batch state updates: don't update 8 agent cards in 8 separate `setState` calls. Collect updates and apply once.
- Set `willChange: 'transform'` on animated elements to hint GPU compositing.
- Add a user preference toggle for reduced animation (beyond `prefers-reduced-motion` — some users don't set that OS preference but still want a static UI).
- Test on a machine with integrated graphics (Intel Iris, not discrete GPU) before marking animations complete.

**Warning signs:**
- Chrome DevTools Performance tab shows layout recalculation > 16ms per frame
- Animation stutters when multiple agents complete simultaneously
- FPS drops below 30 during peak pipeline activity

**Phase:** Phase 4 (animated pipeline viewer). Establish an FPS budget before implementation.

---

### Pitfall 9: Bearer Token Passed in URL or Stored in localStorage — Auth Exposure

**What goes wrong:** The Gateway API uses a bearer token for authentication. The naive web UI implementation stores this token in `localStorage` (accessible to any JS on the page, including third-party Splunk app scripts) or passes it as a URL query parameter (stored in browser history, proxy logs, and Nginx access logs).

**Why it happens:** `localStorage` is the easiest cross-page persistence mechanism in browser JS. URL params are the easiest way to pass state between pages.

**Consequences:** Any malicious or misconfigured Splunk app on the same Splunk instance can read the gateway token from `localStorage`. URL-based tokens appear in server logs, exposing the token to anyone with log access.

**Prevention:**
- Store the gateway token only in `sessionStorage` (cleared on tab close, not accessible across tabs).
- Never include the token in URLs. Use `Authorization: Bearer` headers on all API requests.
- The Splunk setup page (`manage/`) should store the token in Splunk KV Store (server-side), not in browser storage. The React app fetches the token via a Splunk REST endpoint on each session.
- Implement token rotation: the gateway should support issuing short-lived session tokens derived from the master token, so the browser only holds a token valid for the current session.

**Warning signs:**
- Token visible in browser address bar or bookmarks
- `localStorage.getItem('gateway_token')` returns a value
- Nginx access logs contain `Authorization=Bearer...` in request URI

**Phase:** Phase 1 (setup page). Token storage architecture must be correct from the start — retrofitting is painful.

---

### Pitfall 10: Agent Markdown Parsing Produces Stale Capability Metadata

**What goes wrong:** The requirement is to dynamically introspect agent/command definitions from `.claude/agents/*.md` and `.claude/commands/**/*.md` to surface capabilities in the UI without hardcoding. Markdown parsing of these files is fragile: section headings change, new frontmatter fields are added, and the parser silently produces wrong output (missing commands, wrong parameter lists) when the markdown structure drifts from what the parser expects.

**Why it happens:** Markdown is a human-readable format without a machine-readable schema. The parser (regex or remark-based) must make assumptions about document structure that become incorrect when agents are updated.

**Consequences:** The UI shows outdated commands, missing parameters, or stale descriptions. Users see a "Viz Tuner" command that no longer exists, or can't find the "Theme" command that was renamed. Because the parse failure is silent, no alert fires.

**Prevention:**
- Parse only structured frontmatter (YAML front matter block) from agent files, not freeform markdown body. Add explicit frontmatter to every agent file: `name`, `description`, `commands`, `parameters`. The rest of the markdown is human documentation.
- Add a schema validation step to the gateway startup that fails loudly if a required frontmatter field is missing from any agent file.
- Cache parsed metadata with a file modification timestamp. Invalidate and re-parse only when the `.md` file changes.
- Version the metadata schema. If the schema version in an agent file doesn't match what the gateway expects, log a warning and serve the last-known-good cached version.
- Add a `/introspect` endpoint to the gateway that returns parsed metadata and includes a `schema_version` and `last_parsed_at` field so the UI can display "metadata last updated 3 days ago" as a warning.

**Warning signs:**
- UI command list doesn't match `.claude/commands/` directory contents
- A parameter documented in an agent markdown file doesn't appear in the UI
- No error reported when a required agent file is missing or malformed

**Phase:** Phase 5 (agent introspection). Build the schema contract before building the parser — not after.

---

### Pitfall 11: Task State Lost on Gateway Restart — User Sees Orphaned Workflows

**What goes wrong:** The existing `HookRouter` in `agent-gateway/src/router.py` stores task state in memory (up to 200 entries). A gateway restart loses all task history. A workflow that was running for 20 minutes shows as "running" in the UI (because the UI's local state remembers it), but the gateway has no record of it. The user can't cancel it (task ID not found), can't see its output, and the agent subprocess may or may not still be alive.

**Why it happens:** The existing gateway was designed for ML agent tasks (triggered by Splunk alerts, fire-and-forget). Dashboard workflow tasks are longer, interactive, and user-initiated — they have higher visibility requirements.

**Consequences:** Users don't know if their workflow is running or dead after a gateway restart or crash. The UI shows a spinning progress indicator indefinitely. If the agent was mid-file-write, output is partially corrupt.

**Prevention:**
- Persist task state to Splunk KV Store via HEC event (`sourcetype=ninja_task`) at each status transition: `created`, `running`, `awaiting_input`, `completed`, `failed`.
- On gateway startup, query the KV Store for tasks in `running` or `awaiting_input` state older than N minutes and mark them `failed` with reason `gateway_restart`.
- The UI polls `GET /tasks/{id}/status` on page load if it finds a task ID in `sessionStorage` and reconciles with gateway state.
- Do not rely on in-memory `_tasks` dict for UI state. Always query the gateway status endpoint; treat in-memory state as a write-through cache only.

**Warning signs:**
- Restarting the gateway process causes "Task not found" errors for previously running workflows
- UI spinner never stops after gateway restart
- No way to list all workflows that ran in the last hour

**Phase:** Phase 2 (gateway task management). Persistence must be built before workflows go to users — not added as a fix.

---

## Minor Pitfalls

---

### Pitfall 12: Splunk Static Asset Cache Prevents Seeing Bundle Updates

**What goes wrong:** Splunk Web aggressively caches `appserver/static/` files. After deploying a new React bundle, users (and developers) see the old version. Unlike dashboard XML (which has a dedicated reload endpoint), static JS/CSS files have no server-side cache invalidation mechanism. Browser hard refresh works for the developer but not for users.

**Prevention:**
- Use content-hash filenames in the Webpack output: `[name].[contenthash].js`. The HTML page (served by Splunk's Python appserver) must be updated to reference the new hash. Because Splunk's appserver serves HTML from `appserver/templates/`, redeploy the template alongside the JS bundle.
- Alternatively, append a build timestamp as a query param to all script/link tags in the template: `<script src="bundle.js?v=20260412T150000">`.
- Bump `https://splunk:8000/en-US/_bump` after each deployment to invalidate Splunk's internal static cache.

**Phase:** Phase 1 (deployment pipeline setup).

---

### Pitfall 13: `XMLHttpRequest` from Splunk Page Hits Cross-Origin Block on Gateway API

**What goes wrong:** The React app is served from `https://splunk:8000`. The Gateway API is on `https://gateway:8443`. Requests from the React app to the gateway are cross-origin. If the gateway doesn't set `Access-Control-Allow-Origin: https://splunk:8000`, all CORS preflight requests fail silently (no network error in the app — just a blocked response).

**Prevention:**
- Configure FastAPI CORS middleware explicitly with the Splunk host as an allowed origin. Do not use `*` — Splunk Enterprise deployments may be on internal networks but are security-sensitive.
- Include `Authorization` in `Access-Control-Allow-Headers` and `Access-Control-Allow-Methods: GET, POST, OPTIONS`.
- Test with the browser's Network tab filtered to `XHR` — a 0-byte response with no status code indicates a CORS block.

**Phase:** Phase 1 (gateway scaffolding).

---

### Pitfall 14: `prefers-reduced-motion` Ignored in Enterprise Deployments

**What goes wrong:** Enterprise browsers managed by group policy (common in corporate environments) may not propagate the OS-level `prefers-reduced-motion` setting to the browser. Users with motion sensitivity who've configured their OS accordingly get no protection.

**Prevention:**
- Provide an explicit "Reduce motion" toggle in the app's settings page. Store in `localStorage`. Apply via a React context that disables Three.js animations and reduces Framer Motion to instant transitions.
- Make the animated pipeline view a progressive enhancement: the workflow runner works fully without it; animations layer on top.

**Phase:** Phase 4 (animated pipeline viewer).

---

## Technical Debt Patterns

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Duplicate SSE handler in DashboardsView and ThemesView | Faster per-view iteration during v1.1 | Any new event type requires changes in two places; divergence is inevitable | Never for v1.2 — extract the hook before adding audit events |
| Free-text keyword scanning for step detection in `session.py` | Simple to implement without changing agent prompts | Breaks when agent output phrasing changes; zero test coverage | Not acceptable for live pipeline feature |
| `argumentInput` stored in shared workflowStore | Easy access from both views | Contamination between ThemesView and DashboardsView run history | Acceptable if `reset()` is called on every view mount |
| `themeList` in workflowStore | Convenient to co-locate with workflow state | Cleared by reset() if someone adds it to the reset action | Acceptable as long as reset() explicitly excludes it |
| Generic `CommandForm` for all commands (v1.1) | One component to maintain | All commands look identical; `create` and `validate` have very different UX needs | Not acceptable for v1.2 — replace with per-command smart forms |
| Inline `handleSSEEvent` closure capturing stale `selectedCommand` via `useCallback` deps | Keeps handler co-located with view | Stale closure bugs if deps are missed; subtle timing issues | Acceptable with disciplined deps array maintenance |

---

## Integration Gotchas

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| SSE + `EventSource` | Sending `Authorization: Bearer` header | Pass token as `?token=` query parameter — native `EventSource` does not support custom headers |
| Claude CLI stream-json | Parsing every stdout line as JSON | Skip non-JSON lines silently (hooks output non-JSON startup messages on some environments) |
| Splunk KV Store from React | Calling KV Store REST directly from browser JS | Route through gateway — KV Store REST requires admin credentials that cannot be in the browser |
| Framer Motion `AnimatePresence` | Using `mode="wait"` around components that maintain scroll state | Lift scroll-stateful components outside `AnimatePresence` or persist scroll position in React state |
| `workflowStore.reset()` | Assuming reset clears all state | Reset intentionally excludes `themeList`, `appList`, `indexList` — these persist across sessions |
| `CommandForm` → smart form migration | Reusing same component for different commands without `key` prop | Always pass `key={selectedCommand.name}` to force remount on command change |

---

## Performance Traps

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| Rendering PipelineDAG with 6 Framer Motion nodes on every SSE event | Pipeline view stutters during high-frequency tool_use events | Batch SSE updates with `useDeferredValue` or a 100ms debounce before updating steps | High-frequency tool use (MCP queries in tight loops) |
| Fetching `/ui/context` on every DashboardsView and ThemesView mount | Double context fetch on first navigation | Move context fetch to app init; cache in store | Every navigation between Dashboards and Themes |
| `logLines` array growing unbounded in workflowStore | Memory growth during long workflows (60+ min) | Already capped at 5000 lines (T-02-13) — verify cap is not removed | Workflows >5000 log lines (~30-60 minute runs) |
| Smart form with live validation (on every keystroke) running expensive regex | Form input lag on slow hardware | Debounce validation to 300ms after last keystroke | Forms with complex argument validation patterns |

---

## "Looks Done But Isn't" Checklist

- [ ] **Pipeline DAG**: All 6 nodes light up during a real workflow run (not just a test stub) — verify `event.step` is populated on real SSE events
- [ ] **Pipeline DAG completion**: The last node turns green (`'complete'`) after workflow finishes — check that `complete` event includes `step` field
- [ ] **Smart form Back navigation**: Pressing Back and re-selecting the same command shows a fresh form — verify `key={selectedCommand.name}` is present
- [ ] **Smart form argument assembly**: The argument string sent to the gateway matches the format the command's agent prompt expects — test with actual `dash:studio:create` run
- [ ] **Themes carousel scroll position**: Navigating Browse → form → Back returns the user to the same carousel position — verify scroll state preservation
- [ ] **Themes Create form**: The form content reflects the theme agent's actual parameters, not a generic text box — verify it calls the right gateway command (`dash:studio:theme`)
- [ ] **SSE handler deduplication**: `parseBubbleMessage` and `formatLogLine` exist in exactly one place — search for duplicates before shipping
- [ ] **Store reset coverage**: `workflowStore.reset()` does not clear `themeList`, `appList`, `indexList` — verify the reset implementation before and after any store changes

---

## Recovery Strategies

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| SSE step detection not working (Pitfall 15) | MEDIUM | Capture real stream-json output to file; inspect step keyword patterns; adjust regex or add sentinel markers to agent prompts |
| Smart form arguments malformed (Pitfall 16) | LOW | Add `console.log(finalArgs)` before `handleRun` call; compare to expected format; fix `buildArgString` serialization |
| Stale form state from missing `key` prop (Pitfall 17) | LOW | Add `key={selectedCommand.name}` to the form component in `AnimatePresence`; test by re-selecting same command twice |
| Carousel loses scroll position (Pitfall 23) | LOW | Persist `scrollLeft` in a `useRef` and restore via `scrollTo` on carousel re-mount |
| SSE handler duplication causes divergence (Pitfall 21) | MEDIUM | Extract `useWorkflowSSE` hook; replace both view implementations; run both views through a real workflow to verify parity |
| Context fetch race with form render (Pitfall 24) | LOW | Show Skeleton loaders in dropdowns while `appList.length === 0`; move fetch to app init |

---

## Pitfall-to-Phase Mapping

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| SSE step detection fails (Pitfall 15) | v1.2 Phase 1 | Run real workflow; confirm all 6 DAG nodes transition through `running` → `complete` |
| SSE complete event missing step field (Pitfall 19) | v1.2 Phase 1 | Assert `event.step !== null` on complete events in SSE event log |
| Duplicated SSE handler logic (Pitfall 21) | v1.2 Phase 1 | Search codebase: `parseBubbleMessage` appears in exactly one file |
| Smart form arg string malformed (Pitfall 16) | v1.2 Phase 2 | Log assembled argument string; run create command; verify agent uses correct app/theme/index |
| Stale form state without `key` prop (Pitfall 17) | v1.2 Phase 2 | Navigate: select command A → fill form → back → select command A again → form should be empty |
| Shared store `argumentInput` contamination (Pitfall 18) | v1.2 Phase 2 | Run theme command → navigate to Dashboards → run dashboard command → verify run history shows correct args for both |
| Smart form validation missing (Pitfall 22) | v1.2 Phase 2 | Submit empty form; verify inline error messages appear; not just a disabled button |
| Context fetch racing form render (Pitfall 24) | v1.2 Phase 2 | Select command immediately on page load; verify dropdowns show skeleton, not silent empty state |
| Carousel scroll position lost (Pitfall 23) | v1.2 Phase 3 | Scroll to theme 8 → click Create command → Back → verify carousel shows theme 8, not theme 0 |
| Carousel data cleared by reset (Pitfall 20) | v1.2 Phase 3 | Abort a workflow → navigate to Themes Browse → verify carousel shows all 13 themes |

---

## Sources

- Splunk Community: SplunkJS + React AMD module loading conflicts — https://community.splunk.com/t5/Developing-for-Splunk-Enterprise/Splunk-App-with-React-UI-Webpack-and-SplunkJS-stack/m-p/530202
- SSE production readiness critique — https://dev.to/miketalbot/server-sent-events-are-still-not-production-ready-after-a-decade-a-lesson-for-me-a-warning-for-you-2gie
- MDN: SSE HTTP/1.1 connection limits — https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events
- Chrome bug tracker: EventSource 6-connection limit Won't Fix — https://bugs.chromium.org/p/chromium/issues/detail?id=275955
- React Three Fiber: Performance pitfalls — https://r3f.docs.pmnd.rs/advanced/pitfalls
- React Three Fiber GitHub issue: WebGLRenderer leak on unmount — https://github.com/pmndrs/react-three-fiber/issues/514
- FastAPI: Stop streaming on client disconnect — https://github.com/fastapi/fastapi/discussions/7572
- Claude Code GitHub issue: subprocess hangs in stream-json mode — https://github.com/anthropics/claude-code/issues/25629
- Claude Code GitHub issue: 30-minute silent timeout discards output — https://github.com/anthropics/claude-code/issues/44804
- Claude Code GitHub issue: SDK subprocess hangs on initialize — https://github.com/anthropics/claude-code/issues/18666
- Nginx timeout configuration for long-running requests — https://www.netdata.cloud/academy/nginx-eliminate-timeout/
- FastAPI async pitfalls — https://leapcell.io/blog/understanding-pitfalls-of-async-task-management-in-fastapi-requests
- Agent UX patterns: chat-first fails — https://hatchworks.com/blog/ai-agents/agent-ux-patterns/
- Splunk web.conf reference (9.4.2) — https://docs.splunk.com/Documentation/Splunk/9.4.2/Admin/Webconf
- Schema drift in analytical AI agents — https://hackernoon.com/the-ghost-in-the-warehouse-how-to-solve-schema-drift-in-analytical-ai-agents
- Codebase inspection: session.py `_route_stream_json_line`, DashboardsView.tsx, ThemesView.tsx, workflowStore.ts — direct code review 2026-04-13

---
*Pitfalls research for: React UI embedded in Splunk, v1.2 Smart Forms & Live Pipeline additions*
*Researched: 2026-04-12 (v1.0); updated 2026-04-13 (v1.2 additions)*

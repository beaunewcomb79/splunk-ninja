# Domain Pitfalls

**Domain:** React UI embedded in Splunk Enterprise app, real-time agent orchestration via Gateway API
**Researched:** 2026-04-12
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

## Phase-Specific Warnings

| Phase Topic | Likely Pitfall | Mitigation |
|-------------|---------------|------------|
| React page scaffolding in Splunk | AMD/Webpack war (#1), CSP blocks (#2), CORS (#13), asset caching (#12) | Resolve all four before writing any feature code |
| Gateway setup page + token storage | Auth token in localStorage (#9) | Store token server-side in KV Store; fetch per-session |
| SSE/WebSocket streaming | Connection limit (#3), proxy 60s timeout (#4) | Single multiplexed stream + keepalive + reconnect replay |
| Claude Code agent execution | Subprocess hang (#5), semaphore starvation from pending questions (#6) | Watchdog timer + SIGSTOP/resume question flow |
| Task persistence | Orphaned workflows on restart (#11) | Write task transitions to KV Store at startup |
| Interactive workflow runner | CLI-to-web question routing (#6) | Separate answer endpoint, default answers, timeout fallback |
| Animated pipeline viewer | WebGL memory leaks (#7), frame drop (#8), reduced-motion (#14) | Disposal tests, FPS budget, explicit motion toggle |
| Agent introspection | Stale markdown metadata (#10) | Frontmatter schema contract + startup validation |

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
- Nginx timeout configuration for long-running requests — https://www.netdata.cloud/academy/nginx-eliminate-upstream-timeout/
- FastAPI async pitfalls — https://leapcell.io/blog/understanding-pitfalls-of-async-task-management-in-fastapi-requests
- Agent UX patterns: chat-first fails — https://hatchworks.com/blog/ai-agents/agent-ux-patterns/
- Splunk web.conf reference (9.4.2) — https://docs.splunk.com/Documentation/Splunk/9.4.2/Admin/Webconf
- Schema drift in analytical AI agents — https://hackernoon.com/the-ghost-in-the-warehouse-how-to-solve-schema-drift-in-analytical-ai-agents

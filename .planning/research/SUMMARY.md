# Research Summary

**Project:** Splunk Ninja UI — React control plane for dashboard lifecycle agents
**Synthesized:** 2026-04-12

---

## Stack Recommendation

**Frontend:** React 18 + TypeScript + Vite, served as static assets from `Splunk_Ninja/appserver/static/ui/`. Styling via Tailwind CSS (CSP-safe, no inline styles). State management via Zustand. Data fetching via TanStack Query. Pipeline visualization via React Flow with Framer Motion animations. 3D theme carousel via React Three Fiber.

**Gateway:** Extend the existing FastAPI agent gateway with `/ui/` router prefix. SSE via `sse-starlette` for real-time streaming. Claude Agent SDK for programmatic agent execution with tool call interception. Agent/command introspection via filesystem parsing at startup.

**Key constraint:** Splunk's CSP blocks inline scripts/styles. React build must produce external `.js`/`.css` only. No RequireJS integration — load React standalone via `appserver/static/`.

**What NOT to use:** SplunkJS SDK (AMD conflicts), CSS-in-JS (CSP violations), Socket.IO (SSE sufficient), Next.js (SSR unnecessary inside Splunk).

---

## Table Stakes Features

1. **Run trigger with parameter form** — dynamically generated from command introspection
2. **Real-time step-level status** — SSE streaming per-step state changes
3. **Streaming log output** — line-by-line agent logs during execution
4. **Run history** — persist run records in gateway, surface in UI
5. **Abort/cancel running workflows** — gateway cancel endpoint + subprocess SIGTERM
6. **Error surfacing with context** — inline at the pipeline node that failed
7. **Agent/command discovery** — read `.claude/agents/` and `.claude/commands/` dynamically
8. **Gateway health indicator** — heartbeat ping + visible status banner
9. **Output artifact display** — file path, deploy button, link to live dashboard

---

## Differentiating Features

1. **Animated pipeline viewer** — construction-site metaphor per agent, state-driven animations
2. **Interactive Q&A during workflows** — pause agent, present question form, resume on answer
3. **3D theme carousel** — sample dashboard panels rendered with each theme's actual colors
4. **One-click deploy** — deploy to Splunk + link to live dashboard from the UI
5. **Agent introspection panel** — read-only view of agent markdown definitions
6. **System activity dashboard** — HEC-powered Dashboard Studio view of all agent activity
7. **Diff view for optimizer/validator** — before/after comparison of dashboard changes

---

## Architecture

**Single gateway, extended:** Add `/ui/` routes to the existing FastAPI gateway. No separate service.

**Session management:** Per-session `asyncio.Queue` tracks events. `SessionManager` maps `session_id → Queue + subprocess handle + pending question state`.

**Agent execution:** `AgentExecutor` launches Claude Code subprocess via Agent SDK, intercepts `AskUserQuestion` tool calls, routes them as SSE question events. User answers come back via REST POST, resume the agent.

**Introspection:** `IntrospectionReader` parses `.claude/agents/*.md` and `.claude/commands/**/*.md` at startup, caches structured JSON, serves via `GET /ui/capabilities`.

**SSE protocol:** Single multiplexed stream per session. Event types: `progress`, `question`, `tool_use`, `heartbeat`, `complete`, `error`. Heartbeat every 15s. `Last-Event-ID` for reconnect replay.

**Data flow:** User → POST start → Gateway creates session → Agent subprocess runs → Events queue → SSE stream → React renders pipeline animation + question forms.

---

## Critical Pitfalls to Address

| # | Pitfall | Phase | Prevention |
|---|---------|-------|------------|
| 1 | **AMD/RequireJS vs Webpack** — Splunk's module system fights modern bundlers | Phase 1 | Load React standalone via `appserver/static/`; no RequireJS integration |
| 2 | **CSP blocks inline scripts/styles** — Splunk's CSP headers block common React patterns | Phase 1 | Tailwind (external CSS), Vite config to eliminate inline scripts |
| 3 | **SSE connection limit (6 per origin)** — browser HTTP/1.1 caps concurrent SSE | Phase 2 | Single multiplexed SSE stream; HTTP/2 on gateway |
| 4 | **Proxy kills SSE at 60s** — enterprise proxies timeout idle connections | Phase 2 | 15s heartbeat keepalive; server-side event buffering with replay |
| 5 | **Agent subprocess hangs** — Claude Code subprocess enters wait state silently | Phase 2 | Watchdog task, per-read timeouts, separate process pool |
| 6 | **Question-answer blocks semaphore** — pending questions hold concurrency slots | Phase 2 | Question timeout with auto-cancel; persist question state for reconnect |

---

## Build Order Implications

1. **Phase 1:** React scaffolding inside Splunk app + Gateway API skeleton with auth. Must solve CSP and module loading before any feature work.
2. **Phase 2:** SSE streaming + agent execution + interactive Q&A. The core workflow runner. Must handle all pitfalls (reconnect, heartbeat, question routing).
3. **Phase 3:** Animated pipeline viewer + agent introspection + theme carousel. Visual layer on top of working workflow runner.
4. **Phase 4:** HEC logging pipeline + system activity dashboard. Observability layer.
5. **Phase 5:** Polish, deployment hardening, documentation.

---

*Synthesized from: STACK.md, FEATURES.md, ARCHITECTURE.md, PITFALLS.md*

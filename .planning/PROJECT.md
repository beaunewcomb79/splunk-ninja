# Splunk Ninja UI

## What This Is

A React-based visual control plane for Splunk Ninja, embedded in the Splunk_Ninja search head app. It lets users run the entire dashboard lifecycle from the browser — kicking off workflows, answering agent questions through an interactive UI, watching animated pipeline progress with Framer Motion, browsing themes in a 3D carousel, and monitoring system activity through a logs dashboard backed by HEC telemetry. A Gateway API brokers between the React frontend and the Claude Code agents via SSE streaming.

## Core Value

Users can execute any dashboard workflow from the Splunk web UI with real-time interactive feedback — no CLI required.

## Requirements

### Validated

- ✓ Dashboard Builder agent — generates Dashboard Studio JSON from natural language — existing
- ✓ Optimizer agent — consolidates searches, removes orphans, renames IDs — existing
- ✓ Viz Tuner agent — classifies panel intent, sets viz options — existing
- ✓ Theme Builder agent — semantic color assignment, tab-aware palette — existing
- ✓ Design Consultant agent — Playwright-based visual review — existing
- ✓ Validator — structural checks, cross-references, anti-patterns — existing
- ✓ Theme library — 13 theme JSON files with 16 series colors, status, backgrounds — existing
- ✓ Dashboard templates — 7 proven patterns (KPIs, timeseries, tables, multi-tab, absolute) — existing
- ✓ Deploy pipeline — filesystem copy + REST reload, no restart needed — existing
- ✓ MCP data discovery — index/sourcetype/field discovery via Splunk MCP server — existing
- ✓ ML Agent Gateway — FastAPI webhook dispatcher with async agent execution — existing
- ✓ HEC writer — async event ingestion for findings — existing
- ✓ Splunk app scaffolding — app.conf, default.meta, nav management — existing
- ✓ Gateway /ui/ router with CORS, health endpoint, bearer auth — v1.0 Phase 1
- ✓ Setup page for gateway endpoint + auth token configuration — v1.0 Phase 1
- ✓ React + Vite scaffold embedded in Splunk app via Mako template — v1.0 Phase 1
- ✓ Gateway SSE streaming, session management, agent/command introspection — v1.0 Phase 2
- ✓ Interactive workflow runner — command palette, run lifecycle, Q&A, abort, deploy — v1.0 Phase 2
- ✓ Real-time step-level status via SSE with 15s heartbeat — v1.0 Phase 2
- ✓ Agent introspection — dynamically discovers agents from .claude/agents/*.md — v1.0 Phase 2
- ✓ Command introspection — discovers dash:studio/* commands from .claude/commands/ — v1.0 Phase 2
- ✓ SSE channel with 500-event replay buffer and Last-Event-ID reconnect — v1.0 Phase 2
- ✓ Animated pipeline DAG with Framer Motion status transitions — v1.0 Phase 3
- ✓ Info bubbles on pipeline nodes showing action text + elapsed time — v1.0 Phase 3
- ✓ 3D theme carousel with CSS perspective transforms — v1.0 Phase 3
- ✓ Theme preview with mini dashboard panels using actual theme colors — v1.0 Phase 3
- ✓ HEC logging pipeline — dual-write SSE events to Splunk — v1.0 Phase 4
- ✓ Activity dashboard (Dashboard Studio) — run counts, error rates, duration, LLM tokens — v1.0 Phase 4

- ✓ Glass neumorphism visual redesign (black/gray/ocean blue/light gray) — v1.1
- ✓ Dashboards page: command grid with animated fly-out transitions — v1.1
- ✓ Pipeline DAG: chat bubbles below agent icons, SSE message parsing — v1.1
- ✓ Themes page: horizontal scroll carousel, metadata display, command buttons — v1.1
- ✓ Settings persistence: per-user KV Store entries with Splunk username — v1.1
- ✓ Activity dashboard re-themed with Modern Slate + Absolute layout — v1.1
- ✓ Tech debt: fix duration_ms, remove dead props, wire /ui/agents, CORS config — v1.1

- ✓ Fix pipeline DAG icon animation during real agent execution — v1.2
- ✓ Command-specific intelligent form interfaces per dash:studio command — v1.2
- ✓ Themes page: Browse/Create tabs with prompt-driven Create form — v1.2
- ✓ Per-agent audit log with accordion sections — v1.2

- ✓ Fix Themes carousel background scroll-off bug — v1.3
- ✓ Fix dashboard form issues (No Dashboards Found, app dropdowns, sticky selections) — v1.3
- ✓ Fix settings KV Store persistence + auto-populate gateway URL — v1.3

- ✓ Single-page Create form with app selector, theme carousel, layout picker, prompt — v1.4
- ✓ AI workflow runs as overlay on blurred form — v1.4

- ✓ Ninja AI interview overlay with structured understanding card — v1.5
- ✓ Ninja hero SVG illustration — v1.5
- ✓ Gateway interview endpoint with AsyncAnthropic direct call — v1.5

- ✓ Agent SDK integration with Python 3.11 + server-side message formatting — v2.1
- ✓ Interview overlay dismissal fix — v2.1

- ✓ Dashboard builds tracked in KV Store with hash-based IDs — v2.2
- ✓ Builds section + detail popup + View in Splunk link — v2.2
- ✓ Per-user token usage tracking end-to-end — v2.2
- ✓ Rename "app" to "project" throughout UI, gateway, file paths — v2.3
- ✓ Dashboard sync from gateway to search head on startup — v2.3
- ✓ Animated dashboard construction preview during build — v2.3
- ✓ Agent communication upgrade — meaningful chat bubble messages — v2.3
- ✓ Build completion stats card (replaces output file list) — v2.3
- ✓ View in Splunk link + deploy button replaced — v2.3
- ✓ Final prompt stored with dashboard metadata — v2.3

- ✓ All 9 SDK hook callbacks logged to HEC (ninja:agent:hook) — v3.0
- ✓ All SDK message types logged to HEC (ninja:agent:message) — v3.0
- ✓ Session lifecycle events logged to HEC (ninja:agent:lifecycle) — v3.0
- ✓ SSE→HEC dual-write made configurable (verbose setting, off by default) — v3.0
- ✓ All gateway Python modules log to Splunk via HECLoggingHandler — v3.0
- ✓ TaskProgressMessage surfaced in UI as real-time sub-agent activity — v3.0

- ✓ Splunk top bar renders natively above React app via dashboard view — v3.1
- ✓ CSS isolation via targeted reset on #ninja-root — v3.1

- ✓ Form element styling restored inside #ninja-root — v3.2
- ✓ Project list populates in Create wizard — v3.2
- ✓ Connection status anchored to sidebar bottom — v3.2
- ✓ Combobox closes before New Project dialog opens — v3.2

- ✓ Build list syncs every completed dashboard as a Splunk view (auto-deploy + reactive refresh) — v3.3 (Phase 43; to be replaced by ninja-owned push-only architecture in v3.4)

### Active

- [ ] Build list shows only dashboards created by `/dash:studio:create` (ninja-built filter)
- [ ] Build list preserves each dashboard's initial creation date (never resets)
- [ ] Dashboards deploy with a hash-prefixed naming convention to prevent duplicates
- [ ] Build list reads from ninja sources of truth (KV Store + filesystem) — no reverse sync from Splunk view registry
- [ ] XML push to search head only happens after a UI-driven create workflow produces it (no background sync)
- [ ] Build list table shows cost alongside name, project, theme, timestamp
- [ ] Build details card shows duration, input/output tokens, model, and cost
- [ ] Gateway creates new project with skeleton dirs (themes, dashboards, lookups, plans)
- [ ] Create page refreshes project list on load and after new project created
- [ ] New project auto-selected in dropdown after creation
- [ ] Dashboard name input field added to top of create form
- [ ] theme=none propagates to agent (so it doesn't ask for theme later)
- [ ] Project dropdown closes on select (doesn't stick open)
- [ ] Chat bubbles use collision detection to avoid overlap
- [ ] Agent question modal centered, top-level, properly laid out

## Current Milestone: v3.4 Dashboard Lifecycle & Polish Completion

**Goal:** Rebuild the dashboard build list around a ninja-owned lifecycle (persisted creation dates, hash-prefixed naming, ninja-only filter, push-only from UI) and complete the v3.3 carryover (project creation from UI, create-form enhancements, build-time polish).

**Target features:**

*Lifecycle rewrite (new):*
- Persist initial build date in KV Store as authoritative `created_at` — stop relying on Splunk view `updated` field (which resets on `_reload`)
- Filter to ninja-built dashboards only — list shows nothing that wasn't produced by `/dash:studio:create`
- Hash-prefixed naming convention — deterministic short hash in view name prevents collisions and duplicates
- Remove sync-from-Splunk — build list reads from KV Store + filesystem only; XML pushes to search head only after UI create workflow completes
- Cost/tokens/duration in build details card (verify 260422-4hx work, extend if needed)
- Cost visible in main build list table (new column)

*v3.3 carryover:*
- Project management from UI: POST /ui/projects + refresh + auto-select + dropdown close-on-select
- Create form: dashboard name input, `--theme none` propagation
- Build-time polish: chat bubble collision detection, agent question modal centering

### Out of Scope

| Feature | Reason |
|---------|--------|
| ML suite UI (drift, anomaly, data quality, model lifecycle) | Deferred to future milestone |
| Mobile-responsive layout | Splunk is a desktop tool; no mobile users |
| Multi-user collaboration (shared sessions) | Single-user control plane |
| Token-level streaming (StreamEvent) | High volume, deferred behind STREAM_LOGGING flag |
| Custom agent creation from UI | Agents are complex markdown files; UI editor adds risk |
| OAuth/SSO for gateway | Token-based auth sufficient for v1 |
| Animated scene illustrations per agent | Lucide icons as visual metaphors; ninja hero is the exception for the interview overlay |

## Context

- v1.0 shipped with 4 phases, 15 plans, ~17K lines added across 136 files
- Tech stack: React 19 + Vite 8 + TypeScript + Tailwind CSS v4 + Framer Motion + Zustand + shadcn/ui
- Gateway: FastAPI with SSE streaming, Claude CLI subprocess management (migrating to Agent SDK in v2.0), HEC dual-write
- 13 themes available in the carousel, 10 dash:studio commands discoverable
- Splunk 9.4+ target platform, CSP-safe (no inline scripts/styles)

## Constraints

- **Platform**: Must run inside Splunk Enterprise 9.4+ as a Splunk app — React pages served via Splunk Web
- **Separation**: Gateway API and Splunk app may run on different servers — all communication via HTTPS + token auth
- **Agent architecture**: UI introspects agent/command definitions dynamically — sustainable as agents evolve
- **Real-time**: SSE streaming for agent status — single multiplexed stream per session

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Gateway API (not Splunk backend scripts) | Splunk app and agents may be on different servers; gateway provides clean separation | ✓ Good — /ui/ router in existing FastAPI, proven pattern |
| React inside Splunk app (not standalone) | Users manage everything from Splunk UI they already use | ✓ Good — Mako template + XML view, CSP-safe |
| Dashboard agents only for v1 | Reduces scope to single well-defined pipeline | ✓ Good — ML suite deferred, kept v1 focused |
| Dynamic agent introspection | Hardcoding agent features creates maintenance burden | ✓ Good — reads .claude/agents/*.md at startup |
| Workflow runner before visual polish | Core value is executing workflows; animations enhance | ✓ Good — Phase 2 before Phase 3 was correct |
| SSE over WebSocket | Simpler, one-directional, works with proxies | ✓ Good — REST POST for answers, SSE for events |
| Single text input for args (not dynamic forms) | Claude commands use natural language; structured forms don't map | ✓ Good — per user decision D-15 |
| CSS perspective for 3D carousel (not Three.js) | Pure CSS runs everywhere, no WebGL dependency | ✓ Good — lightweight, performant |
| Framer Motion for pipeline animations | Rich declarative animations, layout transitions | ✓ Good — but import from 'framer-motion' not '/react' |
| HEC dual-write (not separate logging layer) | Every SSE event simultaneously to browser and Splunk | ✓ Good — minimal code, fire-and-forget |
| CORS wildcard for dev | Dev environments need flexibility | ⚠️ Revisit — production should use specific origins |

## Known Tech Debt (from v1.2 audit)

- Stale comments in CarouselInline.tsx referencing deleted PipelineView
- TH-08 interpretation B (dynamic form field generation from agent schema) not implemented — shows agent description as text

---
*Last updated: 2026-04-22 after starting milestone v3.4 (Dashboard Lifecycle & Polish Completion)*

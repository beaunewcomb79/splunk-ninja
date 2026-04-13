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

### Active

- [ ] Glass neumorphism visual redesign (black/gray/ocean blue/light gray)
- [ ] Dashboards page: command grid with animated fly-out transitions and contextual forms
- [ ] Pipeline DAG: chat bubbles over agent icons, elegant message parsing, formatted log
- [ ] Themes page: larger carousel, metadata display, command buttons (Create/Browse)
- [ ] Settings persistence: per-user KV Store entries with Splunk username
- [ ] Activity dashboard re-themed with Modern Slate + Absolute layout
- [ ] Tech debt: fix duration_ms, remove dead props, wire /ui/agents, CORS config

## Current Milestone: v1.1 Polish & Refinement

**Goal:** Redesign the UI with glass neumorphism aesthetic, restructure Dashboards and Themes pages with command grids and animated transitions, improve agent communication UX with chat bubbles and elegant message parsing, fix settings persistence, and re-theme the activity dashboard.

**Target features:**
- Glass neumorphism redesign (black, gray, ocean blue, light gray gradients)
- Dashboards page with command grid, fly-out animation, contextual forms
- Enhanced pipeline DAG with chat bubbles and formatted agent messages
- Themes page with larger carousel, metadata, and Create/Browse commands
- Per-user settings persistence via KV Store
- Activity dashboard with Modern Slate theme
- Tech debt cleanup from v1.0 audit

### Out of Scope

| Feature | Reason |
|---------|--------|
| ML suite UI (drift, anomaly, data quality, model lifecycle) | Deferred to v2 milestone |
| Mobile-responsive layout | Splunk is a desktop tool; no mobile users |
| Multi-user collaboration (shared sessions) | Single-user control plane for v1 |
| Custom agent creation from UI | Agents are complex markdown files; UI editor adds risk |
| OAuth/SSO for gateway | Token-based auth sufficient for v1 |
| Dynamic parameter forms from command introspection | Free-text argument input per user decision D-15; commands use natural language args |
| Animated scene illustrations per agent | Lucide icons as visual metaphors; full scene art deferred |

## Context

- v1.0 shipped with 4 phases, 15 plans, ~17K lines added across 136 files
- Tech stack: React 19 + Vite 8 + TypeScript + Tailwind CSS v4 + Framer Motion + Zustand + shadcn/ui
- Gateway: FastAPI with SSE streaming, Claude CLI subprocess management, HEC dual-write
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

## Known Tech Debt (from v1.0 audit)

- `duration_ms` always null in run history records
- `/ui/agents` endpoint has no React consumer
- `DeployButton.commandName` dead prop
- KV Store settings persistence issue across page reloads
- CORS set to wildcard — production needs specific origins
- Phases 3 and 4 lack formal VERIFICATION.md files

---
*Last updated: 2026-04-13 after v1.0 milestone completion*

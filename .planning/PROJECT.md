# Splunk Ninja UI

## What This Is

A React-based visual control plane for Splunk Ninja, embedded in the Splunk_Ninja search head app. It lets users run the entire dashboard lifecycle from the browser — kicking off workflows, answering agent questions through an interactive UI, watching animated pipeline progress, browsing themes in a 3D carousel, and monitoring system activity through a logs dashboard. A Gateway API brokers between the React frontend and the Claude Code agents.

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
- ✓ Theme library — 8+ theme JSON files with 16 series colors, status, backgrounds — existing
- ✓ Dashboard templates — 7 proven patterns (KPIs, timeseries, tables, multi-tab, absolute) — existing
- ✓ Deploy pipeline — filesystem copy + REST reload, no restart needed — existing
- ✓ MCP data discovery — index/sourcetype/field discovery via Splunk MCP server — existing
- ✓ ML Agent Gateway — FastAPI webhook dispatcher with async agent execution — existing
- ✓ HEC writer — async event ingestion for findings — existing
- ✓ Splunk app scaffolding — app.conf, default.meta, nav management — existing

### Active

- [x] Gateway `/ui/` router with CORS, health endpoint, bearer auth — Validated in Phase 1: Foundation
- [x] Setup page in Splunk app for gateway endpoint + auth token configuration — Validated in Phase 1: Foundation
- [x] React + Vite scaffold embedded in Splunk app via Mako template — Validated in Phase 1: Foundation
- [x] Gateway API with SSE streaming, session management, agent/command introspection — Validated in Phase 2: Workflow Runner
- [x] Interactive workflow runner — command palette, run lifecycle, Q&A, abort, deploy — Validated in Phase 2: Workflow Runner
- [x] Real-time step-level status via SSE with 15s heartbeat — Validated in Phase 2: Workflow Runner
- [x] Agent introspection — dynamically discovers agents from .claude/agents/*.md — Validated in Phase 2: Workflow Runner
- [x] Command introspection — discovers dash:studio/* commands from .claude/commands/ — Validated in Phase 2: Workflow Runner
- [x] SSE channel for real-time agent status streaming with 500-event replay buffer — Validated in Phase 2: Workflow Runner
- [x] 15s heartbeat keepalive on SSE stream — Validated in Phase 2: Workflow Runner
- [ ] Animated pipeline viewer — dashboard agents as themed scenes (construction site for Builder, etc.)
- [ ] Info bubbles on pipeline nodes showing agent activity, current step, outputs
- [ ] 3D theme carousel — browse and preview existing themes visually
- [ ] Theme preview — render sample dashboard panels with selected theme colors
- [ ] HEC logging pipeline — capture all agent activity, LLM calls, system events to Splunk
- [ ] System activity dashboard — visualize agent logs, LLM gateway logs, error rates, usage metrics

### Out of Scope

- ML suite UI (drift, anomaly, data quality, model lifecycle) — deferred to future milestone
- Mobile-responsive layout — Splunk is a desktop tool
- Multi-user collaboration (shared sessions) — single-user control plane for v1
- Custom agent creation from UI — agents are defined in markdown files
- OAuth/SSO for gateway — token-based auth sufficient for v1

## Context

- The Splunk_Ninja app already exists as a search head app with dashboards, alert actions, KV Store collections, and saved searches (see `apps_source/Splunk_Ninja/`)
- The ML Agent Gateway already runs as a FastAPI service in Docker — this provides a proven pattern for the new Gateway API
- Splunk apps support custom React pages via the Splunk Dashboard Framework and UDF (Unified Dashboard Framework)
- The existing agent definitions in `.claude/agents/` and commands in `.claude/commands/` contain structured metadata that can be introspected to dynamically surface capabilities
- All dashboard agents follow a strict pipeline: Builder → Optimizer → Viz Tuner → Theme Builder → (Design Consultant) → Validator → Deploy
- The existing HEC writer (`agent-gateway/src/splunk/hec.py`) provides async batch event ingestion — the logging pipeline should follow this pattern
- Splunk 9.4+ is the target platform

## Constraints

- **Platform**: Must run inside Splunk Enterprise 9.4+ as a Splunk app — React pages served via Splunk Web
- **Separation**: Gateway API and Splunk app may run on different servers — all communication via HTTPS + token auth
- **Agent architecture**: UI must introspect agent/command definitions dynamically rather than hardcoding features — sustainable as agents evolve
- **Real-time**: WebSocket or SSE required for streaming agent status — HTTP polling is not acceptable for the animated pipeline experience
- **Existing patterns**: Follow established conventions (ID naming: `ds_`, `viz_`, `input_` prefixes; output naming: `<name>--<theme>--v<N>`)

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Gateway API (not Splunk backend scripts) | Splunk app and agents may be on different servers; gateway provides clean separation and reuse of existing FastAPI patterns | Phase 1: /ui/ router added to existing FastAPI gateway |
| React inside Splunk app (not standalone) | Users should manage everything from the Splunk UI they already use; no separate app to deploy | Phase 1: Mako template + XML view serving React via Splunk Web |
| Dashboard agents only for v1 | Reduces scope to a single well-defined pipeline; ML suite added later | — Pending |
| Dynamic agent introspection | Hardcoding agent features in the UI creates maintenance burden; reading agent definitions ensures UI stays current | — Pending |
| Workflow runner before visual polish | Core value is executing workflows from the browser; animations enhance but aren't the foundation | — Pending |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-04-13 after Phase 1: Foundation completion*

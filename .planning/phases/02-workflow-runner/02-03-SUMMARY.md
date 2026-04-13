---
phase: 02-workflow-runner
plan: "03"
subsystem: gateway-api-surface
tags: [sse, rest-endpoints, workflow-runner, session-manager, introspection, deploy, history]
dependency_graph:
  requires: [02-01-session-manager, 02-01-introspect]
  provides: [ui-rest-api, sse-stream, workflow-run, deploy-endpoint, history-endpoint]
  affects: [agent-gateway/src/ui/router.py, agent-gateway/src/main.py]
tech_stack:
  added: [httpx-async-client-for-deploy-and-history]
  patterns: [starlette-streaming-response, sse-heartbeat, last-event-id-replay, query-param-auth-fallback, pydantic-request-models]
key_files:
  created: []
  modified:
    - agent-gateway/src/ui/router.py
    - agent-gateway/src/main.py
decisions:
  - "Deploy endpoint uses httpx REST API directly instead of shelling out to deploy-dashboard.sh (Pitfall 7: env var name mismatch avoided)"
  - "SSE stream accepts ?token= query param as EventSource cannot send Authorization headers (Pitfall 2 mitigation)"
  - "Command validation in /ui/run rejects unknown commands against cached catalog (T-02-08 injection mitigation)"
  - "Path traversal protection in /ui/deploy: json_file must start with apps/ and end with .json (T-02-09)"
  - "PayloadSizeLimitMiddleware class moved before its first use at module level (pre-existing forward-reference bug fixed)"
metrics:
  duration_minutes: 15
  completed_date: "2026-04-13"
  tasks_completed: 2
  files_modified: 2
---

# Phase 02 Plan 03: Gateway API Surface Summary

**One-liner:** All 8 /ui/* REST and SSE endpoints wired to WorkflowSessionManager and introspection caches, with FastAPI lifespan extended to initialize both at startup.

## What Was Built

### Task 1 — router.py: All Workflow Endpoints (commit 99064d5)

Extended `agent-gateway/src/ui/router.py` from 79 lines to 405 lines by adding:

- **RunRequest / AnswerRequest / DeployRequest** — Pydantic request models
- **GET /ui/commands** — returns cached command catalog from `app.state.commands`
- **GET /ui/agents** — returns cached agent metadata from `app.state.agents`
- **POST /ui/run** — validates command against catalog (T-02-08), creates session, returns session_id
- **GET /ui/stream/{session_id}** — SSE streaming with dual auth (header + `?token=`), 15s heartbeat, Last-Event-ID replay
- **POST /ui/answer/{session_id}** — resumes paused Q&A session via stdin injection
- **POST /ui/cancel/{session_id}** — sends SIGTERM to agent subprocess
- **POST /ui/deploy** — reads companion XML file, POSTs to Splunk REST API via httpx
- **GET /ui/history** — queries KV Store `ninja_workflow_runs` collection via httpx
- **GET /ui/config** — updated from placeholder to return real counts + active session state

### Task 2 — main.py: Lifespan Extensions (commit d76795c)

Extended `agent-gateway/src/main.py` lifespan to:

- Import `WorkflowSessionManager`, `load_commands`, `load_agents`
- Derive `project_root` as 3 parents up from `main.py` → `/opt/projects/splunk-ninja`
- Create `WorkflowSessionManager(project_root)` and store on `app.state.session_manager`
- Call `load_commands` and `load_agents` at startup, cache on `app.state.commands` / `app.state.agents`
- Log "UI workflow runner ready — commands=N agents=N" on successful init
- Cancel active session on shutdown (graceful cleanup)

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed PayloadSizeLimitMiddleware forward reference in main.py**
- **Found during:** Task 2 smoke-test (import error: `NameError: name 'PayloadSizeLimitMiddleware' is not defined`)
- **Issue:** `app.add_middleware(PayloadSizeLimitMiddleware)` at line 157 used the class before it was defined at line 201 — a Python forward-reference error that prevented the module from importing
- **Fix:** Moved `PayloadSizeLimitMiddleware` class definition to before the `app = FastAPI(...)` block and removed the duplicate definition that remained lower in the file
- **Files modified:** `agent-gateway/src/main.py`
- **Commit:** d76795c (included in Task 2 commit)

## Known Stubs

None — all endpoints are fully implemented. The `/ui/history` endpoint returns `[]` on KV Store error (graceful degradation, not a stub).

## Threat Flags

No new trust boundaries introduced beyond those covered in the plan's threat model (T-02-08 through T-02-11). All mitigations applied:

| Threat | Mitigation Applied |
|--------|--------------------|
| T-02-08 Injection via /ui/run | Command validated against `app.state.commands` catalog; 400 on unknown command |
| T-02-09 Path traversal via /ui/deploy | `json_file` must start with `apps/` and end with `.json`; 400 otherwise |
| T-02-10 Token in SSE URL | Accepted — known EventSource limitation, single-user v1 |
| T-02-11 Concurrent sessions | `WorkflowSessionManager.create_session` raises 409 on second active session |

## Self-Check

Files exist:
- `agent-gateway/src/ui/router.py` — 405 lines (min_lines: 150 — PASS)
- `agent-gateway/src/main.py` — 400 lines

Commits exist:
- `99064d5` — Task 1 router endpoints
- `d76795c` — Task 2 lifespan extensions + bug fix

## Self-Check: PASSED

---
phase: 01-foundation
plan: "01"
subsystem: agent-gateway
tags: [gateway, cors, fastapi, ui-router, auth]
dependency_graph:
  requires: []
  provides: [ui-gateway-surface, cors-middleware, health-endpoint]
  affects: [agent-gateway/src/main.py, agent-gateway/src/config.py]
tech_stack:
  added: [fastapi.middleware.cors.CORSMiddleware]
  patterns: [APIRouter prefix grouping, circular-import-safe local auth dependency]
key_files:
  created:
    - agent-gateway/src/ui/__init__.py
    - agent-gateway/src/ui/router.py
  modified:
    - agent-gateway/src/config.py
    - agent-gateway/src/main.py
decisions:
  - "Local _verify_ui_token dependency in ui/router.py instead of importing from main.py — avoids circular imports"
  - "CORSMiddleware registered before PayloadSizeLimitMiddleware — ensures OPTIONS preflight handled outermost"
  - "cors_origins defaults include both localhost:8000 and splunk:8000 — covers common Splunk Web hostnames"
metrics:
  duration_minutes: 15
  completed_date: "2026-04-13"
  tasks_completed: 2
  tasks_total: 2
  files_created: 2
  files_modified: 2
---

# Phase 01 Plan 01: UI Router and CORS Middleware Summary

**One-liner:** FastAPI `/ui/` APIRouter with public health endpoint and CORSMiddleware restricted to Splunk Web origins (localhost:8000, splunk:8000).

## What Was Built

Added the gateway-side API surface that the React UI will communicate with across origins. This is the prerequisite for all subsequent UI plans — without CORS and a registered `/ui/` prefix, no browser request from Splunk Web (port 8000) to the gateway (port 8443) can succeed.

### Files Created

**`agent-gateway/src/ui/__init__.py`** — Python package marker (empty file).

**`agent-gateway/src/ui/router.py`** — UI APIRouter with:
- `ui_router = APIRouter(prefix="/ui", tags=["ui"])`
- `GET /ui/health` — public liveness probe returning `{status, service, timestamp}` (GW-11)
- `GET /ui/config` — authenticated placeholder returning Phase 2 message (GW-02)
- `_verify_ui_token` — local auth dependency mirroring `verify_token` in main.py without importing from it (avoids circular import); 401 for missing header, 403 for invalid token, open in dev mode

### Files Modified

**`agent-gateway/src/config.py`** — Added `cors_origins: list[str]` field to `GatewayConfig` with defaults `["http://localhost:8000", "http://splunk:8000"]`.

**`agent-gateway/src/main.py`** — Added:
- `from fastapi.middleware.cors import CORSMiddleware`
- `from src.ui.router import ui_router`
- `CORSMiddleware` registration (outermost, before `PayloadSizeLimitMiddleware`) with `allow_credentials=True` and explicit origin list from config
- `app.include_router(ui_router)` making `/ui/health` and `/ui/config` immediately available

## Commits

| Task | Commit | Description |
|------|--------|-------------|
| Task 1 | `57261ac` | feat(01-01): add /ui/ APIRouter with public health and authenticated config endpoints |
| Task 2 | `6b9974d` | feat(01-01): add CORS middleware and register UI router in FastAPI app |

## Threat Mitigations Applied

| Threat ID | Mitigation |
|-----------|-----------|
| T-01-01 | `allow_origins` set from `cors_origins` config list — never `["*"]` |
| T-01-02 | Health endpoint returns only status/service/timestamp — no internal state exposed |
| T-01-03 | `_verify_ui_token` implements 401/403 pattern on `/ui/config` |
| T-01-04 | `allow_credentials=True` paired with explicit origin list (not wildcard) |

## Deviations from Plan

None — plan executed exactly as written.

The pre-existing ordering issue in main.py (where `PayloadSizeLimitMiddleware` was used before its class definition) was already present in the file and unchanged by this plan. FastAPI/Python resolves this at module load time because the class is defined in the same module scope before the lifespan function runs.

## Known Stubs

**`agent-gateway/src/ui/router.py` line 64 — `/ui/config` returns placeholder message**

```python
return {"message": "UI config endpoint — implementation in Phase 2"}
```

This is intentional per the plan spec. The endpoint exists to demonstrate authenticated `/ui/*` routes work. Phase 2 (01-02) will implement the actual config response (gateway URL, token presence, feature flags).

## Self-Check: PASSED

| Item | Result |
|------|--------|
| agent-gateway/src/ui/__init__.py | FOUND |
| agent-gateway/src/ui/router.py | FOUND |
| agent-gateway/src/config.py | FOUND |
| agent-gateway/src/main.py | FOUND |
| .planning/phases/01-foundation/01-01-SUMMARY.md | FOUND |
| commit 57261ac | FOUND |
| commit 6b9974d | FOUND |

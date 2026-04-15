---
phase: 20-gateway-interview-endpoint
plan: "01"
subsystem: agent-gateway
tags: [interview, anthropic, fastapi, pydantic, async]
dependency_graph:
  requires: []
  provides: [POST /ui/interview endpoint, InterviewRequest/Response Pydantic models, AsyncAnthropic client on app.state]
  affects: [agent-gateway/src/ui/router.py, agent-gateway/src/main.py]
tech_stack:
  added: [AsyncAnthropic (anthropic SDK), pytest-asyncio 1.2.0]
  patterns: [AsyncAnthropic direct call (not CLI subprocess), Pydantic model_validator for response truncation, lifespan-scoped SDK client]
key_files:
  created:
    - agent-gateway/src/ui/interview.py
    - agent-gateway/tests/test_interview.py
  modified:
    - agent-gateway/src/main.py
    - agent-gateway/src/ui/router.py
decisions:
  - AsyncAnthropic client initialized once in lifespan (not per-request) for connection reuse
  - Model hardcoded to claude-3-5-haiku-20241022 (not from settings.anthropic.model) per INT-02
  - model_validator truncates questions to 4 as a safety net beyond the system prompt cap
  - HTTPException(502) on malformed Claude response — 502 signals upstream failure, not caller error
metrics:
  duration_minutes: 8
  completed_date: "2026-04-15"
  tasks_completed: 2
  files_changed: 4
---

# Phase 20 Plan 01: Gateway Interview Endpoint Summary

**One-liner:** POST /ui/interview endpoint using AsyncAnthropic direct call to claude-3-5-haiku-20241022 with Pydantic-validated structured response and hard 4-question cap.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Interview module with Pydantic models, system prompt, and AsyncAnthropic wiring | f52ca58 | interview.py, main.py, router.py |
| 2 | Interview endpoint tests | f52ca58 | tests/test_interview.py |

## What Was Built

### agent-gateway/src/ui/interview.py

- `InterviewQuestion(BaseModel)` — text, options, allows_free_text (default True)
- `UnderstandingSection(BaseModel)` — data_sources, visualizations, layout, filters (all list[str])
- `InterviewRequest(BaseModel)` — prompt (required), app/theme/layout (optional)
- `InterviewResponse(BaseModel)` — understanding + questions, with `model_validator` that truncates to 4 questions
- `INTERVIEW_SYSTEM_PROMPT` — enforces JSON schema, "NEVER more than 4" question cap, specificity rules
- `run_interview_call(client, body)` — builds context-aware user message, calls AsyncAnthropic, validates response, raises HTTPException(502) on malformed output

### agent-gateway/src/main.py

- `AsyncAnthropic(api_key=settings.anthropic.api_key)` initialized in lifespan, stored on `app.state.anthropic_client`
- `await app.state.anthropic_client.close()` in shutdown cleanup

### agent-gateway/src/ui/router.py

- Import of `InterviewRequest`, `InterviewResponse`, `run_interview_call` from `src.ui.interview`
- `POST /ui/interview` endpoint with `_verify_ui_token` auth dependency

### agent-gateway/tests/test_interview.py

9 tests covering:
- `test_interview_request_minimal` — prompt-only request
- `test_interview_request_full` — all optional context fields
- `test_interview_response_valid` — full valid response
- `test_interview_response_truncates_questions` — 6 questions truncated to 4
- `test_interview_question_defaults` — allows_free_text defaults True
- `test_system_prompt_question_cap` — NEVER/4/JSON/understanding present in prompt
- `test_run_interview_call_success` — mock returns valid JSON, correct model used
- `test_run_interview_call_malformed_json` — garbage response raises HTTPException 502
- `test_run_interview_call_includes_context` — app/theme/layout appear in user message

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Missing Dependency] pytest-asyncio not installed**
- **Found during:** Task 2 test run
- **Issue:** `asyncio_mode = "auto"` in pyproject.toml requires pytest-asyncio, but it was not installed in the environment. Async tests failed with "async def functions are not natively supported."
- **Fix:** `pip3 install "pytest-asyncio>=0.21"` — installed version 1.2.0
- **Files modified:** None (environment install only — already declared in pyproject.toml dev dependencies)
- **Commit:** f52ca58 (resolved before commit)

## Known Stubs

None. The interview module is fully implemented with real AsyncAnthropic calls (mocked in tests only). No placeholder data or hardcoded responses.

## Threat Surface Scan

All threat mitigations from the plan's threat model are implemented:

| Threat ID | Status |
|-----------|--------|
| T-20-01 Spoofing | _verify_ui_token dependency on /ui/interview |
| T-20-02 Tampering | Prompt passed as-is to Claude — no tool use, no exec |
| T-20-03 API key disclosure | Read from settings.anthropic.api_key env var only |
| T-20-04 DoS large payload | Pydantic str type + FastAPI 1MB body limit + max_tokens=2048 |
| T-20-05 Elevation via Claude response | model_validate + HTTPException(502) on failure |

No new threat surface introduced beyond the plan's threat model.

## Self-Check: PASSED

- [x] agent-gateway/src/ui/interview.py exists
- [x] agent-gateway/tests/test_interview.py exists
- [x] agent-gateway/src/main.py modified (anthropic_client in lifespan)
- [x] agent-gateway/src/ui/router.py modified (/interview endpoint)
- [x] Commit f52ca58 exists
- [x] All 9 tests pass

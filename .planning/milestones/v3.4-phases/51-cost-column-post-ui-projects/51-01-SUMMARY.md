---
phase: 51-cost-column-post-ui-projects
plan: "01"
subsystem: api
tags: [fastapi, pydantic, pathlib, pytest, auth, path-traversal]

# Dependency graph
requires:
  - phase: 47-auth-endpoint-hardening
    provides: _verify_ui_token dependency pattern reused by every /ui/* endpoint
provides:
  - Authenticated POST /ui/projects gateway endpoint scaffolding projects/<name>/{dashboards,themes,lookups,plans}/
  - CreateProjectRequest Pydantic model (handler-side validation so HTTP 400 is authoritative, not Pydantic's default 422)
  - Regex-gated name validation `^[a-z][a-z0-9-]{0,99}$` with explicit HTTPException(400) on mismatch
  - Defense-in-depth path-traversal guard via Path.resolve().is_relative_to(projects_root.resolve())
  - 409 on non-empty existing project dir (refuses to merge into existing workspace); idempotent 200 on empty leftover
  - Pytest suite (14 tests) covering success, full 8-name adversarial enumeration, 409 collision, empty-dir idempotency, auth 401/403/200, and defense-in-depth regex-bypass test
affects: [52-create-form-ui-polish, phase-52-wizard-new-project-flow]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Handler-side validation for explicit HTTP 400: when Pydantic's default 422 is contractually wrong, accept a bare `name: str` in the model and validate inside the handler body with `HTTPException(status_code=400, ...)`"
    - "Belt-and-suspenders path-traversal: regex at request-model-adjacent layer + `Path.resolve().is_relative_to(root.resolve())` ancestry check before any mkdir"
    - "Filesystem-creation 409: pre-check `target.exists()` AND `any(target.iterdir())` — empty leftover is safe to reuse, non-empty is never merged into"
    - "Pytest claude_agent_sdk MagicMock stub: must land in sys.modules BEFORE `from src.ui import router` — pattern used by all router tests"

key-files:
  created:
    - "agent-gateway/tests/test_ui_projects_endpoint.py (240 lines, 14 tests)"
  modified:
    - "agent-gateway/src/ui/router.py (+144 lines: CreateProjectRequest model + POST /ui/projects handler + module docstring)"

key-decisions:
  - "Handler-side validation chosen over @field_validator so FastAPI returns HTTP 400 (not Pydantic's default 422) — satisfies ROADMAP SC 4 verbatim"
  - "Empty leftover dir treated as idempotent reuse (200), non-empty dir treated as collision (409) — distinguishes prior-failure recovery from workspace overwrite"
  - "mode=0o775 passed explicitly to mkdir so umask can't reduce group-write needed by subsequent builds"
  - "Defense-in-depth is_relative_to called AFTER resolve() on both sides — canonicalizes symlinks + relative refs before ancestry check (PITFALLS.md §Pitfall 8 rejection of startswith-based guards)"
  - "has_children uses `any(target.iterdir())` with OSError fail-closed — unreadable dir is treated as occupied (409) so an unusual filesystem state can't silently bypass the guard"

patterns-established:
  - "Pattern: FastAPI endpoint that needs HTTP 400 (not 422) on body-shape violations — keep the Pydantic model bare and validate in the handler"
  - "Pattern: any gateway handler that writes to the filesystem must use resolve()+is_relative_to() to enforce ancestry, NEVER startswith() on string paths"
  - "Pattern: test defense-in-depth guards by monkeypatching the first gate (re.fullmatch) and asserting the second gate (path ancestry) still catches the bypass"

requirements-completed: [PROJ-01]

# Metrics
duration: 3min
completed: 2026-04-23
---

# Phase 51 Plan 01: POST /ui/projects with Path-Traversal Hardening Summary

**Authenticated `POST /ui/projects` endpoint scaffolding `projects/<name>/{dashboards,themes,lookups,plans}/` with regex-gated name validation, `Path.resolve().is_relative_to()` ancestry check, and 409 on existing workspaces — plus 14-test pytest suite covering the full ROADMAP SC 4 adversarial enumeration and defense-in-depth bypass.**

## Performance

- **Duration:** 3 min
- **Started:** 2026-04-23T03:17:28Z
- **Completed:** 2026-04-23T03:20:25Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments
- Delivered PROJ-01: Gateway now exposes an authenticated, sanitized endpoint for Phase 52's "New Project" wizard to call instead of drifting filesystem/UI state
- Implemented PITFALLS.md §Pitfall 8 belt-and-suspenders defense: regex gate at the request-body boundary + `Path.resolve().is_relative_to(projects_root.resolve())` ancestry check before any `mkdir()`
- Full 8-name adversarial enumeration from ROADMAP SC 4 (`../foo`, `/etc/passwd`, `foo/../bar`, `""`, `"a" * 1000`, `foo$bar`, `foo bar`, `Foo`) returns HTTP 400 (verified in parametrized pytest)
- 409 semantics clarified: non-empty existing dir rejected, empty leftover dir idempotently reused (prior-failure recovery)
- Auth path verified: `Depends(_verify_ui_token)` wired identically to every other `/ui/*` endpoint — 401 (no header) / 403 (wrong token) / 200 (correct)

## Task Commits

Each task was committed atomically (with `--no-verify` per parallel-executor protocol):

1. **Task 1: Add POST /ui/projects handler with strict name validation and path-traversal hardening** - `83bb5b4` (feat)
2. **Task 2: Add pytest coverage for POST /ui/projects — adversarial names, 409, success, auth** - `b0f4d47` (test)

_Note: Task 2 was marked `tdd="true"` but because the handler from Task 1 was already green, the test file landed passing on first run — no RED → GREEN split commit needed._

## Files Created/Modified
- `agent-gateway/src/ui/router.py` — Added `CreateProjectRequest` Pydantic model, `create_project` POST handler with regex gate + ancestry guard + 409 logic + four-subdir scaffold (+144 lines)
- `agent-gateway/tests/test_ui_projects_endpoint.py` — NEW: 14-test suite (success path, parametrized 8-name rejection, 409/empty-leftover, auth 401/403/200, defense-in-depth with `re.fullmatch` monkeypatch, side-effect assertion that adversarial rejection leaves no stray dirs)

## Decisions Made
- **Handler-side validation instead of Pydantic `@field_validator`:** Pydantic v2 ValidationError on request bodies triggers FastAPI's default HTTP 422 handler. ROADMAP SC 4 requires HTTP 400 literally. We therefore kept `CreateProjectRequest` bare (just `name: str`) and performed regex validation inside the handler with an explicit `HTTPException(status_code=400, ...)`. This is the pattern the plan explicitly called out.
- **`mode=0o775` passed to `mkdir`:** The Linux default umask (often 0o022) would strip group-write, leaving `0755`. Subsequent builds may need group write when the gateway and Splunk processes differ in uid. Explicit mode eliminates the ambiguity.
- **`has_children` with OSError fail-closed:** If `iterdir()` raises (permission/IO error), we treat the dir as occupied (409) rather than falling through to mkdir. Prevents an unusual filesystem state from silently bypassing the collision guard.
- **Defense-in-depth test strategy:** Since the regex rejects anything containing `/` or `.`, no regex-passing name can EVER trigger the `is_relative_to` guard. The only way to test the second gate is to mock out the first — achieved by `monkeypatch.setattr(re_module, "fullmatch", lambda *a, **k: <truthy-Match-mock>)` which matches what the handler does via its lazy `import re`.

## Deviations from Plan

None — plan executed exactly as written. The exact Pydantic model shape, regex pattern, response shape, 400/409/200 status contract, and pytest structure from the plan's `<action>` blocks were implemented verbatim. All acceptance `<done>` criteria for both tasks met on first run; no auto-fixes needed.

## Issues Encountered
None. The 14-test suite ran clean on first invocation (1.12s); no regressions in `test_router_builds_source.py` (verified by co-run showing 21 tests pass).

## Known Stubs
None — the endpoint is fully wired end-to-end. The frontend consumer (Phase 52's New Project wizard) is the expected caller but is out of scope for this plan; its absence is not a stub in this plan's surface area.

## Threat Flags
None — no new trust boundaries introduced beyond those already modeled in the plan's `<threat_model>`. The endpoint is a filesystem-mutating POST that's fully covered by T-51-01 through T-51-08 (regex gate, ancestry gate, 409 on existing, resource caps via regex length, auth dep, no ReDoS risk, acceptable error-detail echo).

## User Setup Required

None — no external service configuration required. The endpoint uses the same `GATEWAY_TOKEN` env var as every other authenticated `/ui/*` route.

## Next Phase Readiness
- **Phase 52 wizard:** Can now call `POST /ui/projects` with `{name: <slug>}` and expect a 200/201 with the four-subdir response structure. The frontend should surface the 400-`invalid_project_name` validation message inline on the name field, and 409-`project_exists` as a duplicate-name toast.
- **Phase 52 combobox refresh:** The existing `GET /ui/context` endpoint (`router.py:274`) already reads `projects/*/` on every call, so a fresh fetch after a successful POST will show the new project without any additional plumbing.
- **Plan 51-02 (frontend cost column) ran in parallel** and merged at commit `3cd5ac0`; file sets are disjoint so no merge conflicts.

## Self-Check: PASSED

- `agent-gateway/src/ui/router.py` — FOUND (contains `class CreateProjectRequest(BaseModel)` + `@ui_router.post("/projects", dependencies=[Depends(_verify_ui_token)])` + `is_relative_to` + regex `^[a-z][a-z0-9-]{0,99}$`)
- `agent-gateway/tests/test_ui_projects_endpoint.py` — FOUND (14 tests, 240 lines, all pass)
- Commit `83bb5b4` (Task 1) — FOUND in `git log`
- Commit `b0f4d47` (Task 2) — FOUND in `git log`
- pytest exit 0: `14 passed in 1.12s` (verified in final run above)

---
*Phase: 51-cost-column-post-ui-projects*
*Completed: 2026-04-23*

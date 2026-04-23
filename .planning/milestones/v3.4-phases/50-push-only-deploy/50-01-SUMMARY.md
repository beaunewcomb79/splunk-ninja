---
phase: 50-push-only-deploy
plan: 01
subsystem: infra
tags: [gateway, fastapi, lifespan, splunk-rest, push-only-deploy, life-07, pytest, asyncio, httpx, ast]

# Dependency graph
requires:
  - phase: 43-backend-deploy-reload
    provides: "_auto_deploy_to_splunk perm-repair + views /_reload + REST upsert (SYNC-01) and deploy_url on SSE complete (SYNC-02)"
  - phase: 49-build-list-source-of-truth-inversion
    provides: "builds source-of-truth invariants that must continue to hold after startup XML push is deleted"
provides:
  - Push-only XML deploy contract (LIFE-07): only session.py::_auto_deploy_to_splunk writes XML views to Splunk; gateway cold-boot no longer force-pushes filesystem XML
  - _startup_deploy_lookups() module helper (renamed from _startup_sync, XML arm deleted) — CSV loop + lookup-table-files /_reload retained
  - Regression test suite locking the KEEP/REMOVE contract (4 static/runtime tests + 2 per-build e2e tests)
affects: [51-*, 52-*, dashboard-deploy-lifecycle, gateway-startup]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Lifespan side-effect tests: mock httpx.AsyncClient + subprocess.run + patch src.main.__file__ to redirect project_root to a tmp dir, then `async with lifespan(fake_app):` + asyncio.sleep to let the background task run"
    - "AST-scoped code-structure assertions: ast.parse + ast.walk to locate a nested AsyncFunctionDef by name, ast.unparse to scope substring checks to the function body (prevents whole-file false positives/negatives)"
    - "Baseline grep-count invariants: hard-coded expected counts for surfaces that must not drift (session.py _auto_deploy_to_splunk == 3, root:splunk == 1, _reload == 2)"
    - "Per-test type rebinding: autouse monkeypatch fixture repoints session_module's SDK type refs to this module's dataclasses so isinstance() resolves correctly even when other test modules load earlier with different stubs"

key-files:
  created:
    - agent-gateway/tests/test_startup_sync_removal.py
    - agent-gateway/tests/test_push_only_e2e.py
  modified:
    - agent-gateway/src/main.py

key-decisions:
  - "Chose Option A (split the function) over Option B (feature flag) — cleaner separation, function name self-documents intent, and a flag would leave the dead XML path in the binary"
  - "Kept `lookups_url` local variable even though it became dead code, per explicit plan directive — fidelity to the plan over micro-optimization"
  - "Test 4 uses ast.unparse() to scope the `/data/ui/views` substring check to the startup helper's function body only — whole-file grep would have false-passed if `/data/ui/views` had been moved to a comment or docstring elsewhere"

patterns-established:
  - "KEEP/REMOVE contract tables in CONTEXT.md as the canonical source of truth for which code moves and which must not — tests mechanize each row"
  - "Zero-line-diff enforcement on Phase 43 regression targets: `git diff --stat agent-gateway/src/ui/session.py` must be empty across the phase's commits"
  - "Per-task atomic commits with plan-prefixed messages: test(50-01), refactor(50-01), test(50-01) — clean bisect surface"

requirements-completed: [LIFE-07]

# Metrics
duration: 14min
completed: 2026-04-23
---

# Phase 50 Plan 01: Push-Only Deploy (Delete `_startup_sync` XML loop) Summary

**Gateway cold-boot no longer force-pushes filesystem XML views to Splunk; `_auto_deploy_to_splunk` in `session.py` is the sole XML write path, and the lookup-CSV startup deploy is preserved to keep dropdown population searches working.**

## Performance

- **Duration:** 14 min
- **Started:** 2026-04-23T02:10:56Z
- **Completed:** 2026-04-23T02:25:07Z
- **Tasks:** 3
- **Files modified:** 1 (main.py)
- **Files created:** 2 (new regression test suites)

## Accomplishments

- **Deleted the `_startup_sync` XML-deploy loop** from `agent-gateway/src/main.py` (HEAD L157-176 XML upsert loop + L204-216 views perm-repair + L218-219 views reload + L153 `views_url` assignment) — gateway cold-boot no longer emits `_startup_sync` XML-deploy HEC events.
- **Renamed `_startup_sync` → `_startup_deploy_lookups`** with a docstring citing the KEEP/REMOVE contract (Phase 50 / LIFE-07 / ARCHITECTURE.md Anti-Pattern 2 / PITFALLS.md Pitfall 5).
- **Preserved the lookup-CSV deploy loop** (HEAD L178-202) + the `lookup-table-files/_reload` POST (HEAD L220-223) verbatim — dropdown population searches continue to work.
- **Locked in the contract with 6 tests** that exercise the startup path and the per-build path separately:
  - `test_startup_sync_removal.py` (4 tests): no `/data/ui/views` POSTs from startup, no `/data/ui/views/_reload` from startup, CSVs still deploy, and session.py grep counts unchanged.
  - `test_push_only_e2e.py` (2 tests): per-build success and error-with-outputs branches still deploy XML with perm repair + views `/_reload` + SSE `deploy_url`.
- **Zero-line diff on `agent-gateway/src/ui/session.py`** across the whole phase — Phase 43 SYNC-01/02/03 regression guard holds.

## Task Commits

Each task was committed atomically with `--no-verify` (parallel-executor convention):

1. **Task 1: Add regression tests BEFORE refactor (RED)** — `f699562` (test)
   - Created `agent-gateway/tests/test_startup_sync_removal.py` (426 insertions).
   - Verified RED state against HEAD: 3 FAILED + 1 PASSED (matches plan spec exactly).
2. **Task 2: Split `_startup_sync` — delete XML arm, rename to `_startup_deploy_lookups` (GREEN)** — `814cf47` (refactor)
   - `agent-gateway/src/main.py` +14 / −43 lines.
   - Deleted L157-176 XML upsert loop, L204-216 post-XML perm-repair, L218-219 views reload + comment, L153 `views_url` local.
   - Rewrote the outer `# ── Background sync …` section header, the function name, its docstring, and the log line.
   - Updated caller at L227 to `asyncio.create_task(_startup_deploy_lookups())`.
   - All 4 RED tests flipped to GREEN.
3. **Task 3: Live end-to-end verification — per-build SYNC contract intact** — `000e71e` (test)
   - Created `agent-gateway/tests/test_push_only_e2e.py` (485 insertions).
   - 2 tests: success path + error-with-outputs path. Both assert XML POST + chown root:splunk + chmod 644 + views `/_reload` + `deploy_url` on SSE event. Both PASS.

## Files Created/Modified

- `agent-gateway/src/main.py` — `_startup_sync` split into `_startup_deploy_lookups`; XML-deploy arm deleted. Net −29 lines.
- `agent-gateway/tests/test_startup_sync_removal.py` — 4 regression tests (RED → GREEN). Tests 1-3 spin the real FastAPI lifespan with all deps mocked + a tmp project_root holding fake CSV/XML, and record every httpx.AsyncClient POST and subprocess.run argv. Test 4 does static grep + AST-scoped substring check on main.py and session.py.
- `agent-gateway/tests/test_push_only_e2e.py` — 2 integration tests for per-build `_route_sdk_message` → `_auto_deploy_to_splunk` path (success + error-with-outputs branches).

### Line-level deltas in `main.py`

```
commit 814cf47: refactor(50-01)
--- a/agent-gateway/src/main.py
+++ b/agent-gateway/src/main.py
 agent-gateway/src/main.py | 57 ++++++++++++-----------------------------------
 1 file changed, 14 insertions(+), 43 deletions(-)
```

**Deleted (per KEEP/REMOVE contract):**
- L153: `views_url = f"{base}/servicesNS/nobody/Splunk_Ninja/data/ui/views"` (only consumer was the deleted loop)
- L157-176: XML upsert loop (20 lines) — the `for proj … for xml_file … client.post(f"{views_url}/{name}", …)` + `client.post(views_url, …)` + `xml_count += 1`
- L204-216: post-XML perm-repair (13 lines) — `views_dir = ".../local/data/ui/views"` + `sudo chmod -R a+r views_dir` + `sudo chown -R root:splunk views_dir`
- L218-219: views reload POST + its `# Reload views + lookups` comment (2 lines)
- L225: old log format `"Startup sync: %d dashboards, %d lookups deployed"` with `xml_count`

**Kept verbatim (KEEP guards):**
- L178-202 → new L164-188: lookup CSV deploy loop — `sudo mkdir -p`, `sudo cp`, `sudo chown root:splunk` for each `projects/*/lookups/*.csv`
- L220-223 → new L191-194: `lookup-table-files/_reload` POST (required so splunkd's EAI cache picks up the new CSV)

**Renamed/rewritten:**
- L141: header comment now reads `Background sync: deploy lookups to Splunk on startup (XML is push-only per Phase 50 / LIFE-07)`
- L144: `async def _startup_sync()` → `async def _startup_deploy_lookups()`
- L145: docstring rewritten to cite the KEEP/REMOVE rationale
- L225 → new L196: log format is now `"Startup sync: %d lookups deployed"` (drops the `xml_count` reference)
- L227 → new L198: `asyncio.create_task(_startup_deploy_lookups())`

## Verification (phase-level, post-execution)

```
$ grep -c _auto_deploy_to_splunk agent-gateway/src/ui/session.py   →  3  (baseline OK)
$ grep -c root:splunk           agent-gateway/src/ui/session.py   →  1  (baseline OK)
$ grep -c _reload               agent-gateway/src/ui/session.py   →  2  (baseline OK)
$ grep -c _startup_sync         agent-gateway/src/main.py         →  0  (removed)
$ grep -c _startup_deploy_lookups agent-gateway/src/main.py       →  2  (def + caller)
$ grep -c /data/ui/views        agent-gateway/src/main.py         →  0  (XML push-at-boot deleted)
$ git diff 95715a0..HEAD -- agent-gateway/src/ui/session.py       → (empty — zero bytes changed)
```

**New tests, all green:**
```
tests/test_startup_sync_removal.py::test_startup_no_xml_posts_to_data_ui_views PASSED
tests/test_startup_sync_removal.py::test_startup_lookup_deploy_still_runs PASSED
tests/test_startup_sync_removal.py::test_startup_no_views_reload_call PASSED
tests/test_startup_sync_removal.py::test_session_py_sole_xml_writer_contract PASSED
tests/test_push_only_e2e.py::test_route_sdk_message_success_deploys_xml_with_perm_repair PASSED
tests/test_push_only_e2e.py::test_route_sdk_message_error_with_outputs_still_deploys PASSED
======================== 6 passed in 3.22s ========================
```

## Decisions Made

- **Option A over Option B (split vs flag):** Followed the CONTEXT.md planner recommendation. Option B (feature-flagged XML loop) would leave the dead code path in the binary and invite resurrection. Option A makes `grep -r _startup_sync` return nothing, which is the best possible regression guard.
- **Preserved unused `lookups_url` local:** The `lookup-table-files/_reload` POST uses the full inline URL (a pre-existing pattern at HEAD); `lookups_url` was already unused in the pre-refactor code. The plan explicitly called this out as "do not delete." Fidelity to the plan over micro-cleanup — a future phase can prune if desired.
- **Test 4 AST-scoped substring check:** Rather than grep `/data/ui/views` against the whole file (which would false-positive on any stray comment or another helper), traverse the AST, find the `AsyncFunctionDef` named `_startup_deploy_lookups` (or `_startup_sync` as a fallback), `ast.unparse()` it, and assert the substring is absent. This robustly proves the XML code path is structurally removed from the startup helper's body.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 – Blocking] Added env-var setup to new test modules before importing `src.main` / `src.ui.session`**
- **Found during:** Task 1 (test RED verification)
- **Issue:** `src.main`'s module-level `_cors_origins = get_settings().gateway.cors_origins` eagerly validates `SplunkConfig`, which requires `SPLUNK_HEC_TOKEN` and `SPLUNK_PASSWORD`. Pytest ran with only some env vars set, producing a pydantic `ValidationError` at test-module import rather than test-method invocation — blocking Tests 1-3.
- **Fix:** Set `os.environ.setdefault(...)` for `SPLUNK_PASSWORD`, `SPLUNK_HEC_TOKEN`, `ANTHROPIC_API_KEY` at the top of both new test files, BEFORE the `import src.main` / `import src.ui.session` lines.
- **Files modified:** `agent-gateway/tests/test_startup_sync_removal.py`, `agent-gateway/tests/test_push_only_e2e.py`
- **Verification:** Tests imported cleanly; `_cors_origins` eager validation no longer blocked collection.
- **Committed in:** `f699562` (Task 1), `000e71e` (Task 3) — part of the initial file creation, no separate commit needed.

**2. [Rule 3 – Blocking] Added autouse fixture to rebind session module's isinstance targets per-test**
- **Found during:** Task 3 (test_push_only_e2e cross-interaction with test_message_routing)
- **Issue:** `test_message_routing.py` patches `session_module.ResultMessage = _MockResultMessage` at module-import time. When pytest runs both files in the same session, whichever imported last "wins", and the earlier module's `isinstance(msg, ResultMessage)` starts returning False — silently skipping the test's deploy path and triggering an AssertionError on "no POSTs recorded."
- **Fix:** Converted the module-top-level type rebinding into an `@pytest.fixture(autouse=True)` that uses `monkeypatch.setattr` so the rebinding is scoped to each test and auto-restored on teardown. No scope-creep change to `test_message_routing.py` — this was a one-sided fix inside the new file.
- **Files modified:** `agent-gateway/tests/test_push_only_e2e.py` (original draft → committed version)
- **Verification:** Running `pytest tests/test_push_only_e2e.py tests/test_message_routing.py` now shows 22 passed; running the full broad suite shows 240 passed / 120 failed — a +6-pass delta over the pre-plan baseline (234 → 240), with zero new failures (120 → 120).
- **Committed in:** `000e71e` (Task 3, part of final test file)

---

**Total deviations:** 2 auto-fixed (both Rule 3 – blocking / test infra).
**Impact on plan:** Both auto-fixes were necessary for the tests to run. No scope creep — no changes to src/main.py, src/ui/session.py, or any other test file beyond what Task 2 directly required. The plan's three production commits match the spec exactly.

## Issues Encountered

- **Pre-existing broken test modules (out of scope):** `tests/test_interview.py`, `tests/test_router_builds_source.py`, and `tests/test_session_lifecycle.py` fail to collect on Python 3.9 because of unrelated `from claude_agent_sdk import query` imports and `STAGE_TIMEOUTS` expectations against a future session.py. These failures predate this plan and are out of scope per SCOPE BOUNDARY. Counts at base (120 failed / 234 passed, excluding un-collectible modules) held exactly at 120 failed / 240 passed after the phase — no new regressions.

## User Setup Required

None — gateway startup logs will now report `"Startup sync: N lookups deployed"` (singular "lookups" noun, no `%d dashboards` count) on next restart. The manual smoke test documented in the plan (restart gateway, confirm log, trigger one build, `ls -la` the new view file for `root:splunk 644`) is the operator's post-deploy verification step and is NOT required for plan-completion — the 6 automated tests cover the contract mechanically.

## Next Phase Readiness

- Push-only deploy contract is enforced by test suite. Future phases can trust that `projects/*/dashboards/*.xml` changes do NOT trigger gateway-side deploys — deploys happen only when a build completes via `session.py::_auto_deploy_to_splunk`.
- Phase 51 (cost column) and Phase 52 (UI polish) are unblocked; both are UI-only and do not touch the startup path.
- Any future code that adds a new writer of `/data/ui/views` MUST do so through `_auto_deploy_to_splunk` or bear the burden of extending the test suite's KEEP/REMOVE contract.

---
*Phase: 50-push-only-deploy*
*Completed: 2026-04-23*

## Self-Check: PASSED

Verification (run post-SUMMARY):

```
$ [ -f agent-gateway/tests/test_startup_sync_removal.py ] && echo FOUND
FOUND
$ [ -f agent-gateway/tests/test_push_only_e2e.py ] && echo FOUND
FOUND
$ git log --oneline --all | grep -q f699562 && echo FOUND f699562
FOUND f699562
$ git log --oneline --all | grep -q 814cf47 && echo FOUND 814cf47
FOUND 814cf47
$ git log --oneline --all | grep -q 000e71e && echo FOUND 000e71e
FOUND 000e71e
```

All referenced files present. All three task commits present in git log. Grep-count invariants hold. session.py byte-for-byte unchanged. Plan executed exactly as specified; two bug-class auto-fixes applied to the test infrastructure only (env vars + isinstance rebinding). Full summary claims verified.

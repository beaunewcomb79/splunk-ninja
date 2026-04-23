---
phase: 50-push-only-deploy
verified: 2026-04-22T00:00:00Z
status: human_needed
score: 5/5 must-haves verified (3 fully automated, 2 require live gateway restart + build)
human_verification:
  - test: "Cold-boot the gateway and grep HEC logs for `_startup_sync` XML-deploy events"
    expected: "Zero new events matching `_startup_sync` XML-deploy activity; a single `Startup sync: N lookups deployed` INFO line appears (no `dashboards` token)"
    why_human: "Requires restarting the live gateway process and tailing HEC index, which is not runnable from the verifier sandbox"
  - test: "Trigger one live build via `/ui/run`, wait for SSE `complete`, then `ls -la /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/<new-dash>.xml`"
    expected: "New XML file exists with `root:splunk 644` permissions; Splunk UI at `/en-US/app/Splunk_Ninja/<view>` renders the dashboard"
    why_human: "Requires a live gateway running real Claude SDK, real Splunk REST API, and privileged sudo for perm repair — mocks cannot substitute for the filesystem + splunkd state transition"
  - test: "Observe the SSE `complete` event payload in the browser devtools Network tab (filter: EventStream) after the build above finishes"
    expected: "Event data carries `deploy_url` = `/en-US/app/Splunk_Ninja/<view_name>` (non-null string); frontend 'View in Splunk' link navigates to that URL successfully"
    why_human: "Requires the live UI session, real WebSocket/SSE stream, and browser-side rendering of the link — automated tests verify the payload but not the browser UX"
---

# Phase 50: Push-Only Deploy Verification Report

**Phase Goal:** Gateway boot no longer force-pushes XML views from filesystem to Splunk; the only XML write path is `_auto_deploy_to_splunk` firing on build completion — lookup CSV startup deployment is preserved.

**Verified:** 2026-04-22
**Status:** human_needed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| #   | Truth | Status | Evidence |
| --- | ----- | ------ | -------- |
| 1   | Gateway cold-boot emits zero `_startup_sync` XML-deploy HEC events — pull-at-startup XML loop is gone | VERIFIED (static) / NEEDS HUMAN (runtime) | `grep -c _startup_sync agent-gateway/src/main.py = 0`; `grep -c /data/ui/views agent-gateway/src/main.py = 0`; `test_startup_no_xml_posts_to_data_ui_views` PASSES; AST-scoped check in `test_session_py_sole_xml_writer_contract` confirms the startup helper body contains zero `/data/ui/views` references. Live HEC-event verification deferred to human (SC 1). |
| 2   | Gateway cold-boot still copies `projects/*/lookups/*.csv` to `/opt/splunk/etc/apps/Splunk_Ninja/lookups/` via sudo cp | VERIFIED | `test_startup_lookup_deploy_still_runs` PASSES; asserts `sudo cp <src> /opt/splunk/etc/apps/Splunk_Ninja/lookups/fake.csv` + `sudo chown root:splunk <…>/fake.csv` both fire from the lifespan task. `main.py:164-194` preserves the CSV loop + `lookup-table-files/_reload` POST verbatim from HEAD. |
| 3   | A live build via `_route_sdk_message` still deploys its XML through `_auto_deploy_to_splunk` with `root:splunk 644` permissions and triggers views `_reload` | VERIFIED (static+mocked) / NEEDS HUMAN (live build) | `test_route_sdk_message_success_deploys_xml_with_perm_repair` PASSES with assertions on: (a) POST to `/data/ui/views/<view>`, (b) `sudo chown root:splunk <view_file>`, (c) `sudo chmod 644 <view_file>`, (d) POST to `/data/ui/views/_reload`. Session.py L432-531 `_auto_deploy_to_splunk` body intact. Live filesystem permission verification deferred to human (SC 4). |
| 4   | SSE `complete` event still carries populated `deploy_url` field (Phase 43 SYNC-02 contract) | VERIFIED (static+mocked) / NEEDS HUMAN (browser UX) | `test_route_sdk_message_success_deploys_xml_with_perm_repair` asserts `payload["deploy_url"]` is non-null and starts with `/en-US/app/Splunk_Ninja/`; `test_route_sdk_message_error_with_outputs_still_deploys` asserts the same on `error` events. `session.py:782` emits `deploy_url` on complete, L758 emits on error-with-outputs. Browser "View in Splunk" link rendering deferred to human (SC 5). |
| 5   | `agent-gateway/src/ui/session.py` bytes unchanged in phase's commits (Phase 43 regression guard) | VERIFIED | `git diff 591d797..HEAD -- agent-gateway/src/ui/session.py` returns empty output; `git log -- agent-gateway/src/ui/session.py` shows last touch at `2533eb4` (Phase 48-01) — no Phase 50 commits modify session.py. Grep counts match baseline exactly: `_auto_deploy_to_splunk=3`, `root:splunk=1`, `_reload=2`. |

**Score:** 5/5 truths verified (3 fully automated; 2 require live gateway restart + build for end-to-end UX confirmation)

### Required Artifacts

| Artifact | Expected | Status | Details |
| -------- | -------- | ------ | ------- |
| `agent-gateway/src/main.py` | Renamed `_startup_deploy_lookups()` covers only CSV deploy + lookups `_reload`; zero `/data/ui/views` references in the helper body | VERIFIED | File exists; `_startup_deploy_lookups` defined L144, called L198; body L155-196 contains only CSV sudo cp/chown/mkdir loop + `lookup-table-files/_reload` POST. Grep: `_startup_sync=0`, `_startup_deploy_lookups=2`, `/data/ui/views=0`. |
| `agent-gateway/src/main.py` | Lifespan caller updated to `asyncio.create_task(_startup_deploy_lookups())` | VERIFIED | L198: `asyncio.create_task(_startup_deploy_lookups())` — exact pattern match per plan. |
| `agent-gateway/src/ui/session.py` | Byte-for-byte unchanged relative to HEAD — grep counts preserved | VERIFIED | `git diff 591d797..HEAD -- agent-gateway/src/ui/session.py` empty. Grep baseline matches: `_auto_deploy_to_splunk=3`, `root:splunk=1`, `_reload=2`. |
| `agent-gateway/tests/test_startup_sync_removal.py` | Regression tests locking in (a) no XML `/data/ui/views` POSTs from startup, (b) CSV deploy still runs, (c) views `_reload` NOT called by startup | VERIFIED | File exists (18,452 bytes). Contains 4 tests: `test_startup_no_xml_posts_to_data_ui_views`, `test_startup_lookup_deploy_still_runs`, `test_startup_no_views_reload_call`, `test_session_py_sole_xml_writer_contract` — all PASS. |
| `agent-gateway/tests/test_push_only_e2e.py` | Per-build SYNC-01/02/03 contract guard (perm repair + views `_reload` + deploy_url on SSE events) | VERIFIED | File exists (18,321 bytes). Contains 2 tests: `test_route_sdk_message_success_deploys_xml_with_perm_repair`, `test_route_sdk_message_error_with_outputs_still_deploys` — both PASS. |

### Key Link Verification

| From | To | Via | Status | Details |
| ---- | -- | --- | ------ | ------- |
| `agent-gateway/src/main.py` lifespan | `_startup_deploy_lookups()` | `asyncio.create_task` | WIRED | L198: exact pattern `asyncio.create_task(_startup_deploy_lookups())` matches plan. The lifespan context manager schedules this coroutine during gateway startup. |
| `_startup_deploy_lookups()` | `/opt/splunk/etc/apps/Splunk_Ninja/lookups/` | `sudo cp` subprocess calls | WIRED | L178-181: `subprocess.run(["sudo", "cp", str(csv_file), f"{splunk_lookups}/{csv_file.name}"], ...)` with `splunk_lookups = "/opt/splunk/etc/apps/Splunk_Ninja/lookups"` at L167. Test 2 (`test_startup_lookup_deploy_still_runs`) asserts this path is traversed. |
| `_route_sdk_message` (session.py:750, 769) | `_auto_deploy_to_splunk` | Both call sites remain on success and error-with-outputs branches | WIRED | session.py L750 (error branch with partial outputs) and L769 (success branch) both `await _auto_deploy_to_splunk(xml_file, project_root)` — untouched by Phase 50. Test `test_route_sdk_message_error_with_outputs_still_deploys` exercises L750; `test_route_sdk_message_success_deploys_xml_with_perm_repair` exercises L769. |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
| -------- | ------------- | ------ | ------------------ | ------ |
| `main.py::_startup_deploy_lookups` | `csv_count` | Iterates live filesystem `projects/*/lookups/*.csv`; populated by real `subprocess.run` on the running host | Yes (live filesystem scan) | FLOWING — test verifies traversal; live runtime will find all real CSVs in `projects/` at gateway start |
| `session.py::_auto_deploy_to_splunk` | `deploy_url` return value | Built from `view_name = full_path.stem` + app = "Splunk_Ninja" → `f"/en-US/app/{app}/{view_name}"` on successful REST upsert | Yes | FLOWING — test asserts URL matches `/en-US/app/Splunk_Ninja/<view>` prefix, populated only after REST returns 200/201. Session.py L528 returns the live URL. |
| `session.py::_route_sdk_message` complete event | `deploy_url` payload field | Populated from `_auto_deploy_to_splunk` return for each `.xml` in `session.output_files` | Yes | FLOWING — L769 invokes deploy, L771 keeps first successful URL, L782 attaches to complete event payload |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
| -------- | ------- | ------ | ------ |
| Phase 50 regression tests pass | `python3 -m pytest agent-gateway/tests/test_startup_sync_removal.py agent-gateway/tests/test_push_only_e2e.py -v` | 6 passed in 2.56s | PASS |
| Related session.py message routing tests still pass | `python3 -m pytest agent-gateway/tests/test_message_routing.py -v` | 20 passed in ~1s | PASS |
| Grep: session.py `_auto_deploy_to_splunk` count | `grep -c "_auto_deploy_to_splunk" agent-gateway/src/ui/session.py` | 3 | PASS (baseline match) |
| Grep: session.py `root:splunk` count | `grep -c "root:splunk" agent-gateway/src/ui/session.py` | 1 | PASS (baseline match) |
| Grep: session.py `_reload` count | `grep -c "_reload" agent-gateway/src/ui/session.py` | 2 | PASS (baseline match) |
| Grep: main.py `_startup_sync` count | `grep -c "_startup_sync" agent-gateway/src/main.py` | 0 | PASS (old name fully removed) |
| Grep: main.py `_startup_deploy_lookups` count | `grep -c "_startup_deploy_lookups" agent-gateway/src/main.py` | 2 (def + caller) | PASS |
| Grep: main.py `/data/ui/views` count | `grep -c "/data/ui/views" agent-gateway/src/main.py` | 0 | PASS (XML push-at-boot structurally gone) |
| session.py byte-for-byte diff across phase commits | `git diff 591d797..HEAD -- agent-gateway/src/ui/session.py` | (empty output) | PASS (zero-line diff guard holds) |
| Task commits present in git log | `git log --oneline` | `f699562`, `814cf47`, `000e71e` all present with plan-spec'd messages | PASS |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
| ----------- | ----------- | ----------- | ------ | -------- |
| LIFE-07 | `50-01-PLAN.md` | Gateway no longer force-pushes XML views on startup; `_startup_sync`'s XML loop is removed. `_auto_deploy_to_splunk` (in-session, on build complete) remains the sole XML write path. Lookup CSV startup deployment preserved. | SATISFIED | All 5 elements verified: (1) XML loop deleted — `grep /data/ui/views main.py = 0`; (2) `_auto_deploy_to_splunk` preserved — `grep session.py = 3`; (3) both call sites in `_route_sdk_message` unchanged (L750 + L769); (4) CSV loop preserved + `lookup-table-files/_reload` intact (main.py L168-194); (5) `deploy_url` still emitted on `complete` and `error` events (session.py L782, L758). |

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
| ---- | ---- | ------- | -------- | ------ |

No blocker or warning anti-patterns detected. The phase is a structural REMOVAL (deletion + rename), not new code — no stubs, placeholders, or empty handlers were introduced. The retained CSV loop preserves existing sudo subprocess calls verbatim from the pre-refactor state (approved KEEP path). The unused `lookups_url` local variable at `main.py:161` is intentional dead-fidelity per the plan directive ("do not delete — preserved per explicit plan directive") and is called out in `50-01-SUMMARY.md` as a deliberate key-decision.

### Human Verification Required

Three items need human testing on a live gateway + Splunk instance:

1. **Cold-boot HEC log scrub (SC 1)**
   - **Test:** Restart the gateway process; tail `index=_internal` filtered for `ninja.main` logger; grep for `_startup_sync` XML-deploy activity.
   - **Expected:** Zero new events; a single `Startup sync: N lookups deployed` INFO line appears on boot (N matches the count of `projects/*/lookups/*.csv` files). No token `dashboards` in any startup log line.
   - **Why human:** Requires restarting the real gateway process, waiting for the async background task to complete, and tailing HEC index — the verifier sandbox cannot restart the live gateway.

2. **Live build end-to-end perm repair (SC 4)**
   - **Test:** Trigger one build via `/ui/run` (or the web UI), wait for the SSE `complete` event. Then run `ls -la /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/<new-dash>.xml` on the Splunk host.
   - **Expected:** New XML file exists with exactly `-rw-r--r--` (644) permissions and owner `root` : group `splunk`. Navigating to `/en-US/app/Splunk_Ninja/<view>` renders the dashboard.
   - **Why human:** Requires a live Claude SDK session producing real output, real Splunk REST API responding, sudo chown/chmod actually running, and an `ls` on the host filesystem — mocks confirm the call shape but not the filesystem state transition.

3. **Browser "View in Splunk" deep-link (SC 5)**
   - **Test:** With the live build from test 2 still open, inspect the browser DevTools Network tab → filter for the SSE endpoint → click the `complete` event. Inspect the JSON payload. Also click the rendered "View in Splunk" button in the UI.
   - **Expected:** Event JSON includes `deploy_url` with value `/en-US/app/Splunk_Ninja/<view_name>` (non-null, non-empty string). The button link navigates cleanly to the Splunk view URL without a 404.
   - **Why human:** Requires the real browser session receiving the real SSE stream, plus visual confirmation of the rendered link and its navigation behavior — no automated check can substitute for the browser UX contract.

### Gaps Summary

No gaps. All five must-haves are structurally present, correctly wired, and covered by automated tests for everything that can be tested without a live gateway + Splunk instance. The three human-verification items listed above cover the live-runtime aspects of SC 1, SC 4, and SC 5 that cannot be proven from code inspection alone — these are UX-layer confirmations (log content, filesystem permissions, browser rendering) that the automated test suite cannot exercise.

The zero-line diff guard on `session.py` holds exactly: `git diff 591d797..HEAD -- agent-gateway/src/ui/session.py` returns empty. Grep baselines are preserved to the digit. The three task commits (`f699562`, `814cf47`, `000e71e`) match plan-spec messages verbatim and are in canonical order.

Phase 50 is mechanically complete. The only remaining verification is the standard operator post-deploy smoke test — logged explicitly in `50-01-SUMMARY.md` as the documented manual check.

---

_Verified: 2026-04-22_
_Verifier: Claude (gsd-verifier)_

---
phase: 43-build-list-sync
plan: 03
subsystem: infra
tags: [vite, uvicorn, splunk-rest, subprocess, react, verification]

requires:
  - phase: 43-build-list-sync
    provides: "backend _auto_deploy_to_splunk self-heal (Plan 01) + frontend deploy_complete/bumpBuildListVersion wiring (Plan 02)"
provides:
  - "Rebuilt UI bundle (bundle.js) containing compiled Plan 02 frontend changes"
  - "Running uvicorn process (PID 1599082/1599102) serving Plan 01 backend changes"
  - "Live end-to-end verification evidence for SYNC-01, SYNC-02, SYNC-03 in 43-03-VERIFICATION.md"
affects: [44-project-creation, 45-create-form-fixes, 46-build-time-polish]

tech-stack:
  added: []
  patterns:
    - "Automated verification pass: force broken-perm state, invoke backend entry point directly, assert post-state heal + registry update + gateway list contents"
    - "Three-source merge correctness check with explicit _BUILTIN filter accounting"

key-files:
  created:
    - .planning/phases/43-build-list-sync/43-03-VERIFICATION.md
    - .planning/phases/43-build-list-sync/43-03-SUMMARY.md
  modified:
    - apps_source/Splunk_Ninja/appserver/static/js/bundle.js

key-decisions:
  - "Used Option 3 (direct _auto_deploy_to_splunk invocation) over Option 1 (/ui/sync) to isolate the exact code path under test — avoids any confounding from session routing or webhook layers"
  - "Forced broken-perm state (root:root 600) on a test view before triggering deploy — proves the self-heal path empirically rather than relying on registry timestamps alone"
  - "Accepted that backend does NOT emit a dedicated deploy_complete event — Plan 01's decision to close Pitfall 7 via error-branch output_files is preserved; frontend remains forward-compatible"
  - "Used SIGKILL escalation when SIGTERM didn't take effect within 20s — acceptable per threat model T-43-10"
  - "Used /services/apps/local/_reload as Splunk cache-invalidation fallback since _bump requires a CSRF session cookie"

patterns-established:
  - "Verification pattern: break → invoke backend directly → check file state → check registry → check downstream endpoint"
  - "Three-source merge correctness: account for _BUILTIN filter explicitly when comparing gateway output to raw Splunk registry"

requirements-completed: [SYNC-01, SYNC-02, SYNC-03]

duration: ~6min
completed: 2026-04-17
---

# Phase 43 Plan 03: Live Verification Summary

**Wave 1 source changes are now observable in production: bundle.js rebuilt and invalidated, gateway restarted on new PID, live end-to-end test proves per-build permission self-heal + views reload + three-source builds list merge all work. All three SYNC requirements PASS.**

## Performance

- **Duration:** ~6 min (including worktree hard-reset, node_modules symlink, gateway restart with SIGKILL escalation)
- **Started:** 2026-04-17T04:33:00Z (approximate)
- **Completed:** 2026-04-17T04:40:00Z (approximate)
- **Tasks:** 2
- **Files modified:** 1 (bundle.js regenerated)
- **Files created:** 2 (VERIFICATION.md + this SUMMARY.md)

## Accomplishments

- Rebuilt `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` via `vite build` — bundle now contains `deploy_complete` SSE handler (1 match) and `bumpBuildListVersion` Zustand action (1 match) from Plan 02's source changes.
- Invalidated Splunk app config cache via `POST /services/apps/local/_reload` (HTTP 200) so the compiled bundle is served on next request.
- Restarted the gateway process cleanly: killed old uvicorn PID 1498389 (required SIGKILL after SIGTERM ignored), relaunched on PID 1599082/1599102. Startup log shows `Uvicorn running on http://0.0.0.0:8443` and `Startup sync:` ran successfully.
- Executed a live end-to-end verification pass that forced a broken `root:root 600` state on `internal-event-count--a-sunny-beach-day--v1.xml`, invoked `_auto_deploy_to_splunk` directly, and confirmed the per-build self-heal successfully restored `root:splunk 644` perms + called the views `_reload` endpoint.
- Compared Splunk view registry (17 Dashboard Studio views) against gateway `/ui/builds` response (17 entries). After accounting for the gateway's `_BUILTIN` filter (which correctly excludes `control_plane`, `scheduled_export_dashboard`, `status`), zero user-facing dashboards are missing from the gateway response. Three filesystem-only JSONs surface with `needs_deploy: true`.
- Wrote `43-03-VERIFICATION.md` containing verbatim command outputs, grep counts, permission diffs, and set-math for the three-source merge. Concludes with `## Overall: PASS`.

## Task Commits

1. **Task 1: Rebuild UI bundle and restart gateway** — `6cc9afd` (chore)
2. **Task 2: Live verification + write 43-03-VERIFICATION.md** — `1baa65c` (docs)

## Files Created/Modified

- `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` — regenerated from `ui-src/` via `vite build`. New bundle is 716.27 kB (gzip 219.29 kB). Contains compiled Plan 02 changes.
- `.planning/phases/43-build-list-sync/43-03-VERIFICATION.md` — live verification report with SYNC-01/02/03 evidence sections and overall PASS verdict.
- `.planning/phases/43-build-list-sync/43-03-SUMMARY.md` — this file.

## Decisions Made

### Option 3 over Option 1 for the deploy trigger

The plan offered three options: Option 1 via `/ui/sync`, Option 2 via a minimal workflow, Option 3 via direct in-process call. Chose Option 3 because:

- It exercises the EXACT code path under test (`_auto_deploy_to_splunk`) without any confounding from session routing, webhook dispatch, or SSE event plumbing.
- It's a deterministic, reproducible one-liner that takes ~1 second.
- `/ui/sync` would have worked but adds unrelated surface (router auth, bearer token, session manager interactions) that would need separate verification if it failed.

### Manual broken-perm setup before deploy

The pre-state audit showed ALL views already had correct `root:splunk 644` perms — `_startup_sync` repaired the known-broken view at gateway startup. To produce a meaningful test of the per-build self-heal path, this verification deliberately broke perms on a test view (`sudo chown root:root` + `sudo chmod 600`) before invoking `_auto_deploy_to_splunk`. Post-deploy audit confirms healed state.

### Accept backend-does-not-emit-deploy_complete

Plan 02's SUMMARY + Plan 01's SUMMARY both make the same point: Pitfall 7 was resolved by extending the `error` branch to carry `output_files` rather than by emitting a new SSE event. The frontend has the handler ready, but the backend never emits. This is intentional and fine — the two existing paths (`complete` → `completeSession` bump, `error`-with-outputs → explicit `bumpBuildListVersion` + `failSession`) cover all the SYNC-02 cases. Documented as a forward-compatibility note in VERIFICATION.md.

### SIGKILL escalation

The plan's `wait_for` pattern polled at 500ms intervals for SIGTERM to take effect. After 40 iterations (20 seconds) the old gateway process was still alive. Escalated to SIGKILL which resolved it instantly. Alternative would have been waiting indefinitely or shipping a broken Task 1. Threat model T-43-10 already accepts in-flight session loss as acceptable in a single-developer environment.

## Deviations from Plan

### 1. [Rule 3 - Blocking] Gateway SIGTERM ignored — escalated to SIGKILL

- **Found during:** Task 1 step 3 (gateway restart).
- **Issue:** SIGTERM did not exit the uvicorn process within 20 seconds of polling.
- **Fix:** Used `kill -9 <PID>`. Process exited within 1s.
- **Files modified:** None (runtime only).
- **Risk:** Low — drops any in-flight SSE session, explicitly accepted by threat model T-43-10.

### 2. [Rule 3 - Env] Splunk `_bump` returned 403 Forbidden via basic auth

- **Found during:** Task 1 step 2 (invalidate browser cache).
- **Issue:** `_bump` requires a CSRF session cookie (authenticated via login), not REST basic auth. HTTPS on port 8000 also failed — port 8000 is plain HTTP.
- **Fix:** Used the plan's documented fallback — `POST https://localhost:8089/services/apps/local/_reload`, which returned HTTP 200 OK.
- **Files modified:** None.
- **Rationale:** Plan explicitly listed this fallback; no gap.

### 3. [Rule 3 - Env] `node_modules` missing in the worktree

- **Found during:** Task 1 step 1.
- **Fix:** Symlinked `ui-src/node_modules` from the main repo, ran `npm run build`, removed the symlink with `unlink`.
- **Files modified:** None committed (symlink is gitignored via `node_modules` rule).
- **Rationale:** Exact repeat of Plan 01's #3 deviation.

### 4. [Rule 3 - Env] Worktree base mismatch

- **Found during:** Pre-task branch check.
- **Issue:** Worktree HEAD was on `19363e0` (unrelated setup commit) instead of expected base `48d93b271e8126f7709c36d266805f9f15a48d6a`.
- **Fix:** `git reset --hard 48d93b271e8126f7709c36d266805f9f15a48d6a` per the worktree branch check protocol.
- **Files modified:** None (reset only).
- **Rationale:** Exact repeat of Plan 01's #2 deviation.

**Total deviations:** 4 (all Rule 3 — environment/runtime blockers resolved without changing plan scope).

## Issues Encountered

- **Initial SYNC-03 diff appeared to FAIL** because the first pass compared raw Splunk view names against gateway output without subtracting the gateway's `_BUILTIN` filter. Re-ran with explicit `_BUILTIN` set in the diff script (copied from `router.py:635-651`) — confirmed the three "missing" names (`control_plane`, `scheduled_export_dashboard`, `status`) are intentionally excluded as app-infrastructure views, not user dashboards. Final verdict: PASS.
- **Test view had `rootNode=form`, not `dashboard`.** The view used for the SYNC-01 test (`internal-event-count--a-sunny-beach-day--v1.xml`) is Simple XML, not Dashboard Studio, so it passes through source 3 (filesystem fallback) rather than source 1 (Splunk registry). The permission/reload test is still valid — `sudo chown`/`chmod` and the `_reload` endpoint work regardless of rootNode type. Noted in the verification report.

## User Setup Required

None. Gateway is restarted and serving the new code. Bundle is rebuilt and the Splunk app config cache was invalidated. No manual deployment or config changes needed.

## Reproducing the verification

1. Ensure gateway is running with current `session.py` (check `ps aux | grep uvicorn`).
2. Baseline: `ls -la /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/ > /tmp/43-pre-perms.txt`
3. Force broken state: `sudo chown root:root <test-xml>; sudo chmod 600 <test-xml>` (choose a view that exists both in Splunk and in `projects/Splunk_Ninja/dashboards/`)
4. Run the direct invocation snippet from VERIFICATION.md → "Deploy trigger used: Option 3"
5. Post-state: `ls -la .../views/ > /tmp/43-post-perms.txt; diff /tmp/43-pre-perms.txt /tmp/43-post-perms.txt` (expect empty)
6. Query Splunk views + gateway `/ui/builds`; run the `_BUILTIN`-aware diff at `/tmp/43-diff.py`
7. `grep -c deploy_complete bundle.js` → 1; `grep -c bumpBuildListVersion bundle.js` → 1

## Next Phase Readiness

- Phase 44 (Project Creation) can proceed — SYNC-01/02/03 are verified operational, so any "new project + first build" flow Phase 44 exercises can rely on the builds list reflecting the new dashboard automatically.
- No outstanding blockers on the Wave 1 → Wave 2 handoff.

## Self-Check: PASSED

Files verified on disk:
- `.planning/phases/43-build-list-sync/43-03-VERIFICATION.md` — FOUND (358 insertions, committed `1baa65c`)
- `.planning/phases/43-build-list-sync/43-03-SUMMARY.md` — FOUND (this file, about to be committed)
- `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` — FOUND (committed in `6cc9afd`, regenerated from source)

Commits verified in branch history:
- `6cc9afd` (Task 1 — bundle rebuild) — FOUND via `git log`
- `1baa65c` (Task 2 — verification report) — FOUND via `git log`

Live state verified:
- Gateway process running: PID 1599082/1599102 (uvicorn).
- Bundle grep counts: `deploy_complete`=1, `bumpBuildListVersion`=1.
- Splunk view registry reload timestamp: `2026-04-17T00:36:09-04:00` (fresh).
- Permission audit diff: empty (both states = healed).
- Gateway `/ui/builds` vs Splunk views: zero user dashboards missing from gateway.

---
*Phase: 43-build-list-sync*
*Completed: 2026-04-17*

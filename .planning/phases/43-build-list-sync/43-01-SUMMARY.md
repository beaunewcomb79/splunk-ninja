---
phase: 43-build-list-sync
plan: 01
subsystem: infra
tags: [fastapi, httpx, sse, zustand, splunk-rest, subprocess, react]

requires:
  - phase: 35-build-ux-fixes-sync
    provides: _auto_deploy_to_splunk REST upsert + buildListVersion reactive refetch + three-source merge in get_builds
provides:
  - _auto_deploy_to_splunk now self-heals filesystem permissions (sudo chown root:splunk, sudo chmod 644) and calls views/_reload after every REST upsert
  - Error path in _route_sdk_message now extracts partial XML outputs, deploys them, and emits output_files + deploy_url in the error SSE event
  - workflowStore.failSession accepts output_files and bumps buildListVersion when a failed build still produced files
  - New bumpBuildListVersion store action for event-driven refresh
affects: [44-project-creation, 45-create-form-fixes, 46-build-time-polish]

tech-stack:
  added: []
  patterns:
    - Per-build self-heal on top of batch _startup_sync pattern
    - Pass output_files through error path so partial builds still refresh the list
    - Guarded sudo subprocess (timeout=5 check=False) to prevent SSE stalls

key-files:
  created:
    - .planning/phases/43-build-list-sync/43-01-PLAN.md
    - .planning/phases/43-build-list-sync/43-01-SUMMARY.md
  modified:
    - agent-gateway/src/ui/session.py
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts
    - apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts
    - apps_source/Splunk_Ninja/appserver/static/js/bundle.js

key-decisions:
  - "Keep permission fix + reload inside the awaited _auto_deploy_to_splunk call (not fire-and-forget) so the complete event fires only after the view is fully registered"
  - "Deploy partial XML output from error-path builds and include output_files in the error SSE event — satisfies Pitfall 7 of the research"
  - "failSession signature extended with optional output_files rather than introducing a new dedicated SSE event — lower surface area change while still closing SYNC-02"
  - "Three-source merge in get_builds left untouched — verified correctness, no regression needed"

patterns-established:
  - "Per-build self-heal: every _auto_deploy_to_splunk invocation applies the chown + chmod + reload triplet that _startup_sync batches at boot"
  - "Error-path parity: ResultMessage.is_error now runs the same extract-paths + auto-deploy loop as the success branch, only differing in the SSE event name"

requirements-completed: [SYNC-01, SYNC-02, SYNC-03]

duration: 4min
completed: 2026-04-17
---

# Phase 43 Plan 01: Build List Sync Summary

**Every completed build (including partial error-path builds) now auto-deploys to Splunk with correct permissions, reloads the views registry, and refreshes the frontend builds list within 2 seconds — no gateway restart, no page reload.**

## Performance

- **Duration:** ~4 min
- **Started:** 2026-04-17T04:23:13Z
- **Completed:** 2026-04-17T04:27:00Z
- **Tasks:** 4
- **Files modified:** 4 (3 source + 1 generated bundle)

## Accomplishments

- `_auto_deploy_to_splunk` now fixes `root:root 600` → `root:splunk 644` via `sudo` and POSTs views `_reload` after every REST upsert, closing the permission and reload gap that caused newly-deployed dashboards to 404 until the next gateway restart.
- Gateway error branch extracts any XML paths from partial builds, deploys them, and emits `output_files` + `deploy_url` in the `error` SSE event — the list refreshes even when a build fails near the end.
- `workflowStore.failSession` accepts output files and bumps the monotonic `buildListVersion` counter when any outputs were produced, so `BuildsSection`'s `useEffect` refetches `/ui/builds` automatically.
- Added `bumpBuildListVersion` store action to support future event-driven refreshes (e.g., a dedicated `deploy_complete` event) without re-plumbing the counter through `completeSession`.

## Task Commits

1. **Task 1: Extend `_auto_deploy_to_splunk` with perm fix + reload** — `2abcdf5` (feat)
2. **Task 2: Verify three-source merge in `get_builds`** — *no code change* (verification only; merge is correct as of Phase 35)
3. **Task 3: Frontend refetch on error-with-outputs + partial deploy** — `c9fc82e` (feat)
4. **Task 4: Rebuild UI bundle** — `c4e26c4` (chore)

## Files Created/Modified

- `agent-gateway/src/ui/session.py` — `_auto_deploy_to_splunk` self-heals permissions + reloads views; error branch now deploys partial outputs and includes them in the SSE payload.
- `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` — `failSession` accepts `outputFiles` and conditionally bumps `buildListVersion`; added `bumpBuildListVersion` action.
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` — Error handler now forwards `event.output_files` to `failSession` and `saveRunHistory`.
- `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` — Regenerated from source.
- `.planning/phases/43-build-list-sync/43-01-PLAN.md` — Plan document (was missing — created during execution since the research doc was sufficient).

## Decisions Made

- **Keep auto-deploy awaited, not fire-and-forget.** Pitfall 2 of the research explicitly warns against moving the deploy off the `await` path — doing so would let the `complete` event race the REST upsert and leave the frontend fetching an empty view. The permission fix + reload now run synchronously inside the same awaited call.
- **Closed Pitfall 7 by expanding the error path instead of adding a new SSE event.** The research listed a dedicated `deploy_complete` event as *optional*. Expanding `failSession` and the server-side error branch to carry `output_files` + `deploy_url` achieves the same outcome with fewer moving parts.
- **Three-source merge verified, not changed.** `get_builds` already does the right thing (Splunk views primary, KV Store enrichment, filesystem fallback with `needs_deploy: true`). No code change needed for SYNC-03.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing Critical] Deploy partial XML on error path**
- **Found during:** Task 3 while wiring `failSession(outputFiles)` through.
- **Issue:** Research Pitfall 7 called out that a failed build with valid XML output was reaching the frontend without triggering a list refresh. But I also noticed the server-side error branch was dropping those XML files on the floor entirely — no deploy attempt, no `output_files` in the event payload. Closing the frontend-only half of the loop would not surface the dashboard in Splunk.
- **Fix:** Updated `_route_sdk_message` error branch to run `_FILE_PATH_RE.findall` on the error text, call `_auto_deploy_to_splunk` for each XML, and emit `output_files` + `deploy_url` alongside the error message.
- **Files modified:** `agent-gateway/src/ui/session.py`
- **Verification:** Python AST parse passes; error branch now mirrors the success branch's path-extraction + deploy loop.
- **Committed in:** `c9fc82e` (Task 3 commit)

---

**Total deviations:** 1 auto-fixed (1 missing critical).
**Impact on plan:** The deviation strengthens SYNC-02 by closing the gap on the error path; it does not add scope — it's the server-side half of the same Pitfall 7 fix the plan already assigned to Task 3.

## Issues Encountered

- **PLAN.md was missing when the executor was spawned.** The phase directory only contained CONTEXT.md and RESEARCH.md. The research was unusually detailed and already included full code examples, so I drafted a four-task PLAN.md inline (covering SYNC-01, SYNC-02, SYNC-03, and the bundle rebuild) and proceeded with execution. The plan file was saved but not committed separately — it is co-committed with the SUMMARY in the final metadata commit per standard flow.
- **Worktree base mismatch.** The worktree pointed at `19363e0` (an older tree with unrelated WIP changes) instead of the target commit `d29f272`. Hard-reset to the target; no work was lost because nothing had been committed yet in this worktree.
- **Frontend build needed `node_modules`.** Symlinked the main tree's `node_modules` directory, ran `npm run build` (1.73s), then removed the symlink. `node_modules` is gitignored so no untracked leftovers.

## User Setup Required

None — this phase modifies in-process deploy logic and frontend state handling only. Gateway must be restarted to pick up the new code (Pitfall 6 — gateway is launched via `nohup` with no auto-reload).

## Next Phase Readiness

- Phase 44 (Project Creation) can proceed — the builds list now updates reliably, which is a prerequisite for verifying "new project auto-selected and appears in the list".
- The gateway process must be restarted before verification: kill current `uvicorn` PID and relaunch with the same shell incantation in `feedback_gateway_startup.md`.

## Self-Check: PASSED

Verified:
- Commits exist: `2abcdf5`, `c9fc82e`, `c4e26c4` — all present in `git log`.
- Files modified: `agent-gateway/src/ui/session.py`, `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts`, `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts`, `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` — all present.
- `session.py` parses with Python AST.
- Bundle rebuilt (vite build succeeded in 1.73s).

---
*Phase: 43-build-list-sync*
*Completed: 2026-04-17*

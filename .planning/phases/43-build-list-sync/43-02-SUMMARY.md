---
phase: 43-build-list-sync
plan: 02
subsystem: ui
tags: [react, zustand, sse, typescript, splunk, frontend]

# Dependency graph
requires:
  - phase: 43-build-list-sync
    provides: "deploy_complete SSE event emitted from gateway (Plan 01)"
provides:
  - bumpBuildListVersion() action on workflowStore — monotonic counter increment reusable from any SSE branch
  - deploy_complete SSE event handler in useWorkflowSSE that refetches the builds list per-XML
  - error-with-outputs bump fix for Pitfall 7 (errored builds that produced XML now refresh the builds list)
  - SSEEvent type union + SSE_EVENT_TYPES array extended with deploy_complete
affects: [43-build-list-sync-plan-03, future build-list-refresh flows, phase-44+ UI work touching workflowStore]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Monotonic counter exposed as a dedicated action (bumpBuildListVersion) usable from multiple SSE branches, not just completeSession"
    - "Per-XML SSE event (deploy_complete) as reactive refresh signal, separate from session-level complete"
    - "Error-branch additive bump conditional on event.output_files length — closes Pitfall 7 without changing failSession semantics"

key-files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useSSEStream.ts

key-decisions:
  - "Left case 'complete' untouched — it already bumps via completeSession; changing it risks regressions on the single-XML success path. A double-bump on multi-XML builds (deploy_complete per-XML + complete at end) is acceptable because React batches setState within a tick."
  - "Added deploy_complete to SSEEvent type union AND SSE_EVENT_TYPES array. The EventSource listener registration iterates SSE_EVENT_TYPES; omitting the new type would have silently dropped events even with the switch case in place."
  - "Destructured bumpBuildListVersion from the store (matching existing pattern for completeSession/failSession) instead of using useWorkflowStore.getState() inline — keeps dependency-array semantics consistent and pairs naturally with the hook's useCallback memoization."

patterns-established:
  - "SSE event types declared in two places stay in sync: type union (typing) + SSE_EVENT_TYPES array (runtime listener registration). Future new event types must be added to both."
  - "Error-branch bumps are additive and guarded by payload inspection — never changes failSession call semantics, only supplements state reactivity."

requirements-completed: [SYNC-02]

# Metrics
duration: ~3 min
completed: 2026-04-17
---

# Phase 43 Plan 02: Frontend deploy_complete wiring Summary

**bumpBuildListVersion action exposed on workflowStore + useWorkflowSSE handles deploy_complete SSE events and bumps on error-with-outputs, closing the SYNC-02 reactive-refetch loop including Pitfall 7.**

## Performance

- **Duration:** ~3 min
- **Started:** 2026-04-17T04:23:16Z
- **Completed:** 2026-04-17T04:25:25Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments

- Added `bumpBuildListVersion: () => void` to `WorkflowState` interface and implemented it with the same monotonic increment pattern already used inside `completeSession`.
- `useWorkflowSSE` now destructures `bumpBuildListVersion` from the store (included in the `useCallback` dependency array) and invokes it from the new `case 'deploy_complete'` branch.
- Added `case 'deploy_complete'` between `case 'heartbeat'` and `case 'complete'` — calls `bumpBuildListVersion()` so BuildsSection refetches per-XML, covering multi-XML builds and the window before the session-level `complete` event arrives.
- In `case 'error'`, added a conditional `bumpBuildListVersion()` call when `event.output_files.length > 0` (SYNC-02 Pitfall 7). The existing `failSession(event.message ?? 'Unknown error')` call and the `saveRunHistory` block are untouched — the bump is strictly additive.
- Extended `SSEEvent.type` union and `SSE_EVENT_TYPES` array in `useSSEStream.ts` to include `'deploy_complete'` so the EventSource actually subscribes to the new event name.

## Task Commits

Each task was committed atomically:

1. **Task 1: Add bumpBuildListVersion action to workflowStore** — `8b516ad` (feat)
2. **Task 2: Handle deploy_complete SSE event + bump on error-with-outputs** — `32f6baf` (feat)

## Files Created/Modified

- `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` — new action `bumpBuildListVersion` in `WorkflowState` interface + implementation (4 insertions). Existing `completeSession` bump and `reset()` monotonic-counter comment preserved unchanged.
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` — destructured new action, added `case 'deploy_complete'`, added conditional bump in `case 'error'` before `failSession`, added `bumpBuildListVersion` to the `useCallback` dependency array, wrapped `case 'error'` in a block scope to host the new local `const errorOutputs`.
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useSSEStream.ts` — added `'deploy_complete'` to the `SSEEvent.type` union and the `SSE_EVENT_TYPES` array so EventSource registers the listener.

## Decisions Made

### Why `case 'complete'` was intentionally left unchanged

`completeSession` already increments `buildListVersion` internally. A double-bump (deploy_complete per-XML + complete at session end) is intentional and acceptable:

- React batches setState calls within a render tick, and the Zustand monotonic counter only triggers a refetch via the `useEffect` dep; two bumps in the same tick coalesce into one refetch.
- `BuildsSection`'s fetch effect already uses `AbortSignal.timeout(10000)` so rapid refetches cannot pile up in-flight requests.
- Modifying `completeSession` risks regressing the single-XML success path which is the current working case — the plan explicitly calls this out as the safest choice.

### Why `deploy_complete` had to be added to `SSE_EVENT_TYPES`

`useSSEStream` registers one `addEventListener` per entry in `SSE_EVENT_TYPES`. Native `EventSource` only fires events whose type matches a registered listener (otherwise they are emitted under `onmessage`, which the hook doesn't use). Adding the type to the TypeScript union alone would have silently dropped the new event at runtime.

### Destructure vs inline getState

Existing cases in the hook use destructured store actions (e.g., `completeSession`, `failSession`). Using the same pattern for `bumpBuildListVersion` keeps the dependency-array shape consistent with the rest of the file and avoids introducing a second invocation style mid-switch.

## Deviations from Plan

None that required additional decisions beyond those the plan already flagged as implementation-choice.

Minor structural adjustments made while following the plan exactly:

1. **Wrapped `case 'error'` in a block scope `{ ... }`** so the new `const errorOutputs` could be declared inside the case without leaking into sibling cases. The plan's Step 3 snippet used a `const` declaration inside the case body — this requires a block-scoped case. The `break` and the enclosing `}` were adjusted accordingly. No behavior change.
2. **Added `bumpBuildListVersion` to `useSSEStream.ts`'s `SSE_EVENT_TYPES` array** — the plan mentioned potentially extending the type union; I extended the runtime array too because EventSource listener registration depends on it. Without this, the switch case would never fire. Classification: **Rule 3 (blocking)** — the event would not have been received at runtime.

**Total deviations:** 1 auto-fixed (Rule 3 — necessary for the event to be received).
**Impact on plan:** None on scope; the plan's success criteria all still hold. The extra runtime-array update is the correct way to honor the plan's directive that `deploy_complete` must be handled.

## Issues Encountered

- The worktree initially had `.planning/phases/43-build-list-sync/` without plan files (only CONTEXT.md and RESEARCH.md). Copied `43-02-PLAN.md` from the main repo working tree so execution could proceed. The plan file is not yet committed in this worktree — the orchestrator presumably handles plan-file propagation after the wave completes.
- TypeScript was not installed in the worktree (no `node_modules`). Created a temporary symlink to the main repo's `apps_source/Splunk_Ninja/ui-src/node_modules` solely for type-checking and removed it afterward. The symlink was never committed.

## Note for Plan 03

Plan 03 (or whoever performs live verification) must:

1. Rebuild the UI bundle: `cd apps_source/Splunk_Ninja/ui-src && npm run build`
2. Trigger Splunk static asset refresh: `curl -sk https://<host>:8000/en-US/_bump`
3. Verify the browser receives `deploy_complete` SSE events and that `BuildsSection` refetches within ~1 tick of each bump.
4. Exercise Pitfall 7 by forcing an agent error after a successful `_auto_deploy_to_splunk` call — the builds list should still refresh, showing the newly-deployed view.

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- SYNC-02 frontend wiring is complete. BuildsSection now reacts to both the session-level `complete` event and per-XML `deploy_complete` events, and also refreshes on errored builds that emitted partial XML output.
- Ready for Plan 03's gateway-side emission of `deploy_complete` events to land (if not already landed in Plan 01) and for live end-to-end verification.

## Self-Check: PASSED

- Created files: none (plan modifies existing files only).
- Modified files exist:
  - `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` — FOUND
  - `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` — FOUND
  - `apps_source/Splunk_Ninja/ui-src/src/hooks/useSSEStream.ts` — FOUND
- Commits exist in branch history:
  - `8b516ad` (Task 1) — FOUND
  - `32f6baf` (Task 2) — FOUND
- TypeScript check (`tsc --noEmit`) — EXIT 0 — PASSED

---
*Phase: 43-build-list-sync*
*Completed: 2026-04-17*

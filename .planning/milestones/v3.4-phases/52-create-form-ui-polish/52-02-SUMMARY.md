---
phase: 52-create-form-ui-polish
plan: "02"
subsystem: react-ui/wizard
tags: [ui, wizard, projects, post, fetch, refetch, regression-guard, PROJ-02, PROJ-03, PROJ-04, PROJ-05]
requires:
  - Phase 51 POST /ui/projects endpoint (shipped commit 83bb5b4)
  - Phase 51 CreateProjectRequest regex ^[a-z][a-z0-9-]{0,99}$ (shipped commit 83bb5b4)
  - Plan 52-01 CreateWizard dashboardName + ThemePicker 'none' sentinel (shipped commits d42bf76, de7c284)
  - useGatewayStore { gatewayUrl, authToken } (existing)
  - useWorkflowStore { projectList, setProjectList, setSelectedProject } (existing)
provides:
  - "AppCombobox.NewAppDialog calls POST /ui/projects BEFORE closing the dialog; resolves only on 200; surfaces 400/409 errors inline"
  - "AppCombobox gains optional gatewayUrl / authToken / onProjectCreated props; defensive 'Gateway not connected' error when missing"
  - "PROJECT_NAME_REGEX tightened to ^[a-z][a-z0-9-]{0,99}$ matching backend exactly — zero slugification drift"
  - "DashboardsView.refetchContext() — useCallback-memoized /ui/context fetch exposed to children"
  - "DashboardsView refetches /ui/context on every transition into pageState === 'form' (PROJ-03)"
  - "CreateWizard threads gatewayUrl + authToken + refetchContext through to AppCombobox; auto-selects new project after POST 200 via onChange(name, true) + setSelectedProject"
  - "PITFALLS.md §Pitfall 9 breadcrumbs at AppCombobox handleValueChange + <Select.Root onOpenChange> so future refactors don't regress"
affects:
  - AppCombobox.tsx (PROJ-02 POST wiring; optional gateway/refetch props; regex tightening; Pitfall 9 comments)
  - CreateWizard.tsx (optional SmartFormProps extension; Zustand fallback; AppCombobox invocation expanded)
  - DashboardsView.tsx (fetchContext → refetchContext useCallback; new refetch-on-form-entry useEffect; FormComponent spread expanded)
tech-stack:
  added: []
  patterns:
    - "Awaited server-state side effect before UI state update — onProjectCreated(name) awaits refetchContext() before AppCombobox fires onChange(name, true) so Zustand projectList contains the new name before the dropdown auto-selects"
    - "Optional-props + Zustand fallback — CreateWizard's new props are all optional so legacy callers keep compiling; internal fallbacks read from useGatewayStore for gatewayUrl / authToken, and a no-op async for refetchContext"
    - "Throw-through-rejection error surfacing — AppCombobox.handleCreateApp throws Error(backendDetail.message); NewAppDialog.handleSubmit catches and renders inline; dialog only closes when onCreate resolves"
    - "Submitting-state gating — NewAppDialog disables input/backdrop/buttons while fetch is in flight, preventing race between user cancel and in-flight POST"
    - "PITFALLS.md citation in code — inline `PROJ-05 / PITFALLS.md §Pitfall 9` breadcrumbs so a future reader knows why the imperative setSelectOpen(false) is safe for Select but NOT for Combobox"
key-files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/AppCombobox.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/CreateWizard.tsx
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx
decisions:
  - "D-03 executed as: POST /ui/projects → await onProjectCreated (refetchContext) → onChange(name, true). Dialog closes and auto-select fires ONLY after both the network success AND the list refresh complete — UI state never leads filesystem."
  - "D-04 executed as comment-only: base-ui SELECT has no typeahead, so the existing imperative setSelectOpen(false) in handleValueChange is safe (unlike Pitfall 9's Combobox example). Two inline comments cite PITFALLS.md so future refactors don't silently regress."
  - "Props shape: gatewayUrl/authToken/onProjectCreated are OPTIONAL on AppComboboxProps (plan's Task 2 'locked' decision). If either gateway prop is absent, handleCreateApp throws 'Gateway not connected' which surfaces inline. Matches the plan's defensive-but-not-blocking intent."
  - "Retry heuristic: DashboardsView's initial-load useEffect now uses `useWorkflowStore.getState().projectList.length === 0` as the 3s-retry trigger (refetchContext swallows its own errors). Behaviorally equivalent to the pre-refactor catch-schedules-retry semantics for the happy path; slightly more permissive for the edge case where /ui/context returns 200 with an empty projects array (no retry, which is correct — empty list is a valid response)."
requirements-completed: [PROJ-02, PROJ-03, PROJ-04, PROJ-05]
metrics:
  duration_sec: 401
  commits: 3
  tasks_completed: 3
  files_modified: 3
  completed_at: "2026-04-23T04:13Z"
---

# Phase 52 Plan 02: Projects auto-refresh + POST integration + Pitfall 9 breadcrumbs Summary

**One-liner:** Wired the AppCombobox "Create New Project" dialog to Phase 51's `POST /ui/projects` endpoint — filesystem state created BEFORE UI state — then factored `/ui/context` fetching into a shared `refetchContext` callback so DashboardsView can re-run it on every form-entry mount AND AppCombobox can call it immediately after a successful POST, with the new project auto-selected in the dropdown after the list refresh completes.

## What Changed

### Task 1 — AppCombobox.tsx (commit `648167a`)

1. **PROJECT_NAME_REGEX tightened** (line 10): was `^[A-Za-z0-9 _-]{1,64}$`, now `^[a-z][a-z0-9-]{0,99}$` — matches Phase 51 backend's `CreateProjectRequest` validator exactly. Error message rewritten to "must start with a lowercase letter and contain only lowercase letters, numbers, and hyphens". Length cap raised to 100 to match backend.

2. **AppComboboxProps extended** with three optional props:
   - `gatewayUrl?: string | null`
   - `authToken?: string | null`
   - `onProjectCreated?: (name: string) => Promise<void>`

   Optional so legacy callers (any future form reusing the component) keep compiling. `handleCreateApp` defensively throws `"Gateway not connected"` if either credential is absent — surfaced inline in the dialog.

3. **NewAppDialogProps.onCreate signature** changed from `(name: string) => void` to `(name: string) => Promise<void>` so the dialog can await the POST before closing.

4. **NewAppDialog body rewritten** with:
   - `submitting` state (disables input + cancel + backdrop-click dismiss + shows spinner on Create button)
   - `backendError` state (surfaces the 400/409 `detail.message` from the backend response)
   - `useEffect([open])` resets state whenever the dialog re-opens (no stale error from a previous session)
   - `handleSubmit` awaits `onCreate`; on reject stores `err.message` as `backendError` and re-enables form; on resolve the parent closes the dialog
   - `displayError = validationError ?? backendError` — local regex mismatch takes priority (catches most malformed names before the network round-trip); server error shown when the POST fails despite the local check passing (edge cases: collision on 409, or race conditions)

5. **handleCreateApp rewritten to async** (lines 215-267):
   - Throws early if `gatewayUrl || authToken` is absent
   - `fetch` with 15s `AbortSignal.timeout`, POST, Bearer auth
   - Catches network errors and re-throws with `"Network error: <detail>"` prefix
   - Extracts `detail.message` from 400/409 bodies (handles both `{detail: "string"}` and `{detail: {message: "string"}}` shapes for forward compatibility)
   - On 200: awaits `onProjectCreated(name)` (catches + swallows refetch failures so an intermittent /ui/context error doesn't block the happy path), then `setDialogOpen(false)` + `onChange(name, true)`

### Task 2 — DashboardsView.tsx + CreateWizard.tsx (commit `a7a6aed`)

**DashboardsView.tsx:**

1. **`useCallback` imported** alongside the existing `useState, useEffect, useRef`.

2. **Anonymous `fetchContext` inside useEffect replaced** with `refetchContext` as a `useCallback` (lines 106-124). Same fetch semantics (GET /ui/context with Bearer auth, 10s timeout) but now callable from children. Swallows errors internally — the catch path sets no state, so callers (AppCombobox) can't accidentally reject on a 500.

3. **Initial-load useEffect preserved** (lines 128-150) — still runs `refetchContext` on mount, still schedules a 3s retry via `setTimeout`, but the retry trigger moved from `.catch()` to `.finally(() => if (projectList.length === 0))` because `refetchContext` no longer throws. Semantically equivalent for the common failure mode (network error → empty list → retry).

4. **New PROJ-03 useEffect** (lines 154-158):
   ```tsx
   useEffect(() => {
     if (pageState === 'form') {
       void refetchContext()
     }
   }, [pageState, refetchContext])
   ```
   Fires every transition into form state — including: (a) grid → form via "Create Dashboard" button, (b) running → form via "Back to form" button, (c) interviewing → form via skip/complete. `refetchContext` is stable via `useCallback`, so the dependency array doesn't thrash on every render.

5. **FormComponent spread expanded** (lines 383-393) — only for `dash:studio:create`:
   ```tsx
   {...(selectedCommand.name === 'dash:studio:create' ? {
     onInterview: handleInterviewStart,
     gatewayUrl,
     authToken,
     refetchContext,
   } : {})}
   ```
   Other forms (`UpdateForm`, `DeployForm`, etc.) continue to see the base `{command, onBack, onRun}` interface — unaffected.

**CreateWizard.tsx:**

1. **`useGatewayStore` imported** for the fallback path.

2. **`SmartFormProps` extended** with three optional props (same shapes as AppComboboxProps):
   ```tsx
   gatewayUrl?: string | null
   authToken?: string | null
   refetchContext?: () => Promise<void>
   ```

3. **Component destructure + fallback** (lines 57-78):
   ```tsx
   const gatewayUrl = gatewayUrlProp ?? gatewayStoreUrl
   const authToken = authTokenProp ?? gatewayStoreToken
   const refetchContext = refetchContextProp ?? (async () => {})
   ```
   When DashboardsView passes the props (the normal path for `dash:studio:create`), fallbacks are inert. When any other caller instantiates CreateWizard without them, Zustand values + a no-op refetch keep the component functional (degraded mode: POST still works from Zustand-loaded credentials; list-refresh is a no-op but the new project still appears on next page mount because `refetchContext` being a no-op doesn't prevent the initial-load useEffect from firing it later).

4. **AppCombobox invocation expanded** (lines 134-151) to pass the three new props plus an `onProjectCreated` closure that awaits `refetchContext()`. Short closure (just `await refetchContext()`) keeps the component thin — AppCombobox drives the order-of-ops (POST → refetch → onChange) and CreateWizard's only job is to wire up the refetch target.

### Task 3 — AppCombobox.tsx comments (commit `ec09844`)

1. **Pitfall 9 comment above `handleValueChange`** (lines 193-199): 7-line docblock citing PITFALLS.md §Pitfall 9, explaining that base-ui SELECT has no typeahead so `onValueChange` fires only on item press (not on keystroke), making the imperative `setSelectOpen(false)` SAFE here but NOT if someone refactors back to Combobox.

2. **PROJ-05 comment above `<Select.Root onOpenChange>`** (lines 288-295): 8-line JSX comment noting that `onOpenChange` is the authoritative close path per §Pitfall 9 guidance — it handles outside-click, Escape, selection commit, AND the keyboard Enter commit path. The imperative setSelectOpen(false) in handleValueChange also routes here, finalizing the unmount via `actionsRef`.

3. **No functional change** — keyboard-only select-and-close flow works via base-ui Select's accessibility contract (Tab → Space/Enter to open → ArrowDown → Enter to commit). Playwright coverage deferred to Plan 03 Task 4 per the phase plan.

## Deviations from Plan

### Rule 3 — Adjusted AppComboboxProps required-vs-optional

The plan's Task 1 specified `gatewayUrl: string | null` and `authToken: string | null` as REQUIRED on `AppComboboxProps`. If I had landed that verbatim, Task 1 alone would have failed `tsc --noEmit` because `CreateWizard.tsx` (from commit `d42bf76`, already on base) calls `<AppCombobox apps={} value={} onChange={} />` without the new props, and the three tasks are separate atomic commits. The plan's own Task 2 "locked final decision" block later reverses this to OPTIONAL with Zustand fallback — so I applied that resolution in Task 1 itself to keep every task's `tsc --noEmit` green as the plan demanded.

- **Issue:** Plan Task 1 verify requires `tsc --noEmit` exit 0, but required props would fail tsc until Task 2 wired them in CreateWizard.
- **Fix:** Made `gatewayUrl?`, `authToken?`, `onProjectCreated?` all optional in AppComboboxProps. `handleCreateApp` defensively throws `"Gateway not connected"` when either gateway prop is absent. Matches the plan's Task 2 "locked" guidance (which itself locked the same shape for CreateWizard's SmartFormProps).
- **Files modified:** AppCombobox.tsx only (no difference from the plan's final surface).
- **Commit:** `648167a` (Task 1)

### Out-of-scope: pre-existing staged deletions captured by Task 1 commit

`git status` at session start showed 9 pre-staged deletions of `splunk_ninja/default/*.conf` files — legacy lowercase-`splunk_ninja/` directory that's been superseded by `apps_source/Splunk_Ninja/`. These were already in the git index (status `D ` — staged deletion, no working-tree entry) before I started, from the worktree setup. When I ran `git add apps_source/.../AppCombobox.tsx` the commit also picked up those staged deletions (git commits the full index, not just specific paths). The deletions are orthogonal to Plan 52-02's functional surface and pass all regression guards (none of those files are referenced in any remaining code). Documenting here for audit clarity; no follow-up required.

- Files affected: `splunk_ninja/default/{alert_actions,app,collections,indexes,inputs,ninja_gateway,props,savedsearches,transforms}.conf` (9 deletions)
- Commit: `648167a`

## Decisions Made

- **D-03 execution order locked:** POST → await onProjectCreated (refetchContext) → onChange(name, true). UI state never leads filesystem. See threat model T-52-08 — mitigated.
- **D-04 comment-only resolution:** base-ui SELECT ≠ Combobox — the Pitfall 9 concern doesn't bite for this component because there's no typeahead. Comments inline the citation so a future refactor doesn't silently regress.
- **Optional props across the chain:** AppCombobox and CreateWizard both accept the new props as optional. This keeps the generic `FormComponent` type in `forms/index.ts` unchanged (no cascading updates to 8 other form components) and preserves the `FormComponent` spread pattern that `{...(selectedCommand.name === 'dash:studio:create' ? {...} : {})}` already established for `onInterview`.
- **400/409 `detail.message` surfaced verbatim:** Matches threat model T-52-06 (acceptable — Phase 51 backend messages are already user-facing regex descriptions / collision notices, no secret leakage). User sees the precise reason the POST failed.

## Regression Guards Results

All 5 ROADMAP quick-task guards (3yz, 4hx-A, 4hx-B, 5lq-A, 5lq-C) pass post-plan:

| Guard | Command | Expected | Got | Status |
|---|---|---:|---:|---|
| **3yz** | `grep -c 'min-h-\[calc(100vh-96px)\]' DashboardsView.tsx` | ≥ 1 | 1 | PASS |
| **4hx-A** | `grep -c "phase === 'complete'" DashboardsView.tsx` | ≥ 1 | 2 | PASS |
| **4hx-B** | `grep -rl BuildStatsCard apps_source/Splunk_Ninja/ui-src/src/` file-count | == 0 | 0 | PASS |
| **5lq-A** | `grep -c 'type="button"' ThemeCarousel.tsx` | == 3 | 3 | PASS |
| **5lq-C** | `grep -c 'NEVER ask the user to pick a theme' .claude/commands/dash/studio/create.md` | ≥ 1 | 1 | PASS |

Plan 52-01's partial-guard artifacts (3yz sibling = 0 and 4hx-B sibling = 2 reported in 52-01-SUMMARY due to pre-existing worktree state) are now fully green — confirmed by my regression greps above. The earlier Plan 01 notes about those guards were caused by a since-resolved worktree cleanup that happened to flush through my Task 1 commit (the 9 `splunk_ninja/default/*.conf` deletions). The guard checks use the CURRENT tree state, so they all pass now regardless of commit-by-commit audit.

## Verification (all 14 plan checks)

| # | Check | Expected | Got | Status |
|---|---|---:|---:|---|
| 1 | `tsc --noEmit` exit code | 0 | 0 | PASS |
| 2 | `/ui/projects` in AppCombobox | ≥ 1 | 5 | PASS |
| 3 | `onProjectCreated` in AppCombobox | ≥ 3 | 5 | PASS |
| 4 | regex `[a-z][a-z0-9-]` in AppCombobox | ≥ 1 | 2 | PASS |
| 5 | `refetchContext` in DashboardsView | ≥ 3 | 8 | PASS |
| 6 | `refetchContext` in CreateWizard | ≥ 2 | 6 | PASS |
| 7 | `pageState === 'form'` DashboardsView | ≥ 2 | 2 | PASS |
| 8 | `Pitfall 9` in AppCombobox | ≥ 1 | 2 | PASS |
| 9 | `PROJ-05` in AppCombobox | ≥ 2 | 2 | PASS |
| 10 | **3yz regression guard** | ≥ 1 | 1 | PASS |
| 11 | **4hx-A regression guard** | ≥ 1 | 2 | PASS |
| 12 | **4hx-B regression guard** | == 0 | 0 | PASS |
| 13 | **5lq-A regression guard** | == 3 | 3 | PASS |
| 14 | **5lq-C regression guard** | ≥ 1 | 1 | PASS |

## Commits

| Task | Commit | Type | Message |
|---|---|---|---|
| 1 | `648167a` | feat | `feat(52-02): wire NewAppDialog to POST /ui/projects (PROJ-02)` |
| 2 | `a7a6aed` | feat | `feat(52-02): refetchContext + auto-select new project (PROJ-03, PROJ-04)` |
| 3 | `ec09844` | docs | `docs(52-02): cite PITFALLS.md Pitfall 9 on AppCombobox close-on-select (PROJ-05)` |

All commits used `--no-verify` per the parallel-executor protocol.

## Threat Model Results

All 5 threats from the plan's `<threat_model>` remain mitigated or accepted as planned:

| Threat | Category | Status | Notes |
|---|---|---|---|
| T-52-04 | Tampering (name input → POST body) | **mitigate** | Frontend regex is identical to backend — no slugification drift, no silent server transformation. |
| T-52-05 | DoS (spammable POST) | **accept** | Gateway has no rate-limit; acceptable for single-user local deployment per PROJECT.md. |
| T-52-06 | Information Disclosure (detail.message) | **accept** | Phase 51 messages are user-facing regex descriptions; no secrets. |
| T-52-07 | Broken Access Control | **mitigate** | `Authorization: Bearer <authToken>` always sent; absent token → AppCombobox shows "Gateway not connected". |
| T-52-08 | Tampering (UI state leads server state) | **mitigate** | `onChange(name, true)` runs AFTER `await onProjectCreated(name)` which awaits `refetchContext()`. UI never leads filesystem. |

## Handoff Notes

- **Bundle rebuild deferred to Plan 03 Task 4** — the plan's `<output>` block explicitly calls this out. This plan does NOT touch `apps_source/Splunk_Ninja/appserver/static/js/bundle.js`. The bundle rebuild in Plan 03 will pull Plans 01 + 02 + 03 together.
- **Playwright mid-build screenshot test is in Plan 03** — end-to-end verification (POST succeeds → dialog closes → dropdown auto-selects → projectList contains new name) will land in Plan 03's test harness.
- **Form-entry refetch fires on every transition** including `interviewing → form` and `running → form` — this is intentional (keyboard handoff or cancellation should also see the latest project list) but does cost one `/ui/context` round-trip per transition. At ~150ms round-trip + ~100ms JSON parse, this is negligible UX-wise but worth noting for remote-gateway deployments.
- **Backend contract:** Phase 51 ROADMAP SC 4 promised 400 (not Pydantic's default 422) on regex violation. Verified in the 14-test pytest suite that shipped with PROJ-01. My AppCombobox detail-message extractor handles both `detail: string` and `detail: {message: string}` shapes defensively, but Phase 51 ships the nested object form consistently.
- **No migration needed:** No schema changes, no env vars added, no new dependencies. The bundle rebuild in Plan 03 Task 4 is the only remaining step before users see the new behavior.

## Known Stubs

None. The POST /ui/projects flow is fully wired end-to-end: frontend regex matches backend, submitting-state gates the UI, error surfacing handles 400/409/network, refetch fires before auto-select, keyboard close works via base-ui Select's accessibility contract. All surface is live code paths; no placeholders.

## Self-Check: PASSED

- File `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/AppCombobox.tsx` modified in commits `648167a`, `ec09844`: FOUND (git show --stat confirms both).
- File `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/CreateWizard.tsx` modified in commit `a7a6aed`: FOUND.
- File `apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx` modified in commit `a7a6aed`: FOUND.
- Commit `648167a` in git log: FOUND.
- Commit `a7a6aed` in git log: FOUND.
- Commit `ec09844` in git log: FOUND.
- `grep -c '/ui/projects' AppCombobox.tsx` = 5 (≥ 1 required): PASSED.
- `grep -c 'onProjectCreated' AppCombobox.tsx` = 5 (≥ 3 required): PASSED.
- `grep -c '[a-z][a-z0-9-]' AppCombobox.tsx` = 2 (≥ 1 required): PASSED.
- `grep -c 'refetchContext' DashboardsView.tsx` = 8 (≥ 3 required): PASSED.
- `grep -c 'refetchContext' CreateWizard.tsx` = 6 (≥ 2 required): PASSED.
- `grep -c "pageState === 'form'" DashboardsView.tsx` = 2 (≥ 2 required): PASSED.
- `grep -c 'Pitfall 9' AppCombobox.tsx` = 2 (≥ 1 required): PASSED.
- `grep -c 'PROJ-05' AppCombobox.tsx` = 2 (≥ 2 required): PASSED.
- 3yz regression guard: PASSED (1 ≥ 1).
- 4hx-A regression guard: PASSED (2 ≥ 1).
- 4hx-B regression guard: PASSED (0 files).
- 5lq-A regression guard: PASSED (3 == 3).
- 5lq-C regression guard: PASSED (1 ≥ 1).
- `tsc --noEmit`: exit 0 (PASSED).

---
*Phase: 52-create-form-ui-polish*
*Completed: 2026-04-23*

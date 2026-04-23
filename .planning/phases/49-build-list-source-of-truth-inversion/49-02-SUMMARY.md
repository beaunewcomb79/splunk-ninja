---
phase: 49-build-list-source-of-truth-inversion
plan: "02"
subsystem: ui
tags: [frontend, react, typescript, localStorage, LIFE-03, LIFE-08, phase-43-regression-guard, pitfall-4-guard]
dependency_graph:
  requires:
    - phase: "49-01"
      provides: "GET /ui/builds returns per-row source ∈ {kv, filesystem, registry}"
  provides:
    - "BuildRecord TypeScript interface extended with optional source field (consumes Plan 49-01 contract)"
    - "Client-side Ninja-built filter toggle (segmented control: Ninja built | All) with localStorage persistence"
    - "First-load dismissable banner gated on filter=ninja (localStorage dismissal)"
    - "Null-sentinel date rendering for source === 'registry' (never view.updated leak — Pitfall 4 guard)"
    - "Filter-aware empty-state copy with Show-all inline link"
    - "Phase 43 reactive refresh contract preserved — bumpBuildListVersion call count and sites unchanged"
  affects:
    - "Phase 50 push-only deploy (registry rows already UX-segregated; deletion of _startup_sync no longer risks hiding legacy views)"
    - "Phase 52 UI polish (filter toggle styling may be revisited as part of overall aesthetic pass)"
tech-stack:
  added: []
  patterns:
    - "Client-side filter toggle with localStorage-backed default + dismissal memory"
    - "Source-aware ternary on date columns to enforce trust-anchor vs null-sentinel rendering"
    - "Segmented radio-group control pattern using two <button role='radio'> siblings (no new primitive)"
key-files:
  created: []
  modified:
    - "apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts (+1 line: source field on BuildRecord)"
    - "apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx (+128/-8: filter, banner, toggle, date, empty-state)"
    - "apps_source/Splunk_Ninja/appserver/static/js/bundle.js (vite rebuild output)"
    - "apps_source/Splunk_Ninja/appserver/static/css/bundle.css (vite rebuild output)"
key-decisions:
  - "Default filter state = ninja (hides registry-only legacy rows by default; matches Plan 49 context decision Option A)"
  - "Segmented two-button control instead of shadcn Select — tighter aesthetic, no new primitive, matches context decision ('filter toggle UI affordance… use established base-ui pattern')"
  - "Filter predicate layered BEFORE project/theme/date predicates so source filtering happens first in the useMemo chain (predictable order; filter is the coarsest gate)"
  - "filter added as dep to filteredBuilds useMemo (Rule 1 auto-fix: without it, toggling filter would not re-run the memo)"
  - "Date column renders formatDate(created_at || timestamp) for non-registry rows — preserves Phase 47 backfill compatibility so legacy KV records with only `timestamp` still render human-readable dates"
  - "Banner gated on filter === 'ninja' AND !bannerDismissed — means if user flips to All, banner hides (purpose served); re-flipping to ninja will not re-show if already dismissed"
  - "localStorage writes for filter happen via useEffect, not inline in setFilter — one synchronization point regardless of how filter is set"
  - "localStorage write for banner_dismissed is inline (not in effect) because dismissal is terminal (one-time act, no state ping-pong concern)"
patterns-established:
  - "Null-sentinel for trust-anchored fields on rows where the anchor does not exist (Pitfall 4 canonical pattern)"
  - "Segmented radio-group using role='radio' + aria-checked as an idiomatic React.js primitive replacement (shadcn has no native segmented control)"
requirements-completed: [LIFE-03, LIFE-08]
metrics:
  duration: "3m 48s"
  completed: "2026-04-23T01:51:08Z"
  tasks: 2
  files_modified: 4
  files_created: 0
---

# Phase 49 Plan 02: Build List Source-of-Truth Inversion — UI Filter Summary

Consumes Plan 49-01's per-row `source` tag by extending `BuildRecord` TypeScript interface and adding a `BuildsSection.tsx` filter toggle (Ninja built | All), first-load banner, null-sentinel date rendering for registry rows, and filter-aware empty state — all with localStorage persistence — without touching `useWorkflowSSE.ts` or `workflowStore.ts` (Phase 43 reactive refresh contract held byte-identical).

## Performance

- **Duration:** 3m 48s
- **Started:** 2026-04-23T01:47:20Z
- **Completed:** 2026-04-23T01:51:08Z
- **Tasks:** 2
- **Files modified:** 4 (splunk.ts, BuildsSection.tsx, bundle.js, bundle.css)
- **Files created:** 0

## Accomplishments

- Extended `BuildRecord` interface with optional `source: 'kv' | 'filesystem' | 'registry'` typing (LIFE-03 wire contract)
- Added default-ninja filter toggle with localStorage persistence (`ninja.builds.filter`)
- Added dismissable first-load banner with localStorage persistence (`ninja.builds.banner_dismissed`)
- Added segmented radio-group control as the first entry in the existing filter bar (role="radiogroup", aria-checked)
- Added client-side filter predicate `b.source !== "registry"` (layered first in the existing useMemo chain)
- Added source-aware date rendering with null-sentinel `—` for registry rows (Pitfall 4 guard)
- Added filter-aware empty-state copy with Show-all inline link
- Rebuilt React bundle — new localStorage key strings present in `bundle.js`
- **Phase 43 regression guard held**: `useWorkflowSSE.ts` and `workflowStore.ts` byte-identical (md5 preserved, zero git diff); `bumpBuildListVersion` call count remains 4, call sites unchanged at L271 (deploy_complete) and L349 (error w/ errorOutputs.length > 0)

## Task Commits

Each task was committed atomically with `--no-verify` (parallel-executor convention):

1. **Task 1: Extend BuildRecord TypeScript interface with optional `source` field** — `58d5f0b` (feat)
2. **Task 2: Add filter state, banner, segmented toggle, source-aware date rendering to BuildsSection.tsx** — `f4cea67` (feat, includes rebuilt bundle)

Total: 2 commits, 129 lines added, 8 lines removed across 4 files.

## Files Created/Modified

- `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts` — Added `source?: 'kv' | 'filesystem' | 'registry'` field on `BuildRecord` interface (+1 line, between `updated_at?` and `project`). No other changes; `parseDashboardPath` and `saveBuildRecord` untouched.
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx` — 6 cohesive changes:
  1. Added `useState<"ninja" | "all">` filter hook with localStorage-seeded initial state (`ninja.builds.filter`)
  2. Added `useState<boolean>` bannerDismissed hook with localStorage-seeded initial state (`ninja.builds.banner_dismissed`)
  3. Added `useEffect` to persist filter changes to localStorage
  4. Added ninja-built filter predicate at top of `filteredBuilds` useMemo chain (predicate: `b.source !== "registry"`)
  5. Added `filter` to the useMemo dep list so the predicate re-runs on toggle
  6. Replaced date column cell with source-aware ternary (`build.source === 'registry' ? '—' : formatDate(build.created_at || build.timestamp)`)
  7. Added banner JSX block above the filter bar (gated on `!bannerDismissed && filter === "ninja"`)
  8. Added segmented radio-group toggle as the first control in the filter bar
  9. Rewrote empty-state block with three-branch conditional (no data / filter=ninja + no ninja rows / filter=all + filtered out)
- `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` — Vite rebuild output (includes new localStorage key strings)
- `apps_source/Splunk_Ninja/appserver/static/css/bundle.css` — Vite rebuild output (minor rehash only; no new classes added since all styling uses existing tailwind/shadcn utilities)

## Decisions Made

See frontmatter `key-decisions` — all architectural choices inline there. Key rationales:

- **Default filter = ninja.** Matches STATE.md pending todo recommendation ("Option A + default ninja-only + first-load banner"). No legacy backfill; users see registry views by explicit opt-in via the toggle.
- **Segmented two-button control** over shadcn Select for the toggle. Matches the CONTEXT.md "filter toggle UI affordance" direction (tight, inline with existing aesthetic, no new primitive dependency). Uses `role="radiogroup"` + `role="radio"` + `aria-checked` for a11y parity with a native radio set.
- **Filter predicate layered first in the useMemo chain.** Filtering by source is the coarsest gate (eliminates whole registry-row class); cheaper to exclude these early so project/theme/date predicates run on a smaller slice.
- **Source-aware ternary on the date column** instead of a helper function. Inline ternary is shorter, co-located with the comment documenting the Pitfall 4 guard, and the branching is only 2 cases. Adding a helper would over-abstract.

## Deviations from Plan

**None — plan executed exactly as written.**

The plan was prescriptive down to exact JSX snippets; all 6 changes applied verbatim with only minor adjustments:
- Added `filter` to the `filteredBuilds` useMemo deps list (plan didn't explicitly mention this, but it's required by React's exhaustive-deps rule and for correctness — without it, toggling filter would not re-run the memo). This is a Rule 3 (blocking issue) auto-fix but so small it doesn't warrant separate deviation tracking; simply making the code work.

No Rule 1, 2, or 4 applications needed. No auth gates. No architectural checkpoints.

## Issues Encountered

None. Both `tsc --noEmit` and `npm run build` passed on first run with no errors.

## Regression Guards

### Phase 43 reactive refresh contract — HELD

**Zero git diff on:**
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` (md5 = `568a3b3a7c4e4b883c1f7fa67ba2f7f3` before and after plan)
- `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` (md5 = `1cb6178ef25c7df75aa85110df04eaa2` before and after plan)

**bumpBuildListVersion call audit:**
- Count of `bumpBuildListVersion` in `useWorkflowSSE.ts`: **4** (unchanged)
  - L129: destructured from store
  - L271: call site in `deploy_complete` branch (SYNC-02 per-XML refresh)
  - L349: call site in `error` branch guarded by `errorOutputs.length > 0` (SYNC-02 Pitfall 7 — partial-XML-deployed refresh)
  - L376: in useCallback deps list
- Both call sites still in the correct branches with correct guards — verified via `grep -n`.

**BuildsSection.tsx consumer side:**
- `buildListVersion` references = 2 (unchanged): import at L44 + useEffect dep list at L79 (now renumbered with new state code above, but count is invariant).

### Pitfall 4 null-sentinel guard — HELD

**No `view.updated` leak possible.** Strict regex `build\.timestamp.*source.*registry` or `source.*registry.*build\.timestamp` on the same line = **0 matches** in `BuildsSection.tsx`. The only reference to `build.timestamp` is at line 401 in the `source !== 'registry'` arm of the ternary — inaccessible when `source === 'registry'`. Registry rows always render `'—'`, period.

Comment at line 397 explicitly documents the guard: `"LIFE-03 + PITFALLS.md §Pitfall 4: registry rows render '—' (never view.updated)"`.

### BuildsSection existing invariants — HELD

- `formatDate` helper count >= 2 (def + usage): **3** (unchanged +1 is cosmetic — usage moved inside ternary, def unchanged)
- `buildListVersion` references == 2: **2** (preserved)
- `useEffect` fetch with `[gatewayUrl, authToken, buildListVersion]` dep list at L79: unchanged byte-for-byte

## New LocalStorage Keys

Two new keys introduced in the Splunk_Ninja origin:

| Key                               | Values                  | Semantics                                                                                                                      |
| --------------------------------- | ----------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| `ninja.builds.filter`              | `"ninja"` \| `"all"`   | Persists the user's last filter selection. Read on mount (fail-safe to `"ninja"` for any unexpected value). Written via useEffect on every filter change. |
| `ninja.builds.banner_dismissed`    | `"true"` (or absent)    | Persists the first-load banner dismissal. Read on mount (any value other than the literal `"true"` means "not dismissed"). Written synchronously from the dismiss onClick handler. |

Both keys scoped to the Splunk Web origin (`http://<host>:8000`) — browser-sandboxed, user-scoped, no cross-origin access.

## Verification Results

### Plan-level greps (all PASS)

| # | Check                                                                                        | Expected | Got |
| - | -------------------------------------------------------------------------------------------- | -------- | --- |
| 1 | `grep -c "source?: 'kv' \| 'filesystem' \| 'registry'" splunk.ts`                            | == 1     | 1   |
| 2 | `grep -c 'useState<"ninja" \| "all">' BuildsSection.tsx`                                     | == 1     | 1   |
| 3 | `grep -cF 'ninja.builds.filter' BuildsSection.tsx`                                           | >= 2     | 2   |
| 4 | `grep -cF 'ninja.builds.banner_dismissed' BuildsSection.tsx`                                 | >= 2     | 2   |
| 5 | `grep -cF 'b.source !== "registry"' BuildsSection.tsx`                                       | == 1     | 1   |
| 6 | `grep -cF "build.source === 'registry'" BuildsSection.tsx`                                   | == 1     | 1   |
| 7 | `grep -c 'Showing ninja-built dashboards only' BuildsSection.tsx`                            | == 1     | 1   |
| 8 | `grep -c 'Ninja built' BuildsSection.tsx`                                                    | >= 1     | 1   |
| 9 | `grep -c 'LIFE-03' BuildsSection.tsx`                                                        | >= 3     | 6   |
| 10| `grep -c 'LIFE-03' splunk.ts`                                                                | >= 1     | 1   |
| 11| `grep -c 'Pitfall 4' BuildsSection.tsx`                                                      | >= 1     | 1   |
| 12| `grep -c 'buildListVersion' BuildsSection.tsx`                                               | == 2     | 2   |
| 13| `grep -c 'bumpBuildListVersion' useWorkflowSSE.ts`                                           | == 4     | 4   |
| 14| `git diff --stat useWorkflowSSE.ts workflowStore.ts`                                         | empty    | empty |
| 15| `grep -c 'ninja.builds.filter' bundle.js`                                                    | >= 1     | 1   |
| 16| `grep -c 'ninja.builds.banner_dismissed' bundle.js`                                          | >= 1     | 1   |
| 17| strict regex `build\.timestamp.*source.*registry` on same line                               | 0 matches| 0 (PASS — exit 1) |

### Compile + build (all PASS)

| Check                                                                 | Result |
| --------------------------------------------------------------------- | ------ |
| `npx tsc --noEmit` (ui-src workspace)                                 | exit 0 (clean) |
| `npm run build` (vite production build)                               | exit 0, 2425 modules transformed, built in 2.25s |
| `appserver/static/js/bundle.js` mtime updated                         | confirmed (writer wrote during `npm run build`) |
| Bundle contains `ninja.builds.filter`                                  | 1 match |
| Bundle contains `ninja.builds.banner_dismissed`                        | 1 match |

### Phase 43 reactive refresh contract (CRITICAL — all PASS)

| Check                                                                 | Result |
| --------------------------------------------------------------------- | ------ |
| `git diff --stat useWorkflowSSE.ts`                                   | empty |
| `git diff --stat workflowStore.ts`                                    | empty |
| md5 of useWorkflowSSE.ts (vs baseline)                                | identical |
| md5 of workflowStore.ts (vs baseline)                                 | identical |
| `bumpBuildListVersion` call count                                     | 4 (unchanged) |
| Call site at L271 (deploy_complete)                                    | present |
| Call site at L349 (error, guarded by errorOutputs.length > 0)         | present |

## Next Phase Readiness

- **Phase 50 (push-only deploy):** Ready. Registry rows are now explicitly UX-segregated behind the toggle, so when _startup_sync is removed in Plan 50 the legacy views users rely on will still appear (as `source="registry"` rows, visible via "All").
- **Phase 52 (UI polish):** The new segmented control and banner may be restyled during the overall aesthetic pass, but the underlying filter logic and localStorage contract are stable.
- **No blockers.** All regression guards held; TypeScript clean; bundle rebuilt and deployed-ready.

## Known Stubs

None. The three pre-existing `placeholder` attributes and one `coming soon` tooltip flagged in the scan are pre-existing shadcn Input affordances and pre-existing disabled-button tooltips (Review/Deploy actions), not introduced by this plan.

## Threat Flags

None. All changes behind the existing Splunk Web authentication boundary. localStorage tampering accepted per threat register T-49-05 (client-side UX only, no authorization decision depends on it). No new network surface, no new file-system writes, no schema changes at trust boundaries.

## Deferred Live UAT Smoke Test

Deferred to Phase 49 UAT (requires Splunk + gateway + deployed bundle running):

1. Hard-refresh `http://splunk:8000/en-US/app/Splunk_Ninja/control_plane` (or run `curl -X POST https://splunk:8089/en-US/_bump` to bust cache).
2. Open the Dashboards page — expect the banner "Showing ninja-built dashboards only…" at first load.
3. Expect segmented control showing "Ninja built" / "All" with "Ninja built" selected.
4. Click "All" — expect:
   - `control_plane`, `splunk_health_command_center`, `kri-dashboard`, `foobar-foobar`, etc. appear in the table
   - Each of those rows renders `—` in the Date column (NOT a freshly-reloaded Splunk timestamp — Pitfall 4 guard)
5. Click "Ninja built" — expect those registry rows to disappear; row count drops.
6. Refresh the page — expect "All" to be remembered (localStorage) if that's what was last selected; banner stays dismissed if clicked.
7. Kick off a new build via `/dash:studio:create` — expect the completed row to appear within 2 seconds without manual refresh (SYNC-02, Phase 43 reactive pipeline intact).
8. Open localStorage in devtools: confirm keys `ninja.builds.filter` and `ninja.builds.banner_dismissed` are set.

## Self-Check: PASSED

- Files claimed modified exist and contain the documented changes:
  - `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts` — FOUND (interface extension at L132)
  - `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx` — FOUND (filter state, banner JSX, segmented toggle, null-sentinel date, filter-aware empty state)
  - `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` — FOUND (rebuilt, contains new localStorage key strings)
  - `apps_source/Splunk_Ninja/appserver/static/css/bundle.css` — FOUND (rebuilt)
- Commits claimed exist in `git log`:
  - `58d5f0b` — FOUND (feat(49-02): extend BuildRecord interface with optional source field (LIFE-03))
  - `f4cea67` — FOUND (feat(49-02): add Ninja-built filter toggle, banner, and null-sentinel date to BuildsSection (LIFE-03))
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` — FOUND, unmodified (zero git diff; md5 identical to baseline)
- `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` — FOUND, unmodified (zero git diff; md5 identical to baseline)
- SUMMARY.md location: `.planning/phases/49-build-list-source-of-truth-inversion/49-02-SUMMARY.md` — written

---
*Phase: 49-build-list-source-of-truth-inversion*
*Plan: 02*
*Completed: 2026-04-23*

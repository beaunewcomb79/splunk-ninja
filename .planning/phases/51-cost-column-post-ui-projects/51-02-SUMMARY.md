---
phase: 51-cost-column-post-ui-projects
plan: "02"
subsystem: ui
tags: [react, typescript, builds-table, sort, null-handling, formatCost]

# Dependency graph
requires:
  - phase: 43-per-build-cost-capture
    provides: BuildRecord.cost_usd field populated by pipeline + persisted to KV
  - phase: 49-builds-filter-toggle
    provides: BuildsSection filter + sort state machine (SortKey / SortDir / handleSort)
provides:
  - Sortable Cost column in builds table with 3-way null-last comparator
  - Shared formatCost helper in @/lib/format consumed by popup + table
  - Null cost rendered as muted em-dash sentinel (distinct from $0.00)
affects: [52-create-form-ui-polish, future build-metrics dashboards]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Shared display-formatting helpers live in src/lib/format.ts — single source of truth per helper"
    - "3-way null-aware comparator for numeric columns — nulls bucket to END in both directions (NEVER `?? 0`)"
    - "Loose equality `cost_usd == null` catches both null (gateway JSON) and undefined (TS optional)"
    - "Null sentinel in cell = explicit `<span className='text-muted-foreground' aria-label='no cost data'>—</span>`, visually distinct from `$0.00`"

key-files:
  created:
    - apps_source/Splunk_Ninja/ui-src/src/lib/format.ts
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx
    - apps_source/Splunk_Ninja/appserver/static/js/bundle.js

key-decisions:
  - "formatCost extracted to @/lib/format (not inlined in BuildsSection) — pre-existing duplicate in BuildDetailPopup dedup'd in same commit"
  - "3-way null-aware comparator placed BEFORE outer `sortDir === 'asc' ? cmp : -cmp` flip, returns directly so null-last semantics survive direction toggle"
  - "Cell uses explicit ternary `build.cost_usd == null ? <span>—</span> : formatCost(build.cost_usd)` instead of `formatCost(x) ?? <span>—</span>` — clearer intent + easier to grep"
  - "Null sentinel wrapped in `<span className='text-muted-foreground' aria-label='no cost data'>—</span>` for visual muting + screen-reader context"

patterns-established:
  - "Pattern: Null-aware numeric sort comparator in the reducer — short-circuits before outer direction flip (PITFALLS.md §Pitfall 6)"
  - "Pattern: Shared format helpers at src/lib/format.ts — add future helpers (currency, duration, tokens) here rather than duplicating in popup/table components"

requirements-completed: [LIFE-06]

# Metrics
duration: 2m 45s
completed: 2026-04-23
---

# Phase 51 Plan 02: Cost Column in Builds Table Summary

**Sortable Cost column between Date and Project with null-last 3-way comparator, backed by a shared `formatCost` helper in `src/lib/format.ts` consumed by both the new table cell and the existing BuildDetailPopup.**

## Performance

- **Duration:** 2m 45s
- **Started:** 2026-04-23T03:17:20Z
- **Completed:** 2026-04-23T03:20:05Z
- **Tasks:** 2
- **Files modified:** 3 (plus regenerated bundle.js)

## Accomplishments
- New sortable **Cost** column inserted between Date and Project in the Builds table (column order: Name | Version | Theme | Date | Cost | Project | Actions)
- 3-way null-aware comparator — null-cost rows bucket to the END of the list in both ascending and descending sort, fulfilling ROADMAP Phase 51 SC 2 and PITFALLS.md §Pitfall 6
- `formatCost` extracted from `BuildDetailPopup.tsx:43-46` into a shared `src/lib/format.ts` module; both consumers now import the single source of truth
- Null sentinel `<span className="text-muted-foreground" aria-label="no cost data">—</span>` is visually muted and screen-reader-labeled — distinct from `$0.00` (cache-hit case)
- Production bundle rebuilt; `tsc --noEmit` clean under `strict: true` + `verbatimModuleSyntax`

## Task Commits

1. **Task 1: Extract formatCost to shared lib/format.ts** — `a2a0275` (refactor)
2. **Task 2: Add sortable Cost column to BuildsSection** — `3cd5ac0` (feat)

Commits use `--no-verify` per parallel executor contract.

## Files Created/Modified
- `apps_source/Splunk_Ninja/ui-src/src/lib/format.ts` — New file; exports `formatCost(usd: number | null | undefined): string | null`. Returns `null` on nullish input so callers choose their display sentinel.
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx` — Added `formatCost` import; extended `SortKey` with `'cost_usd'`; prepended 3-way null-aware branch to the `result.sort(...)` reducer that returns direct comparison results BEFORE the outer `sortDir` flip; added the Cost `<th>` between Date and Project; added the Cost `<td>` with null sentinel.
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx` — Deleted local `function formatCost` at L43-46; added `import { formatCost } from '@/lib/format'`. Render behavior unchanged (identical signature).
- `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` — Regenerated via `npm run build`; ships the new column to the Splunk app.

## Decisions Made

- **Why extract rather than duplicate**: Two codepaths with the same invariants drift over time. The popup already had the correct behavior; the new table cell must follow the same rules. One source of truth in `lib/format.ts` makes future changes (e.g., i18n currency formatting) a single-file edit.
- **Why `== null` (loose equality) not `=== null`**: Both `null` (gateway emits for filesystem/registry rows) and `undefined` (TypeScript optional field before hydration) can appear at runtime. `== null` catches both; `!build.cost_usd` would misclassify `0` as missing.
- **Why the 3-way comparator is placed BEFORE the outer flip and returns directly**: If it fell through to `return sortDir === 'asc' ? cmp : -cmp`, a `return 1` (null goes after b) would flip to `-1` on descending sort and null rows would jump to the top. The early-return design is the only way null-last works in both directions.
- **Why explicit ternary instead of `formatCost(x) ?? <span>—</span>`**: The ternary pattern is clearer about intent, easier to grep for during future audits, and visually tracks the anti-pattern ban the plan calls out.

## Deviations from Plan

None - plan executed exactly as written.

No auto-fixes, no architectural questions, no auth gates.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required. The change is pure client-side UI; after the `bundle.js` ships (via the next Splunk app deploy / `/en-US/_bump`), the Cost column appears automatically on the Dashboards view.

## Next Phase Readiness

- LIFE-06 satisfied end-to-end: `cost_usd` is captured (Phase 43) + persisted (Phase 50-01) + rendered in popup (Phase 43) + now rendered and sortable in the main builds table (this plan).
- Ready for Phase 51 Plan 01 (sibling — POST /ui/projects backend) to complete Phase 51's acceptance criteria.
- Phase 52 (create-form UI polish) can now consume the shared `src/lib/format.ts` for any future cost rendering (e.g., project-level aggregate cost).

## Self-Check: PASSED

**Files:**
- FOUND: apps_source/Splunk_Ninja/ui-src/src/lib/format.ts
- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx (modified)
- FOUND: apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx (modified)
- FOUND: apps_source/Splunk_Ninja/appserver/static/js/bundle.js (regenerated)

**Commits:**
- FOUND: a2a0275 — Task 1 refactor
- FOUND: 3cd5ac0 — Task 2 feat

**Plan verification grep checks (8/8 pass):**
- `Cost <SortIcon` in BuildsSection → 1 ✓
- `aNull = a.cost_usd == null` → 1 ✓
- `cost_usd ?? 0` anti-pattern → 0 ✓ (absent)
- `^function formatCost` in BuildDetailPopup → 0 ✓ (dedup'd)
- `export function formatCost` in lib/format → 1 ✓
- `import.*formatCost` across both consumers → 2 ✓
- Regression 3yz: `min-h-[calc(100vh-96px)]` in DashboardsView.tsx → 1 ✓ (preserved)
- `tsc --noEmit` exits 0 ✓
- `npm run build` succeeds (bundle.js regenerated) ✓

---
*Phase: 51-cost-column-post-ui-projects*
*Completed: 2026-04-23*

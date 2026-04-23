# Phase 49: Build List Source-of-Truth Inversion - Context

**Gathered:** 2026-04-23
**Status:** Ready for planning
**Mode:** Auto-generated (discuss skipped via workflow.skip_discuss)

<domain>
## Phase Boundary

The builds list reads from KV Store + filesystem (ninja-owned) as primary sources and treats the Splunk view registry as read-only merge fallback — users filter between ninja-built and all-visible without losing access to legacy views.

Scope: `GET /ui/builds` merge logic in `agent-gateway/src/ui/router.py` (L600-720 per ROADMAP); `source` field on every response row (`"kv"`, `"filesystem"`, `"registry"`); `BuildsSection.tsx` client-side filter toggle (default: ninja-only); Date column null-rendering (`—` for registry-only rows — NOT `view.updated`).

Out of scope: push-only deploy (Phase 50 — the _startup_sync deletion); cost column (Phase 51); UI polish (Phase 52). Phase 43's reactive refresh (SSE `complete` → `buildListVersion` bump → refetch) MUST remain intact.

</domain>

<decisions>
## Implementation Decisions

### Pre-pinned (from PROJECT.md + STATE.md)
- `source` field added server-side; never server-side drop (PITFALLS.md §Pitfall 2) — every view currently reachable on disk remains in the response
- Default filter state: ninja-built only (per STATE.md pending todo recommendation "Option A + default ninja-only + first-load banner"). No legacy backfill.
- Filter toggle lives in `BuildsSection.tsx`; switching filter is client-side only — the API always returns all rows
- Date column: ninja-built row renders `created_at`; legacy registry-only row renders `—` (NOT freshly-reloaded Splunk `updated` — Pitfall 4 guard from Phase 47 still applies)
- First-load banner: show dismissable banner "Showing ninja-built dashboards only. Click to show all." on first visit — use localStorage dismissal key

### Regression guards (from ROADMAP line 296-301)
Planner MUST include these exact grep checks in acceptance criteria:
- `grep -c "_auto_deploy_to_splunk" agent-gateway/src/ui/session.py` ≥ 3 (both success + error branches preserved)
- `grep -c "root:splunk" agent-gateway/src/ui/session.py` ≥ 1 (perm-repair preserved)
- `grep -c "_reload" agent-gateway/src/ui/session.py` ≥ 1
- Live build test: count rows in `/ui/builds` before + after matches (including all 10+ currently-deployed manual views)
- `buildListVersion` still bumps on `complete` AND on `error` with `output_files.length > 0` (useWorkflowSSE.ts)

### Claude's Discretion
Exact merge dict structure, localStorage key name, banner copy wording, filter toggle UI affordance (segmented control vs switch — use established base-ui pattern in BuildsSection).

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `agent-gateway/src/ui/router.py:600-720` — `get_builds` 3-source merge (KV + filesystem + Splunk registry) — invert priority order
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx` — existing sort framework, row rendering — extend with source filter
- Phase 47's in-memory backfill for legacy rows (L691-694) — preserve
- Phase 48's hash identity-collision 409 in save_build — preserve

### Established Patterns
- Client-side filtering in BuildsSection.tsx uses React useState + useMemo
- localStorage persistence pattern used elsewhere (ThemeCarousel, settings)
- Base-ui components for form controls (combobox, switch)

### Integration Points
- `useWorkflowSSE` complete + error-with-outputs branches bump `buildListVersion` → Phase 43 contract MUST be intact
- `BuildDetailPopup.tsx` reads `created_at` / `updated_at` from row — no change needed (Phase 47 already shipped)
- PITFALLS.md §Pitfall 2 — never server-side drop; §Pitfall 7 — quick-task regression cluster

</code_context>

<specifics>
## Specific Ideas

- `source` enum: `"kv"` (has KV record + filesystem file), `"filesystem"` (file exists, no KV record — legacy ninja builds), `"registry"` (visible in Splunk view registry but no ninja artifacts — user-created XML views)
- Filter state: `useState<"ninja" | "all">("ninja")` with localStorage persistence
- First-load banner: stored under `localStorage["ninja.builds.banner_dismissed"] = "true"` once user interacts
- Empty-state message when filter=ninja and no ninja builds: "No ninja-built dashboards yet. Create one with /dash:studio:create." with "Show all" link

</specifics>

<deferred>
## Deferred Ideas

- Cost column (Phase 51)
- Create form polish (Phase 52)
- Auto-migrate legacy filesystem rows into KV on first access (decided against — Option A from STATE.md)

</deferred>

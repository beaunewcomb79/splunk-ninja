---
phase: 31-build-completion-ux
plan: "01"
subsystem: ui
tags: [react, typescript, splunk, kv-store, sse, dashboard-build]

# Dependency graph
requires:
  - phase: 30-build-tracking-infrastructure
    provides: "gateway /ui/builds POST endpoint, BuildRecord Pydantic model, ninja_dashboard_builds KV Store collection"

provides:
  - "'View in Splunk' link rendered in OutputCard from output_files when JSON dashboard is present"
  - "parseDashboardPath() utility extracting app, dashboardName, theme, version, hash, viewName from filename"
  - "BuildRecord TypeScript interface matching gateway Pydantic model"
  - "saveBuildRecord() fire-and-forget POST to gateway /ui/builds"
  - "Auto-save of build metadata on SSE complete event in useWorkflowSSE"

affects:
  - 32-builds-list
  - dashboard-workflow-ui

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "parseDashboardPath: parse double-hyphen filename convention into structured metadata"
    - "Fire-and-forget async pattern: .catch(() => {}) on non-critical network calls"
    - "IIFE in JSX: (() => { ... })() for inline computed values without extra state"

key-files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/OutputCard.tsx
    - apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts

key-decisions:
  - "Route saveBuildRecord through gateway /ui/builds (not direct KV_BASE) so Pydantic validation and Bearer auth are enforced server-side"
  - "View in Splunk link uses relative URL /app/{app}/{viewName} — safe for same-Splunk-Web origin, no external redirect risk"
  - "hash_id fallback: use parsed.viewName.slice(0,8) when no hash suffix present — handles pre-Phase-30 filename format"
  - "IIFE pattern in OutputCard JSX avoids adding new component state for computed splunkUrl"

patterns-established:
  - "parseDashboardPath: canonical way to extract metadata from <name>--<theme>--v<N>[--<hash>].json filenames"
  - "saveBuildRecord: standard fire-and-forget gateway write pattern (same as saveRunHistory)"

requirements-completed: [BLD-05, BLD-06]

# Metrics
duration: 15min
completed: 2026-04-16
---

# Phase 31 Plan 01: Build Completion UX Summary

**"View in Splunk" link added to OutputCard using parseDashboardPath(), plus auto-save of BuildRecord to gateway /ui/builds on SSE complete event**

## Performance

- **Duration:** ~15 min
- **Started:** 2026-04-16T01:08:00Z
- **Completed:** 2026-04-16T01:23:02Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments

- `parseDashboardPath()` parses the `<name>--<theme>--v<N>[--<hash>].json` convention into `{ app, dashboardName, theme, version, hash, viewName }` — used by both OutputCard and the SSE hook
- `BuildRecord` TypeScript interface and `saveBuildRecord()` function added to `splunk.ts` — POST to gateway `/ui/builds` with Bearer auth, fire-and-forget error handling
- OutputCard now renders a "View in Splunk" link (`/app/{app}/{viewName}`) unconditionally when a JSON output file is present — visible immediately after build, before explicit deploy
- `useWorkflowSSE` auto-saves build metadata (dashboard_name, version, theme, timestamp, prompt_summary, file_path, splunk_app_target) to the gateway on every `complete` SSE event

## Task Commits

Each task was committed atomically:

1. **Task 1: parseDashboardPath, BuildRecord, saveBuildRecord + View in Splunk link (BLD-05)** - `0536302` (feat)
2. **Task 2: Wire auto-save build metadata to KV Store on workflow complete (BLD-06)** - `35a0b0e` (feat)

## Files Created/Modified

- `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts` - Added `BuildRecord` interface, `parseDashboardPath()`, `saveBuildRecord()`
- `apps_source/Splunk_Ninja/ui-src/src/components/workflow/OutputCard.tsx` - Added `ExternalLink` import, `parseDashboardPath` import, "View in Splunk" anchor link
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` - Added `useGatewayStore` import, `saveBuildRecord`/`parseDashboardPath` imports, BLD-06 auto-save block in `complete` case, expanded `useCallback` deps

## Decisions Made

- Routed `saveBuildRecord` through gateway `/ui/builds` rather than the KV_BASE direct path — consistent with the Phase 30 architecture where Pydantic validation and Bearer auth are enforced server-side
- "View in Splunk" link uses a relative URL (`/app/{app}/{viewName}`) because the React app runs inside Splunk Web on the same origin — no external redirect risk (T-31-04 accepted)
- `hash_id` falls back to `parsedViewName.slice(0, 8)` when no hash suffix is present, maintaining backward compatibility with pre-Phase-30 filename formats
- Used an IIFE inside OutputCard JSX to compute `splunkUrl` inline — avoids introducing new component state for a purely derived value

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required. Gateway `/ui/builds` endpoint was delivered by Phase 30 Plan 02.

## Next Phase Readiness

- Phase 32 (Builds List) can now query `GET /ui/builds` and display records saved by this plan
- `parseDashboardPath()` is available as a shared utility for any future component that needs to decode dashboard filenames
- No blockers

---
*Phase: 31-build-completion-ux*
*Completed: 2026-04-16*

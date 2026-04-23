# Phase 51: Cost Column + POST /ui/projects - Context

**Gathered:** 2026-04-23
**Status:** Ready for planning
**Mode:** Auto-generated (discuss skipped via workflow.skip_discuss)

<domain>
## Phase Boundary

Cost is visible in the main builds table with proper null handling, and project creation is backed by a real sanitized backend endpoint that scaffolds `projects/<name>/{dashboards,themes,lookups,plans}/`.

Scope: Builds table — Cost column between Date and Project (sortable, null-sentinel `—`, 3-way null-aware comparator, not `?? 0`); `formatCost` helper extraction; backend `POST /ui/projects` with path-traversal validation + 409 on existing non-empty dir + auth via `_verify_ui_token`.

Out of scope: Create form enhancements (Phase 52), combobox/modal polish (Phase 52), question modal portal (Phase 52).

</domain>

<decisions>
## Implementation Decisions

### Pre-pinned (from STATE.md + PITFALLS.md §Pitfall 6 + §Pitfall 8)
- Null sentinel: `—` (em dash, visually muted) for `cost_usd: null`; `$0.00` for `cost_usd: 0` — null and zero visually distinct
- Sort: **3-way null-aware comparator**, NEVER `?? 0` (per PITFALLS.md §Pitfall 6) — null rows go to end regardless of direction
- Auth dependency pattern: reuse `Depends(_verify_ui_token)` from existing `/ui/*` endpoints (STATE.md Phase 51 pending todo confirmed)
- Project scaffolding: create `projects/<name>/dashboards/`, `projects/<name>/themes/`, `projects/<name>/lookups/`, `projects/<name>/plans/` BEFORE returning 200
- Validation failure → HTTP 400 with validation error message, NEVER HTTP 500, NEVER silent mkdir outside projects root
- Already-exists as non-empty dir → HTTP 409
- Path traversal hardening (per PITFALLS.md §Pitfall 8): reject `..`, absolute paths (`/etc/passwd`), any `/` in name, empty string, >100 char string, non-alphanumeric (allow only `[a-z0-9][a-z0-9-]{0,99}`)

### Claude's Discretion
- Exact Pydantic validator location for name (field_validator vs model_validator)
- Extract `formatCost` from BuildDetailPopup.tsx:43-46 into `lib/format.ts` vs inline — recommend lib/format.ts for reuse
- Sort direction default (asc vs desc) — match existing Date column convention

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx` — sort framework already supports add-a-column (see Date + Name columns)
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx:43-46` — existing `formatCost` helper to extract/reuse
- `agent-gateway/src/ui/router.py` — `_verify_ui_token` dep already used by every `/ui/*` endpoint (grep returns 14 uses per Phase 47 verification)
- Phase 49's filter toggle — cost column integrates with existing filter/sort state

### Established Patterns
- Pydantic v2 `field_validator` for request body validation
- HTTPException(status_code=400 | 409) with `detail={"error": "...", "message": "..."}`
- `pathlib.Path` for filesystem operations (see existing deploy paths)

### Integration Points
- `BuildRecord` already has `cost_usd?: number | null` (Phase 43)
- Backend `/ui/context` reads `projects/*/` listing — new dirs must appear on next refetch
- `BuildsSection` filter + sort state (Phase 49) composes with new cost sort

</code_context>

<specifics>
## Specific Ideas

- Name regex: `^[a-z][a-z0-9-]{0,99}$` (start alphanumeric, kebab-case only, max 100 chars)
- Rejection examples for tests: `../foo`, `/etc/passwd`, `foo/../bar`, `""`, `"a" * 1000`, `foo$bar`, `foo bar`, `Foo` (uppercase)
- Projects root: `/opt/projects/splunk-ninja/projects/` — always resolve absolute and assert prefix after path join
- 3-way comparator pseudocode:
  ```ts
  const compareCost = (a, b, dir) => {
    const aNull = a.cost_usd == null;
    const bNull = b.cost_usd == null;
    if (aNull && bNull) return 0;
    if (aNull) return 1;  // null always last
    if (bNull) return -1; // null always last
    return dir === 'asc' ? a.cost_usd - b.cost_usd : b.cost_usd - a.cost_usd;
  };
  ```

</specifics>

<deferred>
## Deferred Ideas

- Project auto-select in Create wizard after 201 response → Phase 52
- Project combobox refetch / auto-refresh → Phase 52
- Integration tests with live FastAPI (defer automated, UAT the live behavior)

</deferred>

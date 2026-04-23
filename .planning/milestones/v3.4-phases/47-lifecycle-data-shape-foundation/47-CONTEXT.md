# Phase 47: Lifecycle Data-Shape Foundation - Context

**Gathered:** 2026-04-23
**Status:** Ready for planning
**Mode:** Auto-generated (discuss skipped via workflow.skip_discuss)

<domain>
## Phase Boundary

Ninja builds carry stable, first-seen creation dates in KV Store that survive rebuilds, reloads, and Splunk view registry churn — the "created 3 weeks ago" tooltip never silently jumps forward.

Scope: `BuildRecord` Pydantic model (add `created_at`, `updated_at`), `save_build` upsert logic (read-modify-write guard that preserves earliest `created_at`), `GET /ui/builds` response shape (emit both fields), and `useWorkflowSSE` send-path (populate `created_at` on every POST).

Out of scope: filename hashing (Phase 48), source-field inversion (Phase 49), UI column rendering of `updated_at` (Phase 51 handles cost column, 52 handles form polish).

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
All implementation choices are at Claude's discretion — discuss phase was skipped per user setting. Use ROADMAP phase goal, success criteria, PITFALLS.md Pitfall 3/4 guidance, and STATE.md pending todo ("Confirm Pydantic v2 default field syntax for `created_at: str = ""` on the existing BuildRecord; add migration snippet") as authoritative guidance.

Pre-pinned decisions from prior research (already captured in PROJECT.md Key Decisions and STATE.md):
- `created_at` preservation happens via read-modify-write guard in `save_build` — never from client body on UPDATE path
- Frontend send-path populates `created_at` on POST even though gateway preserve-guard is the final authority
- Legacy rows without KV records may have `created_at: null` / `updated_at: null` — acceptable per Success Criterion 2
- Pydantic v2 syntax — confirm during planning; use `Field(default="")` or `str | None = None` as appropriate

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `agent-gateway/src/ui/router.py` — `BuildRecord` model + `save_build` handler (to modify)
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` L268-357 — build-completion POST path (to augment with `created_at` stamping)
- KV Store collection already backs `/ui/builds` — no schema migration required for additive field on new rows

### Established Patterns
- Pydantic v2 used for all `BuildRecord` / `AlertPayload` models (see `agent-gateway/src/config.py`, `agent-gateway/src/splunk/models.py`)
- KV Store access via async httpx client in `agent-gateway/src/splunk/client.py`
- ISO-8601 timestamps already used in SDK hook events (Phase 38-42 telemetry)

### Integration Points
- `GET /ui/builds` response shape consumed by `BuildsSection.tsx` and `BuildDetailPopup.tsx`
- `useWorkflowSSE` POST to `/ui/builds` fires on `complete` and `error`-with-outputs branches (Phase 43 reactive pipeline)
- PITFALLS.md §Pitfall 3 (upsert wipe) — the read-modify-write guard is the primary risk surface
- PITFALLS.md §Pitfall 4 (`updated` is not creation date) — distinct fields required, never collapse

</code_context>

<specifics>
## Specific Ideas

No specific UI ideas — this is a data-shape phase (backend model + persistence). Refer to ROADMAP Success Criteria and PITFALLS.md for authoritative guidance.

Migration snippet requirement from STATE.md pending todo: backfill `created_at = timestamp` for legacy KV records that have `timestamp` but no `created_at`. Non-destructive — one-shot pass on server boot or first read per row.

</specifics>

<deferred>
## Deferred Ideas

- Hash-prefixed view filenames → Phase 48
- `source` field on builds response → Phase 49
- UI rendering of `updated_at` / `—` sentinel on registry rows → Phase 49 Success Criterion 4
- Cost column → Phase 51

</deferred>

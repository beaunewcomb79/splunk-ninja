# Phase 50: Push-Only Deploy (Delete _startup_sync XML loop) - Context

**Gathered:** 2026-04-23
**Status:** Ready for planning
**Mode:** Auto-generated (discuss skipped via workflow.skip_discuss)

<domain>
## Phase Boundary

Gateway boot no longer force-pushes XML views from filesystem to Splunk; the only XML write path is `_auto_deploy_to_splunk` firing on build completion — lookup CSV startup deployment is preserved.

Scope: `agent-gateway/src/main.py:141-227` — the `_startup_sync` function. REMOVE the XML-deploy loop; KEEP the lookup-CSV deploy loop (split the function or preserve CSV arm in place). Preserve Phase 43 `_auto_deploy_to_splunk` perm-repair + `_reload` + REST upsert. Preserve `deploy_url` emission on SSE `complete`.

Out of scope: cost column (Phase 51); UI polish (Phase 52). No UI changes required — this is backend-only.

</domain>

<decisions>
## Implementation Decisions

### KEEP/REMOVE contract (from ROADMAP + PITFALLS.md §Pitfall 5)
- **REMOVE**: `_startup_sync` XML-deploy loop in `main.py:141-227`
- **KEEP**: `_auto_deploy_to_splunk` function body in `agent-gateway/src/ui/session.py:415-515` (perm-repair + `_reload` + REST upsert) — DO NOT TOUCH
- **KEEP**: both call sites in `_route_sdk_message` (success branch AND error-with-outputs branch) — DO NOT TOUCH
- **KEEP**: `_startup_sync`'s lookup-CSV deploy loop — split the function or preserve CSV arm
- **KEEP**: `deploy_url` emission on SSE `complete` event

### Implementation strategy (per STATE.md pending todo)
Planner decides between:
- Option A: split `_startup_sync` into `_startup_deploy_lookups()` (keep) and delete `_startup_deploy_dashboards()` (remove)
- Option B: neuter the XML arm in place with a feature flag (env var or config)

Recommendation: Option A (cleaner separation; function name self-documents intent). Planner may choose otherwise with rationale.

### Regression guards (ROADMAP Success Criterion 3)
`grep -c "_auto_deploy_to_splunk" agent-gateway/src/ui/session.py` ≥ 3 (both branches of `_route_sdk_message` + internal helper).

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `agent-gateway/src/main.py:141-227` — `_startup_sync` has both XML + CSV deploy loops (they're bundled)
- `agent-gateway/src/ui/session.py:415-515` — `_auto_deploy_to_splunk` + `_route_sdk_message` call sites — MUST NOT REGRESS
- HEC log stream — zero `_startup_sync` XML events after restart is the Success Criterion 1 probe

### Established Patterns
- Async HTTP via httpx AsyncClient (already used by both _startup_sync and _auto_deploy_to_splunk)
- Perm-repair via subprocess sudo chown root:splunk / chmod 644 (preserved in _auto_deploy_to_splunk)
- `_reload` endpoint POST after upsert

### Integration Points
- Gateway cold-boot is entry point; lifespan context calls _startup_sync
- Lookup CSVs in `projects/*/lookups/*.csv` deploy to `/opt/splunk/etc/apps/Splunk_Ninja/lookups/` — dropdown population searches depend on these (referenced in CLAUDE.md "Dropdown Lookup Optimization")

</code_context>

<specifics>
## Specific Ideas

- Delete XML loop lines inside `_startup_sync` that walk filesystem views dir and POST to `/data/ui/views`
- Preserve CSV loop that walks `projects/*/lookups/*.csv` and copies into `$SPLUNK_HOME/etc/apps/Splunk_Ninja/lookups/`
- Rename the resulting function to `_startup_deploy_lookups()` for clarity; update lifespan caller
- Add a docstring citing Phase 50 + PITFALLS.md §Pitfall 5 as the KEEP/REMOVE rationale

</specifics>

<deferred>
## Deferred Ideas

- If any manually-deployed XML views become stale after _startup_sync removal, Phase 49's "All" filter still surfaces them (registry source). No user-facing regression expected.

</deferred>

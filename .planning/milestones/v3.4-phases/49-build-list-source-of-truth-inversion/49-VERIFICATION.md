---
phase: 49-build-list-source-of-truth-inversion
verified: 2026-04-22T00:00:00Z
status: human_needed
score: 12/12 automated must-haves verified
human_verification:
  - test: "Banner renders on first load"
    expected: "Visit Dashboards page with empty localStorage — banner 'Showing ninja-built dashboards only. Click Show all to see every view.' renders above the filter bar with a left accent border; dismiss button visible on the right"
    why_human: "Visual appearance and layout/rendering of banner can only be judged by human inspection — requires deployed bundle + live Splunk"
  - test: "Filter toggle default state"
    expected: "Segmented control 'Ninja built' / 'All' appears as first control in filter bar; 'Ninja built' is selected on first visit (aria-checked=true, highlighted); 'All' unselected"
    why_human: "Visual state of the segmented radio group (highlight, contrast, a11y affordance) — cannot verify programmatically"
  - test: "Filter hides registry rows when ninja selected"
    expected: "With filter=ninja, control_plane / splunk_health_command_center / foobar-foobar / kri-dashboard rows DO NOT appear in the table. Row count in DOM matches (API response count minus registry count)"
    why_human: "Live DOM mutation on filter toggle requires rendered app + real data"
  - test: "Filter reveals all rows when All selected"
    expected: "Clicking 'All' causes all 18 on-disk views to appear including control_plane, splunk_health_command_center, kri-dashboard, foobar-foobar, internal-event-count, dashboard-builder, splunk_usage_stats, total-events-24h, and any other views in /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/*.xml"
    why_human: "Live filesystem scan + Splunk view registry count comparison requires deployed app"
  - test: "Null-sentinel on registry rows (Pitfall 4 guard)"
    expected: "With filter=all, inspect the Date column for control_plane / splunk_health_command_center rows — both render em-dash '—' (NOT a fresh Splunk timestamp, NOT view.updated)"
    why_human: "Visual date column content on live data requires deployed app + live KV/registry"
  - test: "localStorage persistence across reloads"
    expected: "Toggle to 'All', refresh page — 'All' remains selected. Dismiss banner, refresh — banner stays hidden. Verify devtools shows ninja.builds.filter='all' and ninja.builds.banner_dismissed='true'"
    why_human: "Browser state persistence across page reloads requires live browser session"
  - test: "Banner dismissal removes banner permanently"
    expected: "Click Dismiss → banner disappears immediately. Refresh page → banner does not reappear. localStorage.ninja.builds.banner_dismissed === 'true'"
    why_human: "UX flow (click + visual disappearance + persistence) requires live browser"
  - test: "Empty-state copy is filter-aware"
    expected: "If no ninja-built builds exist with filter=ninja selected, the empty state reads 'No ninja-built dashboards yet. Create one with /dash:studio:create or Show all to see registry views.' and the 'Show all' text is a functional link that toggles to filter=all"
    why_human: "Conditional DOM rendering + click interaction requires live browser + appropriate data state"
  - test: "Phase 43 reactive refresh still works"
    expected: "Kick off a /dash:studio:create via UI. New completed row appears in table within 2 seconds without manual page refresh (SSE complete event → bumpBuildListVersion → useEffect refetch)"
    why_human: "End-to-end reactive pipeline requires live gateway + SSE event + bundle deployed"
  - test: "Row count matches on-disk view count"
    expected: "With filter=all: document.querySelectorAll('tbody tr').length equals $(ls /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/*.xml | wc -l) minus remaining _BUILTIN views. Currently 18 views on disk → expect 18 rows visible (or close to it)"
    why_human: "Live count comparison requires deployed bundle + real Splunk filesystem state"
---

# Phase 49: Build List Source-of-Truth Inversion Verification Report

**Phase Goal:** The builds list reads from KV Store + filesystem (ninja-owned) as primary sources and treats the Splunk view registry as read-only merge fallback — users filter between ninja-built and all-visible without losing access to legacy views.

**Verified:** 2026-04-22
**Status:** human_needed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | `GET /ui/builds` returns every view reachable on disk in the views directory (no server-side drop) | ✓ VERIFIED | router.py L943-947: registry loop only skips via `seen_view_names` dedup; no filter args. Pitfall 2 guard grep returns 0 matches for `ninja_only\|has_kv_record.*continue\|source_filter` |
| 2 | Every row carries exactly one `source` value from {"kv","filesystem","registry"} | ✓ VERIFIED | Unit test `test_source_field_enum_values_only` asserts closed enum. Code grep: `"source": "kv"` == 1, `"source": "filesystem"` == 1, `"source": "registry"` == 1 |
| 3 | source=kv rows populate created_at from KV; source=filesystem/registry render created_at=None (Pitfall 4 guard) | ✓ VERIFIED | router.py L871: `kv.get("created_at") or None` for kv; L920: `"created_at": None` for filesystem; L967: `"created_at": None` for registry. Tests #2, #3 assert `created_at is None` |
| 4 | Phase 47 in-memory backfill preserved verbatim | ✓ VERIFIED | router.py L756, L758 contain exact strings `r["created_at"] = r.get("timestamp", "")` and `r["updated_at"] = r.get("timestamp", "")` (both grep counts == 1). Test #7 `test_phase_47_backfill_preserves_timestamp_fallback` passes |
| 5 | Phase 48 identity-collision 409 untouched | ✓ VERIFIED | `grep -c hash_id_identity_mismatch` == 1, `grep -c 'Step 1b: LIFE-05 identity-collision'` == 1 |
| 6 | Phase 43 auto-deploy regression guards hold | ✓ VERIFIED | session.py: _auto_deploy_to_splunk == 3 (≥3), root:splunk == 1 (≥1), _reload == 2 (≥1); `git diff 9dc73a5..HEAD -- session.py` is empty |
| 7 | control_plane reachable (not in _BUILTIN) | ✓ VERIFIED | `grep '"control_plane"' router.py` returns NO match. Test #4 `test_registry_views_never_dropped_even_without_kv` includes control_plane fixture and asserts source="registry" |
| 8 | BuildsSection renders filter toggle (segmented: 'Ninja built' / 'All'), default 'Ninja built' | ✓ VERIFIED | `useState<"ninja" \| "all">` with `stored === 'all' ? 'all' : 'ninja'` fail-safe default; role="radiogroup" + aria-checked at L227-254. Visual appearance human-verification-1 |
| 9 | When filter=ninja, source='registry' rows are hidden | ✓ VERIFIED | useMemo predicate `result.filter((b) => b.source !== "registry")` at L134. Human-verification-3 for live DOM count |
| 10 | localStorage persistence (ninja.builds.filter, ninja.builds.banner_dismissed) | ✓ VERIFIED | Code reads/writes both keys in useState initializers + useEffect + onClick. Bundle.js contains both strings. Human-verification-6 for cross-reload behavior |
| 11 | First-load banner renders (gated on !bannerDismissed && filter==='ninja') | ✓ VERIFIED | JSX block at L188 with exact copy "Showing ninja-built dashboards only.". Visual verification is human-verification-1 |
| 12 | Phase 43 reactive refresh contract intact (bumpBuildListVersion x2 in useWorkflowSSE.ts at L271 + L349) | ✓ VERIFIED | `grep -c bumpBuildListVersion useWorkflowSSE.ts` == 4 (1 destructure + 2 call sites + 1 deps list). Grep -n confirms L271 (deploy_complete) and L349 (error). `git diff` on file is empty. End-to-end test is human-verification-9 |

**Score:** 12/12 truths verified (automated). 10 additional human-verification items documented for UX/visual behavior.

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `agent-gateway/src/ui/router.py` | get_builds rewrite with source tagging per row | ✓ VERIFIED | L700-991: 3-step priority chain (KV → fs → registry), source tag on every row dict, control_plane removed from _BUILTIN at L780-796 |
| `agent-gateway/tests/test_router_builds_source.py` | 7 unit tests for source tagging + no-drop contract | ✓ VERIFIED | File exists, 406 lines, 7 async tests, all pass in 0.45s |
| `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts` | BuildRecord interface extended with source field | ✓ VERIFIED | L132: `source?: 'kv' \| 'filesystem' \| 'registry'` with LIFE-03 comment |
| `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx` | Filter state, toggle UI, banner, null-sentinel date, filter-aware empty state | ✓ VERIFIED | All 6 changes present: useState<"ninja" \| "all">, localStorage effect, filter predicate, segmented radio, banner block, source-aware date ternary, 3-branch empty state |
| `apps_source/Splunk_Ninja/appserver/static/js/bundle.js` | Rebuilt bundle containing new localStorage keys | ✓ VERIFIED | Bundle mtime Apr 23 01:49; contains `ninja.builds.filter` (1 match), `ninja.builds.banner_dismissed` (1 match), `Showing ninja-built` (1 match) |

### Key Link Verification

| From | To | Via | Status | Details |
|------|-----|-----|--------|---------|
| router.py::get_builds | KV Store ninja_dashboard_builds | httpx GET with output_mode=json | ✓ WIRED | L740: `storage/collections/data/ninja_dashboard_builds` URL + httpx async client call |
| router.py::get_builds | filesystem projects/*/dashboards/*.json | pathlib.Path.glob | ✓ WIRED | L820-898: `projects_dir = project_root / "projects"` + `json_file in sorted(dash_dir.glob("*.json"))` |
| router.py::get_builds | Splunk view registry /data/ui/views | httpx GET | ✓ WIRED | L766: `{base}/servicesNS/nobody/Splunk_Ninja/data/ui/views` fetch |
| BuildsSection.tsx filter state | localStorage ninja.builds.filter | useEffect sync | ✓ WIRED | L63: getItem on mount; L76: setItem on effect |
| BuildsSection.tsx banner state | localStorage ninja.builds.banner_dismissed | onClick dismiss handler | ✓ WIRED | L70: getItem on mount; L210: setItem inline on onClick |
| BuildsSection.tsx displayed rows | API response rows where source !== 'registry' | useMemo client-side filter | ✓ WIRED | L134: `result.filter((b) => b.source !== "registry")` inside filteredBuilds useMemo |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|--------------------|--------|
| router.py::get_builds response | `results: list[dict]` | 3 live fetches (KV httpx GET + filesystem glob + registry httpx GET) | YES — real httpx calls with auth against localhost:8089, real pathlib iteration, real KV records with actual fields | ✓ FLOWING |
| BuildsSection.tsx `builds` state | `builds: BuildRecord[]` | fetch(`${gatewayUrl}/ui/builds`) at L83, setBuilds(data) at L92 | YES — API fetch populates state, useEffect watches buildListVersion for reactive refresh | ✓ FLOWING |
| BuildsSection.tsx `filteredBuilds` | useMemo output | Derived from `builds`, filter predicate strips registry rows | YES — real predicate execution, dep list includes filter | ✓ FLOWING |
| BuildsSection.tsx date column cell | `build.source === 'registry' ? '—' : formatDate(...)` ternary | `build.source` flows from API response | YES — server tags rows with real source values; UI renders correctly | ✓ FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| router.py syntax valid | `python3 -c "import ast; ast.parse(open('router.py').read())"` | exit 0 | ✓ PASS |
| test file syntax valid | `python3 -c "import ast; ast.parse(open('test_router_builds_source.py').read())"` | exit 0 | ✓ PASS |
| TypeScript compile clean | `cd ui-src && npx tsc --noEmit` | exit 0, no errors | ✓ PASS |
| Unit tests pass | `pytest test_router.py test_router_builds_source.py -v` | 24 passed in 1.91s | ✓ PASS |
| Phase 49 tests pass | `pytest test_router_builds_source.py -v` | 7 passed in 0.45s | ✓ PASS |
| Never-drop-registry contract | `grep -E 'ninja_only\|has_kv_record.*continue\|source_filter' router.py` | 0 matches (PASS) | ✓ PASS |
| Bundle contains new strings | `grep -c ninja.builds.filter bundle.js` | 1 | ✓ PASS |
| session.py unchanged | `git diff 9dc73a5..HEAD -- session.py` | empty | ✓ PASS |
| useWorkflowSSE.ts unchanged | `git log useWorkflowSSE.ts` since 49 start | no phase-49 commits | ✓ PASS |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| LIFE-03 | 49-01, 49-02 | Build list UI filter toggle + source field on every /ui/builds row | ✓ SATISFIED | 7 greps of LIFE-03 in router.py, 6 in BuildsSection.tsx, 1 in splunk.ts. Backend + frontend both implement contract. Client-side filter predicate at L134. |
| LIFE-08 | 49-01 | /ui/builds resolver: KV+filesystem primary, registry read-only | ✓ SATISFIED | 2 greps of LIFE-08 in router.py. Step A (KV) → Step B (filesystem) → Step C (registry) priority chain implemented at L812-983. Test #5 `test_priority_kv_over_filesystem_over_registry` asserts dedup + priority. |

Both requirements fully satisfied at code level. UI visual behavior is in human-verification items.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| agent-gateway/src/ui/router.py | — | (none detected) | — | No TODO, FIXME, placeholder, or coming-soon strings in phase 49 changes |
| agent-gateway/tests/test_router_builds_source.py | — | (none detected) | — | Clean test file |
| apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx | — | (none detected in phase 49 code) | — | No new stubs; pre-existing `placeholder` attrs on shadcn Input are baseline |
| apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts | — | (none detected) | — | Single-line interface extension |

No blocker, warning, or info-level anti-patterns introduced by this phase.

### Human Verification Required

10 items needing human testing — all tied to UI visual behavior, UX flows, or live-environment verification of the filter/banner/toggle system and Phase 43 reactive-refresh end-to-end. See frontmatter `human_verification` for the full list with expected behavior and rationale for each.

Key highlights:
1. **Banner appears on first load** — visual banner with "Showing ninja-built dashboards only." copy and dismiss button
2. **Segmented toggle visual state** — "Ninja built" highlighted, "All" unhighlighted on first visit
3. **Filter hides registry rows** — with filter=ninja, control_plane / splunk_health_command_center / foobar-foobar / kri-dashboard are NOT visible; clicking "All" reveals them
4. **Null-sentinel on Date column** — registry rows show "—" (never a Splunk timestamp)
5. **localStorage persistence** — filter state and banner dismissal persist across page reloads
6. **Empty-state copy is filter-aware** — "No ninja-built dashboards yet..." with Show all link when ninja filter is empty
7. **Phase 43 reactive pipeline** — new build appears within 2s of SSE complete event (end-to-end)
8. **Row count matches on-disk views** — filter=all shows ~18 rows matching `ls views/*.xml | wc -l`

### Gaps Summary

**No gaps found.** All 12 automated truths verified, all 5 artifacts present and substantive, all 6 key links wired, all data flows flowing, all spot-checks pass, both requirements (LIFE-03, LIFE-08) satisfied at code level, all regression guards (Phase 43, Phase 47, Phase 48) intact.

The 10 human-verification items are UX/visual/live-environment behaviors that cannot be validated programmatically — they are not gaps in the implementation but items requiring human sign-off before the phase goal can be declared fully achieved. The implementation is complete and correct; these checks confirm the visual/UX contract matches the spec.

### Regression Guard Summary

**Phase 43 (auto-deploy + reactive refresh) — HELD:**
- session.py: _auto_deploy_to_splunk=3, root:splunk=1, _reload=2 (all ≥ baseline); 0-line diff since phase 49 start
- useWorkflowSSE.ts: bumpBuildListVersion=4, call sites at L271 (deploy_complete) + L349 (error-with-outputs); 0-line diff since phase 49 start
- workflowStore.ts: untouched

**Phase 47 (lifecycle data-shape foundation) — HELD:**
- resolved_created_at=3, resolved_updated_at=3, Pitfall 3=3
- In-memory backfill preserved verbatim (both lines == 1 match)
- BuildRecord Pydantic model (save_build input) unchanged

**Phase 48 (hash-prefixed deterministic naming) — HELD:**
- hash_id_identity_mismatch=1, Step 1b: LIFE-05=1 (both inside save_build, untouched by this phase)
- /ui/run hash injection unchanged
- _generate_build_hash in session.py untouched

---

_Verified: 2026-04-22_
_Verifier: Claude (gsd-verifier)_

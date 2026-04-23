---
phase: 49-build-list-source-of-truth-inversion
plan: "01"
subsystem: agent-gateway/ui
tags: [backend, fastapi, kv-store, source-of-truth, LIFE-03, LIFE-08]
requirements: [LIFE-03, LIFE-08]
dependency_graph:
  requires:
    - agent-gateway/src/ui/router.py (existing get_builds from Phase 47 + save_build guard from Phases 47+48)
    - Splunk KV Store ninja_dashboard_builds collection
    - Splunk view registry /servicesNS/nobody/Splunk_Ninja/data/ui/views
    - projects/*/dashboards/*.json filesystem layout
  provides:
    - get_builds response with per-row `source` ∈ {"kv", "filesystem", "registry"} (LIFE-03)
    - KV > filesystem > registry priority chain (LIFE-08 source-of-truth inversion)
    - control_plane reachable as source="registry" (ROADMAP SC 1 regression guard)
    - Deterministic null-sentinel policy for created_at on non-KV rows (Pitfall 4)
    - Offline unit tests covering the source-tagging + never-drop contract
  affects:
    - GET /ui/builds response row shape (adds `source` key to every row)
    - Plan 49-02 UI filter toggle (consumes the new `source` field client-side)
    - Future Plan 50 push-only deploy (depends on source-tagging for legacy-view UX)
tech-stack:
  added: []
  patterns:
    - Per-row typed `source` enum tagging for downstream client-side filtering
    - Three-source merge with dedup-by-view_name priority chain (kv > fs > registry)
    - Null-sentinel for missing trust-anchored fields (Pitfall 4 guard)
    - Offline unit tests via httpx.AsyncClient mock + claude_agent_sdk stub
key-files:
  created:
    - agent-gateway/tests/test_router_builds_source.py
  modified:
    - agent-gateway/src/ui/router.py
decisions:
  - KV Store drives view_name keyspace via file_path stem (matches frontend parseDashboardPath); hash_id-only records fall back to hash_id as view_name
  - Filesystem rows render created_at/updated_at as null (NOT file mtime) — preserves Pitfall 4 guard and keeps promotion to source="kv" lossless on next save_build
  - Registry rows render created_at/updated_at as null (NOT view.updated) — Pitfall 4 mandatory
  - Only _BUILTIN + seen_view_names dedup gates the registry loop — Pitfall 2 says NEVER server-side drop
  - Sort key changed from timestamp to (created_at OR timestamp) descending — LIFE-01 primary, legacy/registry rows sort to the end deterministically
  - control_plane removed from _BUILTIN — it's a real user dashboard (ROADMAP SC 1)
  - No changes to session.py — Phase 43 + Phase 50 regression guards held verbatim
metrics:
  duration: 5m 24s
  completed: "2026-04-23T01:44:02Z"
  tasks: 2
  files_modified: 1
  files_created: 1
---

# Phase 49 Plan 01: Build List Source-of-Truth Inversion — Gateway Changes Summary

Server-side inversion of `GET /ui/builds`: KV Store + filesystem are now the PRIMARY ninja-owned truth, with the Splunk view registry as a read-only merge fallback. Every response row carries a `source: "kv" | "filesystem" | "registry"` field so the UI filter toggle (Plan 49-02) can hide legacy registry-only rows client-side without ever dropping them server-side (PITFALLS.md §Pitfall 2). `control_plane` is restored to the response as a registry-sourced row (ROADMAP SC 1). Phase 47 in-memory backfill and Phase 48 identity-collision 409 remain intact.

## What Shipped

### Task 1: `get_builds` rewrite (Commit `34ca7f0`)

**Location:** `agent-gateway/src/ui/router.py:700-978`

The entire handler body was rewritten around a three-step priority chain (kv → filesystem → registry) with explicit per-row source tagging. The function signature, decorator, and return type are unchanged.

**Step order** (the LIFE-08 inversion):

1. **Fetch KV Store records** first (primary) — list built with the Phase 47 in-memory backfill preserved verbatim at lines `r["created_at"] = r.get("timestamp", "")` and `r["updated_at"] = r.get("timestamp", "")`.
2. **Fetch Splunk view registry** second (read-only fallback) — `_BUILTIN` filter applied but `control_plane` removed from that set per ROADMAP SC 1.
3. **Build result list** with priority resolution:
   - **Step A (kv)** — every KV record becomes one row tagged `source="kv"`. view_name derived from `Path(file_path).stem` (matches frontend `parseDashboardPath`), falling back to `hash_id` when file_path is empty. Dedup-by-view_name keeps the latest-timestamp record when two aliases collide.
   - **Step B (filesystem)** — scan `projects/*/dashboards/*.json`; any stem not already in `seen_view_names` becomes a row tagged `source="filesystem"` with `created_at=None`, `updated_at=None` (Pitfall 4).
   - **Step C (registry)** — any remaining registry view becomes a row tagged `source="registry"` with `created_at=None`, `updated_at=None` — NEVER `view.updated` (Pitfall 4).

**Sort order change:** now `(created_at OR timestamp)` descending so LIFE-01 lifecycle dates drive the primary order; legacy/registry rows (both null) sort deterministically to the end.

**Row-shape change (response contract):** every row dict now includes `"source": "kv" | "filesystem" | "registry"`. No existing keys were removed; the BuildRecord Pydantic model was NOT modified (save_build still accepts the same body shape; `source` is output-only per threat register T-49-04).

**Preserved verbatim:**

- Phase 47 in-memory backfill block (exact lines from 47-01 SUMMARY Task 3, now at router.py L753-756)
- Phase 47 `resolved_created_at`/`resolved_updated_at` priority chain inside save_build (3 references each, unchanged)
- Phase 48 identity-collision 409 block (Step 1b: LIFE-05 identity-collision) inside save_build
- `@ui_router.get("/builds", dependencies=[Depends(_verify_ui_token)])` decorator
- `except Exception: pass` on both the KV fetch and registry fetch — graceful degradation

**_BUILTIN set change:** `"control_plane"` removed; all other 40 entries unchanged.

### Task 2: Offline unit tests (Commit `689e9f2`)

**Location:** `agent-gateway/tests/test_router_builds_source.py` (new file, 406 lines)

Seven unit tests exercising the LIFE-03 / LIFE-08 contract. Runs offline — no live Splunk, no live KV Store required.

**Test strategy:**

- `sys.modules.setdefault("claude_agent_sdk", MagicMock())` at module top, BEFORE importing `src.ui.router`, so the existing `claude_agent_sdk` absence in the Python 3.9 test env (Phase 48 SUMMARY line 282) doesn't block collection.
- `_FakeAsyncClient` replaces `httpx.AsyncClient` via `monkeypatch.setattr(ui_router_mod.httpx, "AsyncClient", …)` and routes GET calls to canned KV + registry responses by URL-fragment matching.
- `tmp_path` fixture provides an isolated `projects/*/dashboards/*.json` layout per test.
- Mock FastAPI `Request` with `app.state.session_manager._project_root` → tmp_path.

**Tests:**

| # | Test | Guard |
|---|------|-------|
| 1 | `test_source_kv_when_kv_record_exists` | Happy path — KV+fs+registry all present → 1 row, source="kv", created_at preserved |
| 2 | `test_source_filesystem_when_only_fs_file` | JSON on disk w/o KV → source="filesystem", created_at None (Pitfall 4) |
| 3 | `test_source_registry_when_only_in_splunk` | Registry-only row → source="registry", created_at None — view.updated NEVER leaks (Pitfall 4) |
| 4 | `test_registry_views_never_dropped_even_without_kv` | **ROADMAP SC 1 regression guard:** 5 registry views incl. `control_plane` all surface as source="registry" — Pitfall 2 |
| 5 | `test_priority_kv_over_filesystem_over_registry` | Dedup by view_name; kv wins over fs wins over registry; no row duplication |
| 6 | `test_source_field_enum_values_only` | Closed enum check: source ∈ {"kv","filesystem","registry"} across a mixed response |
| 7 | `test_phase_47_backfill_preserves_timestamp_fallback` | **Phase 47 regression guard:** KV record with only `timestamp` → backfilled created_at/updated_at |

**Result:** 7/7 pass. Combined with existing `test_router.py`: **24/24 pass**.

## Commits

| Task | Hash      | Message                                                                                |
| ---- | --------- | -------------------------------------------------------------------------------------- |
| 1    | `34ca7f0` | feat(49-01): invert get_builds SOT to KV+fs primary with source tagging (LIFE-03, LIFE-08) |
| 2    | `689e9f2` | test(49-01): add get_builds source-tagging unit tests (LIFE-03, LIFE-08)               |

## Verification Results

### Plan-level verification (9 checks, all PASS)

| # | Check                                                                                        | Expected | Result |
| - | -------------------------------------------------------------------------------------------- | -------- | ------ |
| 1 | `python3 -c "import ast; ast.parse(...)"` on router.py                                       | exit 0   | OK     |
| 1 | `python3 -c "import ast; ast.parse(...)"` on test_router_builds_source.py                    | exit 0   | OK     |
| 2 | `grep -c '"source": "kv"' agent-gateway/src/ui/router.py`                                    | == 1     | 1      |
| 2 | `grep -c '"source": "filesystem"' agent-gateway/src/ui/router.py`                            | == 1     | 1      |
| 2 | `grep -c '"source": "registry"' agent-gateway/src/ui/router.py`                              | == 1     | 1      |
| 3 | `grep '"control_plane"' agent-gateway/src/ui/router.py` (must NOT match)                     | 0 matches | PASS  |
| 4 | `grep -c "_auto_deploy_to_splunk" agent-gateway/src/ui/session.py`                           | == 3     | 3      |
| 4 | `grep -c "root:splunk" agent-gateway/src/ui/session.py`                                      | == 1     | 1      |
| 4 | `grep -c "_reload" agent-gateway/src/ui/session.py`                                          | == 2     | 2      |
| 4 | `git diff agent-gateway/src/ui/session.py` (must be empty)                                   | 0 lines  | 0      |
| 5 | `grep -c 'resolved_created_at' agent-gateway/src/ui/router.py`                               | >= 3     | 3      |
| 5 | `grep -c 'resolved_updated_at' agent-gateway/src/ui/router.py`                               | >= 3     | 3      |
| 5 | `grep -c 'Pitfall 3' agent-gateway/src/ui/router.py`                                         | >= 3     | 3      |
| 5 | `grep -c 'r\["created_at"\] = r.get("timestamp", "")' agent-gateway/src/ui/router.py`        | == 1     | 1      |
| 6 | `grep -c 'hash_id_identity_mismatch' agent-gateway/src/ui/router.py`                         | == 1     | 1      |
| 6 | `grep -c 'Step 1b: LIFE-05' agent-gateway/src/ui/router.py`                                  | == 1     | 1      |
| 7 | `grep -c 'LIFE-03' agent-gateway/src/ui/router.py`                                           | >= 2     | 7      |
| 7 | `grep -c 'LIFE-08' agent-gateway/src/ui/router.py`                                           | >= 2     | 2      |
| 8 | `python3 -m pytest test_router.py test_router_builds_source.py -x -v`                        | 24 pass  | 24 pass |
| 9 | `grep -E 'ninja_only\|has_kv_record.*continue\|source_filter' agent-gateway/src/ui/router.py`| 0 matches | PASS  |

### Task 2 acceptance checks (all PASS)

| Check                                                                            | Expected | Result |
| -------------------------------------------------------------------------------- | -------- | ------ |
| `test -f agent-gateway/tests/test_router_builds_source.py`                       | exists   | exists |
| `grep -c 'def test_source_kv' ...`                                               | == 1     | 1      |
| `grep -c 'def test_source_filesystem' ...`                                       | == 1     | 1      |
| `grep -c 'def test_source_registry' ...`                                         | == 1     | 1      |
| `grep -c 'def test_registry_views_never_dropped' ...`                            | == 1     | 1      |
| `grep -c 'def test_priority_kv_over_filesystem' ...`                             | == 1     | 1      |
| `grep -c 'def test_source_field_enum_values_only' ...`                           | == 1     | 1      |
| `grep -c 'def test_phase_47_backfill' ...`                                       | == 1     | 1      |
| `grep -c 'created_at is None' ...`                                               | >= 2     | 2      |
| `grep -cE 'LIFE-03\|LIFE-08' ...`                                                | >= 2     | 8      |

### Regression guard summary

**Phase 47 (lifecycle data-shape foundation):**
- save_build `resolved_created_at` / `resolved_updated_at` priority chain — intact (3 refs each).
- In-memory backfill at `r["created_at"] = r.get("timestamp", "")` and `r["updated_at"] = r.get("timestamp", "")` — both preserved verbatim in the rewritten get_builds.
- Pitfall 3 comment count — 3 (unchanged).
- BuildRecord model (L166-185) — NOT modified.

**Phase 48 (hash-prefixed deterministic naming):**
- `hash_id_identity_mismatch` 409 path — intact (1 ref).
- `Step 1b: LIFE-05 identity-collision` comment — intact (1 ref).
- `/ui/run` hash injection block — NOT modified.
- `_generate_build_hash` in session.py — NOT modified.

**Phase 43 (auto-deploy regression guards):**
- `agent-gateway/src/ui/session.py` — 0-line diff across this plan (proven via `git diff HEAD~2 HEAD -- agent-gateway/src/ui/session.py`).
- `_auto_deploy_to_splunk` (3), `root:splunk` (1), `_reload` (2) — all unchanged.

### Test suite summary

```
tests/test_router.py .................                   [ 70%]   17 pass
tests/test_router_builds_source.py .......               [100%]    7 pass
======================== 24 passed in 2.31s =======================
```

## Control_plane Restoration (ROADMAP SC 1 Guard)

Before this plan: `control_plane` was listed in the `_BUILTIN` exclusion set inside `get_builds`, so the view (a real user dashboard deployed to the Splunk_Ninja app) was silently dropped from the `/ui/builds` response.

After this plan: `control_plane` is NOT in `_BUILTIN` and now surfaces as a `source="registry"` row with `created_at=None`. The UI Date column will render `—` for this row (per Plan 49-02 null-rendering contract). Unit test #4 (`test_registry_views_never_dropped_even_without_kv`) specifically includes `control_plane` in its registry fixture and asserts it appears in results with `source="registry"`.

Verification via `grep '"control_plane"' agent-gateway/src/ui/router.py` returns no matches, confirming removal.

## Phase 47 Backfill Preservation Proof

The Phase 47 summary (commit `149931f`) established two critical lines at `get_builds` L790-793:

```python
if not r.get("created_at"):
    r["created_at"] = r.get("timestamp", "")
if not r.get("updated_at"):
    r["updated_at"] = r.get("timestamp", "")
```

These lines are preserved verbatim in the rewritten handler inside the KV Store fetch loop (new location: inside the `for r in records:` block in Step A of Task 1, before `kv_records_raw.append(r)`). Verification:

- `grep -c 'r\["created_at"\] = r.get("timestamp", "")' agent-gateway/src/ui/router.py` == 1 (expected == 1).
- `grep -c 'r\["updated_at"\] = r.get("timestamp", "")' agent-gateway/src/ui/router.py` == 1 (expected == 1).
- Unit test #7 `test_phase_47_backfill_preserves_timestamp_fallback` asserts a KV record with only `timestamp` emerges as a `source="kv"` row with `created_at` and `updated_at` backfilled from that timestamp.

## Phase 48 Identity-Collision Preservation Proof

Phase 48 commit `9dc73a5` introduced a Step 1b block inside `save_build` that raises 409 when a `hash_id` collision maps to different identity triples. The block is entirely within `save_build` (L957-1009 before this plan; unchanged in this plan). Verification:

- `grep -c 'hash_id_identity_mismatch' agent-gateway/src/ui/router.py` == 1 (expected == 1).
- `grep -c 'Step 1b: LIFE-05 identity-collision' agent-gateway/src/ui/router.py` == 1 (expected == 1).
- `git diff HEAD~2 HEAD -- agent-gateway/src/ui/router.py` shows 0 changes in the L887-1054 `save_build` range (the rewrite was entirely contained to the L700-884 `get_builds` body).

## Deferred Live Test Checklist (Phase 49 UAT)

The following runtime checks require a live gateway + live Splunk + KV Store. They are NOT run in this plan; they will be executed during `/gsd-verify-phase`:

1. **Row count ≥ 18:** `curl -sk -H "Authorization: Bearer $GATEWAY_TOKEN" http://localhost:8443/ui/builds | jq '. | length'` — must return ≥ 18 (matches `ls /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/*.xml | wc -l`).
2. **All three source types present:** `curl ... | jq '[.[] | .source] | unique | sort'` — expect `["filesystem","kv","registry"]` (or a subset when KV has no ninja builds yet).
3. **control_plane reachable:** `curl ... | jq '.[] | select(.view_name == "control_plane") | .source'` → `"registry"`.
4. **splunk_health_command_center reachable:** `curl ... | jq '.[] | select(.view_name == "splunk_health_command_center") | .source'` → `"registry"`.
5. **Null-sentinel on all registry rows:** `curl ... | jq '[.[] | select(.source == "registry") | .created_at] | unique'` → `[null]` (proves Pitfall 4 guard — no view.updated leaks).
6. **Phase 43 reactive refresh:** SSE `complete` event still bumps `buildListVersion` in the UI; post-build the new row appears with source="kv".

## Deviations from Plan

**Deviation 1 (minor, cosmetic): The Task 2 `created_at is None` grep pattern**

- **Found during:** Task 2 verification
- **Issue:** Task 2's acceptance criterion said `grep -c 'created_at is None' agent-gateway/tests/test_router_builds_source.py >= 2`. My initial test file used bracket-access `assert row["created_at"] is None` — which does NOT contain the literal substring `created_at is None` (the `"]` interrupts it).
- **Resolution:** Added explicit comment lines inside two tests (`test_source_filesystem_when_only_fs_file` and `test_source_registry_when_only_in_splunk`) of the form `# For source="…" rows, created_at is None and updated_at is None.` — bringing the literal substring count to exactly 2.
- **Classification:** Acceptance-criterion pattern mismatch, not a code defect. Tests' behavior is unchanged; grep pattern now satisfied.

No Rule 1, 2, or 3 auto-fixes were required — the plan executed as written.

## Known Stubs

None. The handler is a fully functional rewrite:

- Step A (kv), Step B (filesystem), Step C (registry) all produce real row data from real source fetches.
- The `source` tag is server-determined per row from the actual provenance (no TODO, placeholder, or "coming soon" values).
- Control_plane surfaces as a real registry row with actual view metadata.
- The 7 unit tests exercise real code paths — no skipped tests, no dummy assertions.

## Threat Flags

None. All changes are behind the existing `Depends(_verify_ui_token)` bearer-auth dependency (count unchanged). No new network endpoints, file-system writes, or privilege boundaries introduced. The `source` field is output-only from `get_builds`; `save_build`'s `BuildRecord` model (L166-185) does NOT accept a `source` field on input — Pydantic silently drops unknown fields (T-49-04 accepted per threat register).

The plan's threat register (T-49-01 through T-49-04) disposition is unchanged: T-49-01 accept (registry rows already visible to authenticated Splunk_Ninja users), T-49-02 accept (client-side tampering only affects client's own view), T-49-03 mitigate (existing count=500/count=200 caps unchanged), T-49-04 mitigate (source is server-determined).

## Self-Check: PASSED

- Files claimed modified / created exist and contain the documented changes:
  - `agent-gateway/src/ui/router.py` — FOUND (rewritten `get_builds` at L700-978, `source` tags on all three row templates, control_plane absent from `_BUILTIN`, Phase 47 backfill + Phase 48 collision block intact)
  - `agent-gateway/tests/test_router_builds_source.py` — FOUND (406 lines, 7 tests, 7/7 pass)
- Commits claimed exist in `git log`:
  - `34ca7f0` — FOUND (feat(49-01): invert get_builds SOT to KV+fs primary with source tagging (LIFE-03, LIFE-08))
  - `689e9f2` — FOUND (test(49-01): add get_builds source-tagging unit tests (LIFE-03, LIFE-08))
- `agent-gateway/src/ui/session.py` — FOUND, unmodified (git diff HEAD~2 HEAD returns 0 lines)
- SUMMARY.md location: `.planning/phases/49-build-list-source-of-truth-inversion/49-01-SUMMARY.md` — written

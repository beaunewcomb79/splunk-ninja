# Project Research Summary — v3.4 Dashboard Lifecycle & Polish Completion

**Project:** Splunk Ninja UI
**Domain:** Subsequent-milestone work on a shipped React + FastAPI + Splunk KV Store control plane
**Researched:** 2026-04-22
**Confidence:** HIGH (every finding verified against live in-tree code; one open design question on hash inputs)

## Executive Summary

v3.4 is a **lifecycle inversion** on top of the Phase 43 shipped system, plus a **v3.3 carryover cleanup** for the Create form and build-time polish. The key structural move is reversing the source of truth for the builds list — v3.3 treated the Splunk view registry as primary and KV Store as enrichment; v3.4 makes KV Store + filesystem the primary sources and removes reverse-sync from Splunk. Everything else (hash-prefixed naming, `created_at` persistence, cost column, POST /ui/projects, create-form fields, modal/bubble polish) is either additive or a small mechanical change. Research confirms **no new dependencies are needed** — the 8-char SHA256 hash generator, filesystem scan, KV upsert, reactive `buildListVersion` refetch, and `<table>` sort framework are all already in tree and load-bearing.

The recommended approach is a **phased, shippable-every-step sequence** that keeps the `buildListVersion` reactive pipeline and `_auto_deploy_to_splunk` push path untouched while inverting the read path and adding the new field. Data-shape additions come first (`created_at` model + upsert guard), then hash naming, then the `/ui/builds` read-path rewrite, then (and only then) the deletion of `_startup_sync`. Cost column, POST /ui/projects, create-form fields, and modal/bubble polish layer on as additive work in any order. The phase order for the lifecycle core is forced by causality; the carryover phases are independent.

The highest-leverage risks are **silent regressions**, not new bugs. Three mandatory "must not regress" constraints dominate: (1) Phase 43's reactive refresh path — `_auto_deploy_to_splunk` with perm-repair, `deploy_url` on `complete` event, `buildListVersion` bump on both success and error-with-outputs branches; (2) the quick-task UX cluster shipped in April — 3yz's `min-h-[calc(100vh-96px)]`, 4hx's auto-return and MetaRows, 5lq's `type="button"` + blurred-preview-below-pipeline layout + "NEVER ask the user to pick a theme" directive in `create.md`; (3) **legacy non-ninja view visibility** — `splunk_health_command_center`, `control_plane`, and 8+ other manually-deployed views currently in the list must not be dropped just because they lack KV records. Every plan that touches shared surface area must carry a grep-checklist in its header.

## Key Findings

### Recommended Stack

**No new dependencies.** Research rejected five commonly-suggested additions (`xxhash`, `uuid4`, `watchdog`, `alembic`/`marshmallow`, `@tanstack/react-table`) because each either fails a requirement, duplicates existing behavior, or adds weight without benefit at the current scale.

**Core technologies (all existing):**
- **Python `hashlib.sha256` (stdlib)** — `_generate_build_hash` already at `session.py:169-184`
- **Python `pathlib.Path.glob` (stdlib)** — already the fallback at `router.py:702-717`, becomes primary
- **httpx async client** — Splunk KV Store upsert, unchanged from Phase 43
- **Pydantic 2** — add `created_at: str = ""` to existing `BuildRecord`
- **React 19 + Zustand `buildListVersion`** — unchanged reactive refetch
- **Plain `<table>` + shadcn/ui** — cost column is ~5 LOC added to existing sort framework
- **base-ui Combobox** — use `onOpenChange`, NOT `onValueChange`, for close-on-select

### Expected Features

v3.4 splits into **6 new lifecycle features** (T1-T7) and **9 v3.3 carryover features** (T8-T13 mapping to SYNC/PROJ/FORM/UI IDs). 6 differentiators (D1-D6) deferred to v3.5+.

**Must have — new lifecycle:** persistent `created_at` (T1); separate updated timestamp (T2); ninja-built filter (T3 — via UI toggle, NOT API filter); deterministic hash-prefixed naming (T4); cost column in main table (T6); push-only deploy (T7).

**Must have — v3.3 carryover:** dropdown close-on-select (T8/PROJ-05); dashboard name input (T9/FORM-01-02); `--theme none` propagation (T10/FORM-03); POST /ui/projects + refresh + auto-select (T11/PROJ-01-04); chat bubble collision (T12/UI-02); question modal centering (T13/UI-03).

**Defer v3.5+:** rolling cost total (D1), version history drawer (D2), full content-hash (D3), rebuild-in-place (D6).

**Anti-features rejected:** retroactive rename of legacy views, two-way sync, auto-delete on KV removal, hash in display name, pre-validate against live Splunk registry, global "rebuild all" button.

### Architecture Approach

v3.4 **inverts the source of truth** for the builds list without introducing new frameworks. The shipped Phase 43 reactive-refresh pipeline stays unchanged; only the `/ui/builds` resolver changes. Auto-deploy remains in-session (from `_route_sdk_message` success AND error branches), just without the `_startup_sync` cold-boot backfill.

**Major components (existing, selectively modified):**
1. **`agent-gateway/src/ui/router.py`** — `get_builds` rewrites 3-source merge to 2-source; `save_build` gains read-modify-write guard for `created_at`; new `POST /ui/projects`
2. **`agent-gateway/src/ui/session.py`** — `_generate_build_hash` as-is; `_auto_deploy_to_splunk` untouched; hash propagation into `create.md` prompt is the one new wiring
3. **`agent-gateway/src/main.py`** — `_startup_sync` loses XML-deploy loop (keeps lookup CSV loop — deleting the whole function breaks dropdown population)
4. **Frontend state/hooks (unchanged)** — `buildListVersion`, SSE `complete`/`error`/`deploy_complete` handlers
5. **Frontend views (modified)** — `BuildsSection.tsx` (cost column + `created_at` source); `CreateWizard.tsx` (name input + `--theme none`); `AppCombobox.tsx` (POST /ui/projects wiring); `DashboardsView.tsx`/`QuestionForm.tsx` (portal-wrap modal); `PipelineDAG.tsx` (bubble collision)

### Critical Pitfalls

1. **Orphaning legitimate non-ninja views (Pitfall 2)** — Most dangerous misinterpretation of "ninja-built only filter". Currently 10+ deployed views lack KV records. If dropped silently, `splunk_health_command_center` (current default view) vanishes. **Fix:** Keep registry merge, add `source` field, filter in UI toggle — never in API.
2. **`created_at` wiped on upsert (Pitfall 3)** — KV upsert is full-document replace; frontend sends fresh timestamp each rebuild. **Fix:** `save_build` does GET-first, carries forward existing `created_at` on UPDATE path, stamps only on INSERT.
3. **Regressing quick-task UX cluster — 3yz/4hx/5lq (Pitfall 7)** — v3.4 touches exactly the files April quick-tasks fixed. **Fix:** Grep checklist in every plan header citing commits d95f23b, 1c2c265, 4e98d94, e873b96, 32eeb8d, 19d52a1.
4. **Push-only refactor removes auto-deploy (Pitfall 5)** — "Push-only" is ambiguous. **Fix:** Every plan claiming "push-only" must include explicit KEEP/REMOVE contract. REMOVE: `_startup_sync` XML loop. KEEP: `_auto_deploy_to_splunk`, perm-repair, `_reload`, `deploy_url` event.
5. **Hash-prefix collision on 8-char SHA256 (Pitfall 1)** — ~14% probability at 5K lifetime builds, silent KV overwrite. **Fix:** Pre-write GET collision check; if `_key` exists AND identity differs, lengthen or 409.

Runner-ups: Pitfall 4 (Splunk `updated` ≠ creation date — render `—` for legacy), Pitfall 6 (cost null → `—` sentinel), Pitfall 8 (POST /ui/projects path traversal), Pitfall 9 (base-ui combobox API), Pitfall 10 (modal must be portal-rendered).

## Implications for Roadmap

### Cross-Document Tension Resolved

STACK.md implicitly framed v3.4 as one milestone (no deps = one story). FEATURES.md suggested 6 feature groupings. ARCHITECTURE.md proposed 6 sequential build phases A-F. PITFALLS.md argued for grouping lifecycle separately from merge-simplification to keep high-risk changes atomic.

**Canonical answer: adopt the ARCHITECTURE.md 6-phase sequence (A-F), re-labeled as Phases 44-49.** First 4 phases are causally forced; last 2 are topically clean additive work.

### Phase 44: Lifecycle Data-Shape Foundation
**Rationale:** Must come first — SOT inversion reads `created_at`, which must exist in the write path first. No user-visible change.
**Delivers:** `BuildRecord.created_at` field; `save_build` read-modify-write guard; `useWorkflowSSE` includes `created_at` in saved record.
**Addresses:** T1, T2.
**Avoids pitfalls:** P3, P4.

### Phase 45: Hash-Prefixed Deterministic Naming
**Rationale:** Must precede SOT inversion so new builds are idempotent-by-hash before list depends on KV as authority.
**Delivers:** `<name>--<theme>--v<N>--<hash8>.xml`; hash computed server-side in `create_session`, passed to agent prompt; collision pre-write check.
**Addresses:** T4, T5.
**Avoids pitfalls:** P1, Anti-Pattern 1.
**OPEN DESIGN QUESTION:** Hash inputs — timestamp-based (fresh hash per rebuild, needs fallback-by-name guard) vs content-addressed (`name + theme + project + final_prompt`, stable across rebuilds, natural `created_at` preservation). **Recommend content-addressed.** **Roadmapper must decide.**

### Phase 46: Build List Source-of-Truth Inversion
**Rationale:** The risky, irreversible structural change. Safe now that Phase 44 and 45 have prepared the data.
**Delivers:** `get_builds` rewrite (KV-primary + filesystem-secondary); `BuildsSection` "Date" column uses `created_at ?? timestamp`; legacy views retained via `source` field.
**Addresses:** T3, T7 partial.
**Avoids pitfalls:** P2, Anti-Pattern 4.
**CRITICAL:** Plan must include legacy view count before/after grep to verify `splunk_health_command_center` et al. still reachable.

### Phase 47: Push-Only — Delete `_startup_sync` XML Loop
**Rationale:** Must come last among backend phases. Now safe because Phase 46 decoupled list from registry.
**Delivers:** `main.py` lifespan no longer force-pushes XMLs at boot; lookup CSV deploy loop preserved; `_auto_deploy_to_splunk` is sole XML write path.
**Addresses:** T7 complete.
**Avoids pitfalls:** P5, Anti-Pattern 2.
**Verification:** `grep -c _auto_deploy_to_splunk agent-gateway/src/ui/session.py` ≥ 3.

### Phase 48: Cost Visibility + v3.3 Carryover Backend
**Rationale:** Additive, low-risk. Can parallelize with 46-47 but linear ordering is easier to verify. Backend endpoint unblocks Phase 49 UI.
**Delivers:** Cost column in `BuildsSection` (3-way null comparator + `—` sentinel); `POST /ui/projects` with name sanitization.
**Addresses:** T6, T11, partial T9-T10 backing (create.md arg recognition).
**Avoids pitfalls:** P6, P8.

### Phase 49: Create Form + Build-Time UI Polish
**Rationale:** Pure frontend; depends on Phase 48 endpoint. Highest-regression-risk files — saved for last to let lifecycle work ship clean first.
**Delivers:** Dashboard name input; `--theme none` propagation; project list auto-refresh + auto-select; AppCombobox close-on-select; portal-wrapped centered question modal; refined bubble collision.
**Addresses:** T8, T9, T10, T11 frontend, T12, T13.
**Avoids pitfalls:** P9, P10, P7.
**CRITICAL:** Plan header MUST contain full grep checklist from PITFALLS.md "Looks Done But Isn't" section (3yz/4hx/5lq invariants).

### Phase Ordering Rationale

- **44 → 45 → 46 → 47 is causally forced.** Swapping any pair creates a broken intermediate state.
- **48 → 49 can shift** but single-threaded is easier to verify.
- **Phase 49 last** because highest regression risk per LOC — shared surface with April quick-tasks.
- **FEATURES.md "polish first" alternative rejected** — regression risk on 5lq running-state layout outweighs morale benefit.

### Research Flags

**Needs research during planning:**
- **Phase 45** — Hash input design (timestamp-based vs content-addressed). Use `/gsd-research-phase` to pin down, then update `create.md` arg-passing pattern.
- **Phase 46** — `source` field UX: toggle default state, first-load banner, legacy-view backfill strategy (Option A no-backfill / Option B one-shot script / Option C boot-time auto-backfill).
- **Phase 49** — Modal portal + theme propagation: verify base-ui primitive choice (Dialog vs Popover vs custom) and keyboard/focus semantics. Template exists in `BuildDetailPopup.tsx:86-106`.

**Standard patterns (skip research):**
- **Phase 44** — Pure Pydantic field addition + read-modify-write upsert. Pattern in ARCHITECTURE.md §A.
- **Phase 47** — Mechanical deletion with KEEP/REMOVE contract.
- **Phase 48** — Cost column follows existing `BuildsSection` sort + `formatCost` helper (~5 LOC).

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | All technologies verified in `package.json`, `pyproject.toml`, live code reads. No new deps required. |
| Features | HIGH | Table-stakes grounded in Grafana/Superset; anti-features rejected with rationale. LOW only on hash-length sweet spot. |
| Architecture | HIGH | Every file:function touchpoint verified in-tree with line numbers. Build order justified causally. |
| Pitfalls | HIGH | Grounded in Phase 43 lessons + live code reads. Quick-task commits cited for regression-guard greps. |

**Overall confidence:** HIGH

### Gaps to Address

- **Hash inputs** (Phase 45): content-addressed recommended, but roadmapper must decide during planning.
- **Legacy view backfill** (Phase 46): 3 options (no-backfill / one-shot script / auto-on-boot). Recommend Option A (no-backfill, render `—` for `created_at`) for minimum risk.
- **`--theme none` sentinel shape** (Phase 49): ThemePicker needs explicit `'none'` distinct from `null`. ARCHITECTURE.md flags this but doesn't pin the value.
- **Orphan cleanup UX** (Phase 46): surface as rows with `orphaned` flag (matches existing `needs_deploy` pattern) vs hide entirely. Recommend surfacing.
- **POST /ui/projects idempotency** (Phase 48): 409 on non-empty existing directory vs silent success. Recommend 409 per Pitfall 8.

## Sources

### Primary (HIGH confidence — verified code reads)
- `agent-gateway/src/ui/session.py` L164-767 — hash, regex, auto-deploy, SSE routing
- `agent-gateway/src/ui/router.py` L80-809 — BuildRecord, /ui/context, /ui/builds, save_build
- `agent-gateway/src/main.py` L141-302 — `_startup_sync`, lifespan
- `apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` — `buildListVersion`
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` L268-357 — SSE handlers, KV write
- `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts` L121-212 — BuildRecord, parseDashboardPath, saveBuildRecord
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx` — list, sort, reactive useEffect
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx` L31-161 — cost/duration/tokens formatters
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/AppCombobox.tsx` — dropdown, handleCreateApp
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/CreateWizard.tsx` L48-145 — args
- `apps_source/Splunk_Ninja/ui-src/src/components/pipeline/PipelineDAG.tsx` — bubble offset
- `.planning/phases/43-build-list-sync/43-RESEARCH.md` — Phase 43 pitfalls
- `.planning/quick/260422-3yz-*`, `260422-4hx-*`, `260422-5lq-*` SUMMARY.md — quick-task commits
- `CLAUDE.md` — project constraints, naming, reload rules

### Secondary (MEDIUM confidence — convention)
- Grafana dashboard HTTP API docs — `creationTimestamp` / `updatedTimestamp` separation
- Superset dashboard model — UUID + slug dual-identifier pattern
- shadcn/ui table guidance — plain table for simple sort/filter, TanStack only for complex

### Tertiary (LOW confidence)
- Hash length sweet spot (8 vs 12 chars) — no industry consensus; 8 chosen because already-implemented. 14% collision probability at 5K builds.
- Legacy view toggle default state — no comparable tool does this inversion; recommend default-on to avoid panic.

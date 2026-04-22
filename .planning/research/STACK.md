# Stack Research — v3.4 Dashboard Lifecycle & Polish Completion

**Domain:** React/Zustand frontend + FastAPI/httpx gateway + Splunk KV Store persistence
**Researched:** 2026-04-22
**Confidence:** HIGH

## Bottom Line

**No new dependencies required.** Every v3.4 capability — hash-prefixed naming, filesystem+KV-first builds list, `created_at` persistence, and cost-visible sortable table — is fully buildable with the existing stack. The hash function is already implemented (`session.py:_generate_build_hash`), filesystem scanning is already in `router.py:get_builds`, KV Store supports POST upserts with arbitrary new fields, and `BuildsSection.tsx` already has a working sort framework that just needs one extra `SortKey` value.

## Per-Capability Decisions

### 1. Hash-Prefixed Deterministic Naming

**Recommendation:** Keep `hashlib.sha256(...).hexdigest()[:8]` — Python stdlib, already implemented.

| Capability | Decision | Why |
|------------|----------|-----|
| Hash algorithm | `hashlib.sha256` truncated to 8 hex chars | Already implemented at `agent-gateway/src/ui/session.py:169-184` as `_generate_build_hash(dashboard_name, theme, timestamp)`. Frontend `parseDashboardPath` at `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts:178-184` already parses the 4th `--` segment as `hash`. The `_FILE_PATH_RE` regex at `session.py:166` documents the hash format is supported end-to-end. |
| Hash input | Change from `name:theme:timestamp` → `name:theme:project:final_prompt` (deterministic per logical build intent, not per build start) — OR keep timestamp if we want a fresh hash on every rebuild | Research question the planner must resolve — the user constraint says "deterministic short hash to prevent duplicates/collisions", which argues for content-addressed (intent-based) over time-based. Content-addressed lets reruns of identical prompts dedupe cleanly. Planner decision. |
| Hash length | 8 hex chars (32 bits, 1-in-4.3B collision) | Already in use; matches the existing regex and `parseDashboardPath` segment count. Do NOT extend to 12 — would require migrating all existing records and regex. |

**Alternatives rejected:**

- **xxhash** — Fast non-cryptographic hash. Rejected: requires `pip install xxhash`, adds a C extension, and provides zero benefit over stdlib sha256 for 8-char collision-resistance. Speed is irrelevant when we hash once per build (not per event).
- **uuid4** — Non-deterministic; fails the "deterministic" requirement outright. Two runs of the same prompt would produce different view names and not dedupe.
- **hashids** (reversible encoding) — Rejected: the hash is a deduplication key, not a lookup key. No benefit from reversibility.
- **Base62 encoding of sha256** — Saves 2 chars but breaks the existing `--` split parser and matches no existing tooling. Not worth the ripple.

### 2. Push-Only Builds List (No Reverse Sync from Splunk Views)

**Recommendation:** Keep `pathlib.Path.glob()` — Python stdlib, already in use.

| Capability | Decision | Why |
|------------|----------|-----|
| Filesystem scan | `pathlib.Path(projects_dir).iterdir()` + `(dash_dir).glob("*.json")` | Already the fallback path in `agent-gateway/src/ui/router.py:702-717`. In v3.4 it becomes the **primary** path (not fallback). Simple, stdlib, stable. |
| KV Store read | `httpx.AsyncClient` → `GET /servicesNS/nobody/Splunk_Ninja/storage/collections/data/ninja_dashboard_builds` | Already in use at `router.py:670-689`. No change — just remove the Splunk views REST call at `router.py:619-667` from the merge. |
| KV Store upsert | `httpx.AsyncClient` → `POST /storage/collections/data/<coll>/<hash_id>` (update-first, create-on-404) | Already the pattern for POST /ui/builds. `hash_id` is already the primary key. |
| Deploy trigger | Keep existing `_auto_deploy_to_splunk` in `session.py` — fires only after UI build completion | Already the only deploy path that matters. Delete `_startup_sync` in `agent-gateway/src/main.py:141-227` (the reverse-sync-from-Splunk cold-start backfill) since push-only makes it meaningless. |

**Alternatives rejected:**

- **`watchdog` (filesystem watcher)** — Would let the gateway react to JSON files appearing outside the UI pipeline. Rejected: v3.4 explicitly requires "no reverse sync" and "build list shows only dashboards created by `/dash:studio:create`". Reactive filesystem sync would violate this.
- **`aiofiles`** — Async filesystem reads. Rejected: `pathlib.glob` is fast enough for tens of project dirs × tens of JSON files (synchronous scan <10ms locally). Async FS IO adds complexity without a real latency win for this call site.

### 3. `created_at` Persistence in KV Store

**Recommendation:** Add `created_at: str` (ISO-8601) as a first-class field on the existing KV Store record. **No schema versioning library needed.**

| Capability | Decision | Why |
|------------|----------|-----|
| Timestamp format | `datetime.now(timezone.utc).isoformat()` — same as existing `timestamp` | Already the codebase convention at `session.py:80, 113, 398, 692`. Keep `timestamp` as "last updated" semantic, add `created_at` as "first created" semantic. |
| Write semantic | Set `created_at` on INSERT only; never overwrite on UPDATE | Implementation: on upsert, check if record exists first via GET; if 404, include `created_at = now`; if 200, omit `created_at` from payload and retain existing value. KV Store PATCH semantics replace the whole doc, so use a read-then-write pattern OR keep `created_at` in the payload with the old value. |
| Migration of existing records | One-shot Python snippet: for each existing record, set `created_at = timestamp` if unset. Run once on gateway startup or as an ad-hoc script in `scripts/`. | Only ~10-100 existing build records total across the dev instance. Idempotent (check-then-write). No library warranted for this scale. |
| Schema versioning library | **None — do not add.** | Libraries like `alembic` (SQL), `umongo`, `marshmallow-mongoengine` are for relational/document DBs with thousands of records and complex migrations. KV Store is a schemaless dict-of-dicts; adding a new optional field is a no-op at the storage layer. The "migration" is literally a 15-line backfill script. |

**Alternatives rejected:**

- **Pydantic versioned models** (`BuildRecordV1` → `BuildRecordV2`) — Rejected: Pydantic doesn't persist version tags; you'd have to add a `schema_version` field anyway, and then write migration code that's identical to the 15-line backfill. Zero added value over just-add-the-field.
- **`alembic`** — SQL migration tool. KV Store is not a SQL database.
- **Splunk KV Store collection schema definitions** (via `collections.conf` `field.*` declarations) — Optional in Splunk. Adding typed field declarations is a one-line conf change IF we want KV Store to index/type-check the field, but it's not required for storage. The KV Store will accept arbitrary JSON without schema declarations.

### 4. Cost Column in Build List Table

**Recommendation:** Extend existing `BuildsSection.tsx` sort state. **Do NOT add TanStack Table.**

| Capability | Decision | Why |
|------------|----------|-----|
| Sortable cost column | Add `'cost_usd'` to `SortKey` union at `BuildsSection.tsx:25`, add a `<th>` at line 249-256 with `onClick={() => handleSort('cost_usd')}`, extend the sort `useMemo` at line 131-142 with a numeric branch: `cmp = (a.cost_usd ?? 0) - (b.cost_usd ?? 0)` | BuildRecord already has `cost_usd?: number` (`splunk.ts:139`). The sort framework at `BuildsSection.tsx:88-145` already handles text (localeCompare) and numeric (parseInt) sorting. Adding a third case is ~5 LOC. |
| Cost formatter | Reuse `formatCost(usd?: number)` from `BuildDetailPopup.tsx:43-46` — extract to `apps_source/Splunk_Ninja/ui-src/src/lib/format.ts` | Already written and working in the detail popup. Extracting to shared lib avoids duplication. |
| Frontend table library | **None — do not add.** | `BuildsSection.tsx` uses plain `<table>` + `<thead>`/`<tbody>` + shadcn/ui `<Badge>`, `<Select>`, `<Input>`. The sort/filter logic is ~60 lines of clean React. Adding TanStack Table would replace working code with a ~14KB dependency + new mental model + ~100 lines of column config, all to add one column. |

**Alternatives rejected:**

- **TanStack Table (`@tanstack/react-table` v8)** — 14KB gzip, fully-featured (virtualization, column resizing, column pinning, grouping). Rejected: (a) the existing table is 329 lines including sort+filter+empty-state+action-buttons; TanStack adds configuration overhead with no virtualization benefit at ~100 builds max; (b) shadcn/ui's own table documentation recommends plain tables for simple sort/filter UIs and only suggests TanStack for complex grids. [Context7: `/shadcn-ui/ui` — "For complex data tables with sorting, filtering, pagination, use @tanstack/react-table. For simple tables, the plain Table component is sufficient."]
- **`react-table` v7** — Deprecated; the v8 rewrite is `@tanstack/react-table`. Don't use v7.
- **ag-grid** — Enterprise-grade data grid. Wildly over-specced for this use case; conflicts with shadcn/ui styling.
- **`react-virtualized` / `react-window`** — For virtualized long lists. Unneeded: build counts stay under ~100 for years.

## Existing Stack — Unchanged

**Backend (agent-gateway):**
| Technology | Version | Role in v3.4 |
|------------|---------|-------------|
| Python | 3.11 | Stdlib `hashlib.sha256` for hash; `pathlib.Path.glob` for filesystem scan; `datetime.now(timezone.utc).isoformat()` for `created_at` |
| FastAPI | 0.100+ | `/ui/builds` GET (rewrite), `/ui/builds` POST (add `created_at` field) |
| httpx | 0.25+ | Async Splunk KV Store upsert (existing pattern preserved) |
| Pydantic | 2.0+ | BuildRecord model — add optional `created_at: str \| None = None` |

**Frontend (ui-src):**
| Technology | Version | Role in v3.4 |
|------------|---------|-------------|
| React | 19.2.5 | Existing hooks; no new patterns |
| TypeScript | (inherited) | Extend `BuildRecord` interface at `lib/splunk.ts:123-142` with `created_at?: string` |
| Zustand | 5.0.12 | `buildListVersion` counter — no changes |
| shadcn/ui | 4.2.0 | `<Badge>`, `<Select>`, `<Input>` — unchanged; plain `<table>` stays |
| Tailwind CSS | v4 | Existing utility classes for new Cost column |
| lucide-react | 1.8.0 | Existing sort icons (`ArrowUp`, `ArrowDown`, `ArrowUpDown`) — unchanged |

## What NOT to Use

| Avoid | Why | Use Instead |
|-------|-----|-------------|
| `xxhash` (Python) | Extra C-extension dep for zero benefit over stdlib sha256 at 8-char truncation | `hashlib.sha256(...).hexdigest()[:8]` (already in use) |
| `uuid4` for dashboard naming | Non-deterministic; breaks the "prevent duplicates" requirement | Content-addressed sha256 of build intent |
| `watchdog` filesystem watcher | Would re-introduce reactive-from-filesystem behavior the milestone explicitly removes | Push-only: UI triggers write → gateway writes KV + filesystem → list reads both |
| `alembic` / `marshmallow` schema migration | Massive overkill for adding one optional field to a schemaless KV Store with <100 records | 15-line Python backfill: `if "created_at" not in rec: rec["created_at"] = rec["timestamp"]` |
| `@tanstack/react-table` | 14KB dep + config overhead to add one sortable column to a 329-line table that already has working sort | Extend `SortKey` union + add `<th>` + add case in sort `useMemo` (~5 LOC) |
| `react-virtualized` / `react-window` | Virtualization for long lists; irrelevant at <100 rows | Plain `<tbody>` render |
| `ag-grid` | Enterprise data grid; conflicts with shadcn/ui styling philosophy | Plain `<table>` + shadcn components |
| Swapping Zustand for Redux/Jotai | Zustand `buildListVersion` counter pattern works perfectly for reactive refetch | Keep Zustand |
| Dropping the `_FILE_PATH_RE` format | Would break `parseDashboardPath` + all filename-parsing across the UI | Extend existing `name--theme--v1--hash8.json` format |

## Integration Notes (for planner + phase researcher)

### Backend touch points

1. **`agent-gateway/src/ui/session.py`**
   - `_generate_build_hash()` at line 169 — **decide hash inputs**: if deterministic-per-intent, change signature from `(name, theme, timestamp)` to `(name, theme, project, final_prompt)`. If this change happens, all callers must be updated.
   - Build record upsert (search for `hash_id` writes around lines 692-752) — add `created_at` field on INSERT path only. Upsert logic must read existing record (GET by hash_id) before writing to preserve original `created_at`.
   - `_auto_deploy_to_splunk` at line 415 — unchanged for v3.4 (push-only is already the behavior; just remove `_startup_sync` from `main.py`).

2. **`agent-gateway/src/ui/router.py`**
   - `get_builds` at line 600 — **major rewrite**: remove the "Query Splunk view registry" block at lines 619-667 (that's the reverse sync). Primary source becomes KV Store + filesystem scan. The 3-source merge collapses to a 2-source merge.
   - Preserve the "ninja-only filter" by deriving every row from either KV Store (all have `hash_id`) or filesystem (only ninja-built JSON lives in `projects/*/dashboards/`). Views deployed outside `/dash:studio:create` have no JSON and no KV record → correctly excluded.
   - Expose `created_at` alongside `timestamp` in the response payload.

3. **`agent-gateway/src/main.py`**
   - Delete or stub `_startup_sync` at lines 141-227 — reverse sync is gone. Permission fix (chown/chmod) may still be needed at startup for existing broken XMLs, but that's now a one-shot repair, not a sync.

### Frontend touch points

1. **`apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts`**
   - `BuildRecord` interface at line 123 — add `created_at?: string`.
   - `parseDashboardPath` at line 158 — no changes (already handles the hash segment).

2. **`apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx`**
   - `SortKey` type at line 25 — add `| 'cost_usd'`.
   - Sort `useMemo` at line 131-142 — add `else if (sortKey === 'cost_usd') { cmp = (a.cost_usd ?? 0) - (b.cost_usd ?? 0) }` branch.
   - `<thead>` at line 230-258 — add `<th onClick={() => handleSort('cost_usd')}>Cost <SortIcon col="cost_usd" /></th>`.
   - `<tbody>` row at line 261-314 — add `<td>{formatCost(build.cost_usd)}</td>` cell.
   - Decide column position: after Date, before Project (matches BuildDetailPopup metadata order).

3. **`apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx`**
   - `formatCost` helper at line 43-46 — extract to `src/lib/format.ts` so BuildsSection can reuse. Or inline-duplicate (4 lines) if extraction is deferred.
   - Add `created_at` row in metadata grid at line 144-161: `<MetaRow label="Created">{formatDate(build.created_at || build.timestamp)}</MetaRow>` — shows first-created date distinctly from last-updated `timestamp`.

## Version Compatibility

| Component | Constraint | Confidence |
|-----------|-----------|------------|
| Python 3.11 `hashlib.sha256` | Stable since Python 2.5; truncation behavior identical across all Python versions | HIGH |
| `pathlib.Path.glob("*.json")` | Deterministic sort via `sorted()` wrapper (already in use at router.py:707) | HIGH |
| Splunk 9.4 KV Store POST `data/<coll>/<key>` | Returns 200 on update, 404 on missing — matches existing upsert pattern | HIGH (CLAUDE.md verified + 43-RESEARCH.md verified) |
| Splunk KV Store arbitrary JSON fields | Accepts arbitrary top-level string/number/bool/null without schema declaration in `collections.conf` | MEDIUM — works in practice (all existing BuildRecord fields added this way); if a future phase adds KV Store search/filter on `created_at`, a `collections.conf` `field.created_at = time` declaration may be needed for indexed queries |
| React 19 + TypeScript strict mode | `created_at?: string` is strict-mode clean; `cost_usd?: number` already works | HIGH |

## Sources

- `/opt/projects/splunk-ninja/agent-gateway/src/ui/session.py:169-184` — existing `_generate_build_hash(name, theme, timestamp)` returning 8-char sha256 [VERIFIED: codebase read]
- `/opt/projects/splunk-ninja/agent-gateway/src/ui/session.py:166` — `_FILE_PATH_RE` regex comment confirming hash format support [VERIFIED]
- `/opt/projects/splunk-ninja/agent-gateway/src/ui/router.py:600-769` — existing 3-source merge in `get_builds`, becoming 2-source in v3.4 [VERIFIED]
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts:123-187` — `BuildRecord` type and `parseDashboardPath` with hash segment support [VERIFIED]
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx:25, 88-145, 230-314` — existing sort framework accepting new SortKey + new column with ~5 LOC [VERIFIED]
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx:43-46, 160` — existing `formatCost` helper and cost MetaRow [VERIFIED]
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/package.json` — confirmed deps: React 19.2.5, Zustand 5.0.12, shadcn 4.2.0, framer-motion 12.38.0, lucide-react 1.8.0; `@tanstack/react-table` NOT present [VERIFIED]
- `/opt/projects/splunk-ninja/.planning/phases/43-build-list-sync/43-RESEARCH.md` — prior research confirming httpx + KV Store upsert pattern and `buildListVersion` reactive refetch [VERIFIED: file read]
- `/opt/projects/splunk-ninja/CLAUDE.md` — Output file naming convention `<name>--<theme>--v<N>` (v3.4 extends to `<name>--<theme>--v<N>--<hash>`) [VERIFIED: project instructions]
- Python stdlib docs — `hashlib.sha256().hexdigest()` deterministic, collision-resistant; `pathlib.Path.glob()` stable across 3.6+ [HIGH confidence — stdlib stability]

---
*Stack research for: v3.4 Dashboard Lifecycle & Polish Completion (additions to existing Splunk Ninja UI stack)*
*Researched: 2026-04-22*

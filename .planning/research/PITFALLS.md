# Pitfalls Research — v3.4 Dashboard Lifecycle & Polish Completion

**Domain:** FastAPI SSE gateway + Splunk REST integration + Zustand reactive UI + existing shipped system
**Researched:** 2026-04-22
**Confidence:** HIGH (grounded in live code reads of `router.py`, `session.py`, and prior-phase summaries)

---

## Carryover from Phase 43 (still applies to v3.4)

Before introducing new pitfalls, these Phase 43 lessons are LOAD-BEARING for v3.4 and must not be re-broken. Each prior pitfall number in parens references `.planning/phases/43-build-list-sync/43-RESEARCH.md`.

| Phase 43 pitfall | Why it still applies to v3.4 | v3.4 regression path |
|------------------|------------------------------|----------------------|
| P43.P1 — REST-deployed views land `root:root 600` | Any new deploy path (even if push-only) still hits Splunk REST; the perm-repair pass is mandatory | If someone "simplifies" `_auto_deploy_to_splunk` during the push-only refactor, removing the sudo chown/chmod block = HTTP 200 in REST, blank page in browser |
| P43.P2 — `complete` event fires before deploy finishes | v3.4 auto-deploy must remain `await`ed BEFORE `_enqueue_event(complete)`. Reactive refresh in P43.P2 is the happy path SYNC-02 covers | Removing the await ordering (e.g. fire-and-forget during "push-only" refactor) will show `needs_deploy: true` on the just-built row until the next refresh |
| P43.P3 — sudo timeout blocking the deploy path | All subprocess calls must stay `timeout=5, check=False` | Easy to copy-paste a new sudo call (e.g. for filesystem writes in POST /ui/projects) without the timeout guard |
| P43.P5 — `rootNode == "dashboard"` filter + `_BUILTIN` exclusion in `get_builds` | v3.4 changes the merge logic. If the new filter drops non-ninja views entirely, user loses access to `splunk_health_command_center`, `control_plane`, etc. (Splunk Ninja's own shell views) | See new Pitfall 2 below |
| P43.P7 — `completeSession` + error-with-outputs paths both bump `buildListVersion` | Removing either bump while refactoring the UI layer regresses SYNC-02 | See new Pitfall 7 below |

---

## Critical Pitfalls

### Pitfall 1: Hash-prefix collision from 8-char SHA256 truncation

**What goes wrong:**
Two builds with different `(name, theme, timestamp)` tuples produce the same 8-char hash prefix and silently overwrite each other in KV Store (upsert keyed by `hash_id`). Birthday-bound collision probability is ~1-in-77k for a single comparison (2^32 namespace, sqrt gives ~65k); at 5,000 lifetime builds across an instance the chance of at least one collision is ~14%. For one user running one instance this is negligible — but not zero, and collisions manifest as lost build history, not as errors.

**Why it happens:**
The current `_generate_build_hash()` in `session.py:169–184` takes `hashlib.sha256(f"{name}:{theme}:{timestamp}").hexdigest()[:8]`. 8 hex chars = 32 bits of entropy. If v3.4 starts using the hash as the authoritative uniqueness marker (instead of a display suffix), collisions become data loss.

**How to avoid:**
- Keep `hash_id` 8 chars for filename display (`name--theme--v1--a3f8b2c1.json` is readable).
- Do NOT use `hash_id` as the KV `_key` unless a collision check runs first: on upsert, if `_key=hash_id` already exists AND `(dashboard_name, theme, version)` differs from the existing record, lengthen to 12 chars or append a counter suffix.
- Phase 43's current code already keys KV by `hash_id` (session/router.py:784 `"_key": body.hash_id`). Audit this: if two builds with different prompts produce the same hash, the second overwrites the first with no warning. Add a pre-write GET to detect.

**Warning signs:**
- A user reports "my build from yesterday disappeared" and the hash in the filename matches a newer build's hash.
- KV Store record count < distinct filenames on disk.

**Phase to address:**
The plan that introduces the hash-prefixed filename convention. Add a `save_build` pre-write check in `router.py:773-809`: GET `_key=hash_id`, if exists and `(dashboard_name, theme, version) != existing`, either (a) lengthen the hash or (b) return a 409 so the builder regenerates with a new timestamp.

---

### Pitfall 2: Removing sync-from-registry orphans legitimate non-ninja views

**What goes wrong:**
The current `get_builds` in `router.py:599–769` primary-sources the Splunk view registry so any view deployed by *any* path (CLI `sudo cp`, manual REST, `/dash:studio:deploy`, pre-v3.4 ninja builds) is visible in the UI's Dashboards list. If v3.4 "simplifies" the merge by making KV Store primary (keyed by `hash_id`) and Splunk registry secondary, then:
- Legacy views deployed before v3.4 (no KV record) vanish from the list.
- Views deployed manually via `/dash:studio:deploy` (which goes through `router.py:396–489` and does NOT write a KV record) vanish.
- The 10+ currently-deployed views in `/opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/` that have no KV record (verified from git status: `control_plane.xml`, `dashboard-builder--modern-slate--v1.xml`, `splunk_health_command_center.xml`, etc.) disappear from the UI.

**Why it happens:**
"Push-only deploy" conflates two independent concerns: (a) no longer running the background `_startup_sync` cold-backfill, and (b) removing the registry-source merge. Only (a) is actually desired; (b) is a regression that hides legitimate user work.

**How to avoid:**
- **Hide, don't drop.** Keep the 3-source merge in `get_builds`. Add a `source` field per row: `"ninja_build"` (has KV record) vs `"manual"` (no KV record, registry-only). The UI can filter to `source == "ninja_build"` by default and expose a "Show all dashboards in app" toggle.
- Alternatively: archive non-ninja views into a `legacy_views` collapsed section of the list — visible but de-emphasized.
- NEVER `continue`/`filter_out` views lacking a KV record. The router.py:656–665 loop must keep emitting them.

**Warning signs:**
- After deploying v3.4, the dashboards list count drops from 18 (current live count) to some smaller number.
- `splunk_health_command_center` stops appearing in the UI list even though it's still the default view.
- User asks "where did my old dashboards go?"

**Phase to address:**
The plan that refactors `get_builds`. MANDATE: retain the filesystem + registry fallbacks; only CHANGE the rendering/sorting layer, not the inclusion logic.

---

### Pitfall 3: `created_at` wiped on upsert because KV is keyed by `hash_id`

**What goes wrong:**
User requested persisting a creation date on every build. Naive implementation: add `created_at` to the `BuildRecord` model and let the existing POST /ui/builds upsert write it. Problem: the record is *keyed by `hash_id`* (`_key: body.hash_id`), and Splunk KV Store upsert semantics = full-document replace, not field-level merge. So on rebuild, the *new* request body's `created_at` overwrites the original. Users see `created_at` jump forward every time they re-theme or re-run a build — exactly the bug they reported ("dates reset daily").

**Why it happens:**
Same hash_id → same `_key` → re-running a build that produces the identical `(name, theme, timestamp)` input (unlikely) OR any build where the frontend resends the same hash with a fresh `created_at` from `new Date().toISOString()` overwrites the record. More commonly: the builder code path sets `created_at = now()` every time, not just on first write.

**How to avoid:**
- **Upsert guard:** In `save_build` (`router.py:773-809`), before POSTing, GET the existing record by `_key`. If it exists, merge the new body with the existing `created_at` preserved: `record["created_at"] = existing.get("created_at") or now_iso()`. Only set `created_at = now_iso()` on the INSERT path (existing GET returned 404).
- **Rename what you actually mean:** Keep `timestamp` as "last updated" and introduce `created_at` as "first seen". Two distinct fields. Frontend reads `created_at` for the "Created" column, `timestamp` for sort order.
- Do NOT rely on Splunk's `_user` or `_time` metadata — those are record-lifecycle fields, not build-creation fields, and Splunk rewrites them on upsert too.

**Warning signs:**
- A user re-themes a dashboard from yesterday and the "Created" column now shows today's date.
- The "Splunk view updated" column (which Splunk auto-bumps on `_reload` — see Pitfall 4) and the KV "created_at" column both show today for old builds.

**Phase to address:**
The plan that adds the creation_date field. Add an integration test: POST /ui/builds with `hash_id=X` twice, 1 second apart. GET /ui/builds should show `created_at` equal to the first POST's timestamp, not the second. Also add a migration: on first v3.4 boot, backfill `created_at` from `timestamp` for records that have no `created_at` field (see Recovery Strategies).

---

### Pitfall 4: Splunk view `updated` field is not a creation date

**What goes wrong:**
The current `get_builds` falls back to Splunk's registry `updated` field when there's no KV record (`router.py:751: "timestamp": kv.get("timestamp", view.get("updated", ""))`). Splunk rewrites `updated` every time `_reload` runs on the views collection. Phase 43's `_auto_deploy_to_splunk` calls `/data/ui/views/_reload` after every build, and `_startup_sync` used to call it at every gateway boot. So `updated` resets daily (user's observed symptom) and is useless as a creation indicator.

**Why it happens:**
Splunk's EAI metadata tracks config-object mtime, not dashboard authorship intent. The field was an acceptable fallback when the list was transient, but for a persistent "Created" column it's structurally wrong.

**How to avoid:**
- For rows WITH a KV record, always prefer `kv.created_at` (new field) over `view.updated`.
- For rows WITHOUT a KV record (legacy/manual), show `"—"` or `"unknown"` in the Created column — never show the Splunk `updated` timestamp labelled as "Created". Use a distinct column header or explicit fallback copy.
- Alternative for legacy views: read the file mtime of `/opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/<name>.xml` — file creation-time via `stat().st_ctime`. More stable than `updated`, though still not a perfect proxy for intent.

**Warning signs:**
- After deploying a fix for Pitfall 3, ninja-built rows show stable `created_at` but legacy rows still "reset daily".
- User inspects a legacy row's tooltip and sees the same date as another legacy row edited recently.

**Phase to address:**
Same plan as Pitfall 3. When fixing the creation-date logic for ninja rows, also handle the legacy-row fallback explicitly — don't quietly inherit the old `updated` fallback.

---

### Pitfall 5: Push-only refactor accidentally removes the SYNC-01 perm-repair

**What goes wrong:**
The milestone context says "push-only deploy" — stop the reactive sync. Someone reads that as "`_auto_deploy_to_splunk` is redundant, we have `/ui/deploy`" and deletes the in-session auto-deploy in `_route_sdk_message`. Every Phase 43 acceptance criterion regresses: SYNC-01 (auto-deploy + perm repair + reload) stops running, SYNC-02 (2-second list appearance) breaks because `deploy_url` is never emitted on the `complete` event, SYNC-03 merge still works but the row shows `needs_deploy: true` forever.

**Why it happens:**
"Push-only" is ambiguous. It probably means "stop the `_startup_sync` background pass" (which was Phase 43's cold-backfill, still live in `main.py:141–227` per prior research). It does NOT mean "stop auto-deploy on build completion" — that's the core of SYNC-01.

**How to avoid:**
- **Lock in the required surface area:** in the plan introducing "push-only", explicitly call out what IS and IS NOT removed:
  - REMOVE: `_startup_sync` call from FastAPI lifespan (or keep but neuter).
  - KEEP: `_auto_deploy_to_splunk` in `_route_sdk_message` (both success and error branches — P43.P7).
  - KEEP: perm-repair (chown/chmod) + `_reload` in `_auto_deploy_to_splunk`.
  - KEEP: `deploy_url` field on `complete` event + frontend bump wiring.
- Add a phase verification step that runs a real build via `POST /ui/run` and greps the resulting XML's stat on disk for `root:splunk 644`.

**Warning signs:**
- First post-v3.4 build shows `needs_deploy: true` in the list for its own row.
- `grep -c "_auto_deploy_to_splunk" agent-gateway/src/ui/session.py` returns 0.
- `ls -la /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/<new-dash>.xml` shows `root:root 600`.

**Phase to address:**
The plan that implements "push-only deploy". Include a contract checklist in the plan header: "This plan MUST NOT modify `_auto_deploy_to_splunk` signature or call sites in `_route_sdk_message`. It MAY modify FastAPI lifespan to drop `_startup_sync`."

---

### Pitfall 6: `cost_usd: null` rendering as "undefined" or breaking sort

**What goes wrong:**
Cost column added to the table. Some rows have `cost_usd` (ninja builds with a model in 4hx's new MetaRows), some don't (legacy views, manually deployed dashboards, pre-KV-schema builds). Three symptom classes:
1. `null.toFixed(2)` throws — crashes the row render.
2. Column renders literally `"undefined"` or `"null"` — looks broken to the user.
3. `cost_usd ?? 0` sorts all missing rows as $0.00 — visually pretends free dashboards cost zero, indistinguishable from `cost_usd: 0` (e.g., a cache-hit build).

**Why it happens:**
TypeScript's `BuildRecord` type (see `router.py:106: cost_usd: float | None = None`) marks it optional, but the React sort/render layer doesn't always check. 4hx's existing MetaRow guard (`build.cost_usd != null`) handles the popup — but if the new TABLE column column-definition copies a render function from elsewhere, the guard may be missing.

**How to avoid:**
- Render helper: reuse the EXACT `formatCost` helper from `BuildDetailPopup.tsx` (inlined in 4hx). For table cells, wrap in an explicit missing-value sentinel: `build.cost_usd == null ? <span className="text-text-muted">—</span> : formatCost(build.cost_usd)`.
- Sort comparator: treat `null` as a distinct bucket, not `0`. Three-way comparator: `(a, b) => a.cost == null ? (b.cost == null ? 0 : 1) : (b.cost == null ? -1 : a.cost - b.cost)` — missing values sort to the end regardless of direction.
- Consider aria-labels: screen readers read `—` as "dash" — better to add `aria-label="no cost data"` on the sentinel.

**Warning signs:**
- Console error: `Cannot read properties of null (reading 'toFixed')`.
- Column shows `$0.00` for every row including ones you know cost real money.
- `undefined` or `NaN` flashing in the column during initial fetch.

**Phase to address:**
The plan adding the cost column. Add a visual test: POST three synthetic builds (cost=null, cost=0, cost=1.23) and screenshot the column.

---

### Pitfall 7: Regressing the quick-task UX cluster (3yz, 4hx, 5lq)

**What goes wrong:**
v3.4 touches `DashboardsView.tsx` (auto-return, running-state wrapper), `BuildDetailPopup.tsx` (stats rows), `ThemeCarousel.tsx` (buttons), and `.claude/commands/dash/studio/create.md` (no theme re-prompt). These are EXACTLY the files that 3yz, 4hx, and 5lq shipped fixes into during April. Specific regressions to watch for:

- **3yz regression (QuestionForm clipping):** Running-state wrapper's `min-h-[calc(100vh-96px)]` + `relative` conditional on `pageState === 'running'`. If v3.4 adds a different conditional (e.g. different layout for "running + has-partial-output") and overwrites the className, mid-build questions get clipped to ~380px again.
- **4hx regression (auto-return):** The `useEffect(() => { if (phase === 'complete') { reset(); setSelectedCommand(null); setPageState('grid') } }, [phase, reset])` effect must NOT be removed or guarded by new state. If the new "persisted creation_date" flow wants to show a summary before auto-return, it needs to be a new state (`pageState === 'complete-summary'`) with its own transition — don't hack it into the existing effect.
- **5lq regression part A (ThemeCarousel buttons):** If v3.4 replaces ThemeCarousel with a different component OR restructures the parent form, buttons without `type="button"` will re-submit the form and dismiss the question.
- **5lq regression part B (blurred preview below pipeline):** If the new running-state layout reverts to the old `absolute inset-0 z-20` overlay + backdrop pattern, preview competes visually with the interactive content.
- **5lq regression part C (no theme re-prompt):** If v3.4 rewrites `create.md` section 2c and doesn't preserve the "NEVER ask the user to pick a theme" directive, mid-build agent questions come back.

**Why it happens:**
Files are shared surface area. Quick-task fixes land in bundle.js as small patches; v3.4 might rebuild from a stale mental model of those files.

**How to avoid:**
- Before any v3.4 plan modifies these files, re-read the respective quick-task SUMMARY.md from `.planning/quick/260422-*-SUMMARY.md`.
- In each plan header, cite the quick-task commits that MUST remain in git log:
  - 3yz: `d95f23b`
  - 4hx: `f2bf5cd`, `db95749`, `ed5fc9a`, `1c2c265`
  - 5lq: `4e98d94`, `e873b96`, `32eeb8d`, `19d52a1`
- Add a `npx tsc --noEmit` + `grep -c 'min-h-\[calc(100vh-96px)\]' DashboardsView.tsx` + `grep -c 'type="button"' ThemeCarousel.tsx` + `grep -c 'NEVER ask the user to pick a theme' .claude/commands/dash/studio/create.md` run to the plan's acceptance criteria.
- After rebuilding bundle.js: `grep -c min-h-\\[calc\\(100vh-96px\\)\\] bundle.js` should still be ≥1, same for `bumpBuildListVersion`, `buildListVersion`.

**Warning signs:**
- Running-state QuestionForm looks cramped / has internal scrollbar (3yz regression).
- After build completion, user stays on the overlay with a summary card (4hx regression).
- Clicking carousel arrows mid-build dismisses the question (5lq-A regression).
- Agent asks "What theme would you like?" during a build (5lq-C regression).

**Phase to address:**
Every v3.4 plan that touches the above files. Each plan header must carry a "DO NOT REGRESS" block with the specific greps above.

---

### Pitfall 8: POST /ui/projects filesystem writes on gateway host (v3.3 carryover)

**What goes wrong:**
New endpoint creates `projects/<new-name>/dashboards/` directory. Gateway runs as `ec2-user` on the Splunk host, where `/opt/projects/splunk-ninja/projects/` is writable. But:
- In a multi-host deployment (milestone context says "Gateway API and Splunk app may run on different servers") the gateway host's filesystem is NOT the Splunk host's — so the builder agent, which reads from `manager._project_root`, can't see the newly-created dir because the agent runs in the gateway context, which IS on the gateway host. OK here, but fragile.
- Directory name sanitization: user POSTs `name: "../etc/passwd"` → traversal. The existing `/ui/deploy` handler has a `startswith("projects/") and endswith(".json")` guard (router.py:416); POST /ui/projects needs similar sanitization on the name.
- SELinux / umask edge cases: new directory might land with wrong perms (755 vs 775), preventing the agent from writing into it later.

**Why it happens:**
Web endpoints that write to the filesystem inherit the security model of the process, which is wider than intended. "Projects" feels harmless — it's just a directory — until the name is attacker-controlled.

**How to avoid:**
- Sanitize: regex-match name against `^[a-zA-Z0-9_-]{1,64}$`. Reject anything else with 400.
- Use `pathlib.Path(project_root) / "projects" / sanitized_name` and verify the resolved path is still under `project_root` via `.resolve().is_relative_to(project_root.resolve())` (Python 3.9+).
- Create with explicit mode: `path.mkdir(parents=True, exist_ok=True, mode=0o775)`. Call `chmod` explicitly if umask strips group write.
- Check for pre-existing directory with same name — if non-empty, return 409 (don't quietly merge into someone else's workspace).

**Warning signs:**
- User types a project name with special chars and the endpoint returns 500 (mkdir failure) rather than 400 (validation).
- The agent fails on first build into a new project with "permission denied" on `dashboards/`.

**Phase to address:**
The plan adding POST /ui/projects. Include a parametrized test with adversarial names (`../foo`, `/etc/passwd`, `foo\0bar`, `foo/../bar`, `.`, `..`, empty, 1000 chars).

---

### Pitfall 9: AppCombobox close-on-select regressing `@base-ui/react` focus management

**What goes wrong:**
`@base-ui/react` combobox has a subtle API: `onValueChange` fires during typing AND on selection. If v3.4 adds an `onValueChange={(v) => { setValue(v); close() }}` to force close-on-select, it will also close the dropdown mid-type (user types "s", dropdown closes before they finish typing "splunk"). The opposite mistake — using `onClose` without restoring focus — leaves the focus ring floating.

**Why it happens:**
base-ui's controlled combobox intentionally separates "value changed" from "user committed to a value". The right hook is usually `onOpenChange` + item-level onSelect, not onValueChange.

**How to avoid:**
- Use the `Combobox.Item`'s built-in select handling + `Combobox.Popup`'s `open` / `onOpenChange` — don't force-close imperatively.
- If the library version really lacks close-on-select, wrap in an explicit state machine: `onItemSelect={(v) => { setValue(v); setOpen(false) }}` on a stable handler, never inside render.
- After close, call `inputRef.current?.blur()` explicitly so the next tab-to-combobox re-opens cleanly.
- Test keyboard-only flow: Tab, ArrowDown, Enter should select + close without requiring mouse.

**Warning signs:**
- Dropdown closes after typing each character.
- After selection, focus ring lingers on a phantom combobox element.
- Tabbing into the field the second time does not re-open the popup.

**Phase to address:**
The plan touching AppCombobox. Include an explicit keyboard-only test in acceptance criteria.

---

### Pitfall 10: Chat bubble / PipelineDAG collision regressing 5lq's blurred-preview layout

**What goes wrong:**
The running-state layout shipped by 5lq places `ConstructionPreview` (blurred) BELOW the pipeline+question stack in normal document flow. If v3.4 adds a chat bubble for agent questions (the milestone's "agent question modal" item), where it renders matters:
- If modal is `position: fixed` over the viewport: likely fine, but must not be clipped by 3yz's `min-h-[calc(100vh-96px)]` or by ancestor `overflow: hidden`.
- If modal is inline within the running overlay: it pushes the blurred preview further down, increasing page scroll, and potentially overlaps with `PipelineDAG` in mid-build moments when both are visible.
- If modal uses a React portal (e.g. Radix Dialog, base-ui Dialog): it renders at `<body>` level and ignores the `DashboardsView` tree — safer, but then it doesn't inherit Splunk Ninja's theme / CSS vars unless the portal root is themed.

**Why it happens:**
Overlay layouts compound: 3yz gave the running wrapper viewport min-height; 5lq moved the blurred preview into the flow. A new modal layer needs to know both constraints and not blindly re-introduce an `absolute inset-0 z-20` overlay.

**How to avoid:**
- Modal should be portal-rendered (base-ui Dialog or equivalent), NOT inline in DashboardsView running branch.
- Theme portal root explicitly: render into a `<div id="ninja-portal" data-theme="dark">` at body root.
- Test the layering: run a build, get a mid-build question, screenshot — pipeline+form should be fully visible, blurred preview below, modal centered in viewport.

**Warning signs:**
- Modal appears but is clipped at the top because parent has `overflow-y: auto`.
- Modal background ignores dark theme (white bg in a dark app).
- Clicking outside the modal dismisses the form AND scrolls the page (event propagation escape).

**Phase to address:**
The plan for agent question modal (v3.3 carryover). Acceptance criteria: screenshot of mid-build question with blurred preview visible behind, modal centered.

---

## Technical Debt Patterns

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Use `hash_id` as the KV `_key` without pre-write collision check | One fewer REST call per save | Silent data loss on hash collision (14% chance at 5K builds) | Only acceptable until total builds per user > 1K |
| Filter `get_builds` by `has_kv_record` to "clean up the list" | Hides unfamiliar legacy views from a busy UI | User permanently loses their pre-v3.4 work unless they know to toggle | NEVER — hide with UI toggle, don't filter in the API |
| `created_at = now()` in frontend instead of backend on first save | Simpler wiring | Time-zone drift, clock-skew across browsers, easy to re-send on rebuild | NEVER — creation_date is authoritative server-side |
| `cost_usd ?? 0` in sort comparator | One-liner | Visually conflates "unknown cost" with "free", ruins sort semantics | NEVER — use 3-way comparator with null-to-end |
| Inline `useEffect(() => { fetch() }, [...])` in BuildsSection without cleanup | No abort-on-unmount complexity | Race condition: rapid `buildListVersion` bumps return in reverse order, stale data clobbers fresh | Only acceptable when fetch is <100ms AND bumps are debounced |
| "Delete `_startup_sync`" to implement push-only | Removes one subsystem | Cold-boot views that existed pre-v3.4 may be in `root:root 600` state until next per-build deploy fixes them | Acceptable if there's a one-shot manual-trigger endpoint to batch-repair |

---

## Integration Gotchas

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| Splunk KV Store upsert | Assume field-level merge — write partial bodies | Full-document replace. Always GET first if preserving fields (Pitfall 3). |
| Splunk REST views `_reload` | Skip after REST upsert (file already written, right?) | REST upsert creates the file but does not re-register with splunkd's in-memory view cache until `_reload` or restart. Always call. |
| Splunk view registry `updated` field | Use as authoritative modification time | Splunk bumps it on `_reload`, which happens after every deploy + on gateway startup. Use KV `timestamp` / new `created_at` instead (Pitfall 4). |
| `sudo` from async FastAPI handler | `subprocess.run(["sudo", ...])` without timeout | `timeout=5, check=False, capture_output=True`. Never block event loop on sudo (P43.P3). |
| `@base-ui/react` Combobox | Use `onValueChange` for close-on-select | Use item-level select + `onOpenChange` — `onValueChange` also fires on typing (Pitfall 9). |
| FastAPI endpoint writing filesystem | Trust `body.name` as directory path | Sanitize with regex + `Path.resolve().is_relative_to(root)` (Pitfall 8). |
| SSE reconnect with Last-Event-ID | Assume frontend resumes from buffer automatically | `router.py:325–331` already handles this — don't break the replay by changing event_counter semantics. |
| React useEffect with async fetch | No AbortController on re-run | Reactive bumps can arrive faster than fetches; older responses overwrite newer data. |

---

## Performance Traps

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| Pre-write GET on every KV upsert (to guard created_at) | +1 REST roundtrip per save (~50-100ms) | Cache the `created_at` in memory keyed by `hash_id`; only GET on cache miss | Break-even at ~10 upserts/min; not a concern at current usage |
| `get_builds` scans `projects/**/dashboards/*.json` on every request | Slow list load as projects accumulate | Already linear in file count — fine up to ~500 JSONs. Cache with TTL if >5K | Breaks at ~5K dashboards OR remote-mounted project dir |
| Reactive `buildListVersion` bump → full `/ui/builds` refetch | Full round-trip even for single-row change | Acceptable for now; optimize with ETag or If-Modified-Since later | Breaks when list has >200 entries (Splunk side) |
| Fetching KV Store + Splunk views + filesystem serially | 3 sequential awaits ≈ 150-300ms | `asyncio.gather(views_task, kv_task)` — already NOT done in router.py:619-689. Parallelize on next touch. | Breaks UX threshold at 500ms |
| Sort comparator calling `.toLowerCase()` per comparison | Measurable on 500+ rows | Memoize key extraction | Breaks at ~2K rows |

---

## Security Mistakes

| Mistake | Risk | Prevention |
|---------|------|------------|
| POST /ui/projects without name sanitization | Path traversal → write outside `projects/` | Regex `^[a-zA-Z0-9_-]{1,64}$` + resolve-and-check ancestry (Pitfall 8) |
| Accepting `file_path` from client on build save | Frontend can claim any file path, poisoning the merge | Server derives `file_path` from `hash_id` + naming convention; reject client-provided values that don't match |
| Not auth'ing POST /ui/projects like other /ui endpoints | Unauth'd directory creation | Apply `Depends(_verify_ui_token)` — same pattern as existing endpoints |
| Shell-escape bugs in sudo calls | Arbitrary command execution | Pass argv list, never shell string. `subprocess.run([...], shell=False)` — current code is correct, don't change it |
| Upsert on hash_id without checking caller identity | Build A's user overwrites Build B's record via collision | D-36 `splunk_user` field exists on SessionInfo; include on save, reject cross-user overwrites in collision case |

---

## UX Pitfalls

| Pitfall | User Impact | Better Approach |
|---------|-------------|-----------------|
| Cost column shows "$0.00" for missing data | User assumes build was free | `—` sentinel + tooltip "cost data not recorded" (Pitfall 6) |
| Removing legacy views from the list silently | User thinks their work was deleted | Hide with UI filter, default off; show banner on first v3.4 load |
| "Created" date resets on re-theme | User can't trust any timestamp in the UI | Two fields: `created_at` (stable) + `updated_at` (mutable) — show whichever the user asked for (Pitfall 3) |
| Mid-build question modal pushes blurred preview off-screen | User loses spatial anchor | Portal + centered modal, don't touch underlying layout (Pitfall 10) |
| AppCombobox closes while user is still typing | Frustrating, needs to re-open | Use `onOpenChange` at commit, not on every `onValueChange` (Pitfall 9) |
| After v3.4, user's `splunk_health_command_center` (default view) vanishes from list | Panic, "did upgrade delete my app?" | Retain 3-source merge; show with source="manual" tag (Pitfall 2) |

---

## "Looks Done But Isn't" Checklist

- [ ] **Hash-prefix naming:** Verify pre-write GET collision check exists and is tested with colliding hashes.
- [ ] **Push-only deploy:** Verify `_auto_deploy_to_splunk` is STILL called in `_route_sdk_message` (both success and error branches) — `grep -c _auto_deploy_to_splunk agent-gateway/src/ui/session.py` >= 3.
- [ ] **Permission repair:** Verify chown + chmod + `_reload` still run after REST upsert — `grep -c "root:splunk" agent-gateway/src/ui/session.py` >= 1, `grep -c "_reload" agent-gateway/src/ui/session.py` >= 1.
- [ ] **created_at preservation:** POST /ui/builds with same `hash_id` twice, GET /ui/builds, verify `created_at` matches the FIRST POST's timestamp.
- [ ] **Legacy view visibility:** Confirm the currently-deployed 10+ non-ninja views (control_plane, splunk_health_command_center, etc.) still appear in GET /ui/builds after v3.4.
- [ ] **Cost column null handling:** Render rows with `cost_usd: null`, `cost_usd: 0`, `cost_usd: 1.23` — verify visual distinction.
- [ ] **3yz preserved:** `grep -c 'min-h-\[calc(100vh-96px)\]' DashboardsView.tsx` >= 1.
- [ ] **4hx preserved:** `grep -c "phase === 'complete'" DashboardsView.tsx` >= 1 AND `grep -c BuildStatsCard apps_source/Splunk_Ninja/ui-src/src/` == 0.
- [ ] **5lq preserved:** `grep -c 'type="button"' ThemeCarousel.tsx` == 3, `grep -c 'NEVER ask the user to pick a theme' .claude/commands/dash/studio/create.md` >= 1, `grep -c 'absolute inset-0 z-20' bundle.js` == 0.
- [ ] **Bundle rebuilt + cache bumped:** mtime of `appserver/static/js/bundle.js` is post-change; Splunk `_bump` version increased.
- [ ] **POST /ui/projects sanitization:** Adversarial name test cases return 400, not 500.
- [ ] **Reactive refresh intact:** Run a live build, verify new row appears in <2s without page reload.

---

## Recovery Strategies

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| Hash collision caused KV overwrite | HIGH (data loss) | Scan filesystem for orphaned XMLs without KV record; backfill a minimal KV record from file path + mtime. Only partial — original prompt/cost is gone. |
| Legacy views filtered out of list | LOW | Revert the merge filter change; redeploy. No data loss, just UX regression. |
| `created_at` wiped by upsert | MEDIUM | One-time KV migration: for every record without `created_at`, set it to the existing `timestamp`. This approximates but doesn't perfectly reconstruct original creation. Run at gateway boot on first detection. |
| Perm repair deleted during push-only refactor | LOW | Redeploy each affected XML via `_auto_deploy_to_splunk` (which re-runs chown/chmod) OR run `sudo chown -R root:splunk /opt/splunk/etc/apps/Splunk_Ninja/local/data/ui/views/ && sudo chmod -R 644 ...`. |
| 3yz/4hx/5lq CSS regression | LOW | `git show <commit>` + cherry-pick the exact className / useEffect hunks. Rebuild bundle, bump Splunk cache. |
| POST /ui/projects created unwanted directory | LOW | `rmdir projects/<bad-name>`. If content was written, archive to `.trash/` and document. |
| Modal portal breaks theming | LOW | Add themed portal root + redeploy. No data risk. |

---

## Pitfall-to-Phase Mapping

| # | Pitfall | Prevention Phase / Plan | Verification |
|---|---------|------------------------|--------------|
| 1 | Hash-prefix collision | Hash-naming plan | Pre-write GET test with synthetic collision |
| 2 | Orphaning legacy views | /ui/builds merge-simplification plan | Count views before/after v3.4 matches |
| 3 | `created_at` upsert wipe | created_at persistence plan (same plan as field addition) | Double-POST test + backfill migration |
| 4 | Splunk `updated` mistaken for creation | Same plan as Pitfall 3 | Legacy rows show `—` not a freshly-reloaded date |
| 5 | Push-only removes auto-deploy | Push-only deploy plan | `grep` checklist + live build produces `root:splunk 644` |
| 6 | Cost column null handling | Cost-column plan | Visual test with 3 cost values |
| 7 | Quick-task regression cluster | EVERY plan touching DashboardsView/BuildDetailPopup/ThemeCarousel/create.md | Grep checklist in each plan header + bundle check |
| 8 | POST /ui/projects path traversal | /ui/projects plan | Parametrized adversarial name test |
| 9 | AppCombobox base-ui API misuse | AppCombobox plan | Keyboard-only interaction test |
| 10 | Chat bubble collision | Agent question modal plan | Screenshot test with mid-build question |

---

## Sources

- `.planning/phases/43-build-list-sync/43-RESEARCH.md` — all 7 prior pitfalls, verified live 2026-04-17 [HIGH]
- `.planning/phases/43-build-list-sync/43-VERIFICATION.md` — 4/5 must-haves verified, one intentionally substituted [HIGH]
- `.planning/quick/260422-3yz-*-SUMMARY.md` — commit `d95f23b`, `min-h-[calc(100vh-96px)]` pattern [HIGH]
- `.planning/quick/260422-4hx-*-SUMMARY.md` — commits `f2bf5cd` (auto-return), `db95749` (MetaRows), `ed5fc9a` (delete card), `1c2c265` (bundle rebuild) [HIGH]
- `.planning/quick/260422-5lq-*-SUMMARY.md` — commits `4e98d94` (type=button), `e873b96` (layout reorder), `32eeb8d` (create.md), `19d52a1` (bundle rebuild) [HIGH]
- `agent-gateway/src/ui/router.py:599–769` — the 3-source merge that must be preserved [HIGH, live read]
- `agent-gateway/src/ui/router.py:772–809` — save_build upsert semantics that drive Pitfall 3 [HIGH, live read]
- `agent-gateway/src/ui/session.py:415–516` — `_auto_deploy_to_splunk` with perm-repair + reload (Phase 43 shipped) [HIGH, live read]
- `agent-gateway/src/ui/session.py:169–184` — `_generate_build_hash` 8-char SHA256 truncation [HIGH, live read]
- `agent-gateway/src/ui/session.py:648–767` — `ResultMessage` handler with both success and error auto-deploy branches (P43.P7 fix) [HIGH, live read]
- CLAUDE.md — project constraints (9.4+ target, reload-over-restart, deployment perms) [HIGH]
- Live git status (current working tree) — 10+ deployed views currently in `apps_source/Splunk_Ninja/local/data/ui/views/`, some ninja-built, some manual [HIGH, verified]

---
*Pitfalls research for: v3.4 Dashboard Lifecycle & Polish Completion*
*Researched: 2026-04-22*

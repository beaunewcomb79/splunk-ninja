# Architecture Research — v3.4 Dashboard Lifecycle & Polish Completion

**Domain:** React + FastAPI + Splunk KV Store, integration milestone on a shipped app
**Researched:** 2026-04-22
**Confidence:** HIGH (all paths verified in-tree)

This is a **subsequent-milestone** research doc. v3.4 does not introduce new frameworks — it inverts the build-list source of truth, adds a deterministic hash to deployed view names, preserves first-seen `created_at`, stops background sync, and absorbs v3.3 carryover (project CRUD from UI, create-form polish, chat-bubble / question-modal layout). The tricky part is sequencing — Phase 43's reactive refresh pattern (`buildListVersion` bump → `BuildsSection` refetch) and its auto-deploy path are load-bearing and must survive.

## System Overview — v3.4 Target State

```
┌───────────────────────────────────────────────────────────────────────────┐
│                React UI  (Splunk_Ninja appserver/static bundle)            │
│  ┌─────────────────┐  ┌────────────────────┐  ┌─────────────────────┐     │
│  │ CreateWizard    │  │ BuildsSection      │  │ PipelineDAG +       │     │
│  │  + AppCombobox  │  │  (KV-enriched list,│  │  ChatBubble +       │     │
│  │  + DashName inp │  │   cost column,     │  │  QuestionModal (z)  │     │
│  │  + Theme = none │  │   created_at col)  │  │                     │     │
│  └────────┬────────┘  └──────────┬─────────┘  └──────────┬──────────┘     │
│           │                      │                       │                 │
│           │ POST /ui/projects    │ GET  /ui/builds       │ SSE stream      │
│           │ POST /ui/run         │                       │ (unchanged)     │
└───────────┼──────────────────────┼───────────────────────┼────────────────┘
            ▼                      ▼                       ▼
┌───────────────────────────────────────────────────────────────────────────┐
│                   Agent Gateway  (agent-gateway/src)                       │
│  ┌─────────────────────────────────────────────────────────────────┐      │
│  │  ui/router.py                                                    │      │
│  │   + NEW  POST /ui/projects    (create project skeleton)          │      │
│  │   MOD    GET  /ui/builds       (remove view-registry query)      │      │
│  │   MOD    POST /ui/builds       (preserve created_at on upsert)   │      │
│  └─────────────────────────────────────────────────────────────────┘      │
│  ┌─────────────────────────────────────────────────────────────────┐      │
│  │  ui/session.py                                                   │      │
│  │   EXISTS _generate_build_hash(name, theme, ts)  ← already there! │      │
│  │   EXISTS _auto_deploy_to_splunk(xml, root)                       │      │
│  │   MOD    _route_sdk_message: ensure hash in filename;            │      │
│  │                               emit deploy_complete already done   │      │
│  └─────────────────────────────────────────────────────────────────┘      │
│  ┌─────────────────────────────────────────────────────────────────┐      │
│  │  main.py                                                         │      │
│  │   DELETE _startup_sync()  ← push-only means no pull-at-startup   │      │
│  └─────────────────────────────────────────────────────────────────┘      │
└────────┬──────────────────────────┬────────────────────────────────────────┘
         ▼                          ▼
┌────────────────────────┐  ┌────────────────────────────────────────────────┐
│ Filesystem              │  │  Splunk                                         │
│  projects/<proj>/       │  │   KV: ninja_dashboard_builds  (PRIMARY SOT)     │
│    dashboards/*.json    │  │     fields: _key=hash_id, dashboard_name,       │
│    dashboards/*.xml     │  │             theme, version, timestamp,          │
│    themes/              │  │             **created_at (NEW)**, cost_usd,     │
│    plans/               │  │             duration_ms, model, file_path      │
│    lookups/             │  │   REST: data/ui/views (WRITE-ONLY from now on) │
└────────────────────────┘  └────────────────────────────────────────────────┘
```

### v3.3 vs v3.4 — Source of Truth Inversion

| Concern | v3.3 (Phase 43, shipped) | v3.4 (this milestone) |
|---------|--------------------------|-----------------------|
| Build list primary source | Splunk `data/ui/views` registry | **KV Store `ninja_dashboard_builds`** |
| Build list secondary source | KV Store (enrichment only) | Filesystem `projects/*/dashboards/*.json` (needs_deploy fallback) |
| Build list tertiary source | Filesystem (needs_deploy) | *(removed — view-registry read dropped)* |
| "Build created" timestamp | Splunk view `updated` field (RESETS on `_reload`) | **KV `created_at` (write-once)**, preserved across rebuilds |
| View-name uniqueness | `<name>--<theme>--v<N>` → collision-prone | `<name>--<theme>--v<N>--<hash8>` (deterministic, `_generate_build_hash` already in tree) |
| Startup behaviour | `_startup_sync` pushes every filesystem XML → Splunk at gateway boot | **No startup sync.** XML push happens only in the `_auto_deploy_to_splunk` call inside `_route_sdk_message` (push-only) |
| Filter | "every view in Splunk_Ninja app with rootNode=dashboard" | "every KV record" (ninja-built) + "every undeployed `projects/*/dashboards/*.json`" |

## Integration Points — File:Function Inventory

Every v3.4 requirement maps to exactly the modifications below. **Preserve everything not listed.**

### Backend — `agent-gateway/src/ui/`

| Purpose | File:Function | Action | Change |
|---------|---------------|--------|--------|
| Hash generation | `session.py` `_generate_build_hash(name, theme, ts)` L169-184 | **KEEP** | Already ships 8-char SHA256 prefix. No change. |
| Filename hash wiring | `session.py` `_FILE_PATH_RE` L164-166 | **KEEP** | Regex already matches both legacy (`name--theme--v1.json`) and hash (`name--theme--v1--a3f8b2c1.json`) formats |
| Hash **propagation to CLI** | `.claude/commands/dash/studio/create.md` agent prompt template | **MODIFY** | Command must write output file with hash suffix. Either (a) compute hash upfront in gateway and pass via `--hash` arg, or (b) command computes it itself. See Build-order §. Current state: agent generates filename without hash. |
| Auto-deploy per XML | `session.py` `_auto_deploy_to_splunk(xml_path, project_root)` L415-515 | **KEEP** | REST upsert + sudo chown/chmod + `_reload`. Phase 43's gap-fix stays. |
| Complete event wiring | `session.py` `_route_sdk_message` success branch L745-767 | **KEEP** | Awaits auto-deploy BEFORE emitting `complete` (Pitfall 2 in 43-RESEARCH). |
| Error-branch partial deploy | `session.py` `_route_sdk_message` error branch L717-742 | **KEEP** | Partial XMLs still auto-deploy on `is_error=True`, emits `output_files` on error event → frontend bumps `buildListVersion`. |
| `deploy_complete` SSE event | (already emitted in ResultMessage handler) | **KEEP** | Phase 43 Plan 02 wired; `useWorkflowSSE.ts` L268-273 consumes it. |
| Startup pull-sync | `main.py` `_startup_sync()` L144-227 | **DELETE** (or disable) | Push-only means we stop auto-pushing every filesystem XML on boot. Preserve lookup CSV deploy (or split: keep lookups, remove XML). |
| `GET /ui/builds` | `router.py::get_builds` L599-769 | **REWRITE** | Remove step 1 (Splunk view-registry query L619-667). Primary = KV Store records; Secondary = filesystem scan for undeployed JSONs. Add `created_at` to output shape. |
| `POST /ui/builds` | `router.py::save_build` L772-809 | **MODIFY** | Preserve `created_at` on upsert: on POST, if the existing KV record already has `created_at`, keep it; else set to `timestamp`. This is the single gateway-side point that guarantees first-seen date persistence. |
| `BuildRecord` model | `router.py::BuildRecord` L93-110 | **ADD FIELD** | `created_at: str = ""` (ISO-8601). Defaults to empty so legacy records stay valid. |
| `POST /ui/projects` | (does not exist) | **NEW** | Accepts `{name: str}`, creates `projects/<name>/{dashboards,themes,lookups,plans}/`. Validates name against `PROJECT_NAME_REGEX` (reuse frontend rule). Returns 200 + name; 409 if exists. |
| `GET /ui/context` (projects list) | `router.py::get_context` L199-247 | **NO CHANGE** | Already scans `projects/` — new projects appear on next fetch. Only thing to add is the frontend refetch call. |

### Frontend — `apps_source/Splunk_Ninja/ui-src/src/`

| Purpose | File:Function | Action | Change |
|---------|---------------|--------|--------|
| `buildListVersion` counter | `stores/workflowStore.ts` L106, L168, L279, L289-290 | **KEEP** | Monotonic counter, bumped in `completeSession` + `bumpBuildListVersion`. v3.4 relies on it unchanged. |
| SSE `complete` handler | `hooks/useWorkflowSSE.ts::handleSSEEvent` `complete` case L275-327 | **KEEP** | Calls `completeSession` → bumps counter. Same pattern. |
| SSE `deploy_complete` handler | `hooks/useWorkflowSSE.ts` L268-273 | **KEEP** | Multi-XML / partial deploy refresh path. |
| SSE `error` handler (partial outputs) | `hooks/useWorkflowSSE.ts` L329-357 | **KEEP** | Still bumps `buildListVersion` when `output_files.length > 0`. |
| `BuildRecord` TS interface | `lib/splunk.ts::BuildRecord` L123-142 | **ADD FIELD** | `created_at?: string`. Optional for legacy records. |
| `saveBuildRecord` in SSE complete | `hooks/useWorkflowSSE.ts` L297-325 | **MODIFY** | Include `created_at: new Date().toISOString()` in the record sent to POST `/ui/builds`. Gateway will preserve earliest on upsert. |
| `parseDashboardPath` | `lib/splunk.ts::parseDashboardPath` L158-187 | **KEEP** | Already parses 4-segment hash format. |
| Build list table (cost column) | `components/dashboard/BuildsSection.tsx` L260-314 | **MODIFY** | Add `<th>Cost</th>` between Date and Project, render `formatCost(build.cost_usd)` (formatter already exists in BuildDetailPopup L43-46 — extract to `lib/format.ts` or inline). |
| Build list "Date" column source | `BuildsSection.tsx::formatDate(build.timestamp)` L281 | **MODIFY** | Use `build.created_at ?? build.timestamp` so the column shows first-seen, not last-build timestamp. |
| Build detail popup cost/duration/tokens/model | `BuildDetailPopup.tsx` L144-161 | **KEEP** | Already renders all four when present; legacy `260422-4hx` work. No change. |
| Project dropdown close-on-select | `components/dashboard/forms/wizard/AppCombobox.tsx` L137-145 | **KEEP / VERIFY** | `setSelectOpen(false)` is already called in `handleValueChange` L139. Manual test is enough. |
| Project creation calls new endpoint | `AppCombobox.tsx::handleCreateApp` L147-150 | **MODIFY** | Currently just calls `onChange(name, true)` — the caller (`CreateWizard`) does NOT actually create the filesystem dir. Add `await fetch('${gatewayUrl}/ui/projects', {method:'POST', body:{name}})` before `onChange`. Handle 409 conflict gracefully. |
| Project list refetch on mount + after create | `CreateWizard.tsx` L48-60 / `DashboardsView.tsx` project list fetch | **MODIFY** | Refetch `/ui/context` (a) when `CreateWizard` mounts, (b) after `AppCombobox.handleCreateApp` resolves. `setProjectList` already exists in store. |
| Auto-select new project | `CreateWizard.tsx::onChange(app, isNew)` L105-109 | **KEEP** | Already sets `selectedProject: app` in both wizardData and store. This works once the filesystem dir exists. |
| Dashboard name input field | `CreateWizard.tsx` L98-116 (App + Layout row) | **NEW FIELD** | Add `<Input>` to the right of `AppCombobox`. State: `dashboardName: string`. Validation: kebab-case or `kebab-me` suggestion. |
| Dashboard name in args | `CreateWizard.tsx::buildFinalArgs()` L65-71 | **MODIFY** | Prepend `--name <kebab>` to args, or use positional. Command reads `--name`. |
| `--theme none` propagation | `CreateWizard.tsx::buildFinalArgs()` L65-71 | **MODIFY** | If user explicitly picks "No Theme" in ThemePicker, append `--theme none`. Currently only adds theme arg if non-null (L68) — need to distinguish "not selected yet" vs "explicitly none". Add a `'none' as string` sentinel to ThemePicker value type. |
| Chat bubble collision detection | `components/pipeline/PipelineDAG.tsx::steps.map` L57-104 | **IMPROVE** | Existing offset logic (L58-70) stacks consecutive bubbles but ALL bubbles sit at the same absolute vertical position before offset. The `BUBBLE_HEIGHT = 48` heuristic is crude — some bubbles are 2-line. Switch to ref-based measurement or set a `max-width` + line-clamp to enforce the 48px assumption. |
| Question modal centering + z-index | `views/DashboardsView.tsx` L419-420, `components/workflow/QuestionForm.tsx` | **WRAP** | QuestionForm currently renders inline inside a DashboardsView container (not a modal). Wrap in a `fixed inset-0 z-[100] flex items-center justify-center` portal when `currentQuestion` is set, with backdrop + focus trap (same pattern as `BuildDetailPopup.tsx` L86-106). |

## Build Order — Safe Sequence for v3.4

The core risk is that Phase 43's reactive-refresh pipeline is coupled to the 3-source `/ui/builds` merge and to `_startup_sync`. Change those without care and the Dashboards page goes empty mid-milestone. This order keeps every intermediate state shippable.

### Phase A — Data-shape foundations (no user-visible change)

1. **Add `created_at` to backend model + frontend interface** (`BuildRecord` L93-110, `splunk.ts::BuildRecord` L123-142). Defaults to `""`. Nothing reads it yet.
2. **Preserve `created_at` in `POST /ui/builds`** (`router.py::save_build`): fetch existing record by `_key`, carry forward `created_at` if present; else stamp it from incoming `timestamp`. Legacy records pass through unchanged.
3. **Populate `created_at` from the frontend** in `saveBuildRecord` call (`useWorkflowSSE.ts` L297-325). Still writes; nothing reads.

*Ship point — no regression possible; next rebuild begins persisting the field.*

### Phase B — Hash-prefixed naming (changes filenames, but list still shows them)

4. **Wire hash into filename generation.** Two options:
   - **(preferred)** Pre-compute hash at session start in `session.py::WorkflowSessionManager.create_session`, inject into agent arguments as `--hash <8chars>`, have the `create.md` command template honor it.
   - (simpler) Update the create command's Write-to-disk step to always append `--<hash>` using a deterministic `sha256(name:theme:session_start)[:8]`. `_generate_build_hash` already exists — expose it.
5. **Update KV Store write to include hash** (both `file_path` and `hash_id` already use it — `_FILE_PATH_RE` accepts either; `parseDashboardPath` already extracts `segments[3]`).

*Ship point — new builds get hash-suffixed filenames; old builds continue to render; the list still reads from Splunk view registry so everything still appears.*

### Phase C — Source-of-truth inversion (the risky part)

6. **Rewrite `GET /ui/builds` to KV-primary + filesystem-secondary.** Drop the view-registry query. Keep the `deployed_names` computation but derive it from KV `file_path` endings (XML vs JSON-only). This is one commit with a clear rollback.
7. **Verify BuildsSection renders correctly** — must show every row from KV Store + any `projects/*/dashboards/*.json` that doesn't have a KV record (marked `needs_deploy: true`).
8. **Switch the "Date" column to `created_at ?? timestamp`** (`BuildsSection.tsx::formatDate`) — this is where first-seen dates become visible to the user.

*Ship point — "ninja-built only" filter is now implicit (no KV = no row). List preserves first-seen date.*

### Phase D — Delete startup sync (push-only)

9. **Remove `_startup_sync`** from `main.py::lifespan` or split it: keep lookup CSV deploy (still needed because lookups aren't pushed per-build), delete the XML deploy loop. Document in commit message that auto-deploy via `_auto_deploy_to_splunk` now owns the sole write path.

*Ship point — gateway boot no longer force-pushes filesystem state to Splunk. Views deployed in a previous session that got removed from filesystem stay in Splunk (orphan) but no longer appear in the Ninja list because there's no KV record.*

### Phase E — Cost column (purely additive UI)

10. **Add `<th>Cost</th>` + `<td>{formatCost(build.cost_usd)}</td>`** to `BuildsSection.tsx`. Extract `formatCost` to `lib/format.ts`. Sort support optional — not requested.

### Phase F — v3.3 carryover, order matters

11. **`POST /ui/projects` endpoint** (backend, standalone — no UI dependency).
12. **Wire `AppCombobox::handleCreateApp` to call it.** Add refetch of `/ui/context` projects list in `CreateWizard` on mount and after create.
13. **Dashboard name input field** in `CreateWizard` + `buildFinalArgs()` threading.
14. **`--theme none` propagation.** Depends on `ThemePicker` exposing an explicit "none" state distinct from null.
15. **Question modal wrap** (`DashboardsView.tsx` + `ThemesView.tsx`). Low risk — layout-only.
16. **Chat bubble collision improvements** (`PipelineDAG.tsx`). Low risk — visual-only.

### Why this order

- **A before B:** `created_at` must exist in the write path before we switch the read path to depend on it (Phase C step 8).
- **B before C:** If we invert the SOT first without hash naming, we will regress into the exact "duplicate view name, silent overwrite" problem that motivated v3.4.
- **C before D:** Never delete `_startup_sync` while `/ui/builds` still depends on view-registry data — the two are decoupled after step 6.
- **D last among backend:** Deleting startup sync is the irreversible step; everything else is a shape change.
- **E before F:** Additive UI is low-risk — ship cost column while backend stabilizes.
- **F ordering:** Project create endpoint before the UI wire-up, modal wrap before bubble collision (less risk, less blast radius).

## Data Flow — New-World `buildListVersion` Path

The reactive refresh pattern Phase 43 shipped is **unchanged**. Only the resolver behind `/ui/builds` changes.

```
User finishes build              User creates new project
       │                                 │
       ▼                                 ▼
SSE "complete" arrives         AppCombobox.handleCreateApp
       │                                 │
       ├──▶ completeSession             ├──▶ POST /ui/projects
       │      ↓ bumps                   │      ↓ 200 OK
       │      buildListVersion++        ├──▶ refetch /ui/context
       │                                │      ↓ setProjectList
       ├──▶ saveBuildRecord             │
       │      POST /ui/builds           └──▶ setSelectedProject(name)
       │      gateway preserves                 (auto-select)
       │      created_at
       ▼
BuildsSection useEffect fires (dep: buildListVersion)
       │
       ├──▶ GET /ui/builds
       │      Phase A: KV records merged (primary)
       │      Phase B: filesystem scan (undeployed JSONs)
       │      Phase C: enriched shape with created_at
       ▼
setBuilds() → re-render → cost column visible
```

### Error-branch preservation

```
SSE "error" arrives WITH output_files  (partial build)
       │
       ├──▶ session.py auto-deploys partial XMLs (L717-742)
       │       emits: error event with output_files[] + deploy_url
       │
       └──▶ useWorkflowSSE error case L339-342
              if output_files.length > 0 → bumpBuildListVersion()
                → BuildsSection refetches → sees new KV row
```

**Do not** simplify away the error-branch auto-deploy. It closes Pitfall 7 from 43-RESEARCH (partial build produces valid XML; user sees link but empty list).

## Anti-Patterns to Avoid in v3.4

### Anti-Pattern 1: Computing the hash in the frontend
**What people do:** Have `CreateWizard` compute `sha256(name + theme + Date.now())[:8]` and pass it as `--hash`.
**Why it's wrong:** The hash must survive retries, resumption, error→partial-deploy paths, and the frontend is not the authoritative session clock. Also breaks `/dash:studio:create` invocations that come from outside the UI.
**Do this instead:** Compute in `session.py::create_session` (already has `_generate_build_hash`). Inject into agent prompt via a structured `hash=<8chars>` instruction.

### Anti-Pattern 2: Dropping `_startup_sync` entirely (lookups break)
**What people do:** Delete `main.py` L144-227 wholesale.
**Why it's wrong:** The same function also deploys `projects/*/lookups/*.csv` files (L180-200). Lookups don't have a per-build push path; deleting this breaks dropdown population searches.
**Do this instead:** Keep the lookup-CSV deploy loop, delete only the XML deploy loop. Or split into `_startup_deploy_lookups()` and drop `_startup_deploy_dashboards()`.

### Anti-Pattern 3: Overwriting `created_at` in `save_build`
**What people do:** In `POST /ui/builds`, always set `created_at = body.created_at`.
**Why it's wrong:** Frontend sends `new Date().toISOString()` every time — an update workflow would reset creation date to now.
**Do this instead:** Read-modify-write: fetch existing KV record by `_key=hash_id`; if `created_at` is present, carry forward; else stamp once. For this to work with the deterministic hash, the hash must be stable across rebuilds of the same dashboard — meaning `_generate_build_hash` inputs need to include something stable (name + theme) AND NOT the timestamp for the second-build-onwards case. **Open question for planning:** does "rebuild" use the same hash or a fresh one? If fresh, `created_at` inheritance needs a fallback by `dashboard_name` lookup.

### Anti-Pattern 4: Reading view registry "just to be safe"
**What people do:** In `/ui/builds`, keep the Splunk view-registry query as a fallback when KV is empty.
**Why it's wrong:** Defeats the "ninja-built only" filter — any view in `Splunk_Ninja` reappears. The whole point of the SOT inversion is that non-ninja views must NOT surface.
**Do this instead:** Trust KV. An empty KV collection means "no ninja builds yet" — show the empty state.

### Anti-Pattern 5: Adding a fifth SSE event type for "created_at available"
**What people do:** Invent `build_persisted` event to tell the UI the KV write succeeded.
**Why it's wrong:** `buildListVersion` bump → refetch already fetches the persisted record. No new event needed.
**Do this instead:** Rely on the existing refetch. If KV write is slow (>2s), accept eventual consistency or add a retry inside `saveBuildRecord` — but don't proliferate SSE event types.

## Integration Points — Summary Matrix

| v3.4 capability | Backend touch | Frontend touch | New file? | Deletion? |
|-----------------|---------------|----------------|-----------|-----------|
| Hash-prefixed naming | `session.py` create_session wiring; `.claude/commands/dash/studio/create.md` | none | no | no |
| KV-first build list | `router.py::get_builds` (rewrite L619-717) | none (shape compatible) | no | no |
| `created_at` persistence | `router.py::save_build` + `BuildRecord` model | `splunk.ts::BuildRecord`, `useWorkflowSSE.ts` | no | no |
| Push-only | `main.py::_startup_sync` | none | no | yes (XML deploy half) |
| Cost column | none | `BuildsSection.tsx` | optional (`lib/format.ts`) | no |
| POST /ui/projects | `router.py` new handler | `AppCombobox.tsx`, `CreateWizard.tsx` | no | no |
| Project auto-refresh | none | `CreateWizard.tsx`, `DashboardsView.tsx` | no | no |
| Dashboard name input | maybe `create.md` (accept `--name`) | `CreateWizard.tsx` | no | no |
| `--theme none` | maybe `create.md` (recognize) | `CreateWizard.tsx`, `ThemePicker` | no | no |
| Chat bubble collision | none | `PipelineDAG.tsx` | no | no |
| Question modal top-z | none | `DashboardsView.tsx`, `ThemesView.tsx` (wrap existing QuestionForm) | no | no |

## Sources

- `/opt/projects/splunk-ninja/agent-gateway/src/ui/session.py` L164-515, L551-767 — hash generator, regex, auto-deploy, SSE routing [VERIFIED]
- `/opt/projects/splunk-ninja/agent-gateway/src/ui/router.py` L80-110 (models), L199-247 (/ui/context), L599-809 (/ui/builds GET+POST) [VERIFIED]
- `/opt/projects/splunk-ninja/agent-gateway/src/main.py` L141-227 (`_startup_sync`), L283-302 (app init) [VERIFIED]
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts` L106, L168, L271-280, L289-290 — `buildListVersion` monotonic counter + bump actions [VERIFIED]
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` L268-357 — `deploy_complete`, `complete`, `error` event handlers and KV write [VERIFIED]
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts` L121-212 — `BuildRecord`, `parseDashboardPath`, `saveBuildRecord` [VERIFIED]
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx` full — list rendering, reactive `useEffect` dep on `buildListVersion` [VERIFIED]
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildDetailPopup.tsx` L31-161 — existing cost/duration/tokens formatters [VERIFIED]
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/AppCombobox.tsx` full — project dropdown with local create dialog (no backend call yet) [VERIFIED]
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/CreateWizard.tsx` L48-145 — current form args assembly [VERIFIED]
- `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src/src/components/pipeline/PipelineDAG.tsx` full — existing collision offset logic (crude) [VERIFIED]
- `/opt/projects/splunk-ninja/.planning/phases/43-build-list-sync/43-RESEARCH.md` full — SOT for existing SYNC-01/02/03 patterns being superseded [CITED]
- `/opt/projects/splunk-ninja/.planning/PROJECT.md` Active + Current Milestone sections — v3.4 requirement decomposition [VERIFIED]

---
*Architecture research for: Splunk Ninja UI v3.4 Dashboard Lifecycle & Polish*
*Researched: 2026-04-22*

# Feature Research — v3.4 Dashboard Lifecycle & Polish Completion

**Domain:** Dashboard authoring control-plane (embedded in Splunk Web)
**Researched:** 2026-04-22
**Confidence:** HIGH — most patterns verified against Grafana/Superset conventions and existing v3.3 codebase; LOW only on the hash-length sweet spot (no industry consensus — decision left to design).

## Scope Note

This is a SUBSEQUENT-milestone research. v3.3 shipped Phase 43 (reactive sync, auto-deploy, build-detail popup). v3.4 rebuilds lifecycle around **ninja-owned sources of truth** (KV Store + filesystem, not Splunk view registry) and finishes the v3.3 carryover (project creation, create form, build-time UX). Research focuses on NEW features; React/SSE/Framer patterns are not re-researched.

---

## Feature Landscape

### Table Stakes (Users Expect These)

Features that, if missing, make the build list feel broken relative to Grafana/Superset/Looker. All categorized by concern.

| # | Feature | Category | Why Expected | Complexity | Notes |
|---|---------|----------|--------------|------------|-------|
| T1 | Persistent `created_at` (never overwritten by re-deploy/reload) | Lifecycle | Grafana stores `creationTimestamp` separately from `updatedTimestamp`; Superset has both. Users expect "created 3 weeks ago" to stay stable. | LOW | Write once on first KV insert; never touch on subsequent `replace` ops. Source: KV Store `ninja_dashboard_builds`. |
| T2 | Separate `updated_at` / `last_built_at` column | Lifecycle | Mirrors `created_at` but reflects most recent build. Users sort by recency. | LOW | Bump on every rebuild; include in /ui/builds response. |
| T3 | Filter to "Ninja-built" only (hide hand-authored Splunk views) | Filtering | Users opening the Ninja UI don't want to see views they never created from it; Phase 43's Splunk-registry merge actively confused users. | LOW | Authority moves to KV Store. List = KV records, enriched with filesystem presence. No Splunk registry scan. |
| T4 | Deterministic naming that survives re-runs without duplicating | Naming | Re-running `/dash:studio:create` for the same dashboard name should update, not create a second row. Same user-intent = same identity. | MEDIUM | Hash prefix of (project + name + theme) — or content-hash — gives idempotency. See differentiators for alternatives. |
| T5 | Collision-safe when two users/runs pick the same display name | Naming | Multi-tenant reality: two analysts can both type "cpu-dashboard". Must not silently overwrite. | MEDIUM | Hash prefix (from run_id / timestamp / author) disambiguates in the *Splunk view name*, while display name stays clean. |
| T6 | Build list shows cost column | Visibility | Cost is the #1 operating metric users watch; hiding it in a detail popup forces clicks. Grafana/Superset don't have this — table-stakes for an AI-powered tool. | LOW | Field already exists in KV Store (`cost_usd`). Add column + header-sort. |
| T7 | Push-only deployment (no background reverse sync) | Deploy | Users already confused by Phase 43: dashboards appearing/disappearing because Splunk registry reloaded. One direction: UI → Splunk. | MEDIUM | Remove `_startup_sync` reverse-read path; keep forward-push on build complete. |
| T8 | Project dropdown closes on select (PROJ-05) | UI carryover | Standard combobox behavior — stuck-open state is universally perceived as bug. | LOW | `onValueChange` → `setOpen(false)`. Already scoped in v3.3. |
| T9 | Dashboard name input on create form (FORM-01/02) | UI carryover | Every comparable tool (Grafana "New dashboard", Superset "Create chart") asks for a name up-front. | LOW | Text input, validated against naming convention, propagated into CLI args + agent prompt. |
| T10 | `--theme none` propagates from UI "No Theme" (FORM-03) | UI carryover | Without this the agent re-asks for theme, breaking the "one form, one run" promise. | LOW | Wizard → args translator already exists; one conditional branch. |
| T11 | POST /ui/projects creates skeleton dirs (PROJ-01..04) | UI carryover | Current UI shows the dialog but has no backend — classic broken-feature. | LOW | Python `Path.mkdir`, return 201, list refreshes on success. |
| T12 | Chat bubble collision avoidance (UI-02) | UI carryover | Chat bubbles overlapping during agent chatter is visually broken; already causes support complaints. | MEDIUM | Bounding-box check + vertical offset stack. |
| T13 | Agent question modal centered, top z-index (UI-03) | UI carryover | Buried modal = user doesn't see the agent is waiting = workflow stalls. | LOW | `position: fixed; inset: 0; z-index: 9999;` + portal. |

### Differentiators (Competitive Advantage)

Features that would make Ninja materially better than Grafana/Superset lifecycle UX — not required for v3.4 to ship, but high-leverage.

| # | Feature | Value Proposition | Complexity | Notes |
|---|---------|-------------------|------------|-------|
| D1 | Cost-per-dashboard **rolling total** across rebuilds | Shows cumulative spend on a dashboard (not just latest run). Unique to AI-authored dashboards. | MEDIUM | Requires `cost_history[]` in KV record. Out of v3.4 scope (keep latest-run cost only). |
| D2 | Version history drawer (v1, v2, v3 of same dashboard) | Grafana has this; Superset doesn't. For Ninja it's natural — every rebuild is a new version. | MEDIUM | Already hinted by `--v<N>` naming convention. Could surface existing versions as a sub-list. Defer to v3.5. |
| D3 | Content-hash naming (not just name-hash) | Same SPL + theme = same hash = perfect idempotency; different content = different file, safe coexistence. | HIGH | Needs full post-build normalization. Overkill for v3.4; name-hash is enough. |
| D4 | Cost sort/filter in build list | Find "most expensive dashboards to rebuild" at a glance. | LOW | Trivial once T6 column exists. |
| D5 | Orphan detection (KV record but no filesystem XML, or vice versa) | Catches partial failures — the #1 source of Phase 43 bugs. | LOW | Added to /ui/builds response as a health flag. |
| D6 | Rebuild-in-place from build list row | One-click re-run with same prompt/theme — major UX win for iteration. | MEDIUM | Needs stored prompt (already have `final_prompt`). Wire up "Rebuild" action. Defer to v3.5. |

### Anti-Features (Commonly Requested, Often Problematic)

Features that look useful but break the user mental model or conflict with existing conventions.

| Feature | Why Requested | Why Problematic | Alternative |
|---------|---------------|-----------------|-------------|
| Retroactively rename legacy Splunk views with hash prefix | "Makes the list consistent" | Breaks bookmarks, breaks any SimpleXML dashboard referencing the view, breaks nav entries. Users who have typed these URLs into runbooks lose them silently. | Apply hash naming **only to new builds**. Legacy views either show with "unknown creation date" or are hidden by T3 filter. |
| Two-way sync (Splunk → KV when admin edits XML on disk) | "Keep them in sync" | Reintroduces exactly the Phase 43 confusion v3.4 is meant to fix. Admin edits are out-of-band; any automated sync creates races. | One-way push only. If admin edits on disk, that's now a "legacy view" and hidden by the ninja-only filter. |
| Auto-delete Splunk view when KV record deleted | "Clean up" | Destructive; admin may have attached saved searches or alerts to the view. | Soft-delete: remove from KV (hiding from list); leave XML on disk. User can manually unlink. |
| Hash in the user-visible display name | "More unique" | Adds noise — `cpu-dashboard` becomes `cpu-dashboard-a7f3`. Users don't care about hashes. | Hash lives in **Splunk view name** (filename), display name stays clean. Pattern: `<name>-<hash>--<theme>--v<N>.xml`. |
| Surface version history in main list | "I want to see all my versions" | Explodes the list; 1 dashboard × 10 rebuilds = 10 rows. | Collapse by `(project, name, theme)`; show latest + expandable versions drawer (D2, future milestone). |
| Pre-validate dashboard name against live Splunk registry | "Prevent any collision at all" | Requires live REST call on every keystroke; slow; racy; defeats the point of push-only. | Rely on hash prefix for uniqueness; client-side validates format only. |
| Global "rebuild all" button | "One-click refresh" | Massive LLM spend (N × cost_per_dashboard); users will click it by accident. | Per-row rebuild only (D6). |

---

## Feature Dependencies

```
T1 created_at persistence
    └──enables──> T2 updated_at separation
                       └──enables──> D2 version history (future)

T4 deterministic naming
    ├──enables──> T5 collision safety
    │                 └──enables──> T7 push-only (removes reverse-sync need)
    └──enables──> D3 content-hash (future)

T3 ninja-built filter
    ├──requires──> KV Store as authority (already exists from v2.2)
    └──enables──> T7 push-only (reverse sync no longer justified)

T6 cost column
    └──enhances──> D4 cost sort/filter (trivial add-on)

T11 POST /ui/projects
    └──required-by──> T9 dashboard name input
                           └──required-by──> T10 --theme none propagation
                                                    (all three gate the Create form carryover)

T12 chat bubble collision + T13 question modal centering
    └──independent──> purely rendering fixes, no backend coupling
```

### Dependency Notes

- **T1 → T7:** Can't ship push-only deployment until KV Store is the undisputed authority for creation date. If Splunk registry is still a source, Phase 43's reverse-sync can't be cleanly removed.
- **T4 → T7:** Hash-prefixed naming is what makes push-only safe — you can push idempotently without worrying "does this view already exist?" The hash IS the answer.
- **T3 → T7:** The ninja-built filter is the *observable* side of push-only. If users still see every Splunk view, they'll expect reverse-sync.
- **T11, T9, T10:** These three are a tight cluster — all the Create form work. Ship them together or nothing feels finished.
- **T12, T13:** Pure-UI polish, completely decoupled. Can ship first to get a quick visible win.
- **D2, D6:** Future milestone — both depend on v3.4 lifecycle foundation (T1, T2, T4) being in place.

---

## Phase Sequencing Recommendation

Suggested phase ordering (for roadmapper — rationale included):

1. **Phase: Lifecycle Foundation** — T1 (created_at persist) + T2 (updated_at) + T3 (ninja-built filter) + T7 (push-only rewrite). This is the core KV-authority rewrite; everything else builds on it. Ship together because partial migration leaves the list in a confusing hybrid state.
2. **Phase: Hash Naming** — T4 + T5. Touches deploy path; must come after Phase 1 locks down authority. Also unblocks collision-free re-runs needed by PROJ/FORM testing.
3. **Phase: Cost Visibility** — T6. Small, standalone, can slot in parallel with Phase 2. Build-detail popup already exists (quick task 260422-4hx); just surface the field in the table.
4. **Phase: Project Creation Backend** — T11. Pure backend addition; no lifecycle entanglement. Can run parallel to Phases 1–3.
5. **Phase: Create Form Enhancements** — T9 + T10 + T8 (close-on-select). Depends on T11 for end-to-end flow. UI-only once backend lands.
6. **Phase: Build-Time UX Polish** — T12 + T13. Independent; can ship first as a quick win or bundled at end to close out visible gaps.

**Rationale:** Phases 1–2 (the risky/structural ones) land first to stabilize lifecycle model. Phases 3–6 are additive and can be parallelized. Phase 6 (polish) could ship first as a morale-boosting quick win since it has zero dependencies — roadmapper's call.

---

## Sources

- [Manage dashboard version history | Grafana](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-version-history/) — confirms `creationTimestamp` / `updatedTimestamp` separation pattern (supports T1, T2)
- [Dashboard HTTP API | Grafana](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/dashboard/) — metadata field structure
- [Apache Superset dashboard model (dashboard.py)](https://github.com/apache/superset/blob/master/superset/models/dashboard.py) — UUID + slug dual-identifier pattern (supports T4/T5)
- [Superset Make Dashboard Url unguessable discussion](https://github.com/apache/superset/discussions/19627) — UUID-in-URL rationale (supports hash-in-view-name approach)
- Internal: `.planning/PROJECT.md` v3.4 milestone scope, `.planning/REQUIREMENTS.md` v3.3 SYNC/PROJ/FORM/UI requirements, `.planning/phases/43-build-list-sync/43-CONTEXT.md` Phase 43 scope
- Internal: `CLAUDE.md` naming conventions (`<name>--<theme>--v<N>`), KV Store `ninja_dashboard_builds` schema, ID prefixes

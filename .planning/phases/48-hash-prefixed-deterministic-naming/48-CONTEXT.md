# Phase 48: Hash-Prefixed Deterministic Naming - Context

**Gathered:** 2026-04-23
**Status:** Ready for planning
**Mode:** Auto-generated (discuss skipped via workflow.skip_discuss)

<domain>
## Phase Boundary

Deployed view filenames carry a deterministic 8-char hash so rebuilds are idempotent-by-identity and different dashboards with the same display name never collide in KV Store.

Scope: `_generate_build_hash` + `_FILE_PATH_RE` in `agent-gateway/src/ui/session.py:164-184`; view filename emission path (compute hash server-side from `name + theme + project` identity); collision-check pre-write in `save_build` (extend the Phase 47 read-modify-write guard); agent prompt arg threading in `.claude/commands/dash/studio/create.md`.

Out of scope: source-field inversion (Phase 49), push-only deploy (Phase 50), UI label rendering (label must stay clean display name — NOT hashed value).

</domain>

<decisions>
## Implementation Decisions

### Pre-pinned (from PROJECT.md + STATE.md + PITFALLS.md §Pitfall 1)
- Hash inputs: **content-addressed** (`name + theme + project`), NOT timestamp-based. Rationale: enables clean `created_at` inheritance across rebuilds (Phase 47 guard relies on identical hash_id for same dashboard identity). Documented in STATE.md pending todo for Phase 48 and .planning/research/PITFALLS.md §Pitfall 1.
- Hash computed **server-side only** — never in the browser. Documented in PROJECT.md Key Decisions (v3.4 entry) and PITFALLS.md Anti-Pattern 1.
- 8-character lowercase hex (first 8 chars of SHA256) per STATE.md pending todo wording.
- Collision behavior on `hash_id` exists but `(dashboard_name, theme, project)` identity differs: reject with 409 OR auto-lengthen the hash segment (planner to pick one — 409 is simpler; auto-lengthen is more permissive). Default: 409 + error message pointing operator to rename.
- User-visible display name in builds list remains the clean `name` field — the hash lives only in view name / filename / URL, not in the label column.

### Claude's Discretion
All remaining implementation choices: where in `session.py` to slot the collision check, exact regex update to `_FILE_PATH_RE` to match the new 4-segment filename, how to thread hash through agent args (env var vs CLI flag in `/dash:studio:create` agent prompt).

</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `agent-gateway/src/ui/session.py:164-184` — `_generate_build_hash` and `_FILE_PATH_RE` already exist from Phase 43-era work (may need refactor for content-addressed inputs)
- `agent-gateway/src/ui/router.py` `save_build` — Phase 47's read-modify-write guard is the natural place to add identity-collision check (same hash_id → must match existing name+theme+project)
- `.claude/commands/dash/studio/create.md` — agent prompt to thread computed hash through into `--theme` and `--name` CLI arg lane

### Established Patterns
- `hash_id` field already on BuildRecord (Phase 43) — reused as PK in KV Store
- Filename format today: `<name>--<theme>--v<N>.xml` → extend to `<name>--<theme>--v<N>--<hash8>.xml`
- Python `hashlib.sha256` standard for hashing (already used in session.py)

### Integration Points
- `_auto_deploy_to_splunk` in session.py writes the XML file → filename must include hash8 segment
- SSE `complete` event's `deploy_url` field must point at the new hashed filename
- PITFALLS.md §Pitfall 1 — 8-char SHA256 collision risk (birthday bound ≈ 65k) → collision check on save_build is the safety net

</code_context>

<specifics>
## Specific Ideas

- Identity tuple = `(name, theme, project)` — stable across rebuilds; empty project defaults to `default`
- `hash_id` = first 8 lowercase hex chars of `sha256(f"{name}|{theme}|{project}")` — pipe separator avoids slug collisions between e.g. `foo-bar` with theme `baz` vs `foo` with theme `bar-baz`
- Display name (builds list label column): keep plain `name` field (NOT hashed)
- Filename + view name + URL: include `--<hash8>` segment
- Agent prompt arg threading (`.claude/commands/dash/studio/create.md`): pass computed hash as `--hash <hash8>` CLI arg; agent uses it verbatim in its output filename

</specifics>

<deferred>
## Deferred Ideas

- Push-only deploy (Phase 50) — filename change here is prerequisite for Phase 50's REST upsert path
- Auto-lengthen on collision (consider if operators hit 409s in real usage); default behavior is reject

</deferred>

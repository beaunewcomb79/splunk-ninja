---
phase: 48-hash-prefixed-deterministic-naming
plan: "01"
subsystem: agent-gateway/ui
tags: [backend, fastapi, kv-store, hashing, deterministic-naming, LIFE-04, LIFE-05]
requirements: [LIFE-04, LIFE-05]
dependency_graph:
  requires:
    - agent-gateway/src/ui/session.py (existing _generate_build_hash stub from Phase 43)
    - agent-gateway/src/ui/router.py (existing RunRequest + BuildRecord + Phase 47 save_build guard)
    - Splunk KV Store ninja_dashboard_builds collection (per-record GET by _key)
  provides:
    - Content-addressed 8-char hash formula (sha256(name|theme|project)[0:8]) — server-side only
    - _FILE_PATH_RE comment documenting both 3-segment and 4-segment filename formats
    - _parse_run_arguments helper (shlex-based CLI flag extractor)
    - _derive_dashboard_name helper (slug fallback mirroring create.md Step 1)
    - /ui/run server-side --hash injection (LIFE-04 SC-1, sole hash origin)
    - save_build identity-collision 409 (LIFE-05, detail.error = "hash_id_identity_mismatch")
  affects:
    - POST /ui/run arguments for command == "dash:studio:create" (appended --hash <hash8>, --name <name> if absent)
    - POST /ui/builds error surface (new 409 when hash_id exists but identity triple mismatches)
    - Downstream: Plan 48-02 threads --hash through .claude/commands/dash/studio/create.md agent prompt
tech-stack:
  added: []
  patterns:
    - shlex.split for CLI-ish argument parsing (graceful fallback to .split() on unbalanced quotes)
    - Content-addressed hashing with pipe separator (slug-collision-proof: name|theme|project)
    - Identity-triple comparison before KV upsert (409 on mismatch instead of silent overwrite)
    - Fail-closed defensive coding (empty project → "default" on both sides of comparison)
key-files:
  created: []
  modified:
    - agent-gateway/src/ui/session.py
    - agent-gateway/src/ui/router.py
decisions:
  - Hash signature changed from (name, theme, timestamp: float) to (name, theme, project: str) — timestamp removed; rebuilds now produce identical hashes for clean created_at inheritance (Phase 47 guard relies on this determinism)
  - Pipe separator "|" over ":" — prevents slug collisions like ("foo-bar","baz") vs ("foo","bar-baz")
  - Empty project coerced to "default" — wizard's "no project" path must still be deterministic
  - _FILE_PATH_RE regex UNCHANGED (already permissive via [^\s]+) — only the comment block was updated to document both legacy and 4-segment formats
  - _parse_run_arguments uses lazy `import shlex` inside the helper — keeps the top-level import list stable and avoids surfacing shlex as a module-level dependency
  - Hash injection is ONLY for command == "dash:studio:create" (other commands don't produce build records); --hash never injected twice if user passed it explicitly
  - --name is only injected when wizard did NOT supply one (don't clobber the wizard's explicit pick)
  - 409 on identity mismatch chosen over auto-lengthen — simpler, surfaces the issue to operator; birthday-bound ~65k builds before expected collision
metrics:
  duration: 4m 00s
  completed: "2026-04-23T01:15:15Z"
  tasks: 3
  files_modified: 2
---

# Phase 48 Plan 01: Hash-Prefixed Deterministic Naming — Gateway Changes Summary

Server-side content-addressed 8-char SHA256 hash threading (LIFE-04) plus identity-collision 409 guard on the `/ui/builds` KV Store upsert (LIFE-05) — together ensuring rebuilds are idempotent-by-identity and an 8-char collision cannot silently overwrite an earlier dashboard's history.

## What Shipped

### Task 1: `_generate_build_hash` refactor + `_FILE_PATH_RE` comment (Commit `2533eb4`)

**Location:** `agent-gateway/src/ui/session.py:164-201`

**Before (lines 164-184, Phase 43-era):**
- `_FILE_PATH_RE` comment: "Matches both old format (name--theme--v1.json) and new hash format (name--theme--v1--a3f8b2c1.json)" (2-line comment)
- Signature: `_generate_build_hash(dashboard_name: str, theme: str, timestamp: float) -> str`
- Body: `raw = f"{dashboard_name}:{theme}:{timestamp}"` (timestamp-based, drifts across clock skew)

**After (lines 164-201):**
- `_FILE_PATH_RE` comment expanded to 6 lines citing the UI helper (`apps_source/.../lib/splunk.ts:160-189`) and explicitly calling out the intentionally permissive `[^\s]+` class. Regex unchanged.
- Signature: `_generate_build_hash(dashboard_name: str, theme: str, project: str) -> str`
- Body:
  ```python
  coerced_project = project or "default"
  raw = f"{dashboard_name}|{theme}|{coerced_project}"
  return hashlib.sha256(raw.encode()).hexdigest()[:8]
  ```
- Docstring added: cites PITFALLS.md §Pitfall 1 (8-char collision birthday bound) and Anti-Pattern 1 (MUST be server-side, never in browser).

**Verified by inline test:**
- Determinism: `h('cpu','ocean','lab') == h('cpu','ocean','lab')` ✓
- Empty project coercion: `h('foo','none','') == h('foo','none','default')` ✓
- Slug-collision immunity: `h('foo-bar','baz','p') != h('foo','bar-baz','p')` ✓
- Format: `re.fullmatch(r'[0-9a-f]{8}', h('x','y','z'))` ✓
- Regex compat: both 3-segment and 4-segment filenames match via `.findall` ✓

### Task 2: `_parse_run_arguments` + `_derive_dashboard_name` + `/ui/run` hash injection (Commit `ba6069a`)

**Location:** `agent-gateway/src/ui/router.py:41-117` (helpers) and `297-348` (extended `run_workflow`)

**Two new helpers added** immediately after the router declaration:

```python
def _parse_run_arguments(arguments: str) -> dict[str, str]:
    # shlex-based CLI flag extractor with graceful fallback for unbalanced quotes.
    # Returns dict with keys: prompt, name, theme, project, layout.
    ...

def _derive_dashboard_name(prompt: str) -> str:
    # Slug fallback: first 3-4 meaningful words, lowercase, stopword-stripped,
    # regex-cleaned to [a-z0-9-]. Returns "dashboard" when prompt is empty.
    ...
```

**`run_workflow` hash-injection block (the LIFE-04 core):**

```python
# ── LIFE-04: server-side hash injection for dash:studio:create ──
enriched_arguments = body.arguments
if body.command == "dash:studio:create":
    parsed = _parse_run_arguments(body.arguments)
    name = parsed["name"] or _derive_dashboard_name(parsed["prompt"])
    theme = parsed["theme"] or "none"
    project = parsed["project"] or "default"
    hash8 = _generate_build_hash(name, theme, project)

    # Append --hash (always) and --name (only if absent — don't clobber wizard's pick)
    if "--hash " not in body.arguments and not body.arguments.endswith("--hash"):
        enriched_arguments = f"{body.arguments} --hash {hash8}"
    if not parsed["name"]:
        enriched_arguments = f"{enriched_arguments} --name {name}"
```

**Behavior:**
- For every other command, `enriched_arguments == body.arguments` (no-op) — backward-compatible with all existing flows.
- For `dash:studio:create`, arguments are enriched with `--hash <hash8>` and, if the wizard did not supply a name, also `--name <name>`. Plan 48-02 will make the agent consume `--hash` to write a 4-segment filename.
- Existing T-02-08 command-validation path preserved.

**Verified by isolated inline tests:**
- `_parse_run_arguments('foo bar --theme oc --project P --layout absolute')` → `{'prompt':'foo bar','name':'','theme':'oc','project':'P','layout':'absolute'}` ✓
- `_parse_run_arguments('hello --name mine --theme t')` → `name=='mine'`, `prompt=='hello'` ✓
- `_derive_dashboard_name('Create a CPU dashboard for production')` → `'cpu-dashboard-production'` ✓
- `_derive_dashboard_name('')` → `'dashboard'` (fallback) ✓
- Unbalanced quotes fallback: returns dict, no exception ✓
- Prompt with only stopwords: returns `'dashboard'` ✓
- Non-alphanumeric chars stripped: `'CPU Usage!!! Dashboard'` → `'cpu-usage-dashboard'` ✓

**Existing `tests/test_router.py` (17 tests) still passes.**

### Task 3: Identity-collision 409 in `save_build` (Commit `9dc73a5`)

**Location:** `agent-gateway/src/ui/router.py` — new **Step 1b** block inserted between Step 1 (pre-write GET from Phase 47) and Step 2 (compute `created_at`). The insertion lands right after the `except Exception as get_exc` block's fail-closed `existing = {}` reassignment.

**Block inserted (~60 LOC):**

```python
# ── Step 1b: LIFE-05 identity-collision check ──
# hash_id is content-addressed (sha256(name|theme|project)[0:8] in session.py
# _generate_build_hash). Same hash_id MUST mean same identity triple. If
# the existing record's (dashboard_name, theme, project) differs from the
# incoming body, this is an 8-char SHA256 collision — birthday-bound ~65k
# (PITFALLS.md §Pitfall 1). Reject with 409 rather than silently overwrite
# the earlier record's history.
#
# Coerce empty project → "default" on both sides so legacy records without
# a project field compare cleanly (matches _generate_build_hash coercion).
if path_hint == "update" and existing:
    existing_triple = (
        (existing.get("dashboard_name") or "").strip(),
        (existing.get("theme") or "").strip(),
        (existing.get("project") or "default").strip(),
    )
    incoming_triple = (
        body.dashboard_name.strip(),
        body.theme.strip(),
        (body.project or "default").strip(),
    )
    if existing_triple != incoming_triple:
        logger.warning("save_build identity-collision REJECTED (LIFE-05): ...")
        raise HTTPException(
            status_code=409,
            detail={
                "error": "hash_id_identity_mismatch",
                "message": f"Hash {body.hash_id!r} already exists ...",
                "hash_id": body.hash_id,
                "existing": {"dashboard_name": ..., "theme": ..., "project": ...},
                "incoming": {"dashboard_name": ..., "theme": ..., "project": ...},
            },
        )
```

**What changed and what did NOT:**
- NEW: 409 rejection path BEFORE any write runs — same-identity rebuild still passes through to Steps 2-4 unchanged.
- UNCHANGED: Step 2 (`resolved_created_at` priority chain), Step 3 (`resolved_updated_at` bump), Step 4 (merged POST), and the final `except HTTPException: raise` passthrough (preserved from Phase 47; confirmed at L895, count unchanged).
- UNCHANGED: Response shape on success — still `{"status", "hash_id", "path", "created_at", "updated_at"}`.

**Verified by simulation:**
- Existing `{dashboard_name:'cpu-dash',theme:'ocean',project:'lab'}` vs same incoming triple → equal, rebuild succeeds ✓
- Same hash_id but `dashboard_name` differs → triples differ, 409 fires ✓
- Legacy record with empty project vs incoming `project='default'` → both coerce to `'default'`, rebuild succeeds ✓
- Whitespace-different triples → equal after `.strip()` ✓

**Existing `tests/test_router.py` (17 tests) still passes.**

## Commits

| Task | Hash      | Message                                                                |
| ---- | --------- | ---------------------------------------------------------------------- |
| 1    | `2533eb4` | feat(48-01): refactor _generate_build_hash to content-addressed formula (LIFE-04) |
| 2    | `ba6069a` | feat(48-01): inject server-computed hash into /ui/run arguments (LIFE-04) |
| 3    | `9dc73a5` | feat(48-01): add identity-collision 409 to save_build (LIFE-05)        |

## Verification Results

### Task 1 acceptance checks

| Check                                                                                                   | Expected | Result |
| ------------------------------------------------------------------------------------------------------- | -------- | ------ |
| `grep -c 'raw = f"{dashboard_name}\|{theme}\|{coerced_project}"' agent-gateway/src/ui/session.py`       | 1        | 1      |
| `grep -c 'coerced_project = project or "default"' agent-gateway/src/ui/session.py`                      | 1        | 1      |
| `grep -c 'PITFALLS.md §Pitfall 1' agent-gateway/src/ui/session.py`                                      | ≥1       | 1      |
| `grep -c 'Anti-Pattern 1' agent-gateway/src/ui/session.py`                                              | ≥1       | 1      |
| `grep -c 'timestamp: float' agent-gateway/src/ui/session.py` (signature change proof)                   | 0        | 0      |
| `grep -c 'project: str' agent-gateway/src/ui/session.py`                                                | ≥1       | 1      |
| `python3 -c "import ast; ast.parse(...)"` on session.py                                                 | exit 0   | OK     |
| Inline hash determinism + coercion + slug-collision + 8-char-hex test                                   | OK       | OK     |
| Inline regex 3-segment + 4-segment + mixed text test                                                    | OK       | OK     |

### Task 2 acceptance checks

| Check                                                                                                   | Expected | Result |
| ------------------------------------------------------------------------------------------------------- | -------- | ------ |
| `grep -c 'def _parse_run_arguments' agent-gateway/src/ui/router.py`                                     | 1        | 1      |
| `grep -c 'def _derive_dashboard_name' agent-gateway/src/ui/router.py`                                   | 1        | 1      |
| `grep -c 'from src.ui.session import _generate_build_hash' agent-gateway/src/ui/router.py`              | 1        | 1      |
| `grep -c 'LIFE-04' agent-gateway/src/ui/router.py`                                                      | ≥2       | 4      |
| `grep -c 'Anti-Pattern 1' agent-gateway/src/ui/router.py`                                               | ≥1       | 1      |
| `grep -c -- '--hash' agent-gateway/src/ui/router.py`                                                    | ≥2       | 4      |
| `grep -c 'dash:studio:create' agent-gateway/src/ui/router.py`                                           | ≥1       | 4      |
| `python3 -c "import ast; ast.parse(...)"` on router.py                                                  | exit 0   | OK     |
| Inline `_parse_run_arguments` test (4 shape checks)                                                     | OK       | OK     |
| Inline `_derive_dashboard_name` test (normal + empty + stopwords + punctuation)                         | OK       | OK     |
| `python3 -m pytest tests/test_router.py -x`                                                             | 17 pass  | 17 pass |

### Task 3 acceptance checks

| Check                                                                                                   | Expected | Result |
| ------------------------------------------------------------------------------------------------------- | -------- | ------ |
| `grep -c 'Step 1b: LIFE-05 identity-collision' agent-gateway/src/ui/router.py`                          | 1        | 1      |
| `grep -c 'hash_id_identity_mismatch' agent-gateway/src/ui/router.py`                                    | 1        | 1      |
| `grep -c 'existing_triple != incoming_triple' agent-gateway/src/ui/router.py`                           | 1        | 1      |
| `grep -c 'LIFE-05' agent-gateway/src/ui/router.py`                                                      | ≥2       | 2      |
| `grep -c 'status_code=409' agent-gateway/src/ui/router.py`                                              | ≥1       | 1      |
| `grep -c 'PITFALLS.md §Pitfall 1' agent-gateway/src/ui/router.py`                                       | ≥1       | 2      |
| `grep -c 'except HTTPException:' agent-gateway/src/ui/router.py` (Phase 47 passthrough preserved)       | ≥1       | 2      |
| `python3 -c "import ast; ast.parse(...)"` on router.py                                                  | exit 0   | OK     |
| Inline identity-triple comparison test (equal, mismatch, legacy, whitespace)                            | OK       | OK     |
| `python3 -m pytest tests/test_router.py -x`                                                             | 17 pass  | 17 pass |

### Phase 47 guard preservation (regression protection)

| Check                                                            | Expected | Result |
| ---------------------------------------------------------------- | -------- | ------ |
| `grep -c 'resolved_created_at' agent-gateway/src/ui/router.py`   | ≥3       | 3      |
| `grep -c 'resolved_updated_at' agent-gateway/src/ui/router.py`   | ≥3       | 3      |
| `grep -c 'Pitfall 3' agent-gateway/src/ui/router.py`             | ≥3       | 3      |

### Hash is server-side only (Anti-Pattern 1 guard)

- `grep -rn 'crypto.subtle\|subtle.digest\|sha256' apps_source/Splunk_Ninja/ui-src/src/` → **0 matches** ✓
- Hash signature: `def _generate_build_hash(dashboard_name: str, theme: str, project: str) -> str:` (no timestamp param) ✓

## Deferred Verification (requires live gateway + KV Store)

The plan's `<verification>` defines two runtime tests that need a running gateway + Splunk KV Store. These were **not** run in this plan; they will be exercised by:

1. **Collision rejection end-to-end** — POST `/ui/builds` with `hash_id=TEST48`, then POST same `hash_id` with different `dashboard_name` → expect 409 with `detail.error == "hash_id_identity_mismatch"`. Third POST with original identity → 200 update, `created_at` preserved.
2. **Hash injection wires through** — POST `/ui/run` with `command="dash:studio:create"`, `arguments="foo bar --theme ocean --project lab"` → gateway logs should show enriched arguments containing `--hash <8-hex-chars>` and `--name foo-bar`.

Both will be exercised during real build flows once Plan 48-02 threads the `--hash` flag through the `/dash:studio:create` agent prompt into the agent's output filename.

## Deviations from Plan

**Deviation 1 (minor, cosmetic): The plan's Task 1 acceptance criterion wording**

- **Found during:** Task 1 verification.
- **Issue:** Plan line 201 prescribes `grep -c 'sha256(f"{dashboard_name}|{theme}|{coerced_project}"' agent-gateway/src/ui/session.py == 1`. The actual implementation follows the plan's exact code template (lines 164-166 of the plan), which splits the logic across two lines: `raw = f"{dashboard_name}|{theme}|{coerced_project}"` and `return hashlib.sha256(raw.encode()).hexdigest()[:8]`. The grep string assumed the f-string was inside the `sha256(...)` call, but the template uses a named `raw` variable.
- **Resolution:** Substituted two grep patterns that match the shipping code 1:1:
  - `grep -c 'raw = f"{dashboard_name}|{theme}|{coerced_project}"'` → 1 match (covers the f-string assignment)
  - `grep -c 'hashlib.sha256(raw.encode()).hexdigest()'` → 1 match (covers the hash call)
- **Impact:** None on behavior — the hash formula is exactly as prescribed. Classification: acceptance-criteria-wording mismatch (not a code deviation).

**Deferred: Broader pytest suite (test_session_lifecycle.py, test_message_routing.py) not run**

- **Issue:** The plan-level verification calls for running `python3 -m pytest tests/test_router.py tests/test_session_lifecycle.py tests/test_message_routing.py -x`. `test_router.py` passes all 17 tests cleanly, but `test_session_lifecycle.py` and `test_message_routing.py` cannot be collected — both import `src.ui.session`, which imports `claude_agent_sdk`, which is not installed in this worktree's Python 3.9 environment.
- **Evidence this is pre-existing:** I re-ran the same collection against an unmodified tree (`git stash` → collect → `git stash pop`) and got the identical `ModuleNotFoundError: No module named 'claude_agent_sdk'`. The failure is orthogonal to my changes.
- **Resolution:** Out-of-scope per deviation Rule (SCOPE BOUNDARY) — logged here for the verifier. No fix attempted. `test_router.py` directly covers the modified handler (`save_build`) and passes cleanly.
- **Classification:** Pre-existing environment constraint, not a regression.

No Rule 1, 2, or 3 auto-fixes were required — the plan executed as written with only the acceptance-criterion wording substitution above.

## Known Stubs

None. All three tasks ship fully functional code paths:

- `_generate_build_hash` is now a real hash function with determinism guarantees (not a stub).
- `_parse_run_arguments` and `_derive_dashboard_name` are fully implemented and cover all documented edge cases (empty prompt, unbalanced quotes, stopwords, punctuation).
- The 409 guard in `save_build` triggers on a real identity comparison — no placeholders or TODO branches.

The downstream consumer of `--hash <hash8>` (the agent prompt in `.claude/commands/dash/studio/create.md`) is intentionally deferred to **Plan 48-02** — this is documented in the plan's own `<context>` block and is NOT a stub in this plan's deliverables. Until Plan 48-02 ships, `--hash` is appended to arguments but not yet consumed by the agent.

## Threat Flags

None. All changes are behind the existing `Depends(_verify_ui_token)` bearer-auth dependency (count unchanged at 14). No new network endpoints, file-system writes, or privilege boundaries introduced. The new 409 detail dict exposes `existing.{dashboard_name,theme,project}` to an already-authenticated operator — captured as accepted threat T-48-03 in the plan's threat register.

## Self-Check: PASSED

- Files claimed modified exist and contain the documented changes:
  - `agent-gateway/src/ui/session.py` — FOUND (`_generate_build_hash` signature + body match, `_FILE_PATH_RE` comment expanded)
  - `agent-gateway/src/ui/router.py` — FOUND (helpers at L41-117, `/ui/run` hash-injection block at L304-347, Step 1b collision check inside `save_build`)
- Commits claimed exist in `git log`:
  - `2533eb4` — FOUND (feat(48-01): refactor _generate_build_hash to content-addressed formula (LIFE-04))
  - `ba6069a` — FOUND (feat(48-01): inject server-computed hash into /ui/run arguments (LIFE-04))
  - `9dc73a5` — FOUND (feat(48-01): add identity-collision 409 to save_build (LIFE-05))
- SUMMARY.md location: `.planning/phases/48-hash-prefixed-deterministic-naming/48-01-SUMMARY.md` — written

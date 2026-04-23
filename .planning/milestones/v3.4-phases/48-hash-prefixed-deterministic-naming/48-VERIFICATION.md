---
phase: 48-hash-prefixed-deterministic-naming
verified: 2026-04-22T00:00:00Z
status: human_needed
score: 6/6 automated must-haves verified (2 live-gateway smoke checks deferred to human)
human_verification:
  - test: "KV collision rejection — double POST /ui/builds with same hash_id but different (dashboard_name, theme, project) identity"
    expected: "Second POST returns HTTP 409 with body.detail.error == 'hash_id_identity_mismatch'; third POST with identity matching the first returns 200 and preserves original created_at"
    why_human: "Requires live gateway + Splunk KV Store round-trip; Phase 47 read-modify-write guard + Phase 48 Step 1b can only be exercised end-to-end against real KV Store, not mockable inline"
  - test: "Hash injection wires through to agent arguments — POST /ui/run with command='dash:studio:create' and arguments='foo bar --theme ocean --project lab'"
    expected: "Gateway logs / session.arguments show enriched string containing '--hash <8-hex-chars>' and '--name foo-bar' appended by run_workflow before agent launch"
    why_human: "Requires running gateway with a live session manager; the code-shape checks confirm the injection is wired (run_workflow lines 354-367), but observing the end-to-end transmission to the Claude agent needs a live invocation"
  - test: "End-to-end build flow — trigger Create wizard with prompt 'test dashboard', theme 'ocean-glass', project 'Ninja_Lab'"
    expected: "Agent writes projects/Ninja_Lab/dashboards/test-dashboard--ocean-glass--v1--<hash8>.{json,xml}; builds list shows clean label 'test-dashboard' (no hash suffix); Splunk view name and deploy URL both carry the 4-segment hash"
    why_human: "Full wizard → gateway → agent → filesystem → Splunk REST → UI display chain; requires running stack and visual verification of label column in builds list (LIFE-04 SC-4)"
---

# Phase 48: Hash-Prefixed Deterministic Naming Verification Report

**Phase Goal:** Deployed view filenames carry a deterministic 8-char hash so rebuilds are idempotent-by-identity and different dashboards with the same display name never collide in KV Store.

**Verified:** 2026-04-22
**Status:** human_needed (all code-shape checks pass; three live-gateway behaviors deferred to human verification)
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Hash formula is `sha256(f"{name}\|{theme}\|{project}")[:8]` computed server-side | ✓ VERIFIED | `agent-gateway/src/ui/session.py:199-201` — `coerced_project = project or "default"; raw = f"{dashboard_name}\|{theme}\|{coerced_project}"; return hashlib.sha256(raw.encode()).hexdigest()[:8]` |
| 2 | `_FILE_PATH_RE` tolerates 4-segment filename `<name>--<theme>--v<N>--<hash8>.xml` | ✓ VERIFIED | `session.py:170` — regex `projects/[^\s]+/dashboards/[^\s]+\.(?:json\|xml)` with permissive `[^\s]+` class that spans `--` segments; spot-check (run above) confirms findall returns both legacy and 4-segment paths intact |
| 3 | `/ui/run` injects `--hash <hash8>` server-side before agent launch | ✓ VERIFIED | `router.py:354-367` — `run_workflow` parses args via `_parse_run_arguments`, computes `hash8 = _generate_build_hash(name, theme, project)`, appends `--hash {hash8}` (and `--name` if absent) to `enriched_arguments` before `manager.create_session(...)` |
| 4 | `save_build` rejects same `hash_id` with different `(name, theme, project)` identity → HTTP 409 | ✓ VERIFIED | `router.py:957-1009` — Step 1b compares `existing_triple != incoming_triple` with `.strip()` + empty-project coercion; raises `HTTPException(status_code=409, detail={"error": "hash_id_identity_mismatch", ...})` before any write |
| 5 | `create.md` documents `--hash` threading + clean display label (no hash in label column) | ✓ VERIFIED | `.claude/commands/dash/studio/create.md` — §Parse Arguments L14-17 (hash opaque-input directive), §Step 1 L65-67 (HASH8 capture), §Step 4 L208-223 (4-segment composition + VERBATIM directive + Anti-Pattern 1 citation), §Step 13 L327-329 (`Dashboard label: \`<BASE_NAME>\`` clean-label rule) |
| 6 | Anti-Pattern 1 (no browser hashing) enforced — grep `apps_source/` for crypto.subtle/sha256 | ✓ VERIFIED | `grep -rn 'crypto.subtle\|subtle.digest\|sha256\|SHA-256' apps_source/Splunk_Ninja/ui-src/src/` → **0 matches**. Hash is only computed in `agent-gateway/src/ui/session.py:199-201` (single origin) |

**Score:** 6/6 automated truths verified. Three live-gateway smoke checks (KV collision POST cycle, /ui/run hash-injection log, end-to-end wizard build) deferred to human verification because they require a running stack.

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `agent-gateway/src/ui/session.py` | Content-addressed `_generate_build_hash(name, theme, project)`, 4-segment-tolerant `_FILE_PATH_RE` | ✓ VERIFIED | L173-201 signature matches; docstring cites Pitfall 1 + Anti-Pattern 1; pipe separator; "default" coercion; 8-char lowercase hex output; regex at L170 with expanded comment L164-169 |
| `agent-gateway/src/ui/router.py` | `_parse_run_arguments`, `_derive_dashboard_name`, /ui/run hash injection, save_build Step 1b collision 409 | ✓ VERIFIED | Helpers at L43-117; hash-injection block L354-367; Step 1b collision check L957-1009; ast.parse clean; 17/17 router tests pass |
| `.claude/commands/dash/studio/create.md` | Agent prompt threads `--hash`, composes 4-segment filename, presents clean `<BASE_NAME>` label | ✓ VERIFIED | --hash bullet at L14-17 (Anti-Pattern 1 cited); HASH8 capture at L65-67; 4-segment composition at L210-211; VERBATIM / "Do NOT compute it yourself" at L218-220; Dashboard label directive at L327-329; 5lq guard `NEVER ask the user to pick a theme` still intact at L112 |

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|----|--------|---------|
| `/ui/run run_workflow` | `_generate_build_hash` in session.py | Local import + call with parsed (name, theme, project) | ✓ WIRED | `router.py:343` — `from src.ui.session import _generate_build_hash`; `router.py:361` — `hash8 = _generate_build_hash(name, theme, project)`; invoked only when `body.command == "dash:studio:create"` |
| `save_build` | Splunk KV Store GET `/ninja_dashboard_builds/{hash_id}` | Pre-write GET (Phase 47) + identity-triple comparison (Phase 48) | ✓ WIRED | `router.py:957-1009` — reads `existing` dict from Phase 47's pre-write GET; compares triples; raises 409 on mismatch; Step 2/3/4 guard unchanged (grep counts: `resolved_created_at`=3, `resolved_updated_at`=3, `Pitfall 3`=3 — all match Phase 47 baseline) |
| `_auto_deploy_to_splunk` | Splunk REST `/data/ui/views/{view_name}` | `view_name = full_path.stem` — now carries 4-segment hash | ✓ WIRED | Unchanged from prior phases; `full_path.stem` already picks up whatever filename the agent writes. When Plan 02's agent produces `test-dashboard--ocean-glass--v1--abc12345.xml`, stem becomes `test-dashboard--ocean-glass--v1--abc12345` — passed through verbatim as view_name |
| Gateway enrichment | `create.md §Parse Arguments` | CLI flag `--hash <hash8>` treated as opaque input | ✓ WIRED | Documented in create.md L14-17; Plan 01 injects the flag at L365; Plan 02 parses it at L65-67 and threads into filename at L210-211 |
| `create.md §Step 4 DASHBOARD_NAME composition` | Agent file-write paths | Append `--<HASH8>` as 4th segment when HASH8 present | ✓ WIRED | `create.md:210-211` — `DASHBOARD_NAME = <BASE_NAME>--<THEME_NAME>--v<N>--<HASH8>`; `create.md:246` — Step 6 reinforcement "Write to exactly those paths — do not alter the filename" |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|--------------------|--------|
| `_generate_build_hash` | `raw` (f-string of 3 identity components) | Function arguments from caller | Yes — real SHA256 over real identity tuple; deterministic across invocations | ✓ FLOWING |
| `run_workflow` hash injection | `enriched_arguments` | `body.arguments` (from /ui/run POST) + `hash8` (from _generate_build_hash call) | Yes — computed in-line; unit test spot-check confirms 8-hex output; existing `--hash ` tokens not clobbered | ✓ FLOWING |
| `save_build` Step 1b collision check | `existing_triple` / `incoming_triple` | Phase 47's pre-write GET (existing) + RunRequest body (incoming) | Yes — reads real KV response shape; compares real identity tuples with defensive .strip() + "default" coercion on both sides | ✓ FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Hash formula determinism / slug-collision immunity / 8-hex format | `python3 -c` inline SHA256 check — 4 assertions | PASS | ✓ PASS |
| `_FILE_PATH_RE` captures both 3-segment and 4-segment filenames | `python3 -c` inline regex findall over mixed text — 3 assertions | PASS | ✓ PASS |
| `session.py` AST parses | `python3 -c "import ast; ast.parse(...)"` | PASS | ✓ PASS |
| `router.py` AST parses | `python3 -c "import ast; ast.parse(...)"` | PASS | ✓ PASS |
| Router pytest suite | `cd agent-gateway && pytest tests/test_router.py -x` | 17 passed in 1.54s | ✓ PASS |
| Phase 47 guard regression | `grep -c resolved_created_at`=3, `resolved_updated_at`=3, `Pitfall 3`=3 — matches Phase 47 baseline | PASS | ✓ PASS |
| Browser-side hashing forbidden (Anti-Pattern 1) | `grep -rn 'crypto.subtle\|subtle.digest\|sha256\|SHA-256' apps_source/Splunk_Ninja/ui-src/src/` | 0 matches | ✓ PASS |
| create.md markdown structure | 7 HASH8 refs, 2 Anti-Pattern 1, 2 LIFE-04, 1 VERBATIM, 2 NEVER compute, 1 Dashboard label `<BASE_NAME>`, 5lq guard intact | PASS | ✓ PASS |
| Live KV collision rejection (double-POST different identity → 409) | Requires running gateway + KV Store | — | ? SKIP (→ human_verification) |
| Live /ui/run hash-injection log observation | Requires running gateway | — | ? SKIP (→ human_verification) |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| LIFE-04 | 48-01, 48-02 | Deployed view filenames use hash-prefixed naming `<name>--<theme>--v<N>--<hash8>.xml` with 8-char hash computed server-side from name+theme+project identity — not embedded in display label | ✓ SATISFIED | Server-side hash formula (session.py L173-201); server-side injection (router.py L354-367); agent threading (create.md §Step 4); clean-label directive (create.md §Step 13); browser-hashing forbidden (grep=0 in apps_source/) |
| LIFE-05 | 48-01 | Before KV upsert, gateway checks for hash collisions via pre-write GET; if an existing `_key` is found with a different identity, upsert is rejected or hash is lengthened — never silent overwrite | ✓ SATISFIED | Step 1b collision check (router.py L957-1009); HTTP 409 with `detail.error == "hash_id_identity_mismatch"`; Phase 47 pre-write GET reused; `existing_triple != incoming_triple` comparison with defensive coercion |

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| (none) | — | No TODO/FIXME/placeholder patterns introduced in this phase's changes | ℹ️ Info | `_generate_build_hash` is a real function; collision check is a real comparison; create.md directives are executable agent instructions. Zero stubs. |

Anti-Pattern 1 (no browser hashing) actively enforced: `grep -rn 'crypto.subtle\|subtle.digest\|sha256\|SHA-256' apps_source/Splunk_Ninja/ui-src/src/` returns 0 matches.

### Human Verification Required

Three live-stack behaviors cannot be exercised from static code analysis. All code-shape checks pass; these smoke tests confirm the end-to-end wiring against a running gateway:

#### 1. KV Collision Rejection Round-Trip

**Test:**
- POST `/ui/builds` with `hash_id=TEST48`, `dashboard_name="a"`, `theme="oc"`, `project="p"` → expect HTTP 200 insert.
- POST `/ui/builds` with `hash_id=TEST48`, `dashboard_name="b"`, `theme="oc"`, `project="p"` → expect HTTP **409** with `detail.error == "hash_id_identity_mismatch"` and populated `detail.existing` + `detail.incoming` dicts.
- POST `/ui/builds` with `hash_id=TEST48`, `dashboard_name="a"`, `theme="oc"`, `project="p"` again → expect HTTP 200 update, `created_at` unchanged from first POST.

**Expected:** Second POST surfaces the 409; third POST inherits `created_at` cleanly (Phase 47 read-modify-write guard intact).

**Why human:** Requires live gateway + Splunk KV Store round-trip. The code-shape comparison passes inline, but observing the HTTP status and response body depends on a real KV roundtrip that cannot be mocked cheaply.

#### 2. Hash Injection Wires Through

**Test:** POST `/ui/run` with `command="dash:studio:create"` and `arguments="foo bar --theme ocean --project lab"`.

**Expected:** Gateway logs (or inspection of the resulting session's `arguments` field) show the enriched string contains `--hash <8-hex-chars>` and `--name foo-bar` appended after the original arguments.

**Why human:** The hash-injection code at router.py L354-367 is statically confirmed, but observing the transmitted string arriving at the Claude agent's context requires a live session.

#### 3. End-to-End Build Flow (Label/Filename Separation)

**Test:** Trigger the Create wizard in the UI with prompt "test dashboard", theme "ocean-glass", project "Ninja_Lab".

**Expected:**
- Agent writes `projects/Ninja_Lab/dashboards/test-dashboard--ocean-glass--v1--<hash8>.{json,xml}` (4-segment filename).
- Builds list in the UI shows **Label column = "test-dashboard"** (clean, no hash suffix) — per LIFE-04 SC-4.
- Splunk view name is `test-dashboard--ocean-glass--v1--<hash8>` (hash visible in URL).
- Rebuilding the same (prompt, theme, project) triple produces the same `<hash8>` → Phase 47's read-modify-write guard hits UPDATE path, `created_at` preserved.

**Why human:** Full wizard → gateway → agent → filesystem → Splunk REST → UI display chain requires the running stack and visual verification of the label column (LIFE-04 SC-4 is a UI/UX guarantee, not a programmatic check).

### Gaps Summary

No gaps. All six code-shape must-haves verified:

1. **Hash formula** — pipe separator, "default" coercion, 8-lowercase-hex SHA256 output, server-side only. ✓
2. **Regex 4-segment tolerance** — `[^\s]+` permissive class handles 4-segment filenames without change; comment updated. ✓
3. **/ui/run injection** — `run_workflow` parses args, computes hash, appends `--hash` + `--name` (if absent) only for `dash:studio:create`. ✓
4. **save_build 409 collision** — Step 1b compares identity triples with defensive coercion; raises 409 with `hash_id_identity_mismatch` error before any write; Phase 47 guard untouched on happy path. ✓
5. **create.md threading** — --hash documented as opaque input, HASH8 captured in Step 1, 4-segment DASHBOARD_NAME composed in Step 4 with VERBATIM + Anti-Pattern 1 enforcement, clean label separated in Step 13; 5lq theme-picker guard preserved. ✓
6. **Anti-Pattern 1 guard** — zero browser-side hash computations in `apps_source/Splunk_Ninja/ui-src/src/`. ✓

Commits `2533eb4`, `ba6069a`, `9dc73a5`, `bddc25e` all present; 17/17 router tests pass; both modified Python files parse cleanly.

**Status is `human_needed`** (not `passed`) because LIFE-04/SC-1 and LIFE-05 each have live-gateway behaviors (HTTP 409 round-trip, /ui/run argument enrichment in a real session, UI label display) that belong to human smoke testing — the phase's code shape is fully correct, but the runtime contracts need hand-exercised confirmation against the running Splunk + gateway stack before closure.

---

*Verified: 2026-04-22*
*Verifier: Claude (gsd-verifier)*

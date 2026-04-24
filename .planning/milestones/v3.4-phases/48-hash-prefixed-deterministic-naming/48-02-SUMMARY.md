---
phase: 48-hash-prefixed-deterministic-naming
plan: "02"
subsystem: dashboard-lifecycle/agent-prompt
tags: [agent-prompt, create-md, hash-threading, deterministic-naming, LIFE-04]

# Dependency graph
requires:
  - phase: 48-hash-prefixed-deterministic-naming
    provides: "Plan 01 gateway hash-injection contract (`--hash <hash8>` in /ui/run arguments)"
provides:
  - ".claude/commands/dash/studio/create.md agent prompt that consumes `--hash` verbatim"
  - "4-segment output filename format (`<name>--<theme>--v<N>--<hash8>.{json,xml}`)"
  - "Display-name / filename separation: clean `<BASE_NAME>` for label, hashed path for files/URLs"
  - "Explicit agent-side prohibition on self-computed hashes (sha256/uuid/md5/Date.now())"
affects:
  - "Plan 49 (source-field inversion): filenames written by the agent now carry the hash; downstream consumers can rely on full_path.stem including hash8"
  - "Plan 50 (push-only deploy): 4-segment filename is the stable identity across REST upsert cycles"

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Server → agent contract via opaque CLI flag (--hash treated as string; never computed by consumer)"
    - "4-segment output filename (<name>--<theme>--v<N>--<hash8>) for dashboards produced under gateway orchestration"
    - "Label/path separation: clean <BASE_NAME> in UI copy, hashed identifier in file path and view name"

key-files:
  created: []
  modified:
    - .claude/commands/dash/studio/create.md

key-decisions:
  - "Do NOT modify scripts/deploy-dashboard.sh — its --auto regex rejects 4-segment filenames, but gateway-triggered deploys go through _auto_deploy_to_splunk (not the shell script), and CLI users fall through to explicit-name mode which already accepts any filename"
  - "Hash fallback behavior: bare-CLI invocation (no --hash from gateway) falls back to the 3-segment legacy filename — backward compatible for offline users"
  - "Label copy in Step 13: `Dashboard label: <BASE_NAME>` is a directive to the agent, not a template — agents composing summaries for end users must show the clean name, never the hashed one"
  - "All five edits are additive to existing sections (no section rewrite); the 5lq theme-picker guard in §2c remains fully intact (PITFALLS.md §Pitfall 7 regression protection)"

patterns-established:
  - "Agent-prompt hash threading: gateway injects opaque identifier, agent uses verbatim — never generates or modifies"
  - "Dual filename format support: legacy 3-segment (CLI) + new 4-segment (gateway-orchestrated) coexist cleanly"

requirements-completed: [LIFE-04]

# Metrics
duration: 2m 00s
completed: "2026-04-23T01:21:25Z"
tasks: 1
files_modified: 1
---

# Phase 48 Plan 02: Hash Threading Through Agent Prompt Summary

Agent prompt `/dash:studio:create` now accepts `--hash <hash8>` and `--name <name>` as opaque server-injected CLI flags, composes a 4-segment filename (`<name>--<theme>--v<N>--<hash8>.{json,xml}`) when the gateway provides a hash, and presents a clean `<BASE_NAME>` label to users while keeping the hash visible in file paths, view names, and deploy URLs — completing the hash-propagation chain from gateway (Plan 01) through to Splunk filesystem.

## Performance

- **Duration:** 2m
- **Started:** 2026-04-23T01:19:37Z
- **Completed:** 2026-04-23T01:21:25Z
- **Tasks:** 1
- **Files modified:** 1

## Accomplishments

- Agent prompt now consumes gateway-computed hash verbatim (LIFE-04 / SC-1 end-to-end complete)
- Display-name / path separation enforced in §Step 13: `Dashboard label: <BASE_NAME>` (clean), file paths carry `--<HASH8>` suffix (LIFE-04 / SC-4)
- Explicit "NEVER compute" prohibition added (sha256/uuid/md5/Date.now() all banned) — redundant with PITFALLS.md Anti-Pattern 1 for defense-in-depth
- 5lq regression guard (`NEVER ask the user to pick a theme`) verified intact (PITFALLS.md §Pitfall 7)
- Fallback path for bare CLI invocation preserved: 3-segment filename still works when `--hash` is absent
- No code files modified — prompt-only change, verified by `git diff --stat`

## Task Commits

1. **Task 1: Thread --hash and --name flags into create.md agent prompt** — `bddc25e` (feat)

## Files Created/Modified

- `.claude/commands/dash/studio/create.md` — 51 insertions, 8 deletions across five discrete, localized edits:
  - **§Parse Arguments (edit 1a):** Added `--hash` and `--project` bullets; clarified `--name` as server-injected for UI-triggered builds (inserted before the existing `--skip-planning` bullet, preserving the rest of the list).
  - **§Step 1 Parse and Prepare (edit 1b):** Appended a paragraph that captures `--hash` as `HASH8` (opaque), with explicit fallback to empty string when absent.
  - **§Step 4 Determine Versioned Name (edit 1c):** Added "Filename composition (LIFE-04 / SC-1)" sub-block with two bullets (HASH8 present → 4-segment; HASH8 empty → 3-segment), followed by a CRITICAL directive that bans self-computed hashes and cites PITFALLS.md Anti-Pattern 1 + §Pitfall 1.
  - **§Step 6 Launch the Dashboard Builder Agent (edit 1d):** Added one reinforcing paragraph after the `Output XML:` line confirming the agent must write to the exact paths without alteration.
  - **§Step 13 Present Results (edit 1e):** Replaced the output-files list with a version that separates the clean `<BASE_NAME>` label (LIFE-04 / SC-4 directive) from the hashed `<DASHBOARD_NAME>` paths; updated the deploy command to use explicit-name mode (4-segment filenames are incompatible with `--auto`).

## Before / After Snippets

### Edit 1a: §Parse Arguments

**Before (L9):**

```markdown
- **--name** (optional): Dashboard name/ID for the output file
- **--skip-planning** (optional): Skip the interactive planning phase and go straight to building
```

**After (L9-21):**

```markdown
- **--name** (optional; server-injected for UI-triggered builds): Dashboard
  name/ID for the output file. When invoked from the Create wizard, the gateway
  derives this from the prompt and injects it so the filename matches the
  server-computed `--hash`. CLI users may still omit it (falls back to Step 1
  derivation); UI users always receive it.
- **--hash** (server-injected): 8-char lowercase hex hash computed by the gateway
  from `(name, theme, project)` identity. **Treat this as opaque input** — use it
  verbatim as the fourth segment of the output filename. NEVER compute or modify
  this value yourself. See `.planning/research/PITFALLS.md` Anti-Pattern 1.
- **--project** (optional): Ninja workspace/project name used by the gateway for
  hash derivation. You may ignore it in your output unless the description asks
  you to scope data to a specific project.
- **--skip-planning** (optional): Skip the interactive planning phase and go straight to building
```

### Edit 1b: §Step 1 Parse and Prepare

**Before (L50-52):**

```markdown
### Step 1: Parse and Prepare

Determine the dashboard base name from `--name` flag or by deriving from the description (first 3-4 meaningful words, lowercase, hyphens, no special characters or underscores).
```

**After:** Same content plus a new paragraph:

```markdown
Capture the `--hash` flag value if present — store it as `HASH8` (an opaque
8-char lowercase hex string from the gateway). If `--hash` is absent (bare CLI
invocation, no gateway in front), leave `HASH8` empty and fall back to the
3-segment filename format in Step 4.
```

### Edit 1c: §Step 4 Determine Versioned Name

**Before (L189-191):**

```markdown
Parse the results to find the highest version number and increment by 1. If no matches, start at `v1`.

Set `DASHBOARD_NAME` = `<BASE_NAME>--<THEME_NAME>--v<N>` (e.g., `splunk-usage-stats--liquidglass--v1`).
```

**After:**

```markdown
Parse the results to find the highest version number and increment by 1. If no
matches, start at `v1`.

**Filename composition (LIFE-04 / SC-1):**

- **If `HASH8` was provided** (Step 1 captured `--hash` from the server):
  `DASHBOARD_NAME` = `<BASE_NAME>--<THEME_NAME>--v<N>--<HASH8>`
  (e.g., `splunk-usage-stats--liquidglass--v1--a3f8b2c1`)

- **If `HASH8` is empty** (bare CLI invocation):
  `DASHBOARD_NAME` = `<BASE_NAME>--<THEME_NAME>--v<N>`
  (e.g., `splunk-usage-stats--liquidglass--v1`)

**CRITICAL: Use `HASH8` VERBATIM.** Do NOT compute it yourself (no `sha256`,
`uuid`, `md5`, `Date.now()`, or any other derivation). The hash is content-
addressed by the gateway from `(name, theme, project)` identity — fabricating
your own value breaks `created_at` inheritance across rebuilds and can silently
overwrite unrelated records in KV Store. See `.planning/research/PITFALLS.md`
Anti-Pattern 1 and §Pitfall 1.
```

### Edit 1d: §Step 6 Launch the Dashboard Builder Agent

**Before (after `Output XML: ...`):** blank line, then `Specific requirements from planning:`

**After:** New paragraph inserted between `Output XML:` and `Specific requirements from planning:`:

```markdown
The `<DASHBOARD_NAME>` you received already includes the full `--<HASH8>`
segment when the gateway provided one. Write to exactly those paths —
do not alter the filename.
```

### Edit 1e: §Step 13 Present Results

**Before:**

```markdown
Once validation passes, present to the user:
- Summary of what was built (panels, data sources, inputs, tabs)
- App context: `<APP_NAME>`
- Validation result (pass/warnings)
- Output files:
  - `projects/<app>/dashboards/<name>.json` — raw JSON definition (for editing in Dashboard Studio source editor)
  - `projects/<app>/dashboards/<name>.xml` — full XML envelope (for REST API deployment or filesystem copy)
- Deploy command: `SPLUNK_APP=<app> ./scripts/deploy-dashboard.sh projects/<app>/dashboards/<name>.json --auto`
- Live validation: `python3 scripts/validate-dashboard.py --live projects/<app>/dashboards/<name>.json`
```

**After:**

```markdown
Once validation passes, present to the user:
- Summary of what was built (panels, data sources, inputs, tabs)
- Dashboard label: `<BASE_NAME>` (LIFE-04 / SC-4 — show the CLEAN name in the
  "Dashboard" / "Label" field. The hash must appear ONLY in file paths, the
  view name, and the deploy URL — NEVER as a suffix on the label.)
- App context: `<APP_NAME>`
- Validation result (pass/warnings)
- Output files (hash visible in path, as intended):
  - `projects/<APP_NAME>/dashboards/<DASHBOARD_NAME>.json` — raw JSON definition
    (for editing in Dashboard Studio source editor)
  - `projects/<APP_NAME>/dashboards/<DASHBOARD_NAME>.xml` — full XML envelope
    (for REST API deployment or filesystem copy)
- Deploy command: `SPLUNK_APP=<APP_NAME> ./scripts/deploy-dashboard.sh projects/<APP_NAME>/dashboards/<DASHBOARD_NAME>.json <BASE_NAME> <THEME_NAME>`
  (use explicit-name mode for 4-segment filenames; `--auto` mode works only
  for legacy 3-segment names)
- Live validation: `python3 scripts/validate-dashboard.py --live projects/<APP_NAME>/dashboards/<DASHBOARD_NAME>.json`
```

## Verification Results

### Task 1 acceptance criteria

| Check | Expected | Actual |
| ----- | -------- | ------ |
| `grep -c '^- \*\*--hash\*\*' .claude/commands/dash/studio/create.md` | 1 | 1 |
| `grep -c '^- \*\*--project\*\* (optional)' .claude/commands/dash/studio/create.md` | 1 | 1 |
| `grep -c 'HASH8' .claude/commands/dash/studio/create.md` | ≥4 | 7 |
| `grep -c '<BASE_NAME>--<THEME_NAME>--v<N>--<HASH8>' .claude/commands/dash/studio/create.md` | ≥1 | 1 |
| `grep -c 'Anti-Pattern 1' .claude/commands/dash/studio/create.md` | ≥1 | 2 |
| `grep -cE 'VERBATIM' .claude/commands/dash/studio/create.md` | ≥1 | 1 |
| `grep -cE 'NEVER compute\|Do NOT compute it yourself' .claude/commands/dash/studio/create.md` | ≥1 | 2 |
| `grep -c 'LIFE-04' .claude/commands/dash/studio/create.md` | ≥2 | 2 |
| `grep -c 'Dashboard label: \`<BASE_NAME>\`' .claude/commands/dash/studio/create.md` | 1 | 1 |
| `grep -c '5lq' .claude/commands/dash/studio/create.md` | 0 | 0 |
| `grep -c 'NEVER ask the user to pick a theme' .claude/commands/dash/studio/create.md` | ≥1 | 1 |
| Markdown fence balance | even | 22 (even) |
| All five affected headers present | all | all 5 |

### Plan-level verification

1. **Structural integrity (fences + headers):**
   - Code fences: 22 (even) ✓
   - `## Parse Arguments` present ✓
   - `### Step 1: Parse and Prepare` present ✓
   - `### Step 4: Determine Versioned Name` present ✓
   - `### Step 6: Launch the Dashboard Builder Agent` present ✓
   - `### Step 13: Present Results` present ✓

2. **Hash directives:**
   - `HASH8` = 7 occurrences (expected ≥4) ✓
   - `VERBATIM` = 1 (expected ≥1) ✓
   - `Anti-Pattern 1` = 2 (expected ≥1) ✓
   - `LIFE-04` = 2 (expected ≥2) ✓

3. **5lq regression guards (PITFALLS.md §Pitfall 7):**
   - `NEVER ask the user to pick a theme` = 1 (expected ≥1) ✓

4. **Display name separation (LIFE-04 SC-4):**
   - `Dashboard label: \`<BASE_NAME>\`` = 1 (expected 1) ✓
   - `NEVER as a suffix on the label` = 1 (expected 1) ✓

5. **End-to-end dry run (manual, requires live wizard):** deferred to actual UI-triggered build — covered by Plan 01's deferred verification item "Hash injection wires through" (SUMMARY 48-01).

6. **Rebuild idempotency (LIFE-04 SC-2 full chain):** deferred to live build flow. Logic is sound: hash is content-addressed from `(name, theme, project)` — version change does not affect hash, so rebuild → same hash_id → Phase 47 guard UPDATE path → `created_at` preserved.

### Code-scope confirmation

```bash
$ git diff --stat ab85a67..HEAD
 .claude/commands/dash/studio/create.md | 59 +++++++++++++++++++++++++++++-----
 1 file changed, 51 insertions(+), 8 deletions(-)
```

**Single file modified — `.claude/commands/dash/studio/create.md` only.** No code files, no deploy scripts, no tests touched (as prescribed).

### PITFALLS.md §Pitfall 7 regression guards (5lq preservation)

The plan explicitly calls out that the 5lq "NEVER ask the user to pick a theme" directive in §2c must survive the edits. Verified:

```bash
$ grep -n 'NEVER ask the user to pick a theme' .claude/commands/dash/studio/create.md
96:runs. NEVER ask the user to pick a theme — the form's theme dropdown always
```

The directive is preserved verbatim at L96 (§Step 2c: Color theme resolution). The §2c block as a whole is untouched by this plan's edits — all five edits landed in §Parse Arguments, §Step 1, §Step 4, §Step 6, and §Step 13. No collateral damage to the quick-task regression guards.

## Decisions Made

- **Do NOT modify `scripts/deploy-dashboard.sh`:** The script's `--auto` regex matches only 3-segment names, but gateway-triggered deploys bypass the script entirely (via `_auto_deploy_to_splunk`), and CLI users retain explicit-name mode. The plan's §interfaces block documented this as verified read-only; no functional regression. Documented in Step 13 by instructing the agent to emit the explicit-name form (`<file> <base-name> <theme-name>`) instead of `--auto` for 4-segment filenames.
- **Additive edits over section rewrites:** Every edit extends existing content rather than replacing whole blocks. This minimizes diff surface area and preserves adjacent directives (notably the §2c 5lq guard) without risk of accidental deletion.
- **Bare-CLI fallback (HASH8 empty):** Preserves backward compatibility for offline invocations and existing CLI workflows. The agent falls through to the legacy 3-segment filename when no gateway-provided hash is available — documented in both Step 1 (capture) and Step 4 (branch).
- **Two-pronged "never compute" prohibition:** The same anti-pattern is called out in §Parse Arguments (initial directive) AND §Step 4 (enforcement during name composition). This redundancy is intentional — T-48-07 (Tampering: agent re-computes its own hash) is the highest-severity threat in the plan's STRIDE register.

## Deviations from Plan

None - plan executed exactly as written.

All five edits (1a–1e) landed in the exact §sections the plan specified, with the exact content templates the plan provided. Every acceptance criterion passes on the first try. No Rule 1/2/3 auto-fixes were required. No architectural decisions needed.

The `scripts/deploy-dashboard.sh` "no changes needed" determination in the plan was honored — the script is intentionally NOT modified.

## Issues Encountered

None.

## Known Stubs

None. The change is prompt-only: `.claude/commands/dash/studio/create.md` now contains fully actionable instructions that the agent will execute the next time `/dash:studio:create` is invoked (either via CLI or via the gateway's enriched `/ui/run` arguments). No placeholders, no TODOs, no deferred wiring.

## Threat Flags

None. No new network endpoints, file paths, or trust boundaries introduced. The change is entirely a documentation/prompt edit inside `.claude/commands/` which is read at command-invocation time and does not affect the authenticated API surface. All four STRIDE threats in the plan's register (T-48-07 through T-48-10) are addressed by the shipping edits:

- T-48-07 (Tampering: agent re-computes its own hash) — Mitigated: explicit "VERBATIM" directive + "NEVER compute" prohibition + Anti-Pattern 1 citation (twice: §Parse Arguments + §Step 4).
- T-48-08 (Information Disclosure: hash in user-facing label) — Mitigated: §Step 13 explicitly separates "Dashboard label: `<BASE_NAME>`" (clean) from the hashed file/URL paths.
- T-48-09 (Repudiation: 4-segment filename breaks CLI deploy) — Accepted per plan: CLI users get clear error on `--auto`, fall through to explicit-name mode; gateway users bypass the script. No silent failure.
- T-48-10 (Tampering: 5lq directive accidentally removed) — Mitigated: grep verified the phrase still matches at L96.

## Next Phase Readiness

Plan 48-01 + Plan 48-02 together close LIFE-04 (deterministic hashing end-to-end) and LIFE-05 (identity-collision protection). Phase 48 is now complete; the gateway and agent are in sync on the hash-prefixed filename format.

Ready for Phase 49 (source-field inversion): the agent now writes 4-segment filenames that include the server-computed hash, so Phase 49's downstream consumers can reliably extract the hash via `full_path.stem.split('--')[3]` without a regex fallback.

## Self-Check: PASSED

- Files claimed modified exist and contain the documented changes:
  - `.claude/commands/dash/studio/create.md` — FOUND (all five edits present, 51 insertions / 8 deletions verified via `git diff --stat`)
- Commits claimed exist in `git log`:
  - `bddc25e` — FOUND (`feat(48-02): thread --hash/--name through create.md; enforce verbatim use and clean display label`)
- SUMMARY.md location: `.planning/phases/48-hash-prefixed-deterministic-naming/48-02-SUMMARY.md` — written

---
*Phase: 48-hash-prefixed-deterministic-naming*
*Completed: 2026-04-23*

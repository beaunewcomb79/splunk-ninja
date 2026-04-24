---
phase: 260423-lev
plan: 01
subsystem: dashboard-tooling
tags: [validator, dashboard-studio, splunk, agent-docs, charset]

requires: []
provides:
  - "`DS_NAME_PATTERN` regex check in validate-dashboard.py that rejects data source `name` values containing characters outside `[A-Za-z0-9 _.-]`"
  - "Builder + Optimizer agent guidance to produce compliant `name` values at build/rename time"
  - "Schema reference subsection documenting the charset rule alongside ID naming conventions"
affects: [dashboard-builder, dashboard-optimizer, dash:studio:fix]

tech-stack:
  added: []
  patterns:
    - "Module-level UPPERCASE compiled regex for validator rules, aligned with existing HEX8_PATTERN style"
    - "Good/bad table pattern for agent-doc charset rules (same style as underLabel brevity and Always/Never tables)"

key-files:
  created: []
  modified:
    - scripts/validate-dashboard.py
    - .claude/agents/dashboard-builder.md
    - .claude/agents/dashboard-optimizer.md
    - references/dashboard-studio-schema.md

key-decisions:
  - "Emit the charset violation as an error, not a warning — Splunk Web throws a modal on dashboard open, so this is a correctness bug, not a style nit"
  - "Skip the check when `name` is absent or empty string (truthy guard) — `name` is an optional display label, not structurally required"
  - "Place the check inside the existing data sources loop (after the type-specific branches) so every ds.search / ds.chain / ds.savedSearch is covered with one rule"
  - "Did NOT backfill existing dashboards — out of scope; this plan ships the rule, the user can run `/dash:studio:fix` against the 10 affected files"

patterns-established:
  - "Charset-enforcement pattern: regex constant at module level + per-item check inside the relevant section loop + CLI `--help` line + agent guidance in both Builder and Optimizer"

requirements-completed: [QUICK-260423-lev]

duration: 3min
completed: 2026-04-23
---

# Phase 260423-lev Plan 01: Data Source Name Charset Validation Summary

**Prevents the "modal error on Studio open" failure mode by validating `dataSources[*].name` against `[A-Za-z0-9 _.-]+` and teaching Builder/Optimizer agents to produce compliant names.**

## Performance

- **Duration:** ~3 min
- **Started:** 2026-04-23T15:29:09Z
- **Completed:** 2026-04-23T15:32:21Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments
- Validator now errors on any data source `name` containing `:`, `|`, `()`, `/`, `?`, `*`, `#`, `&`, quotes, or other punctuation outside the Splunk Studio editor charset.
- Builder agent's Build Order step 1 expanded with a good/bad table and sanitization recipe; Quality Checklist gained a matching charset entry.
- Optimizer agent's Step 2 "Meaningful IDs" and Step 5 rename-reminder list both now enforce the rule.
- Schema reference documents the rule in a dedicated `### \`name\` Field Charset` subsection between ID Naming Convention and Visualization Types.

## Task Commits

Each task was committed atomically:

1. **Task 1: Add data source name charset validator** - `31a7891` (feat)
2. **Task 2: Teach Builder, Optimizer, and schema reference the charset rule** - `a67620e` (docs)

## Files Created/Modified
- `scripts/validate-dashboard.py` - Added `DS_NAME_PATTERN` constant, charset check inside the data sources loop, and a new line in the `--help` "Checks performed" output.
- `.claude/agents/dashboard-builder.md` - Replaced the terse naming-rule run-on with an expanded block (good/bad table + sanitization recipe); added a Quality Checklist item.
- `.claude/agents/dashboard-optimizer.md` - Added charset sub-bullet to Step 2 "Meaningful IDs"; added a sanitize-at-rename-time reminder to the Step 5 Critical list.
- `references/dashboard-studio-schema.md` - Added `### \`name\` Field Charset` subsection immediately after the ID Naming Convention bullets.

## Decisions Made
- Error (not warning) for violations: Splunk Web throws a blocking modal, so this is correctness, not style.
- Skip empty/absent `name` values: the field is optional; only non-empty strings are validated.
- Did NOT touch existing dashboards — rule delivery only. Backfill belongs to `/dash:studio:fix`.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None. Both task verification scripts passed on the first run; no retries needed.

## Pre-Existing Non-Compliant Names (Surfaced by New Rule)

Running the validator across every dashboard under `projects/*/dashboards/*.json`:

- **29** charset-violation errors
- Across **10** distinct dashboards
- **8** of those dashboards now fail validation *solely* because of the new rule (the other 2 had unrelated pre-existing errors).

Sample violations (not exhaustive):
- `"Base: Internal Event Count"` (colon)
- `"Total Events (singlevalue)"` (parens)
- `"KPI - Total Events Over Time (sparkline)"` (parens)
- `"API Base — External Consumers Only"` (em-dash)

**Follow-up recommendation:** Run `/dash:studio:fix` (or manually re-save via Builder/Optimizer with the updated rules) against the 10 affected dashboards to clear the backlog. Once fixed, the validator gate will remain clean going forward because Builder/Optimizer now produce compliant names at generation time.

## Next Phase Readiness
- Rule is live, agents are aware, schema documents it. Any new dashboard generated via `/dash:studio:create` or run through `/dash:studio:optimize` should produce compliant `name` values by construction.
- No blockers.

## Self-Check

- [x] `scripts/validate-dashboard.py` exists and passes `--help` — verified
- [x] Commit `31a7891` present — verified via `git log`
- [x] Commit `a67620e` present — verified via `git log`
- [x] `.claude/agents/dashboard-builder.md` contains expanded rule + checklist item — verified via task 2 verification script
- [x] `.claude/agents/dashboard-optimizer.md` contains charset mention in Step 2 + Step 5 — verified via task 2 verification script (occurrence count >= 2)
- [x] `references/dashboard-studio-schema.md` contains `### \`name\` Field Charset` subsection placed between ID Naming Convention and Visualization Types — verified via task 2 verification script

## Self-Check: PASSED

---
*Phase: 260423-lev — Add data source name validation rule*
*Completed: 2026-04-23*

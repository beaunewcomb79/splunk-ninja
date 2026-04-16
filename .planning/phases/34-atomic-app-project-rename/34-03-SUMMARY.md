---
phase: 34-atomic-app-project-rename
plan: 03
subsystem: infra
tags: [rename, documentation, gitignore, filesystem, agent-commands]

# Dependency graph
requires:
  - phase: 34-01
    provides: Gateway code updated with projects/ paths
  - phase: 34-02
    provides: Frontend code updated with projects/ paths and --project flag
provides:
  - Agent/command markdown files referencing projects/ and --project flag
  - CLAUDE.md documentation with projects/ as workspace directory
  - .gitignore rules targeting projects/ directory
  - Script examples updated to projects/ paths
  - Filesystem rename apps/ -> projects/ via git mv
affects: [all-dashboard-commands, agent-instructions, deploy-scripts]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Dual-prefix path inference in benchmark script (projects/ primary, apps/ backward compat)"

key-files:
  created: []
  modified:
    - ".claude/commands/dash/studio/create.md"
    - ".claude/commands/dash/studio/update.md"
    - ".claude/commands/dash/studio/deploy.md"
    - ".claude/commands/dash/studio/review.md"
    - ".claude/commands/dash/studio/theme.md"
    - ".claude/commands/dash/studio/optimize.md"
    - ".claude/commands/dash/studio/fix.md"
    - ".claude/commands/dash/studio/pull.md"
    - ".claude/commands/dash/studio/theme/create.md"
    - ".claude/agents/dashboard-builder.md"
    - ".claude/agents/dashboard-optimizer.md"
    - ".claude/agents/theme-builder.md"
    - ".claude/agents/dashboard-validator.md"
    - ".claude/agents/dashboard-deploy.md"
    - "CLAUDE.md"
    - ".gitignore"
    - "scripts/deploy-dashboard.sh"
    - "scripts/benchmark-dashboard.py"
    - "scripts/design-analyzer.py"
    - "docs/commands.md"
    - "docs/setup.md"
    - ".claude/commands/sys/git/prepare.md"

key-decisions:
  - "benchmark-dashboard.py infer_app() uses dual-prefix (projects/ then apps/) for backward compat"
  - "Historical plan files and design specs keep original apps/ paths (not load-bearing)"
  - "pull.md sed regex on /opt/splunk/etc/apps/ paths preserved as Splunk-context"

patterns-established:
  - "Splunk-context app references (/opt/splunk/etc/apps/, services/apps/, SPLUNK_APP) never renamed"

requirements-completed: [REN-01, REN-04]

# Metrics
duration: 8min
completed: 2026-04-16
---

# Phase 34 Plan 03: Documentation, Scripts, and Filesystem Rename Summary

**Updated 22 files across agent commands, agent instructions, CLAUDE.md, .gitignore, and scripts, then renamed apps/ to projects/ via git mv**

## Performance

- **Duration:** 8 min
- **Started:** 2026-04-16T03:51:47Z
- **Completed:** 2026-04-16T03:59:55Z
- **Tasks:** 2
- **Files modified:** 22 (plus 26 files renamed via git mv)

## Accomplishments
- All 15 agent/command markdown files updated from apps/ to projects/ workspace paths
- CLAUDE.md fully updated with projects/ as the workspace directory throughout
- .gitignore rules changed from apps/* to projects/* (with Splunk_Ninja exception preserved)
- Scripts (deploy, benchmark, design-analyzer) updated with projects/ examples and paths
- benchmark-dashboard.py infer_app() updated with dual-prefix backward compat logic
- docs/commands.md and docs/setup.md example paths updated
- Filesystem rename completed: `git mv apps projects`
- Post-commit verification grep confirms zero stale workspace apps/ references

## Task Commits

Each task was committed atomically:

1. **Task 1: Update agent command .md files and agent instruction .md files** - `40bea27` (refactor)
2. **Task 2: Update CLAUDE.md, .gitignore, scripts, filesystem rename** - `5ca30c1` (refactor)

## Files Created/Modified

### Task 1 (14 files)
- `.claude/commands/dash/studio/create.md` - 18 workspace path references updated
- `.claude/commands/dash/studio/update.md` - path references and examples updated
- `.claude/commands/dash/studio/deploy.md` - path references updated
- `.claude/commands/dash/studio/review.md` - path references and glob patterns updated
- `.claude/commands/dash/studio/theme.md` - path references updated
- `.claude/commands/dash/studio/optimize.md` - path references and examples updated
- `.claude/commands/dash/studio/fix.md` - path references updated
- `.claude/commands/dash/studio/pull.md` - workspace path references updated (Splunk sed regex preserved)
- `.claude/commands/dash/studio/theme/create.md` - example path updated
- `.claude/agents/dashboard-builder.md` - output path instructions updated
- `.claude/agents/dashboard-optimizer.md` - lookup and dashboard path examples updated
- `.claude/agents/theme-builder.md` - theme directory paths updated
- `.claude/agents/dashboard-validator.md` - example paths updated
- `.claude/agents/dashboard-deploy.md` - file path references updated

### Task 2 (8 files + 26 renamed)
- `CLAUDE.md` - ~15 workspace path references updated across all sections
- `.gitignore` - 4 lines updated (comment + 3 rules: projects/*, !projects/Splunk_Ninja/)
- `scripts/deploy-dashboard.sh` - 3 example path comments updated
- `scripts/benchmark-dashboard.py` - 8 edits: usage examples, docstring, infer_app() dual-prefix logic
- `scripts/design-analyzer.py` - 1 usage example path updated
- `docs/commands.md` - 6 example paths updated
- `docs/setup.md` - 4 path references updated
- `.claude/commands/sys/git/prepare.md` - 1 reference updated
- 26 files renamed via `git mv apps projects`

## Decisions Made
- benchmark-dashboard.py infer_app() uses dual-prefix (try projects/ first, fall back to apps/) for backward compatibility with any callers using old paths
- Historical plan files inside projects/Splunk_Ninja/plans/ retain their original apps/ source paths since they are historical records, not load-bearing references
- Design spec in docs/superpowers/specs/ retains historical apps/ directory tree diagram

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing Critical] Fixed docs/commands.md stale workspace paths**
- **Found during:** Task 2 (post-edit verification sweep)
- **Issue:** docs/commands.md had 6 example commands with apps/ workspace paths not listed in the plan
- **Fix:** Updated all example paths to projects/
- **Files modified:** docs/commands.md
- **Committed in:** 5ca30c1

**2. [Rule 2 - Missing Critical] Fixed docs/setup.md stale workspace paths**
- **Found during:** Task 2 (post-edit verification sweep)
- **Issue:** docs/setup.md had deploy examples and directory tree with apps/ workspace paths
- **Fix:** Updated workspace path references while preserving Splunk filesystem paths
- **Files modified:** docs/setup.md
- **Committed in:** 5ca30c1

**3. [Rule 2 - Missing Critical] Fixed .claude/commands/sys/git/prepare.md stale reference**
- **Found during:** Task 2 (post-edit verification sweep)
- **Issue:** prepare.md referenced "apps/ dashboard files" as files to not touch
- **Fix:** Updated to "projects/ dashboard files"
- **Files modified:** .claude/commands/sys/git/prepare.md
- **Committed in:** 5ca30c1

**4. [Rule 1 - Bug] Fixed benchmark-dashboard.py infer_app() runtime logic**
- **Found during:** Task 2 (verification)
- **Issue:** infer_app() still used parts.index("apps") as runtime path inference -- would fail on new projects/ paths
- **Fix:** Added dual-prefix logic (try "projects" first, fall back to "apps")
- **Files modified:** scripts/benchmark-dashboard.py
- **Committed in:** 5ca30c1

---

**Total deviations:** 4 auto-fixed (3 missing critical, 1 bug)
**Impact on plan:** All auto-fixes necessary for correctness. The plan's file list missed docs/ and sys/git/prepare.md. The benchmark script's infer_app() was load-bearing runtime code that would have broken silently. No scope creep.

## Issues Encountered
None - plan executed smoothly with verification sweep catching the additional files.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- The workspace directory is now projects/ across the entire codebase
- All agent commands will correctly reference projects/ paths when invoked
- Gateway code (Plans 01-02) already handles projects/ paths
- Frontend code (Plan 02) already handles projects/ paths with backward compat
- Ready for Phase 35 (Build Tracking & Sync)

---
*Phase: 34-atomic-app-project-rename*
*Completed: 2026-04-16*

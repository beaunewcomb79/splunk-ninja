---
phase: 34-atomic-app-project-rename
verified: 2026-04-16T04:15:00Z
status: gaps_found
score: 4/5 must-haves verified
gaps:
  - truth: "Agent command .md files (dash:studio/*) reference projects/ paths in their examples -- no agent instruction file still shows apps/ in path examples"
    status: partial
    reason: "review.md line 7 and line 16 still reference --app flag instead of --project. Line 7 documents --app as a CLI flag name, line 16 uses --app in an example. All frontend forms emit --project, creating a mismatch."
    artifacts:
      - path: ".claude/commands/dash/studio/review.md"
        issue: "Lines 7 and 16 still use '--app' flag instead of '--project'. Line 7: '**--app** (optional): Splunk app context'. Line 16: '--app Splunk_Ninja' in example."
    missing:
      - "Change review.md line 7 from '--app' to '--project' (or document as Splunk app context if intentionally different)"
      - "Change review.md line 16 example from '--app Splunk_Ninja' to '--project Splunk_Ninja'"
  - truth: "All changes are committed in a single atomic commit so the system is never in a partial-rename state"
    status: failed
    reason: "Phase was spread across 8 commits (fcd7397..5ca30c1) instead of 1 atomic commit. Between commits fcd7397 (gateway code referencing projects/) and 5ca30c1 (git mv apps projects), the system was in a partial-rename state where gateway code expected projects/ but the filesystem still had apps/. The phase goal explicitly required 'one atomic commit'."
    artifacts:
      - path: "git log"
        issue: "8 commits: fcd7397, cfc732a, ca0dfa6, e4ecbc5, e2810fb, 806019a, 40bea27, 5ca30c1. Plan 03 specified a single git commit containing all changes."
    missing:
      - "This is a historical issue that cannot be retroactively fixed without rewriting git history. The code is currently consistent (all references match the filesystem state). The atomicity guarantee was violated during the execution window but the end state is correct."
human_verification:
  - test: "Open the Dashboards page in the Splunk Ninja UI and verify the project dropdown label says 'Project' or 'Target Project'"
    expected: "Dropdown labels display 'Project' or 'Target Project', not 'App' or 'Target App'"
    why_human: "Label rendering depends on the full React build and Splunk web embedding -- cannot verify from source alone"
  - test: "Start a dashboard build and verify the run args string contains '--project' not '--app'"
    expected: "The SSE payload or gateway logs show '--project Splunk_Ninja' in the command args"
    why_human: "Requires running the full stack to verify end-to-end arg assembly"
  - test: "View a pre-existing build record (created before the rename) in the builds list and click View in Splunk"
    expected: "The link resolves correctly because parseDashboardPath handles the apps/ prefix from the old KV Store record"
    why_human: "Requires a real KV Store record with apps/-prefixed path to test backward compatibility"
---

# Phase 34: Atomic app->project Rename Verification Report

**Phase Goal:** The word "app" is replaced by "project" everywhere it is load-bearing -- filesystem directory, gateway regex and path guards, frontend store fields and form labels, agent instruction markdown files -- in one atomic commit so the system is never in a partial-rename state
**Verified:** 2026-04-16T04:15:00Z
**Status:** gaps_found
**Re-verification:** No -- initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | The apps/ directory on the filesystem has been renamed to projects/ -- any existing dashboard JSON and XML files are accessible at projects/<app>/dashboards/ | VERIFIED | `projects/` directory exists with `Splunk_Ninja` and `prospera` subdirectories. Dashboard JSON files confirmed at `projects/Splunk_Ninja/dashboards/*.json`. Old `apps/` directory only contains an untracked `apps/test/` artifact (not from the rename). |
| 2 | Gateway endpoints that previously rejected paths not starting with apps/ now accept projects/ paths -- a POST to /ui/deploy with a projects/-prefixed file path returns 200, not 400 | VERIFIED | `session.py` line 93: `_FILE_PATH_RE = re.compile(r"projects/...")`. `router.py` line 201: `projects_dir = project_root / "projects"`. Line 233: `return {"projects": projects, ...}`. Line 402: `startswith("projects/")` guard. Zero stale workspace `apps/` references in gateway code. |
| 3 | The frontend form label "App" reads "Project", the Zustand store field appList is projectList, and the --app CLI flag argument is assembled as --project in the run args string | VERIFIED | `workflowStore.ts` has 7 occurrences of `projectList`/`selectedProject`, zero of `appList`/`selectedApp`. All 10 form components emit `--project` flag. All 8 "Target App" labels changed to "Target Project". AppCombobox shows "Create New Project", "Search projects...", "New Project...". TypeScript compiles cleanly. |
| 4 | Agent command .md files (dash:studio/*) reference projects/ paths in their examples -- no agent instruction file still shows apps/ in path examples | PARTIAL | 14 of 15 agent/command files correctly use `projects/` paths. However, `review.md` line 7 still documents `--app` as a CLI flag and line 16 uses `--app Splunk_Ninja` in an example. All 5 agent instruction files (dashboard-builder.md, dashboard-optimizer.md, theme-builder.md, dashboard-validator.md, dashboard-deploy.md) correctly use `projects/` paths. |
| 5 | A KV Store build record written before the rename (containing an apps/-prefixed file path) still renders a working View in Splunk link -- parseDashboardPath handles both apps/ and projects/ prefixes without throwing | VERIFIED | `splunk.ts` lines 165-166: `let prefixIdx = parts.indexOf('projects'); if (prefixIdx === -1) prefixIdx = parts.indexOf('apps')`. `DeployButton.tsx` lines 25-26: identical dual-prefix fallback. Both parsers try `projects` first, fall back to `apps`. |

**Score:** 4/5 truths verified (1 partial)

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `projects/` | Renamed workspace directory | VERIFIED | Exists with Splunk_Ninja and prospera subdirectories |
| `agent-gateway/src/ui/session.py` | _FILE_PATH_RE regex for projects/ paths | VERIFIED | Line 93: `r"projects/[^\s]+/dashboards/[^\s]+\.(?:json\|xml)"` |
| `agent-gateway/src/ui/router.py` | /ui/context and /ui/deploy with projects/ paths | VERIFIED | Lines 201-233 (context), line 402 (deploy guard) |
| `apps_source/.../workflowStore.ts` | Renamed store fields projectList, selectedProject | VERIFIED | 7 occurrences of renamed fields, zero stale |
| `apps_source/.../splunk.ts` | Backward-compatible parseDashboardPath | VERIFIED | Lines 165-166: dual-prefix fallback |
| `apps_source/.../DeployButton.tsx` | Backward-compatible extractDeployInfo | VERIFIED | Lines 25-26: dual-prefix fallback |
| `apps_source/.../interviewStore.ts` | Updated comment | VERIFIED | Line 26: `--project X --theme Y` |
| `apps_source/.../AppCombobox.tsx` | Updated labels from App to Project | VERIFIED | "Target Project", "Create New Project", "New Project..." |
| `apps_source/.../DashboardsView.tsx` | Updated context response and projectMatch regex | VERIFIED | Line 119: `data?.projects`, Line 219: `--project\s+(\S+)` |
| `apps_source/.../ThemesView.tsx` | Updated context response consumption | VERIFIED | Line 95: `data?.projects` |
| `.gitignore` | Updated gitignore rules for projects/ | VERIFIED | Lines 41-46: `projects/*`, `!projects/Splunk_Ninja/` |
| `CLAUDE.md` | Updated documentation with projects/ paths | VERIFIED | 12+ workspace path references use `projects/<app>/`. Zero stale workspace `apps/` references. |
| `.claude/commands/dash/studio/create.md` | Updated command instructions | VERIFIED | 10+ `projects/` references confirmed |
| `.claude/commands/dash/studio/review.md` | Updated command instructions | PARTIAL | Paths updated to `projects/` but `--app` flag on lines 7 and 16 not renamed to `--project` |
| All 10 form components | --project flag, Target Project labels | VERIFIED | All forms emit `--project`, all labels say "Target Project" |

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| router.py | projects/ directory | `project_root / "projects"` | WIRED | Line 201: `projects_dir = project_root / "projects"` |
| session.py | SSE output_files extraction | `_FILE_PATH_RE` regex | WIRED | Line 93 regex matches `projects/`, line 485 uses it |
| splunk.ts | KV Store build records | dual-prefix indexOf fallback | WIRED | Lines 165-166: tries projects then apps |
| DeployButton.tsx | KV Store build records | dual-prefix indexOf fallback | WIRED | Lines 25-26: same pattern |
| DashboardsView.tsx | workflowStore.ts | `setProjectList` selector | WIRED | Line 119: `setProjectList(data.projects)` |
| DashboardsView.tsx | gateway /ui/context response | `data?.projects` field | WIRED | Line 119: reads `data?.projects` |
| Form buildFinalArgs() | agent command .md files | `--project` CLI flag | PARTIAL | All forms emit `--project` but review.md still documents `--app` |
| .gitignore | projects/ directory | gitignore rules | WIRED | Lines 44-46: `projects/*`, `!projects/Splunk_Ninja/` |
| CLAUDE.md | projects/ directory | documentation paths | WIRED | `projects/<app>/dashboards/` throughout |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|-------------------|--------|
| DashboardsView.tsx | projectList | gateway /ui/context -> data?.projects | Yes (scans projects/ dir) | FLOWING |
| ThemesView.tsx | projectList | gateway /ui/context -> data?.projects | Yes (scans projects/ dir) | FLOWING |
| workflowStore.ts | projectList | set by views from gateway response | Yes (populated by setProjectList) | FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| projects/ directory has dashboards | `ls projects/Splunk_Ninja/dashboards/*.json` | 5 JSON files found | PASS |
| session.py regex matches projects/ | `grep -c "projects/" agent-gateway/src/ui/session.py` | 1 match | PASS |
| TypeScript compiles cleanly | `npx tsc --noEmit` | No errors | PASS |
| No stale store refs in frontend | `grep -rn appList\|selectedApp ui-src/src/` | Zero matches | PASS |
| gitignore excludes projects/* | `grep -c "projects/*" .gitignore` | Match found | PASS |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-----------|-------------|--------|----------|
| REN-01 | Plan 03 | `apps/` directory renamed to `projects/` on the filesystem | SATISFIED | `projects/` exists with dashboard files, `apps/` only has untracked test dir |
| REN-02 | Plan 01 | All gateway code references updated atomically (session.py, router.py) | SATISFIED | session.py regex, router.py paths/guards/response all reference `projects/` |
| REN-03 | Plan 02 | All frontend references updated (parseDashboardPath, store fields, form labels, arg flags) | SATISFIED | All store fields renamed, all forms emit --project, all labels say Project/Target Project |
| REN-04 | Plan 03 | Agent command .md files updated with new path references | PARTIAL | 14/15 files fully updated. review.md still has --app flag references (lines 7, 16) |
| REN-05 | Plan 01 | Backward compatibility: parseDashboardPath handles both apps/ and projects/ prefixes | SATISFIED | Dual-prefix fallback in splunk.ts (lines 165-166) and DeployButton.tsx (lines 25-26) |

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| .claude/commands/dash/studio/review.md | 7 | Stale `--app` CLI flag name | Warning | review.md documents `--app` but frontend emits `--project` -- mismatch between command spec and frontend |
| .claude/commands/dash/studio/review.md | 16 | Stale `--app Splunk_Ninja` in example | Warning | Example shows old flag name, would confuse agents parsing args |
| apps/test/ (untracked) | - | Leftover untracked `apps/test/` directory | Info | Untracked local artifact, not in git. Does not affect functionality but creates confusing optics alongside `projects/` |
| git history | 8 commits | Non-atomic commit (8 commits instead of 1) | Info | Phase goal specified "one atomic commit" but changes were spread across 8 commits. End state is consistent but atomicity guarantee was violated during execution. |

### Human Verification Required

### 1. Project Dropdown Label in Live UI

**Test:** Open the Dashboards page in the Splunk Ninja UI and verify the project dropdown label
**Expected:** Dropdown labels display "Project" or "Target Project", not "App" or "Target App"
**Why human:** Label rendering depends on the full React build and Splunk web embedding

### 2. Run Args String in Live Build

**Test:** Start a dashboard build and verify the run args string contains --project not --app
**Expected:** The SSE payload or gateway logs show `--project Splunk_Ninja` in the command args
**Why human:** Requires running the full stack to verify end-to-end arg assembly

### 3. Backward Compatibility with Pre-Rename Build Records

**Test:** View a pre-existing build record (created before the rename) in the builds list and click View in Splunk
**Expected:** The link resolves correctly because parseDashboardPath handles the apps/ prefix from the old KV Store record
**Why human:** Requires a real KV Store record with apps/-prefixed path to test backward compatibility

### Gaps Summary

Two gaps were identified:

**1. Stale --app flag in review.md (REN-04 partial):** The `review.md` agent command file still documents `--app` as a CLI flag (line 7) and uses `--app Splunk_Ninja` in an example (line 16). All other agent/command files correctly use `projects/` paths. All frontend forms emit `--project`. This creates a mismatch where the review command specification expects `--app` but the frontend sends `--project`. Fix: two targeted string replacements in review.md.

**2. Non-atomic commit (phase goal violation):** The phase goal explicitly required "one atomic commit so the system is never in a partial-rename state." In practice, the work was spread across 8 commits (fcd7397 through 5ca30c1). Between the first code commit (gateway referencing `projects/`) and the final commit (filesystem `git mv`), the system was in a partial-rename state. The end state is fully consistent -- all code and filesystem references agree. This is a process deviation, not a functional gap. The code is correct today. Rewriting git history to squash commits is possible but carries risk and the functional outcome is already achieved.

---

_Verified: 2026-04-16T04:15:00Z_
_Verifier: Claude (gsd-verifier)_

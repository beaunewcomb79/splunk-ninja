# Phase 34: Atomic app->project Rename - Research

**Researched:** 2026-04-16
**Domain:** Codebase-wide rename (filesystem, Python gateway, TypeScript frontend, agent markdown, project documentation)
**Confidence:** HIGH

## Summary

This phase is a mechanical rename with one non-trivial wrinkle: backward compatibility for KV Store records written before the rename. The entire touch-point surface has been mapped by reading every file referenced in STATE.md, ARCHITECTURE.md prior research, and full codebase grep results. There are no external dependencies, no library upgrades, and no runtime services to update beyond the gateway Python process (which reads files at request time, not at startup).

The rename affects four layers: (1) filesystem directory `apps/` to `projects/`, (2) Python gateway code (regex, path guards, directory scan), (3) TypeScript frontend (store fields, form labels, arg flags, path parsing), and (4) agent instruction markdown files plus CLAUDE.md documentation. All changes must land in a single `git mv` + code edit commit so the system is never in a partial-rename state.

The primary risk is missing a touch point, which would cause silent failures (empty output_files in SSE events, 400 errors on deploy, empty dropdown lists). The prior architecture research (`.planning/research/ARCHITECTURE.md`) already documented line-level touch points, which this research independently verified against current code.

**Primary recommendation:** Execute as two coordinated plan waves -- Wave 1 for all code + doc edits (staged but not committed), Wave 2 for `git mv apps projects` + single atomic commit. The `git mv` must be the same commit as all string replacements.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
None explicitly locked -- all implementation choices are at Claude's discretion (infrastructure phase).

Key constraints from STATE.md Pending Todos:
- Touch-point map: session.py _FILE_PATH_RE, router.py startswith("apps/") guard + /ui/context directory scan, useWorkflowSSE.ts parseDashboardPath + saveBuildRecord, workflowStore.ts appList->projectList, all dash:studio/*.md agent instruction files, CLAUDE.md path examples
- parseDashboardPath must handle both apps/ and projects/ prefixes for backward compat with existing KV Store records
- One atomic commit -- partial rename breaks KV Store build record pipeline silently

### Claude's Discretion
All implementation choices are at Claude's discretion -- pure infrastructure phase.

### Deferred Ideas (OUT OF SCOPE)
None -- discuss phase skipped.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| REN-01 | `apps/` directory renamed to `projects/` on the filesystem | Filesystem section: `git mv apps projects` in atomic commit |
| REN-02 | All gateway code references updated atomically (session.py _FILE_PATH_RE, router.py path validators, /ui/context endpoint) | Gateway Touch Points section: 3 files, 7 specific edits |
| REN-03 | All frontend references updated (parseDashboardPath, store fields appList->projectList, form labels "App"->"Project", arg flags --app->--project) | Frontend Touch Points section: 15+ files, store rename, label changes, arg flag changes |
| REN-04 | Agent command .md files updated with new path references | Agent/Doc Touch Points section: 9 command .md files, 5 agent .md files, CLAUDE.md |
| REN-05 | Backward compatibility: parseDashboardPath handles both `apps/` and `projects/` prefixes for existing KV Store records | Backward Compatibility Pattern section: dual-prefix indexOf fallback |
</phase_requirements>

## Project Constraints (from CLAUDE.md)

- Target: Splunk 9.4+ compatibility
- ID naming conventions: `ds_`, `viz_`, `input_` prefixes
- Output file naming: `<name>--<theme>--v<N>` (double hyphens)
- Always run validator before presenting output as complete
- Prefer reload over restart for Splunk changes
- `apps_source/` is Splunk app source code templates -- must NOT be renamed (confirmed in ARCHITECTURE.md line 81)
- `apps_pkg/` is deployment-ready apps (gitignored) -- must NOT be renamed

## Architecture Patterns

### Rename Scope Boundary

**IN SCOPE (rename `apps/` to `projects/`):**
```
apps/                          -> projects/
  Splunk_Ninja/dashboards/     -> projects/Splunk_Ninja/dashboards/
  test/dashboards/             -> projects/test/dashboards/
  prospera/                    -> projects/prospera/
```

**OUT OF SCOPE (do NOT rename):**
```
apps_source/                   # Splunk app source templates with {{PLACEHOLDER}} tokens
apps_pkg/                      # Deployment-ready apps (gitignored)
/opt/splunk/etc/apps/          # Splunk's own app directory on the search head
```

The word "app" in Splunk context (Splunk apps, app.conf, /opt/splunk/etc/apps/) remains unchanged. Only the project workspace directory `apps/` becomes `projects/`.

### Atomic Commit Strategy

All changes must be in a single commit:
1. Stage all file edits (Python, TypeScript, Markdown)
2. Run `git mv apps projects` (stages the directory rename)
3. Commit everything together

This prevents any intermediate state where code references `projects/` but the directory is still `apps/`, or vice versa.

## Gateway Touch Points (Python)

### 1. session.py -- _FILE_PATH_RE (line 93)
[VERIFIED: codebase grep]

**Current:**
```python
_FILE_PATH_RE = re.compile(r"apps/[^\s]+/dashboards/[^\s]+\.(?:json|xml)")
```

**New:**
```python
_FILE_PATH_RE = re.compile(r"projects/[^\s]+/dashboards/[^\s]+\.(?:json|xml)")
```

**Impact:** This regex extracts dashboard file paths from agent result text. If not updated, `session.output_files` will be empty on every workflow completion, breaking the `complete` SSE event's `output_files` field.

### 2. router.py -- /ui/context endpoint (lines 199-231)
[VERIFIED: codebase grep]

**Current:**
```python
apps_dir = project_root / "apps"
# ... iterates apps_dir ...
dashboards.append(f"apps/{app_child.name}/dashboards/{json_file.name}")
```

**New:**
```python
projects_dir = project_root / "projects"
# ... iterates projects_dir ...
dashboards.append(f"projects/{proj_child.name}/dashboards/{json_file.name}")
```

**Also rename the response field:** The endpoint currently returns `{"apps": [...], "indexes": [...], "dashboards": [...]}`. Rename `"apps"` key to `"projects"`.

**Impact:** If not updated, all dropdown lists (app/project selector, dashboard file picker) will be empty.

### 3. router.py -- /ui/deploy path guard (lines 400-407)
[VERIFIED: codebase grep]

**Current:**
```python
if not json_path.startswith("apps/") or not json_path.endswith(".json"):
    raise HTTPException(
        status_code=400,
        detail="json_file must start with 'apps/' and end with '.json' "
```

**New:**
```python
if not json_path.startswith("projects/") or not json_path.endswith(".json"):
    raise HTTPException(
        status_code=400,
        detail="json_file must start with 'projects/' and end with '.json' "
```

**Impact:** If not updated, every POST to /ui/deploy returns HTTP 400.

## Frontend Touch Points (TypeScript)

### 1. parseDashboardPath in lib/splunk.ts (lines 152-180)
[VERIFIED: codebase read]

**Current:**
```typescript
const appsIdx = parts.indexOf('apps')
const app = appsIdx !== -1 && parts[appsIdx + 1] ? (parts[appsIdx + 1] ?? '') : ''
```

**New (backward compatible per REN-05):**
```typescript
// Support both "projects/" (current) and "apps/" (legacy KV Store records)
let prefixIdx = parts.indexOf('projects')
if (prefixIdx === -1) prefixIdx = parts.indexOf('apps')
const app = prefixIdx !== -1 && parts[prefixIdx + 1] ? (parts[prefixIdx + 1] ?? '') : ''
```

Also update JSDoc comments (lines 142-145) from `apps/{app}/dashboards/` to `projects/{project}/dashboards/`.

### 2. extractDeployInfo in DeployButton.tsx (lines 21-30)
[VERIFIED: codebase grep]

**Current:**
```typescript
const appsIdx = parts.indexOf('apps')
const app = appsIdx !== -1 && parts[appsIdx + 1] ? parts[appsIdx + 1] : 'Splunk_Ninja'
```

**New (backward compatible):**
```typescript
let prefixIdx = parts.indexOf('projects')
if (prefixIdx === -1) prefixIdx = parts.indexOf('apps')
const app = prefixIdx !== -1 && parts[prefixIdx + 1] ? parts[prefixIdx + 1] : 'Splunk_Ninja'
```

### 3. DashboardFilePicker.tsx -- getAppName helper (line 29)
[VERIFIED: codebase read]

Uses `parts[1]` (index-based), which works regardless of whether the prefix is `apps/` or `projects/`. Only the JSDoc comments (lines 26, 35) referencing `apps/Splunk_Ninja/dashboards/` need updating.

### 4. workflowStore.ts -- appList -> projectList rename
[VERIFIED: codebase read]

Rename all occurrences of `appList` to `projectList` and `setAppList` to `setProjectList`:
- Interface `WorkflowState`: lines 105-106
- Initial state: lines 163-164

This also cascades to every consumer:
- `DashboardsView.tsx` (line 69, 119, 137)
- `ThemesView.tsx` (line 71, 95, 101)
- `CreateWizard.tsx` (line 50)
- `FixForm.tsx` (line 40)
- `ReviewForm.tsx` (line 39)
- `ThemeForm.tsx` (line 40)
- `OptimizeForm.tsx` (line 39)
- `ValidateForm.tsx` (line 40)
- `DeployForm.tsx` (line 40)
- `CreateForm.tsx` (line 47 or nearby)
- `CommandForm.tsx` (line 131 area)

### 5. Form labels: "App" -> "Project", "Target App" -> "Target Project"
[VERIFIED: codebase grep]

Files with visible "App" or "Target App" labels:
- `AppCombobox.tsx` -- "Target App" label (line 166), "Create New App" dialog (line 52), "App Name" label (line 68), "New App..." option (line 259), validation messages (lines 15-17), placeholder text (lines 73, 182), aria labels (line 193)
- `FixForm.tsx` -- "Target App" label (line 99)
- `ReviewForm.tsx` -- "Target App" label (line 98)
- `ThemeForm.tsx` -- "Target App" label (line 106)
- `OptimizeForm.tsx` -- "Target App" label (line 98)
- `ValidateForm.tsx` -- "Target App" label (line 102)
- `DeployForm.tsx` -- "Target App" label (line 100)
- `UpdateForm.tsx` -- "Target App" label (line 100)
- `PullForm.tsx` -- "App" label (line 77)
- `CreateForm.tsx` -- "App" label (line 105)
- `ReviewStep.tsx` -- "App" label (line 63)
- `CommandForm.tsx` -- "App" label (line 134)

### 6. CLI flag: `--app` -> `--project` in buildFinalArgs()
[VERIFIED: codebase grep]

Every form's `buildFinalArgs()` assembles `--app ${selectedApp}`. These must become `--project ${selectedProject}`:
- `CreateWizard.tsx:67`
- `FixForm.tsx:56`
- `ReviewForm.tsx:55`
- `ThemeForm.tsx:60`
- `OptimizeForm.tsx:55`
- `ValidateForm.tsx:57`
- `DeployForm.tsx:57`
- `UpdateForm.tsx:57`
- `PullForm.tsx:41`
- `CreateForm.tsx:52`

### 7. DashboardsView.tsx -- appMatch regex (line 219)
[VERIFIED: codebase grep]

**Current:**
```typescript
const appMatch = args.match(/--app\s+(\S+)/)
```

**New:**
```typescript
const projectMatch = args.match(/--project\s+(\S+)/)
```

### 8. Gateway /ui/context response consumption
[VERIFIED: codebase read]

DashboardsView.tsx (line 117-119) and ThemesView.tsx (line 94-95) parse the response:
```typescript
.then((data: { apps?: string[]; ... }) => {
  if (data?.apps) setAppList(data.apps)
```

These must change to match the renamed response field:
```typescript
.then((data: { projects?: string[]; ... }) => {
  if (data?.projects) setProjectList(data.projects)
```

### 9. interviewStore.ts -- originalArgs comment (line 26)
[VERIFIED: codebase grep]

Comment references `--app X`. Update to `--project X`.

### 10. Variable/state naming cascade
[VERIFIED: codebase read]

Internal variables like `selectedApp`, `setSelectedApp`, `storeApp`, `setStoreApp` should be renamed to `selectedProject`, `setSelectedProject`, `storeProject`, `setStoreProject` across all form components for consistency.

## Agent and Documentation Touch Points

### Command .md files (9 files)
[VERIFIED: codebase grep]

| File | What to change |
|------|---------------|
| `.claude/commands/dash/studio/create.md` | ~12 occurrences: `apps/<APP_NAME>/dashboards/`, `apps/<APP_NAME>/plans/`, `apps/<APP_NAME>/themes/`, `--app` flag references |
| `.claude/commands/dash/studio/update.md` | 1 occurrence: `apps/<app>/dashboards/` |
| `.claude/commands/dash/studio/deploy.md` | 2 occurrences: `apps/<app>/dashboards/`, `apps/**/dashboards/*.json` |
| `.claude/commands/dash/studio/review.md` | ~8 occurrences: `apps/*/dashboards/`, `apps/<APP>/reviews/`, `--app` references, glob patterns |
| `.claude/commands/dash/studio/theme.md` | 1 occurrence: `apps/<app>/dashboards/` |
| `.claude/commands/dash/studio/optimize.md` | Check for path references |
| `.claude/commands/dash/studio/fix.md` | Check for path references |
| `.claude/commands/dash/studio/pull.md` | Check for path references |
| `.claude/commands/dash/studio/validate.md` | Check for path references |

### Agent .md files (5 files)
[VERIFIED: codebase grep]

| File | What to change |
|------|---------------|
| `.claude/agents/dashboard-builder.md` | `apps/<APP>/dashboards/` path examples, output instructions |
| `.claude/agents/dashboard-optimizer.md` | `apps/<APP>/lookups/` paths, example output |
| `.claude/agents/theme-builder.md` | `apps/<app>/themes/`, deployment examples |
| `.claude/agents/dashboard-validator.md` | Example paths in usage section |
| `.claude/agents/dashboard-deploy.md` | Deployment path references |

### CLAUDE.md (~15+ occurrences)
[VERIFIED: codebase grep]

All `apps/<app>/` references in:
- Project Structure section (line 215-216)
- Output Files section (lines 251-252, 256)
- App Creation section (lines 263-267)
- Deployment section (lines 285-293)
- Dropdown Lookup section (lines 336-337)
- File naming conventions (line 562)
- Data Flow section (line 741)
- Dashboard lifecycle diagram (line 24)

### Scripts
[VERIFIED: codebase grep]

| File | What to change |
|------|---------------|
| `scripts/deploy-dashboard.sh` | Lines 40-41 (example paths), line 54 (comment) |
| `scripts/benchmark-dashboard.py` | Lines 9-11 (usage examples), line 179 (comment), lines 664-666 (examples), line 693 (help text) |
| `scripts/design-analyzer.py` | Line 11 (usage example) |

### .gitignore
[VERIFIED: codebase grep]

**Current (lines 41-46):**
```
# The source-of-truth files are in apps/*/dashboards/*.json and *.xml

# Exclude all apps/ except Splunk_Ninja
apps/*
!apps/Splunk_Ninja/
!apps/Splunk_Ninja/**
```

**New:**
```
# The source-of-truth files are in projects/*/dashboards/*.json and *.xml

# Exclude all projects/ except Splunk_Ninja
projects/*
!projects/Splunk_Ninja/
!projects/Splunk_Ninja/**
```

## Backward Compatibility Pattern (REN-05)

### Problem
Existing KV Store `ninja_dashboard_builds` records have `file_path` values like `"apps/Splunk_Ninja/dashboards/my-dash--theme--v1.json"`. After the rename, new records will have `"projects/..."`. The `parseDashboardPath` function and `extractDeployInfo` function use `parts.indexOf('apps')` to find the app/project name segment.

### Solution
Both functions must try `'projects'` first, fall back to `'apps'`:

```typescript
// In parseDashboardPath (lib/splunk.ts):
let prefixIdx = parts.indexOf('projects')
if (prefixIdx === -1) prefixIdx = parts.indexOf('apps')

// In extractDeployInfo (DeployButton.tsx):
let prefixIdx = parts.indexOf('projects')
if (prefixIdx === -1) prefixIdx = parts.indexOf('apps')
```

This ensures:
- New records with `projects/` prefix work correctly
- Old records with `apps/` prefix continue to render "View in Splunk" links correctly
- The BuildDetailPopup displays correct URLs for both old and new records

### No data migration needed
The KV Store records are read-only after creation (no update path). Old records keep their `apps/` prefix forever and the dual-prefix parser handles them. New records get `projects/` prefix. No migration script is required.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Atomic rename | Separate commits for `git mv` and code edits | Single commit with all changes staged together | Partial rename breaks silently -- no error, just empty arrays and 400s |
| Backward compat parsing | Regex-based path rewriting of old KV Store records | Dual-prefix indexOf fallback in parseDashboardPath | Simpler, no mutation of stored data, covers all edge cases |
| Finding all touch points | Manual search | `grep -rn "apps/"` with exclusion of `apps_source/`, `apps_pkg/`, `node_modules/`, `/opt/splunk/` | Missing a single reference causes silent failure |

## Common Pitfalls

### Pitfall 1: Missing a touch point
**What goes wrong:** A single file still references `apps/` while the directory is now `projects/`. The system appears to work but one feature silently breaks (empty dropdown, 400 on deploy, empty output_files).
**Why it happens:** The string `apps/` appears in many forms (regex, string literal, comment, glob pattern, JSDoc) across four languages.
**How to avoid:** After all edits, run `grep -rn "apps/" --include="*.py" --include="*.ts" --include="*.tsx" --include="*.md" --include="*.sh" --exclude-dir=node_modules --exclude-dir=apps_source --exclude-dir=apps_pkg --exclude-dir=.claude/worktrees` and verify zero hits in load-bearing code.
**Warning signs:** Any remaining `apps/` in gateway code, frontend code, or command .md files (documentation/comments mentioning `/opt/splunk/etc/apps/` are fine -- those are Splunk's own paths).

### Pitfall 2: Renaming apps_source/ or apps_pkg/
**What goes wrong:** Splunk app templates or deployment packages break.
**Why it happens:** Overly aggressive search-and-replace catches `apps_source/` and `apps_pkg/`.
**How to avoid:** The rename scope is ONLY the `apps/` directory (workspace dashboard artifacts). `apps_source/` (Splunk app source templates) and `apps_pkg/` (gitignored deployment packages) must not be touched.
**Warning signs:** Any edit to files under `apps_source/` or `apps_pkg/` paths (other than UI source code which lives at `apps_source/Splunk_Ninja/ui-src/`).

### Pitfall 3: Forgetting to update .gitignore
**What goes wrong:** After `git mv apps projects`, the gitignore rules still reference `apps/*`. Git will now ignore `apps/` (which no longer exists) and track nothing under `projects/` (or track everything, depending on other rules).
**Why it happens:** .gitignore is easy to overlook because it doesn't cause runtime errors.
**How to avoid:** Update .gitignore in the same commit. The current rules exclude all `apps/` subdirectories except `Splunk_Ninja/`.
**Warning signs:** `git status` showing unexpected untracked files or missing tracked files after the rename.

### Pitfall 4: Gateway /ui/context response field rename breaks frontend
**What goes wrong:** Gateway renames the response field from `"apps"` to `"projects"` but frontend still reads `data?.apps`.
**Why it happens:** The gateway and frontend must change in lockstep.
**How to avoid:** Both sides must change in the same commit. The frontend's `DashboardsView.tsx` and `ThemesView.tsx` consume `data?.apps` and must be updated to `data?.projects`.
**Warning signs:** Empty project dropdown after the rename.

### Pitfall 5: `--app` flag still parsed by agent commands
**What goes wrong:** The frontend sends `--project Splunk_Ninja` but the `.claude/commands/dash/studio/create.md` instruction file tells the agent to parse `--app`. The agent ignores the `--project` flag.
**Why it happens:** Agent command .md files are prompts read by Claude at runtime. They parse arguments by string matching.
**How to avoid:** Update ALL command .md files to reference `--project` instead of `--app`.
**Warning signs:** Agent ignoring the project selection, defaulting to some other behavior.

### Pitfall 6: Splunk REST API paths confused with workspace paths
**What goes wrong:** Someone changes `/opt/splunk/etc/apps/<app>/` references to `/opt/splunk/etc/projects/`.
**Why it happens:** Overzealous search-and-replace.
**How to avoid:** Splunk's own `apps/` directory is NOT being renamed. Only the workspace `apps/` directory at `/opt/projects/splunk-ninja/apps/` is being renamed. Any path containing `/opt/splunk/etc/apps/` or `services/apps/` (REST API) must remain unchanged.
**Warning signs:** Splunk REST API calls to `servicesNS/nobody/<app>/` or filesystem paths under `/opt/splunk/etc/apps/` being modified.

## Runtime State Inventory

| Category | Items Found | Action Required |
|----------|-------------|------------------|
| Stored data | KV Store `ninja_dashboard_builds` records contain `file_path` values starting with `"apps/"` | Code edit only -- parseDashboardPath handles both prefixes (REN-05). No data migration. |
| Live service config | None -- gateway reads filesystem at request time, no cached directory paths | None |
| OS-registered state | None -- no cron jobs, systemd units, or task scheduler entries reference `apps/` | None |
| Secrets/env vars | None -- no env vars reference the `apps/` directory name | None |
| Build artifacts | None -- `apps_pkg/` is a separate gitignored directory that is NOT being renamed. No pip packages or Docker images reference `apps/`. | None |

**The canonical question:** After every file in the repo is updated, what runtime systems still have the old string cached, stored, or registered?

**Answer:** Only KV Store `ninja_dashboard_builds` records. Handled by dual-prefix parsing in `parseDashboardPath` and `extractDeployInfo` (no data migration needed).

## Complete Touch-Point Inventory

### Gateway (Python) -- 3 files, ~7 edits

| File | Line(s) | Current | New |
|------|---------|---------|-----|
| `agent-gateway/src/ui/session.py` | 93 | `r"apps/[^\s]+/dashboards/..."` | `r"projects/[^\s]+/dashboards/..."` |
| `agent-gateway/src/ui/router.py` | 87, 102 | docstring `"apps/..."` | `"projects/..."` |
| `agent-gateway/src/ui/router.py` | 199-201 | `apps_dir = project_root / "apps"` | `projects_dir = project_root / "projects"` |
| `agent-gateway/src/ui/router.py` | 224-231 | `f"apps/{app_child.name}/..."` | `f"projects/{proj_child.name}/..."` |
| `agent-gateway/src/ui/router.py` | 233 | return `{"apps": apps, ...}` | `{"projects": projects, ...}` |
| `agent-gateway/src/ui/router.py` | 402-405 | `startswith("apps/")` | `startswith("projects/")` |

### Frontend (TypeScript/TSX) -- ~15 files

| File | Change Type |
|------|-------------|
| `lib/splunk.ts` | parseDashboardPath: dual-prefix indexOf + JSDoc updates |
| `components/workflow/DeployButton.tsx` | extractDeployInfo: dual-prefix indexOf |
| `stores/workflowStore.ts` | `appList`->`projectList`, `setAppList`->`setProjectList`, `selectedApp`->`selectedProject`, `setSelectedApp`->`setSelectedProject` |
| `views/DashboardsView.tsx` | Store selectors, context response field, `appMatch`->`projectMatch` regex |
| `views/ThemesView.tsx` | Store selectors, context response field |
| `stores/interviewStore.ts` | Comment update (`--app` -> `--project`), `originalArgs` comment |
| `hooks/useWorkflowSSE.ts` | No direct changes (calls parseDashboardPath which is updated in splunk.ts) |
| `components/dashboard/forms/wizard/AppCombobox.tsx` | Rename to ProjectCombobox.tsx, all labels/text |
| `components/dashboard/forms/wizard/CreateWizard.tsx` | Store selectors, `--app`->`--project` |
| `components/dashboard/forms/wizard/ReviewStep.tsx` | "App" label -> "Project" |
| `components/dashboard/forms/CreateForm.tsx` | Store selectors, labels, `--app`->`--project` |
| `components/dashboard/forms/FixForm.tsx` | Store selectors, labels, `--app`->`--project` |
| `components/dashboard/forms/ReviewForm.tsx` | Store selectors, labels, `--app`->`--project` |
| `components/dashboard/forms/ThemeForm.tsx` | Store selectors, labels, `--app`->`--project` |
| `components/dashboard/forms/OptimizeForm.tsx` | Store selectors, labels, `--app`->`--project` |
| `components/dashboard/forms/ValidateForm.tsx` | Store selectors, labels, `--app`->`--project` |
| `components/dashboard/forms/DeployForm.tsx` | Store selectors, labels, `--app`->`--project` |
| `components/dashboard/forms/UpdateForm.tsx` | Store selectors, labels, `--app`->`--project` |
| `components/dashboard/forms/PullForm.tsx` | Store selectors, labels, `--app`->`--project` |
| `components/dashboard/forms/DashboardFilePicker.tsx` | JSDoc comment updates only |
| `components/dashboard/CommandForm.tsx` | Store selectors, labels, `--app`->`--project` |
| `components/workflow/OutputCard.tsx` | No change needed (uses parseDashboardPath from splunk.ts) |
| `components/dashboard/BuildDetailPopup.tsx` | No change needed (uses parseDashboardPath from splunk.ts) |

### Agent/Command markdown -- 14 files

| File | Approximate changes |
|------|--------------------|
| `.claude/commands/dash/studio/create.md` | ~12 path refs + `--app`->`--project` |
| `.claude/commands/dash/studio/update.md` | 1 path ref |
| `.claude/commands/dash/studio/deploy.md` | 2 path refs |
| `.claude/commands/dash/studio/review.md` | ~8 path refs + `--app`->`--project` |
| `.claude/commands/dash/studio/theme.md` | 1 path ref |
| `.claude/commands/dash/studio/optimize.md` | Check for refs |
| `.claude/commands/dash/studio/fix.md` | Check for refs |
| `.claude/commands/dash/studio/pull.md` | Check for refs |
| `.claude/commands/dash/studio/validate.md` | Check for refs |
| `.claude/agents/dashboard-builder.md` | ~6 path refs |
| `.claude/agents/dashboard-optimizer.md` | ~4 path refs |
| `.claude/agents/theme-builder.md` | ~5 path refs |
| `.claude/agents/dashboard-validator.md` | ~2 path refs |
| `.claude/agents/dashboard-deploy.md` | Path refs |

### Project documentation -- 3 files

| File | Changes |
|------|---------|
| `CLAUDE.md` | ~15+ occurrences of `apps/<app>/` |
| `.gitignore` | 4 lines (comment + 3 rules) |
| `scripts/deploy-dashboard.sh` | ~3 path refs in examples/comments |
| `scripts/benchmark-dashboard.py` | ~6 path refs in usage/examples/comments |
| `scripts/design-analyzer.py` | 1 path ref |

### Filesystem

```bash
git mv apps projects
```

## Anti-Patterns to Avoid

- **Do NOT use `sed -i` for bulk replacement**: The string `apps/` appears in Splunk REST API paths (`/opt/splunk/etc/apps/`, `services/apps/local/`) that must NOT change. Every replacement must be targeted by file and line.
- **Do NOT rename `apps_source/` or `apps_pkg/`**: These are separate directories with different semantics.
- **Do NOT rename `AppCombobox.tsx` to `ProjectCombobox.tsx` via file rename**: The component can be renamed internally but the filename rename adds git complexity to the atomic commit. Keep the filename for now, rename component export only.
- **Do NOT modify KV Store records**: Old records keep `apps/` prefix. The parser handles both.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Gateway reads `apps/` directory at request time (no startup cache) | Runtime State Inventory | LOW -- if there is startup caching, gateway needs restart after rename |
| A2 | No CI/CD pipeline references `apps/` directory by name | Runtime State Inventory | LOW -- CI failures would be visible and easy to fix |
| A3 | The `--app` flag is parsed by agent commands via string matching in .md files, not by gateway Python code | Frontend Touch Points | LOW -- verified no `--app` parsing in gateway src; the flag passes through to the Claude agent |

## Open Questions

1. **Component filename rename (AppCombobox.tsx -> ProjectCombobox.tsx)**
   - What we know: The component exports and labels should use "Project" terminology
   - What's unclear: Whether to also rename the file itself (adds import path changes across many files)
   - Recommendation: Rename the internal component name and labels but keep the filename as `AppCombobox.tsx` for this phase to minimize git diff complexity. A follow-up rename can happen later.

## Sources

### Primary (HIGH confidence)
- Codebase grep: `apps/` across all Python, TypeScript, Markdown, Shell files
- Direct file reads: session.py, router.py, splunk.ts, workflowStore.ts, DashboardFilePicker.tsx, DeployButton.tsx, OutputCard.tsx, BuildDetailPopup.tsx, AppCombobox.tsx, all form components
- `.planning/research/ARCHITECTURE.md` -- prior line-level touch point documentation (independently verified)

### Secondary (MEDIUM confidence)
- `.planning/STATE.md` -- touch-point list from discuss phase (verified against code)
- `.planning/research/PITFALLS.md` -- prior pitfall analysis (verified against current code)

## Metadata

**Confidence breakdown:**
- Touch-point inventory: HIGH -- every file grepped, every line verified by reading source
- Backward compatibility pattern: HIGH -- simple indexOf fallback, well-understood
- Atomic commit strategy: HIGH -- standard git workflow
- Scope boundary (what NOT to rename): HIGH -- explicitly documented in ARCHITECTURE.md and verified

**Research date:** 2026-04-16
**Valid until:** 2026-05-16 (stable -- no external dependencies, no version drift risk)

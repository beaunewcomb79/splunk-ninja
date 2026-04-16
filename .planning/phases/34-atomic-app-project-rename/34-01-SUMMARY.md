---
phase: 34-atomic-app-project-rename
plan: 01
subsystem: gateway-api, frontend-core
tags: [rename, refactor, backward-compat]
dependency_graph:
  requires: []
  provides: [projects-api-contract, projects-store-shape, dual-prefix-parsing]
  affects: [34-02, 34-03]
tech_stack:
  added: []
  patterns: [dual-prefix-fallback]
key_files:
  created: []
  modified:
    - agent-gateway/src/ui/session.py
    - agent-gateway/src/ui/router.py
    - apps_source/Splunk_Ninja/ui-src/src/stores/workflowStore.ts
    - apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts
    - apps_source/Splunk_Ninja/ui-src/src/components/workflow/DeployButton.tsx
    - apps_source/Splunk_Ninja/ui-src/src/stores/interviewStore.ts
decisions:
  - "Dual-prefix fallback in parseDashboardPath and extractDeployInfo checks 'projects' first, falls back to 'apps' for backward compat with existing KV Store records (REN-05)"
  - "Docstring examples in DeployRequest and BuildRecord models updated to show projects/ paths"
metrics:
  duration: 2m 44s
  completed: "2026-04-16T03:41:42Z"
  tasks_completed: 2
  tasks_total: 2
  files_modified: 6
requirements: [REN-02, REN-05]
---

# Phase 34 Plan 01: Gateway + Core TypeScript Rename (apps -> projects) Summary

Gateway Python and core TypeScript contracts updated to use "projects" instead of "apps" for workspace directory paths, with dual-prefix backward compatibility in path parsers.

## What Was Done

### Task 1: Update gateway Python -- session.py regex and router.py paths (fcd7397)

Updated the gateway API layer to scan `projects/` directory instead of `apps/`:

- **session.py**: `_FILE_PATH_RE` regex changed from `r"apps/..."` to `r"projects/..."` for SSE output_files extraction
- **router.py /ui/context**: Variable renamed `apps_dir` to `projects_dir`, scans `projects/` directory, returns `{"projects": [...]}` key in response
- **router.py /ui/deploy**: Path guard validates `startswith("projects/")` instead of `startswith("apps/")`
- **Docstrings**: All docstrings and comments updated (context endpoint, deploy endpoint, model examples)
- **Preserved**: All Splunk `/opt/splunk/etc/apps/` and `services/apps/` references left unchanged

### Task 2: Update core TypeScript -- store, path parsers, interviewStore (cfc732a)

Updated the Zustand store shape and path parsing functions:

- **workflowStore.ts**: Renamed interface fields `appList` -> `projectList`, `setAppList` -> `setProjectList`, `selectedApp` -> `selectedProject`, `setSelectedApp` -> `setSelectedProject`. Updated initial state, setter implementations, and reset function.
- **splunk.ts parseDashboardPath**: Dual-prefix fallback -- tries `indexOf('projects')` first, falls back to `indexOf('apps')` for legacy KV Store records. JSDoc updated to document both formats.
- **DeployButton.tsx extractDeployInfo**: Same dual-prefix fallback pattern applied. Comment updated to show `projects/` example.
- **interviewStore.ts**: Comment updated from `--app X` to `--project X`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Stale docstring references in router.py**
- **Found during:** Task 1 verification
- **Issue:** Two docstrings still referenced `apps/` (context endpoint description, deploy endpoint path traversal note)
- **Fix:** Updated both docstrings to reference `projects/`
- **Files modified:** agent-gateway/src/ui/router.py
- **Commit:** fcd7397

**2. [Rule 2 - Missing] DeployRequest and BuildRecord model comments**
- **Found during:** Task 1 code review
- **Issue:** Example comments in Pydantic model field definitions (`json_file` in DeployRequest, `file_path` in BuildRecord) still showed `apps/` paths
- **Fix:** Updated both example comments to show `projects/` paths
- **Files modified:** agent-gateway/src/ui/router.py
- **Commit:** fcd7397

## Verification Results

All 5 plan verification checks passed:

1. No stale `appList`/`setAppList`/`selectedApp`/`setSelectedApp` in workflowStore.ts
2. `projects/` present in session.py (count: 1)
3. `"projects":` present in router.py return dict (count: 1)
4. `indexOf('projects')` present in splunk.ts (count: 1)
5. `indexOf('apps')` present in splunk.ts for backward compat (count: 1)

## Commits

| Task | Commit | Description |
|------|--------|-------------|
| 1 | fcd7397 | Gateway session.py and router.py updated to projects/ paths |
| 2 | cfc732a | TypeScript store, path parsers, and comment renamed |

## Self-Check: PASSED

All 6 modified files exist on disk. Both commit hashes (fcd7397, cfc732a) found in git log.

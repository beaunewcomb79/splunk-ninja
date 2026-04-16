---
phase: 34-atomic-app-project-rename
plan: "02"
subsystem: ui-frontend
tags: [rename, forms, views, project-terminology]
dependency_graph:
  requires:
    - "34-01 (store contract: projectList, selectedProject, setProjectList, setSelectedProject)"
  provides:
    - "All form components emit --project CLI flag"
    - "All view components consume data?.projects from gateway"
    - "All form labels display Project/Target Project"
  affects:
    - "Gateway CLI arg parsing (expects --project)"
    - "Build record pipeline (--project regex in DashboardsView)"
tech_stack:
  added: []
  patterns:
    - "Store selector rename: selectedApp -> selectedProject across 16 files"
    - "CLI flag rename: --app -> --project in buildFinalArgs"
key_files:
  created: []
  modified:
    - apps_source/Splunk_Ninja/ui-src/src/views/DashboardsView.tsx
    - apps_source/Splunk_Ninja/ui-src/src/views/ThemesView.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/AppCombobox.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/ReviewStep.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/wizard/CreateWizard.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/CommandForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/CreateForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/FixForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/ReviewForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/ThemeForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/OptimizeForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/ValidateForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/DeployForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/UpdateForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/PullForm.tsx
    - apps_source/Splunk_Ninja/ui-src/src/components/dashboard/forms/DashboardFilePicker.tsx
decisions:
  - "Kept AppCombobox.tsx filename unchanged per research recommendation -- only internal labels renamed"
  - "Renamed all JSDoc comments alongside code to maintain documentation accuracy"
metrics:
  duration: "9m 15s"
  completed: "2026-04-16T03:48:27Z"
  tasks_completed: 2
  tasks_total: 2
  files_modified: 16
---

# Phase 34 Plan 02: Frontend Form & View Components Rename Summary

All 16 frontend form and view components updated from "app" to "project" terminology -- store selectors, form labels, CLI flag args, and gateway response field consumption.

## What Changed

### Task 1: View Components, Wizard, and CommandForm (2a554cc)

**DashboardsView.tsx:**
- Store selector: `setAppList` -> `setProjectList`
- Gateway response: `data?.apps` -> `data?.projects`
- Interview regex: `--app\s+(\S+)` -> `--project\s+(\S+)`
- Variable: `appMatch` -> `projectMatch`

**ThemesView.tsx:**
- Store selector: `setAppList` -> `setProjectList`
- Gateway response: `data?.apps` -> `data?.projects`

**AppCombobox.tsx (filename kept, internals renamed):**
- Label: "Target App" -> "Target Project"
- Dialog: "Create New App" -> "Create New Project"
- Validation: `validateAppName` -> `validateProjectName` with updated messages
- Placeholder: "Search apps..." -> "Search projects..."
- Empty state: "No apps found" -> "No projects found"
- Option: "New App..." -> "New Project..."

**ReviewStep.tsx:**
- Interface prop: `selectedApp` -> `selectedProject`
- Section label: "App" -> "Project"

**CreateWizard.tsx:**
- Store selectors: `selectedApp` -> `selectedProject`, `appList` -> `projectList`
- buildFinalArgs: `--app` -> `--project`
- AppCombobox props: `apps={appList}` -> `apps={projectList}`

**CommandForm.tsx:**
- Store selector: `appList` -> `projectList`
- buildFinalArgs: `--app` -> `--project`
- Label: "App" -> "Project"
- Select mapping: `appList.map((app)` -> `projectList.map((project)`

### Task 2: Standalone Form Components (2d436da)

All 8 "Target App" forms (FixForm, ReviewForm, ThemeForm, OptimizeForm, ValidateForm, DeployForm, UpdateForm, CreateForm) received identical changes:
1. Store selectors: `storeApp` -> `storeProject`, `appList` -> `projectList`
2. Local state: `selectedApp` -> `selectedProject`
3. buildFinalArgs: `--app` -> `--project`
4. Labels: "Target App" -> "Target Project"
5. Select mapping: `appList.map((app)` -> `projectList.map((project)`
6. isDisabled: `!selectedApp` -> `!selectedProject`

**PullForm.tsx (different pattern):**
- Placeholder: "No apps found" -> "No projects found", "Select app..." -> "Select project..."
- Label: "App" -> "Project"

**DashboardFilePicker.tsx (JSDoc only):**
- Path examples: "apps/Splunk_Ninja/..." -> "projects/Splunk_Ninja/..."

**DeployForm.tsx:**
- `--project ${selectedProject} --${darkLight}` (darkLight suffix preserved)

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed stale JSDoc in DeployForm.tsx**
- **Found during:** Task 2 verification
- **Issue:** JSDoc comment still referenced `--app ${selectedApp}` after code was updated
- **Fix:** Updated JSDoc to `--project ${selectedProject}`
- **Files modified:** DeployForm.tsx
- **Commit:** 2d436da

**2. [Rule 1 - Bug] Fixed stale JSDoc in CreateForm.tsx**
- **Found during:** Task 2 verification
- **Issue:** JSDoc comment still referenced "optional app dropdown" and "app (optional)"
- **Fix:** Updated JSDoc to "optional project dropdown" and "project (optional)"
- **Files modified:** CreateForm.tsx
- **Commit:** 2d436da

## Verification Results

1. Zero occurrences of `appList`, `setAppList`, `selectedApp`, `setSelectedApp`, `storeApp`, `--app ` across all 16 modified files
2. `Target Project` present in AppCombobox.tsx (count: 1)
3. `setProjectList` present in DashboardsView.tsx (count: 3)

## Self-Check: PASSED

All 16 modified files verified present on disk. Both task commits (2a554cc, 2d436da) verified in git log.

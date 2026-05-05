Update an existing Splunk Dashboard Studio dashboard: $ARGUMENTS

## Parse Arguments

Extract from the arguments:
- **File path** (optional): Path to the existing `.json` file in `projects/<app>/dashboards/`. If not provided, list available dashboards and ask.
- **--plan** (optional): Path to an update plan `.md` file with the changes to apply
- **--theme** (optional): Path to a color theme JSON to apply after updates (checks `projects/<app>/themes/` first, then `themes/`)
- **--name** (optional): Override the output dashboard name (defaults to same name as source)
- **--skip-planning** (optional): Skip the interactive planning phase and apply changes directly from a plan file
- **`--target-version <X>`** (optional): Force the output version to exactly `<X>` (e.g. `1.1`, `2`, `3.4`). When present, Step 1b uses this verbatim instead of computing a default major bump. The UI passes this when editing a non-latest version so the result is a minor branch like `1.1` rather than overwriting the next major.
- **`--project <name>`** (optional): Splunk Ninja project context. If a file path is provided, this is normally redundant.

If no arguments provided, list available dashboards in `projects/**/dashboards/*.json` and ask which to update.

Examples:
- `/dash:studio:update projects/Operations/dashboards/splunk_usage_stats.json`
- `/dash:studio:update projects/Operations/dashboards/splunk_usage_stats.json --theme themes/splunk-classic.json`
- `/dash:studio:update --plan projects/Operations/plans/update_splunk_usage_stats_2026-03-24.md`

## App Resolution

App is always inferred from the file path (`projects/<app>/dashboards/`). If no file path is provided and a prompt describes which dashboard to update, confirm the app and name before proceeding:

`App: <app> | Dashboard: <name> — proceed?`

If app is ambiguous, ask: "Which app contains this dashboard?"

## Steps

### Step 1: Load the Existing Dashboard

Read the source dashboard JSON file. Identify the app context from the path (`projects/<app>/dashboards/`). Read the existing plan if one exists at `projects/<app>/plans/<dashboard_name>.md`.

### Step 1b: Compute Output Version (CRITICAL)

An update produces a **new version** — the source files and the deployed Splunk view must remain untouched.

Parse the source filename `<name>--<theme>--v<N>[--<hash>].(json|xml)`:
- `<name>` — base dashboard name
- `<theme>` — theme slug (or `default`)
- `<N>` — current version, dot-separated integers (e.g. `2`, `1.1`)
- `<hash>` — optional 8-char hash suffix (preserve verbatim if present)

**Determining the output version `<NEXT>`** (in priority order):

1. **If `--target-version <NEXT>` is present in the arguments**, use it verbatim. The UI passes this when the user edits a build from the popup so that minor-version branches (e.g. `1.1` when v2 already exists) end up at exactly the version the user was promised.
2. **Otherwise**, default to a major bump: `<NEXT>` = `parseInt(<N>) + 1`.

If the source filename does not match the convention (legacy unversioned file), assume `<N>=1` and `<NEXT>=2` (unless overridden by `--target-version`).

Use these output paths everywhere downstream (replace any unversioned `<DASHBOARD_NAME>.json` references in later steps):
- Source JSON: `projects/<APP>/dashboards/<name>--<theme>--v<N>[--<hash>].json` (read-only — DO NOT modify)
- Output JSON: `projects/<APP>/dashboards/<name>--<theme>--v<NEXT>[--<hash>].json`
- Output XML:  `projects/<APP>/dashboards/<name>--<theme>--v<NEXT>[--<hash>].xml`

### Step 2: Determine Update Plan

If `--plan` was provided, read that plan file. Otherwise, enter interactive planning:

**2a. Review current state**

Summarize the existing dashboard to the user:
- Tabs, panels, inputs, data sources
- Current theme/colors
- Layout type (grid vs absolute)

**2b. Gather changes**

Use AskUserQuestion to understand what changes the user wants. Common change categories:
- **Add panels**: New visualizations, KPIs, tables
- **Remove panels**: Delete unwanted visualizations
- **Modify panels**: Change queries, titles, options, colors
- **Reorder/resize**: Move panels, adjust layout positions
- **Change theme**: Apply a different color theme
- **Modify inputs**: Add, remove, or change filter dropdowns
- **Fix issues**: Correct broken queries, wrong field names, display issues

**2c. Confirm the update plan**

Summarize all planned changes and ask the user to confirm before proceeding.

### Step 3: Save the Update Plan

Save the plan as a markdown file using the naming convention:
`projects/<APP>/plans/update_<dashboard_name>_<YYYY-MM-DD>.md`

Format:
```markdown
# Update: <Dashboard Title>

**Source:** `projects/<app>/dashboards/<name>.json`
**Date:** YYYY-MM-DD
**Theme:** <theme name if changing>

## Changes

### <Tab Name>
- <change description>
- <change description>

### <Tab Name>
- <change description>
...
```

### Step 4: Apply Changes

Launch the Dashboard Builder agent with `subagent_type: "Dashboard Builder"` to apply the changes. The agent receives:
- The full existing dashboard JSON (read the file)
- The update plan with specific changes
- Theme file path if specified
- Output paths for the updated JSON and XML

Prompt template:
```
Update an existing Splunk Dashboard Studio dashboard.

Source dashboard: <SOURCE_PATH>
App context: <APP_NAME>
Dashboard name: <DASHBOARD_NAME>
Output JSON: projects/<APP>/dashboards/<DASHBOARD_NAME>.json
Output XML: projects/<APP>/dashboards/<DASHBOARD_NAME>.xml
Color theme file: <THEME_FILE or "none — keep existing colors">

The existing dashboard JSON is at the source path above. Read it, then apply these changes:

<CHANGES FROM UPDATE PLAN>

IMPORTANT:
- Preserve all existing panels, data sources, inputs, and layout that are NOT mentioned in the changes
- Test new/modified SPL queries via MCP before embedding them
- Maintain the base+chain data source architecture
- Keep the same layout type (absolute/grid) unless changing it is part of the plan
- Save both .json and .xml output files
- Run the validator: python3 scripts/validate-dashboard.py <output_json>
```

### Step 5: Optimize (if significant changes)

If new data sources were added or queries were modified, run the Dashboard Optimizer:

```
Optimize the dashboard at projects/<APP>/dashboards/<DASHBOARD_NAME>.json

- Consolidate duplicate or near-duplicate searches into shared base+chain patterns
- Remove orphaned data sources not referenced by any visualization
- Rename new IDs to follow conventions (ds_, viz_, input_ prefixes)
- Test key SPL queries via MCP
- Re-validate after changes
```

### Step 6: Apply Theme (if specified)

If `--theme` was provided, run the Theme Builder agent:

```
Apply the theme from <THEME_FILE> to the dashboard at projects/<APP>/dashboards/<DASHBOARD_NAME>.json

Read every panel, classify semantics (negative, positive, latency, neutral), and apply
tab-aware colors. Update sparkline colors, trend colors, rangeValue context colors,
series colors, backgrounds, and text colors. Ensure 0 placeholder colors remain.

App: <APP_NAME>
Dashboard: <DASHBOARD_NAME>
```

### Step 7: Validate

Run validation:
```bash
python3 scripts/validate-dashboard.py projects/<APP>/dashboards/<DASHBOARD_NAME>.json
```

Fix any errors and re-validate until passing.

### Step 8: Present Results

Show the user:
- Summary of changes applied
- Validation result
- Output files
- Diff summary (what was added/removed/modified)

Deployment is a separate manual step — do not attempt to copy files into `/opt/splunk/etc/apps/...`, call `scripts/deploy-dashboard.sh`, or hit any Splunk reload/restart endpoint from this command.

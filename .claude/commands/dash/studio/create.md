Create a Splunk Dashboard Studio dashboard: $ARGUMENTS

## Parse Arguments

Extract from the arguments:
- **Description** (required): The natural language description of the desired dashboard
- **--theme** (optional): Path to a color theme JSON to override theme selection (e.g., `projects/<app>/themes/my-theme.json` or `themes/ocean-breeze.json`)
- **--layout** (optional): `grid` or `absolute` (default)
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

If no description is provided, ask the user what dashboard they want to build.

Examples:
- `/dash:studio:create KPI dashboard showing web traffic from access_combined`
- `/dash:studio:create monitoring dashboard for _internal`
- `/dash:studio:create --name security_ops failed logins dashboard`

## App Resolution

1. **File path in arguments** (contains `projects/<app>/`): extract app from path — no confirmation needed
2. **App name clear from the description** (e.g., "for the security app"): confirm — `App: <app> | Dashboard: <name> — proceed?`
3. **App ambiguous**: ask — "Which Splunk app should this go in?" — use `mcp__splunk__splunk_get_knowledge_objects` with `type: "apps"` to list installed user-facing apps (filter out those starting with `_`, `splunk_`, `learned`, `launcher`, `alert_logevent`, `alert_webhook`, `appsbrowser`, `introspection_generator_addon`, `journald_input`, `legacy`). Include an option to "Create a new app".

If the user chooses "Create a new app", ask for the app name, then create it:
```bash
curl -k -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD https://localhost:8089/services/apps/local \
  -d name=<app_name> -d label="<App Label>" -d visible=true
```

After REST creation, always apply the app scaffold to ensure the app is properly configured (visible, exportable, with nav):
```bash
# Copy app.conf template (substitute {{APP_LABEL}} and {{APP_DESCRIPTION}})
sudo mkdir -p /opt/splunk/etc/apps/<app_name>/default
sudo mkdir -p /opt/splunk/etc/apps/<app_name>/metadata
sed 's/{{APP_LABEL}}/<App Label>/g; s/{{APP_DESCRIPTION}}/<description>/g' \
  templates/app-scaffold/app.conf | sudo tee /opt/splunk/etc/apps/<app_name>/default/app.conf > /dev/null
sudo cp templates/app-scaffold/default.meta /opt/splunk/etc/apps/<app_name>/metadata/default.meta
sudo chmod 644 /opt/splunk/etc/apps/<app_name>/default/app.conf /opt/splunk/etc/apps/<app_name>/metadata/default.meta
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD https://localhost:8089/services/apps/local/_reload -X POST
```

Dashboard filename follows the naming convention: `<name>--<theme>--v<N>` (double hyphens separate the three parts)
- `<name>`: derive from the human-readable title using lowercase-with-hyphens (spaces and underscores to hyphens, remove special characters)
- `<theme>`: the selected theme name (lowercase, hyphens), or `default` if no theme
- `v<N>`: auto-incremented version number (no leading zeroes) per name+theme pair

## Steps

### Step 1: Parse and Prepare

Determine the dashboard base name from `--name` flag or by deriving from the description (first 3-4 meaningful words, lowercase, hyphens, no special characters or underscores).

Capture the `--hash` flag value if present — store it as `HASH8` (an opaque
8-char lowercase hex string from the gateway). If `--hash` is absent (bare CLI
invocation, no gateway in front), leave `HASH8` empty and fall back to the
3-segment filename format in Step 4.

### Step 2: Interactive Planning Phase

Unless `--skip-planning` was specified, help the user flesh out their idea before building. This produces much better dashboards than guessing at requirements.

**2a. Discover available data**

Before asking questions, quickly discover what data is available on the Splunk instance:
- Use `mcp__splunk__splunk_get_indexes` to get available indexes and sourcetypes
- If the user mentioned a specific index or sourcetype, use `mcp__splunk__splunk_get_metadata` to discover fields and hosts

Summarize what you found: "I can see data in indexes X, Y, Z with sourcetypes A, B, C."

**2b. Ask clarifying questions**

Use the AskUserQuestion tool to gather requirements. Ask 1-4 questions at a time based on what's unclear from the description. Adapt your questions to what the user provided — don't ask about things they already specified.

Common questions to consider (pick the relevant ones):

**Data source:**
- Which index and sourcetype should this dashboard use? (offer choices from what you discovered)
- Should we filter by a specific host, source, or field?

**Visualizations:**
- What panels do you want? (KPI single values, time series charts, tables, pie charts, etc.)
- How many panels roughly? (compact 3-4 panel view, or comprehensive 8-10+ panels?)

**Interactivity:**
- Should the dashboard have filter dropdowns? (host, sourcetype, custom field)
- Do you want click-to-drill-down from tables or charts?
- Should there be a time range picker beyond the global default?

**Layout:**
- Single tab or multiple tabs? If multi-tab, what should each tab focus on?
- Grid layout (auto-snapping, easier) or absolute layout (pixel-perfect, presentation-ready)?

**Coloring and thresholds:**
- Should KPI panels change color based on thresholds? (e.g., green when healthy, red when critical)
- What values would be considered good vs. bad for your key metrics?

**2c. Color theme resolution**

Theme selection is handled by the UI form (or CLI flag) BEFORE this command
runs. NEVER ask the user to pick a theme — the form's theme dropdown always
provides a valid choice (either a specific theme name OR "none"), so every
user intent is already captured.

Resolve the theme as follows:

- If `--theme <name>` was specified: locate the theme file. Check
  `projects/<APP_NAME>/themes/<name>.json` first (app-specific); fall back
  to `themes/<name>.json` (shared). If neither exists, proceed with no theme.
- If `--theme` is absent or empty: proceed with no theme. The Dashboard
  Builder agent will use placeholder colors (#000000) and the Theme Builder
  agent (if later invoked) will handle any color decisions.

Do NOT call `AskUserQuestion` for theme selection under any circumstance in
this command. The previous interactive picker has been removed because the
form-based selection makes it redundant and produces a jarring re-prompt
during build.

Store the resolved theme file path (or empty string if no theme) — it gets
passed to the Dashboard Builder agent.

**2d. Confirm the plan**

After gathering answers, summarize the dashboard plan back to the user:

```
Here's what I'll build:

Dashboard: <NAME>
App: <APP_NAME>
Color theme: <THEME_NAME or "none"> (themes/<theme-file>.json, if any)
Layout: <grid or absolute>
Data: index=<INDEX> sourcetype=<SOURCETYPE>

Tab 1: Overview
  - KPI row: <metric 1>, <metric 2>, <metric 3> (with threshold coloring)
  - Line chart: <metric> over time by <split field>

Tab 2: Details
  - Table: <fields> with drilldown
  - Pie chart: top 10 <field>

Inputs: <dropdown for X>, <time range picker>
```

Ask the user to confirm or adjust before proceeding.

### Step 3: Save the Plan

Always save the plan as a markdown file, whether it came from `--plan` or was built interactively. This creates a reproducible record that can be used to rebuild the dashboard later.

```bash
mkdir -p projects/<APP_NAME>/plans
```

Save to `projects/<APP_NAME>/plans/<DASHBOARD_NAME>.md` with this format:

```markdown
# <Dashboard Title>

<Description from planning phase>

**App:** <APP_NAME>
**Layout:** <grid or absolute>
**Theme:** <theme name>

## Global Inputs

- **Time Range** — default last 7 days
- **<Filter 1>** — <description>
- **<Filter 2>** — <description>

## Tabs

### <Tab Name>

- <viz type>: <Panel title> — <brief description of what it shows>
- <viz type>: <Panel title> — <brief description>
...
```

Keep it concise — list the inputs, tabs, and panels with short descriptions. Don't include SPL queries or implementation details. This is a requirements document, not a build spec.

### Step 4: Determine Versioned Name

Query Splunk REST to find the next version number for this base name + theme combination:

```bash
curl -sk -u admin:$SPLUNK_PASS \
  "https://localhost:8089/servicesNS/nobody/<SPLUNK_APP>/data/ui/views" \
  -d output_mode=json -d "search=name=<BASE_NAME>--<THEME_NAME>--v*" -d count=0
```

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

### Step 5: Create Output Directory

```bash
mkdir -p projects/<APP_NAME>/dashboards
```

### Step 6: Launch the Dashboard Builder Agent

Use the Agent tool with `subagent_type: "Dashboard Builder"` and this prompt:

```
Build a Splunk Dashboard Studio dashboard with these requirements:

Description: <FULL DESCRIPTION including all details from the planning phase>
Color theme file: <THEME_FILE_PATH or "themes/splunk-classic.json" if none selected>
Layout type: <grid or absolute>
App context: <APP_NAME>
Dashboard name: <DASHBOARD_NAME>
Output JSON: projects/<APP_NAME>/dashboards/<DASHBOARD_NAME>.json
Output XML: projects/<APP_NAME>/dashboards/<DASHBOARD_NAME>.xml

The `<DASHBOARD_NAME>` you received already includes the full `--<HASH8>`
segment when the gateway provided one. Write to exactly those paths —
do not alter the filename.

Specific requirements from planning:
<Include all the confirmed details: panels, data sources, inputs, tabs, thresholds, etc.>

You MUST produce both files:
1. projects/<APP_NAME>/dashboards/<DASHBOARD_NAME>.json — the raw Dashboard Studio JSON definition
2. projects/<APP_NAME>/dashboards/<DASHBOARD_NAME>.xml — the complete XML deployment envelope wrapping the JSON

Discover the available data on the Splunk instance using MCP tools, test your SPL queries,
build the dashboard JSON, save both files, then run the validator:
python3 scripts/validate-dashboard.py projects/<APP_NAME>/dashboards/<DASHBOARD_NAME>.json
```

### Step 7: Optimize Searches

After the builder finishes, run the Dashboard Optimizer agent to consolidate data sources, remove orphans, and ensure efficient search architecture (base+chain pattern). This happens BEFORE theming so the optimizer works with clean placeholder colors.

Use the Agent tool with `subagent_type: "Dashboard Optimizer"`:

```
Optimize the dashboard at projects/<APP_NAME>/dashboards/<DASHBOARD_NAME>.json

- Consolidate duplicate or near-duplicate searches into shared base+chain patterns
- Remove orphaned data sources not referenced by any visualization
- Rename IDs to follow conventions (ds_, viz_, input_ prefixes)
- Test key SPL queries via MCP to verify they still return data after optimization
- Re-validate after changes: python3 scripts/validate-dashboard.py <filepath>
```

If the optimizer made changes, rebuild the XML envelope before proceeding to viz tuning.

### Step 8: Tune Visualization Options

After the optimizer finalizes the search architecture, run the Dashboard Viz Tuner agent to
intelligently configure all visualization options based on each panel's intent and data semantics.
This happens AFTER optimization (stable IDs and queries) and BEFORE theming (colors go on top).

Use the Agent tool with `subagent_type: "Dashboard Viz Tuner"`:

```
Tune visualization options for the dashboard at projects/<APP_NAME>/dashboards/<DASHBOARD_NAME>.json

- Classify each panel's intent (error, latency, volume, ranking, trend, detail, etc.)
- Apply all relevant options: sparklines, trends, stack modes, legends, axes, data labels,
  null handling, number formatting, table row counts, gauge ranges, etc.
- Fix anti-patterns (stacked with dominant series, missing axis labels on scatter, etc.)
- Do NOT change colors (leave #000000 placeholders for Theme Builder)
- Do NOT change data sources or SPL
- Re-validate after changes: python3 scripts/validate-dashboard.py <filepath>
```

### Step 9: Post-Tuning Theming

After viz options are set, run the Theme Builder agent to apply colors. Colors are applied last
so they go on top of a fully-configured visualization structure.

### Step 10: Post-Build Validation

After theming, run a final validation:
```bash
python3 scripts/validate-dashboard.py projects/<APP_NAME>/dashboards/<DASHBOARD_NAME>.json
```

### Step 11: Fix if Needed

If validation fails, report the errors and fix them. Re-run validation until it passes.

### Step 12: Capture Lessons Learned

If you had to fix any errors (either from the agent's output or during any step), check whether
the mistake is already documented in the relevant agent's anti-patterns section. If it's a new
structural pattern likely to recur, add it to the appropriate agent MD file and/or
`references/dashboard-studio-schema.md` with a correct/incorrect example.

### Step 13: Present Results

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

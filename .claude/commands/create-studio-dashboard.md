Create a Splunk Dashboard Studio dashboard: $ARGUMENTS

## Parse Arguments

Extract from the arguments:
- **Description** (required): The natural language description of the desired dashboard
- **--app** (optional): Splunk app context to deploy into (e.g., `search`, `my_custom_app`)
- **--theme** (optional): `dark` (default) or `light` (Splunk base theme)
- **--theme-file** (optional): Path to a color theme JSON from `themes/` (e.g., `themes/ocean-breeze.json`)
- **--layout** (optional): `grid` (default) or `absolute`
- **--name** (optional): Dashboard name/ID for the output file
- **--skip-planning** (optional): Skip the interactive planning phase and go straight to building

If no description is provided, ask the user what dashboard they want to build.

Examples:
- `/create-studio-dashboard KPI dashboard showing web traffic from access_combined`
- `/create-studio-dashboard --app my_app monitoring dashboard for _internal --theme light`
- `/create-studio-dashboard --name security_ops --app security_app failed logins dashboard`

## Steps

### Step 1: Parse and Prepare

Determine the dashboard name from `--name` flag or by deriving from the description (first 3-4 meaningful words, lowercase, hyphens, no special characters).

### Step 1.5: Determine App Context

If `--app` was specified, use that app. Otherwise, ask the user which app to deploy into.

Use `mcp__splunk-remote__splunk_get_knowledge_objects` with `type: "apps"` to get the list of installed apps. Filter out system/internal apps (those starting with `_`, `splunk_`, `learned`, `launcher`, etc.) and present the user-facing apps.

Use AskUserQuestion to present choices:
- List the available apps (e.g., "search", "my_custom_app", etc.)
- Include an option to "Create a new app"

If the user chooses "Create a new app", ask for the app name, then create it:
```bash
curl -k -u user:pass https://localhost:8089/services/apps/local \
  -d name=<app_name> -d label="<App Label>" -d visible=true
```

Store the chosen app context — it will be passed to the agent and used in deployment.

### Step 2: Interactive Planning Phase

Unless `--skip-planning` was specified, help the user flesh out their idea before building. This produces much better dashboards than guessing at requirements.

**2a. Discover available data**

Before asking questions, quickly discover what data is available on the Splunk instance:
- Use `mcp__splunk-mcp__get_indexes_and_sourcetypes` to get available indexes and sourcetypes
- If the user mentioned a specific index or sourcetype, use `mcp__splunk-remote__splunk_get_metadata` to discover fields and hosts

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

**2c. Color theme selection**

If `--theme-file` was specified, use that theme. Otherwise, present a color theme picker.

Read 3-4 theme files from `themes/` and present them using AskUserQuestion with `preview` fields showing ASCII art mockups. Each preview should show the series colors as bar swatches, status indicators, and a simulated dashboard layout.

Build the preview string for each theme like this:
```
{name}
"{description}"

Series:
  ████████  {seriesColors[0]}
  ████████  {seriesColors[1]}
  ████████  {seriesColors[2]}
  ████████  {seriesColors[3]}
  ████████  {seriesColors[4]}

Status: ● {status.healthy} ● {status.warning} ● {status.critical}

  ┌─ Chart ─────────────────────┐
  │ ███████████████  {colors[0]} │
  │ ██████████░░░░░  {colors[1]} │
  │ ███████░░░░░░░░  {colors[2]} │
  │ ████░░░░░░░░░░░  {colors[3]} │
  └─────────────────────────────┘
```

Present 4 options:
- Splunk Classic (default)
- 2 curated picks that fit the dashboard's purpose
- "More themes..." to see the rest

If "More themes..." is selected, show the remaining themes with previews.

Store the selected theme file path — it gets passed to the Dashboard Builder agent.

**2d. Confirm the plan**

After gathering answers, summarize the dashboard plan back to the user:

```
Here's what I'll build:

Dashboard: <NAME> (<THEME> theme, <LAYOUT> layout)
App: <APP_NAME>
Color theme: <THEME_NAME> (themes/<theme-file>.json)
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

### Step 3: Create Output Directory

```bash
mkdir -p apps/<APP_NAME>/dashboards
```

### Step 4: Launch the Dashboard Builder Agent

Use the Agent tool with `subagent_type: "Dashboard Builder"` and this prompt:

```
Build a Splunk Dashboard Studio dashboard with these requirements:

Description: <FULL DESCRIPTION including all details from the planning phase>
Theme: <dark or light>
Color theme file: <THEME_FILE_PATH or "themes/splunk-classic.json" if none selected>
Layout type: <grid or absolute>
App context: <APP_NAME>
Dashboard name: <DASHBOARD_NAME>
Output JSON: apps/<APP_NAME>/dashboards/<DASHBOARD_NAME>.json
Output XML: apps/<APP_NAME>/dashboards/<DASHBOARD_NAME>.xml

Specific requirements from planning:
<Include all the confirmed details: panels, data sources, inputs, tabs, thresholds, etc.>

You MUST produce both files:
1. apps/<APP_NAME>/dashboards/<DASHBOARD_NAME>.json — the raw Dashboard Studio JSON definition
2. apps/<APP_NAME>/dashboards/<DASHBOARD_NAME>.xml — the complete XML deployment envelope wrapping the JSON

Discover the available data on the Splunk instance using MCP tools, test your SPL queries,
build the dashboard JSON, save both files, then run the validator:
python3 scripts/validate-dashboard.py apps/<APP_NAME>/dashboards/<DASHBOARD_NAME>.json
```

### Step 5: Post-Agent Validation

After the agent completes, run validation yourself to confirm:
```bash
python3 scripts/validate-dashboard.py apps/<APP_NAME>/dashboards/<DASHBOARD_NAME>.json
```

### Step 6: Fix if Needed

If validation fails, report the errors and fix them. Re-run validation until it passes.

### Step 7: Capture Lessons Learned

If you had to fix any errors (either from the agent's output or during step 6), read `CLAUDE.md` and check whether the mistake is already documented in the "Dashboard Studio Anti-Patterns" section. If it's a new structural pattern likely to recur, append it:
```
- Never <wrong thing> — <correct approach> (learned: YYYY-MM-DD)
```
If the lesson has a useful correct/incorrect JSON example, also update the "Common Mistakes to Avoid" section in `references/dashboard-studio-schema.md`.

### Step 8: Present Results

Once validation passes, present to the user:
- Summary of what was built (panels, data sources, inputs, tabs)
- App context: `<APP_NAME>`
- Validation result (pass/warnings)
- Output files:
  - `apps/<app>/dashboards/<name>.json` — raw JSON definition (for editing in Dashboard Studio source editor)
  - `apps/<app>/dashboards/<name>.xml` — full XML envelope (for REST API deployment or filesystem copy)
- Deploy command: `SPLUNK_APP=<app> ./scripts/deploy-dashboard.sh apps/<app>/dashboards/<name>.json <name>`
- Live validation: `python3 scripts/validate-dashboard.py --live apps/<app>/dashboards/<name>.json`

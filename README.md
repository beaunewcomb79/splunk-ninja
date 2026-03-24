<p align="center">
  <img src="assets/splunk-ninja.png" alt="Splunk Ninja" width="600">
</p>

# Splunk Ninja
![Splunk Ninja](./assets/splunk-ninja.png)

An AI-powered Splunk development toolkit built on [Claude Code](https://claude.ai/claude-code). Splunk Ninja uses specialized agents to build, validate, and deploy Splunk configurations from natural language descriptions.

## What It Does

Splunk Ninja connects to your Splunk instance via MCP, discovers your actual data (indexes, sourcetypes, fields, saved searches), and generates production-ready configurations that are validated before you ever touch Splunk.

Currently focused on **Dashboard Studio** — generating complete, deployable dashboards from plain English descriptions.

## Requirements

- [Claude Code](https://claude.ai/claude-code) CLI
- Splunk Enterprise 9.x+ or Splunk Cloud with Dashboard Studio
- A Splunk MCP server configured in your Claude Code settings (see [Setup](#setup))

## Commands

### `/create-studio-dashboard`

Build a Dashboard Studio dashboard from a natural language description.

```
/create-studio-dashboard KPI dashboard showing web traffic metrics from access_combined
```

**What happens:**
1. A specialized Dashboard Builder agent reads the full Dashboard Studio schema reference
2. It discovers your available data by querying Splunk via MCP
3. It tests every SPL query against your live instance before embedding it
4. It generates the dashboard JSON and wraps it in the XML deployment envelope
5. It runs the structural validator automatically
6. You get two files: `.json` (for the source editor) and `.xml` (for deployment)

**Options:**
```
/create-studio-dashboard --name my_dashboard description here     # Set a specific dashboard name
/create-studio-dashboard description here --theme light           # Light theme (default: dark)
/create-studio-dashboard description here --layout absolute       # Absolute layout (default: grid)
```

**Output files:**
- `apps/<app>/dashboards/<name>.json` — Raw JSON definition. Paste into Dashboard Studio's source editor.
- `apps/<app>/dashboards/<name>.xml` — Full XML envelope. Deploy via REST API or copy to filesystem.

### `/validate-studio-dashboard`

Validate an existing Dashboard Studio JSON file for structural errors.

```
/validate-studio-dashboard apps/<app>/dashboards/my_dashboard.json
/validate-studio-dashboard apps/<app>/dashboards/my_dashboard.json live    # Also test against Splunk REST API
```

**What it checks:**
- Valid JSON syntax
- All 7 required top-level keys present
- Valid visualization types (25+ types from Studio v1.20.5)
- Valid input and data source types
- Cross-references: visualizations reference existing data sources, layout references existing items
- Chain data source parent references and circular chain detection
- Token syntax validation
- Common anti-patterns (`viz.tab`, `encoding` blocks, custom token handlers)
- 7MB size limit (Splunk's hard cap)
- Missing global time range binding
- Unplaced visualizations or inputs

**Live mode** (`live` flag) additionally POSTs the dashboard to Splunk's REST API as a temporary dashboard, checks for server-side errors, then auto-cleans up.

## Project Structure

```
splunk-ninja/
  CLAUDE.md                          Project conventions for all agents
  README.md                          This file
  references/
    dashboard-studio-schema.md       Complete Dashboard Studio JSON schema reference
  templates/
    01-kpi-single-values.json        Single values with sparklines + conditional coloring
    02-timeseries-monitoring.json    Line/area charts with dynamic host dropdown
    03-table-drilldown.json          Table with click-to-filter token drilldown
    04-multi-tab-inputs.json         3 tabs, cascading dropdowns, submit button
    05-absolute-layout.json          Pixel-perfect executive dashboard
    06-skeleton-grid.json            Minimal grid starting point
    07-skeleton-absolute.json        Minimal absolute starting point
  scripts/
    validate-dashboard.py            Structural + live validator (Python, no deps)
    deploy-dashboard.sh              REST API deployment helper
  apps/<app>/dashboards/                            Generated dashboards land here
  .claude/
    agents/
      dashboard-builder.md           Dashboard Studio specialist agent
    commands/
      create-studio-dashboard.md     /create-studio-dashboard command
      validate-studio-dashboard.md   /validate-studio-dashboard command
    settings.json                    Project permissions
```

## Setup

### 1. Configure the Splunk MCP Server

Add a Splunk MCP server to your Claude Code config (`~/.claude/mcp.json`):

```json
{
  "mcpServers": {
    "splunk": {
      "command": "npx",
      "args": ["-y", "splunk-mcp"],
      "env": {
        "SPLUNK_HOST": "localhost",
        "SPLUNK_PORT": "8089",
        "SPLUNK_USERNAME": "admin",
        "SPLUNK_PASSWORD": "your_password",
        "SPLUNK_SCHEME": "https",
        "VERIFY_SSL": "false"
      }
    }
  }
}
```

### 2. Open the Project in Claude Code

```bash
cd /path/to/splunk-ninja
claude
```

Claude Code automatically loads the `CLAUDE.md` conventions and makes the `/create-studio-dashboard` and `/validate-studio-dashboard` commands available.

### 3. Build Your First Dashboard

```
/create-studio-dashboard a monitoring dashboard for the _internal index showing event volume, error rates, and top sourcetypes
```

## Deploying Dashboards

### Option A: Deploy Script

```bash
./scripts/deploy-dashboard.sh apps/<app>/dashboards/my_dashboard.json my_dashboard
```

The script wraps the JSON in the XML envelope and POSTs it to Splunk's REST API. Set `SPLUNK_USER` and `SPLUNK_PASS` environment variables, or it will prompt for credentials.

### Option B: REST API

```bash
curl -k -u admin:password \
  https://localhost:8089/servicesNS/nobody/search/data/ui/views \
  -d name=my_dashboard \
  --data-urlencode "eai:data@apps/<app>/dashboards/my_dashboard.xml"
```

### Option C: Filesystem

Copy the XML file directly:
```bash
cp apps/<app>/dashboards/my_dashboard.xml /opt/splunk/etc/apps/search/local/data/ui/views/my_dashboard.xml
/opt/splunk/bin/splunk restart
```

### Option D: Paste in Splunk UI

Open Dashboard Studio, create a new dashboard, switch to the source editor, and paste the contents of the `.json` file.

## Validation Details

The validator (`scripts/validate-dashboard.py`) is more thorough than Splunk's own validation. Splunk's REST API accepts completely invalid schema JSON without complaint — errors only surface at render time. Our validator catches problems before deployment.

```bash
# Offline validation (no Splunk connection needed)
python3 scripts/validate-dashboard.py apps/<app>/dashboards/my_dashboard.json

# Live validation (tests against Splunk REST API too)
SPLUNK_USER=admin SPLUNK_PASS=changeme python3 scripts/validate-dashboard.py --live apps/<app>/dashboards/my_dashboard.json
```

Run `python3 scripts/validate-dashboard.py` with no arguments to see the full list of checks.

## Roadmap

Future agents planned for Splunk Ninja:

- **Saved Search Builder** — Create and optimize saved searches from natural language
- **SPL Query Optimizer** — Analyze queries for performance and suggest improvements
- **Addon/TA Scaffolder** — Generate Technology Add-on boilerplate and configs
- **Alert Configurator** — Set up correlation searches, alert actions, and notable events

<p align="center">
  <img src="assets/splunk-ninja-banner.png" alt="Splunk Ninja" width="600">
</p>

# Splunk Ninja

An AI-powered Splunk development toolkit built on [Claude Code](https://claude.ai/claude-code). Specialized agents build, optimize, theme, validate, fix, and deploy Splunk Dashboard Studio dashboards from natural language — connected to your live Splunk instance via MCP.

## Key Features

- **Natural language to production dashboard** — Describe what you want in plain English, get a deployable Dashboard Studio dashboard with tested SPL queries
- **Live data discovery** — Agents query your Splunk instance via MCP to discover indexes, sourcetypes, fields, and saved searches before writing a single line of SPL
- **Every query tested before embedding** — No untested SPL makes it into a dashboard; queries are validated against your live data
- **Semantic color theming** — The Theme Builder reads panel titles and queries to understand what each panel means (errors get red, success gets green, latency gets amber) rather than applying colors blindly
- **Self-learning feedback loop** — When `/fix-studio-dashboard` resolves an issue, it automatically documents the lesson in CLAUDE.md anti-patterns, updates the Dashboard Builder agent instructions, and adds validator checks so the same mistake never happens twice
- **Structural validation beyond Splunk's own** — Catches broken cross-references, circular chains, type mismatches, bad token syntax, and anti-patterns that Splunk's REST API silently accepts
- **Zero-restart deployment** — Dashboards deploy via REST API or filesystem copy with a targeted reload endpoint — no Splunk restart needed
- **9 built-in color themes** — From corporate slate to neon pulse, each with 16 series colors, status colors, trend indicators, and visualization defaults
- **7 proven templates** — KPI grids, timeseries monitoring, table drilldowns, multi-tab layouts, and absolute positioning starting points
- **Plan-driven builds** — Save and replay dashboard plans as markdown files for reproducible, version-controlled builds

---

## Agents

Splunk Ninja uses a pipeline of specialized agents, each with a focused responsibility. No single agent tries to do everything — they hand off to each other in a defined sequence.

### Dashboard Builder

The core construction agent. Takes a natural language description (or a plan file) and produces a complete Dashboard Studio JSON + XML deployment envelope.

**What it does:**
- Reads the full Dashboard Studio schema reference at startup
- Discovers available data on your Splunk instance via MCP (indexes, sourcetypes, fields, saved searches)
- Tests every SPL query against your live instance before embedding it
- Builds data sources using the base + chain pattern (expensive queries run once, chains filter/aggregate)
- Constructs visualizations with sparklines, trend indicators, and rangeValue thresholds
- Wires up interactive inputs (dropdowns, time pickers) with proper token binding
- Generates both grid and absolute layouts, single or multi-tab
- Outputs `#000000` color placeholders — colors are the Theme Builder's job

**What it doesn't do:** Apply colors. It intentionally defers all color decisions to the Theme Builder to keep concerns separated.

### Dashboard Optimizer

Takes a working dashboard and restructures its data sources for maximum efficiency.

**What it does:**
- Maps the entire data source architecture (which viz references which search)
- Identifies duplicate base searches hitting the same index/sourcetype and consolidates them
- Converts direct viz-to-base-search references into chain searches
- Removes orphaned data sources that nothing references
- Renames all IDs to meaningful conventions (`ds_baseAudit`, `viz_kpiFailedLogins`, `input_timerange`)
- Tests every search via MCP after restructuring to verify correctness

**What it doesn't do:** Change colors or redesign the dashboard structure. It optimizes the search layer only.

### Theme Builder

A color specialist with semantic awareness. It doesn't just apply a palette — it reads each panel to understand its meaning and assigns colors accordingly.

**What it does:**
- Reads every panel title, query, and field name to classify semantics (negative, positive, latency, neutral)
- Assigns colors with meaning: failed logins get critical red, successful logins get healthy green, response times get warning amber
- Handles tab-aware color differentiation so adjacent panels are visually distinct
- Sets sparkline stroke colors, trend indicator colors, and rangeValue conditional backgrounds
- Applies `seriesColorsByField` on charts (e.g., `succeeded` = green, `failed` = red)
- Supports browsing, applying, creating, and auditing themes
- Guarantees zero `#000000` placeholders remain after application

**What it doesn't do:** Modify SPL queries, layout structure, or panel types.

### Validator

A structural analysis engine that catches problems Splunk's own REST API silently accepts.

**What it checks:**
- Valid JSON syntax and all 7 required top-level keys
- 25+ valid visualization types, input types, and data source types
- Cross-references: every viz references an existing data source, every layout item references an existing viz/input
- Chain data source parent references and circular chain detection
- Token syntax validation (malformed `$token$` patterns)
- Anti-patterns: `viz.tab` usage, `encoding` blocks, custom token handlers, `type: "block"` on inputs
- 7MB size limit (Splunk's hard cap)
- Missing global time range binding
- Unplaced visualizations or inputs

**Live mode** additionally POSTs the dashboard to Splunk's REST API as a temporary view, checks for server-side errors, and auto-cleans up.

---

## Commands

| Command | Purpose |
|---------|---------|
| `/create-studio-dashboard` | Build a new dashboard from a natural language description |
| `/update-studio-dashboard` | Modify an existing dashboard with specific changes |
| `/optimize-studio-dashboard` | Consolidate searches, remove orphans, rename IDs |
| `/theme-studio-dashboard` | Browse, apply, or create color themes |
| `/validate-studio-dashboard` | Run structural + optional live validation |
| `/fix-studio-dashboard` | Diagnose and fix dashboard issues (with learning loop) |
| `/deploy-studio-dashboard` | Deploy to Splunk with a validation gate |
| `/pull-studio-dashboard` | Pull a deployed dashboard from Splunk to local files |

### `/create-studio-dashboard`

Build a Dashboard Studio dashboard from a natural language description.

```
/create-studio-dashboard KPI dashboard showing web traffic metrics from access_combined
/create-studio-dashboard --app Operations --name security-overview failed logins and auth activity
/create-studio-dashboard --theme-file themes/ocean-breeze.json monitoring dashboard for _internal
```

**What happens:**
1. Discovers your available data by querying Splunk via MCP
2. Runs an interactive planning phase — asks clarifying questions about panels, filters, tabs, and thresholds
3. Saves the plan as a versioned markdown file for reproducibility
4. Launches the Dashboard Builder agent to construct the dashboard
5. Runs the Optimizer to consolidate searches
6. Applies the selected color theme via the Theme Builder
7. Validates the output and presents two files: `.json` (source editor) and `.xml` (deployment)

**Options:** `--app`, `--name`, `--theme`, `--theme-file`, `--layout` (grid/absolute), `--skip-planning`

### `/update-studio-dashboard`

Modify an existing dashboard — add panels, change queries, swap themes, fix inputs.

```
/update-studio-dashboard apps/Operations/dashboards/splunk-usage-stats-v3.json
/update-studio-dashboard --plan apps/Operations/plans/update_splunk-usage-stats_2026-03-24.md
```

Supports loading a saved update plan or running an interactive session. Saves the update plan for reproducibility.

### `/optimize-studio-dashboard`

Restructure data sources for efficiency without changing what the dashboard displays.

```
/optimize-studio-dashboard apps/search/dashboards/splunk-health-monitor.json
/optimize-studio-dashboard apps/search/dashboards/my-dashboard.json --in-place
```

### `/theme-studio-dashboard`

Browse, apply, or create color themes with ANSI terminal previews.

```
/theme-studio-dashboard                              # Browse themes with color preview
/theme-studio-dashboard "Splunk Slate" my-dashboard  # Apply a specific theme
/theme-studio-dashboard create "My Custom Theme"     # Create a new theme interactively
/theme-studio-dashboard --list                        # List available themes
```

### `/validate-studio-dashboard`

Run structural validation, optionally testing against the live Splunk REST API.

```
/validate-studio-dashboard apps/search/dashboards/my-dashboard.json
/validate-studio-dashboard apps/search/dashboards/my-dashboard.json live
```

### `/fix-studio-dashboard`

Diagnose and fix dashboard issues. This is the entry point for the self-learning feedback loop.

```
/fix-studio-dashboard All panels show "Error in where command" in apps/search/dashboards/my-dashboard.json
/fix-studio-dashboard the pie chart on the Searches tab is empty
```

**The fix workflow:**
1. Reads the dashboard and categorizes the issue (SPL, structural, visual, input)
2. Tests failing queries via MCP to reproduce the problem
3. Identifies the root cause and presents it before making changes
4. Applies a surgical fix — only what's needed, no drive-by refactoring
5. Validates and redeploys
6. **Documents the lesson** across all four locations (see below)

### `/deploy-studio-dashboard`

Deploy with a validation gate — the dashboard must pass validation before it reaches Splunk.

```
/deploy-studio-dashboard apps/search/dashboards/splunk-health-monitor.json
```

Supports REST API deployment, filesystem copy + reload, and creating new Splunk apps on the fly.

### `/pull-studio-dashboard`

Pull a deployed dashboard from Splunk back to local files.

```
/pull-studio-dashboard Operations splunk-usage-stats
```

Extracts JSON from the deployed XML, formats it, and saves both `.json` and `.xml` files locally.

---

## The Self-Learning Feedback Loop

When `/fix-studio-dashboard` resolves an issue, it doesn't just fix the JSON and move on. It updates four locations so the same mistake never recurs:

| Location | What gets added |
|----------|----------------|
| **CLAUDE.md** anti-patterns section | A new "Never do X — do Y instead" rule with the date learned |
| **Dashboard Builder agent** | Updated build instructions and validation checklist item |
| **Validator script** | A new automated check (where programmatically possible) |
| **Schema reference** | Corrected documentation with correct/incorrect examples |

This means every bug makes the entire system smarter. The Dashboard Builder learns not to produce the pattern, the Validator learns to catch it, and the documentation explains why.

**Example cycle:**

1. The Builder generates a dashboard with `type: "block"` for an input item
2. Dashboard Studio crashes with `undefined is not an object (evaluating 'e.title')`
3. `/fix-studio-dashboard` traces the root cause: inputs must use `type: "input"`, not `"block"`
4. The fix command:
   - Patches the JSON and redeploys
   - Adds `- Never use type: "block" for input items in layout structure` to CLAUDE.md
   - Adds a checklist item to the Builder agent
   - Adds a programmatic check to `validate-dashboard.py`
5. Next time the Builder runs, it reads the updated CLAUDE.md and avoids the pattern entirely

---

## Dashboard Lifecycle

```
    Describe ──► Plan ──► Build ──► Optimize ──► Theme ──► Validate ──► Deploy
                  │                                            │
                  │                                       FAIL │
                  │                                            ▼
                  │                                     Fix + Learn
                  │                                       (updates 4 locations)
                  │                                            │
                  └────── saved as .md for ◄───────────────────┘
                          reproducible builds
```

Each stage is handled by a dedicated agent or script. The pipeline can be run end-to-end via `/create-studio-dashboard` or stage-by-stage using individual commands.

---

## Themes

9 built-in themes in `themes/`, each providing a complete color specification:

| Theme | Style |
|-------|-------|
| **Splunk Slate** | Professional gray-blue with muted status colors |
| **Splunk Classic** | Traditional Splunk dark theme |
| **Ocean Breeze** | Cool blues and teals |
| **Arctic Frost** | Icy whites and light blues |
| **Corporate Slate** | Neutral corporate palette |
| **Forest Canopy** | Earth tones and greens |
| **Midnight Purple** | Deep purples and magentas |
| **Neon Pulse** | Vibrant neon on dark backgrounds |
| **Sunset Fire** | Warm oranges and reds |

Each theme file contains 16 series colors, status colors (critical/warning/healthy), trend indicators (positive/negative), background colors (panel/header/border/accent), text colors, and visualization defaults (gauge, sparkline, link, axis, grid, table header).

Create custom themes interactively with `/theme-studio-dashboard create "My Theme"`.

---

## Templates

7 proven starting-point templates covering common dashboard patterns:

| Template | Pattern |
|----------|---------|
| `01-kpi-single-values.json` | Single values with sparklines + conditional coloring |
| `02-timeseries-monitoring.json` | Line/area charts with dynamic host dropdown |
| `03-table-drilldown.json` | Table with click-to-filter token drilldown |
| `04-multi-tab-inputs.json` | 3 tabs, cascading dropdowns, submit button, global time |
| `05-absolute-layout.json` | Pixel-perfect executive dashboard with styled sections |
| `06-skeleton-grid.json` | Minimal valid grid dashboard (starting point) |
| `07-skeleton-absolute.json` | Minimal valid absolute dashboard (starting point) |

---

## Project Structure

```
splunk-ninja/
├── .claude/
│   ├── agents/
│   │   ├── dashboard-builder.md      Structure + SPL specialist
│   │   ├── dashboard-optimizer.md    Search consolidation + cleanup
│   │   └── theme-builder.md          Semantic color application
│   └── commands/
│       ├── create-studio-dashboard.md
│       ├── update-studio-dashboard.md
│       ├── optimize-studio-dashboard.md
│       ├── theme-studio-dashboard.md
│       ├── validate-studio-dashboard.md
│       ├── fix-studio-dashboard.md
│       ├── deploy-studio-dashboard.md
│       └── pull-studio-dashboard.md
├── apps/<app>/
│   ├── dashboards/                   Generated .json and .xml files
│   └── plans/                        Saved plan files for reproducible builds
├── themes/                           9 color theme JSON files
├── templates/                        7 proven Dashboard Studio templates
├── references/
│   └── dashboard-studio-schema.md    Complete Dashboard Studio JSON schema (~900 lines)
├── scripts/
│   ├── validate-dashboard.py         Structural + live validator
│   ├── deploy-dashboard.sh           REST API deployment helper
│   └── apply-theme.py                Utility theme applicator
├── CLAUDE.md                         Project conventions + anti-patterns (self-updating)
└── README.md
```

---

## Requirements

- [Claude Code](https://claude.ai/claude-code) CLI
- Splunk Enterprise 9.x+ or Splunk Cloud with Dashboard Studio
- A Splunk MCP server configured in your Claude Code settings (see [Setup](#setup))

## Setup

### 1. Install the Official Splunk MCP Server

Install the [Splunk MCP Server](https://splunkbase.splunk.com/app/7931) app on your Search Head, then generate an encrypted token from the app's UI in Splunk Web.

Add a `.mcp.json` to the project root (or `~/.claude/mcp.json` for global):

```json
{
  "mcpServers": {
    "splunk": {
      "command": "npx",
      "args": [
        "-y", "mcp-remote",
        "https://YOUR-SPLUNK-HOST:8089/services/mcp",
        "--header", "Authorization: Bearer YOUR_ENCRYPTED_TOKEN",
        "--timeout", "120000"
      ],
      "env": {
        "NODE_TLS_REJECT_UNAUTHORIZED": "0"
      }
    }
  }
}
```

> Set `NODE_TLS_REJECT_UNAUTHORIZED=0` only for self-signed certs in dev. Use a real cert in production.

### 2. Open the Project in Claude Code

```bash
cd /path/to/splunk-ninja
claude
```

Claude Code automatically loads the `CLAUDE.md` conventions and makes all commands available.

### 3. Build Your First Dashboard

```
/create-studio-dashboard a monitoring dashboard for the _internal index showing event volume, error rates, and top sourcetypes
```

## Deploying Dashboards

### Option A: Deploy Command (recommended)

```
/deploy-studio-dashboard apps/search/dashboards/my-dashboard.json
```

Validates first, then deploys via REST API. Handles app creation if needed.

### Option B: REST API

```bash
curl -k -u admin:password \
  https://localhost:8089/servicesNS/nobody/search/data/ui/views \
  -d name=my_dashboard \
  --data-urlencode "eai:data@apps/search/dashboards/my_dashboard.xml"
```

### Option C: Filesystem + Reload

```bash
sudo cp apps/search/dashboards/my_dashboard.xml \
  /opt/splunk/etc/apps/search/local/data/ui/views/my_dashboard.xml
curl -sk -u admin:password \
  https://localhost:8089/servicesNS/nobody/search/data/ui/views/_reload -X POST
```

### Option D: Paste in Splunk UI

Open Dashboard Studio, create a new dashboard, switch to the source editor, and paste the contents of the `.json` file.

## Roadmap

Future agents planned for Splunk Ninja:

- **Saved Search Builder** — Create and optimize saved searches from natural language
- **SPL Query Optimizer** — Analyze queries for performance and suggest improvements
- **Addon/TA Scaffolder** — Generate Technology Add-on boilerplate and configs
- **Alert Configurator** — Set up correlation searches, alert actions, and notable events

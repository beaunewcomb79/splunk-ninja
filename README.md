<p align="center">
  <img src="assets/splunk-ninja-banner.png" alt="Splunk Ninja" width="600">
</p>

# Splunk Ninja

An AI-powered Splunk development toolkit built on [Claude Code](https://claude.ai/claude-code). Specialized agents build, optimize, theme, validate, fix, and deploy Splunk Dashboard Studio dashboards from natural language — connected to your live Splunk instance via MCP.

## Key Features

- **Natural language to production dashboard** — Describe what you want in plain English, get a deployable Dashboard Studio dashboard with tested SPL queries
- **Live data discovery** — Agents query your Splunk instance via MCP to discover indexes, sourcetypes, fields, and saved searches before writing a single line of SPL
- **Every query tested before embedding** — No untested SPL makes it into a dashboard; queries are validated against your live data
- **Intelligent visualization tuning** — The Viz Tuner classifies each panel's intent (error, latency, ranking, trend) and applies all relevant options — stack modes, legends, axis labels, null handling, number formatting — before colors are applied
- **Semantic color theming** — The Theme Builder reads panel titles and queries to understand what each panel means (errors get red, success gets green, latency gets amber) rather than applying colors blindly
- **Self-learning feedback loop** — When `/dash:studio:fix` resolves an issue, it automatically documents the lesson in agent instructions and adds validator checks so the same mistake never happens twice
- **Structural validation beyond Splunk's own** — Catches broken cross-references, circular chains, type mismatches, bad token syntax, and anti-patterns that Splunk's REST API silently accepts
- **Zero-restart deployment** — Dashboards deploy via REST API or filesystem copy with a targeted reload endpoint — no Splunk restart needed
- **9 built-in color themes** — Each with 32 series colors, semantic field mappings (log levels, HTTP status, booleans), layout colors, shape defaults, and threshold presets for common metric types
- **7 proven templates** — KPI grids, timeseries monitoring, table drilldowns, multi-tab layouts, and absolute positioning starting points
- **Plan-driven builds** — Save and replay dashboard plans as markdown files for reproducible, version-controlled builds
- **MCP token management** — Generate and rotate encrypted MCP bearer tokens from the CLI without touching the Splunk UI

---

## Agents

Splunk Ninja uses a pipeline of specialized agents, each with a focused responsibility. No single agent tries to do everything — they hand off to each other in a defined sequence.

### Dashboard Builder

The core construction agent. Takes a natural language description (or a plan file) and produces a complete Dashboard Studio JSON + XML deployment envelope.

<p align="center">
  <img src="assets/v14.png" alt="Dashboard Example" width="800">
</p>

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

### Viz Tuner

An intelligence layer that configures all visualization options based on each panel's intent, data shape, and dataviz best practices. Runs after the Optimizer (stable search architecture) and before the Theme Builder (colors go on top of a fully configured structure).

**What it does:**
- Classifies every panel's intent: error count, latency, ranking, trend, volume, detail, composition
- Applies options matched to that intent: sparklines on/off, trend display, stack modes, legend placement, null value handling, axis titles, data labels, number precision
- Fixes anti-patterns silently: `stackMode: "stacked100"` with `nullValueDisplay: "zero"` (causes 0÷0 rendering), missing axis titles on scatter charts, missing `useThousandSeparators`
- Enforces cross-panel consistency: KPI row formatting, axis scale alignment across related charts
- Flags issues requiring business context rather than guessing: gauge thresholds, ambiguous intent

**What it doesn't do:** Touch colors (all `#000000` placeholders remain), change SPL, or modify layout.

### Theme Builder

A color specialist with semantic awareness. It doesn't just apply a palette — it reads each panel to understand its meaning and assigns colors accordingly.

**What it does:**
- Reads every panel title, query, and field name to classify semantics (negative, positive, latency, neutral)
- Assigns colors with meaning: failed logins get critical red, successful logins get healthy green, response times get warning amber
- Handles tab-aware color differentiation so adjacent panels are visually distinct
- Sets sparkline stroke colors, trend indicator colors, and rangeValue conditional backgrounds
- Applies `seriesColorsByField` on charts using theme semantic mappings (log levels, HTTP status, booleans)
- Supports browsing, applying, creating, and auditing themes
- Guarantees zero `#000000` placeholders remain after application

**What it doesn't do:** Modify SPL queries, layout structure, panel types, or non-color viz options.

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

### Dashboard commands

| Command | Purpose |
|---------|---------|
| `/dash:studio:create` | Build a new dashboard from a natural language description |
| `/dash:studio:update` | Modify an existing dashboard with specific changes |
| `/dash:studio:optimize` | Consolidate searches, remove orphans, rename IDs |
| `/dash:studio:theme` | Browse, apply, or create color themes |
| `/dash:studio:validate` | Run structural + optional live validation |
| `/dash:studio:fix` | Diagnose and fix dashboard issues (with learning loop) |
| `/dash:studio:deploy` | Deploy to Splunk with a validation gate |
| `/dash:studio:pull` | Pull a deployed dashboard from Splunk to local files |

### Instance metadata commands

| Command | Purpose |
|---------|---------|
| `/sys:meta:all` | Cache all instance metadata (apps, indexes, top fields) |
| `/sys:meta:indexes` | Pull index + sourcetype inventory from the live instance |
| `/sys:meta:fields` | Pull field summary for a specific index + sourcetype |
| `/sys:meta:apps` | Pull installed app inventory from the live instance |

### MCP commands

| Command | Purpose |
|---------|---------|
| `/sys:mcp:token` | Generate or rotate an encrypted MCP bearer token |

---

### `/dash:studio:create`

Build a Dashboard Studio dashboard from a natural language description.

```
/dash:studio:create KPI dashboard showing web traffic metrics from access_combined
/dash:studio:create --app Operations --name security-overview failed logins and auth activity
/dash:studio:create --theme themes/ocean-breeze.json monitoring dashboard for _internal
```

**What happens:**
1. Discovers your available data by querying Splunk via MCP (checks `instance/` cache first)
2. Runs an interactive planning phase — asks clarifying questions about panels, filters, tabs, and thresholds
3. Saves the plan as a versioned markdown file for reproducibility
4. **Builder** — constructs data sources, visualizations, inputs, and layout with `#000000` color placeholders
5. **Optimizer** — consolidates duplicate searches into base+chain patterns, removes orphans, renames IDs
6. **Viz Tuner** — classifies each panel's intent and applies all visualization options
7. **Theme Builder** — applies the selected color theme with semantic awareness
8. Validates the output and presents two files: `.json` (source editor) and `.xml` (deployment)

**Options:** `--app`, `--name`, `--theme`, `--layout` (grid/absolute), `--skip-planning`

### `/dash:studio:update`

Modify an existing dashboard — add panels, change queries, swap themes, fix inputs.

```
/dash:studio:update apps/Operations/dashboards/splunk-usage-stats-v3.json
/dash:studio:update --plan apps/Operations/plans/update_splunk-usage-stats_2026-03-24.md
```

Supports loading a saved update plan or running an interactive session. Saves the update plan for reproducibility.

### `/dash:studio:optimize`

Restructure data sources for efficiency without changing what the dashboard displays.

```
/dash:studio:optimize apps/search/dashboards/splunk-health-monitor.json
```

### `/dash:studio:theme`

Browse, apply, or create color themes with ANSI terminal previews.

```
/dash:studio:theme                               # Browse themes with color preview
/dash:studio:theme "Splunk Slate" my-dashboard   # Apply a specific theme
/dash:studio:theme create "My Custom Theme"      # Create a new theme interactively
```

### `/dash:studio:validate`

Run structural validation, optionally testing against the live Splunk REST API.

```
/dash:studio:validate apps/search/dashboards/my-dashboard.json
/dash:studio:validate apps/search/dashboards/my-dashboard.json --live
```

### `/dash:studio:fix`

Diagnose and fix dashboard issues. This is the entry point for the self-learning feedback loop.

```
/dash:studio:fix All panels show "Error in where command" in apps/search/dashboards/my-dashboard.json
/dash:studio:fix the pie chart on the Searches tab is empty
```

**The fix workflow:**
1. Reads the dashboard and categorizes the issue (SPL, structural, visual, input)
2. Tests failing queries via MCP to reproduce the problem
3. Identifies the root cause and presents it before making changes
4. Applies a surgical fix — only what's needed, no drive-by refactoring
5. Validates and redeploys
6. **Documents the lesson** in the relevant agent file so the same mistake never recurs

### `/dash:studio:deploy`

Deploy with a validation gate — the dashboard must pass validation before it reaches Splunk.

```
/dash:studio:deploy apps/search/dashboards/splunk-health-monitor.json
```

Supports REST API deployment, filesystem copy + reload, and creating new Splunk apps on the fly.

### `/dash:studio:pull`

Pull a deployed dashboard from Splunk back to local files.

```
/dash:studio:pull Operations splunk-usage-stats
```

Extracts JSON from the deployed XML, formats it, and saves both `.json` and `.xml` files locally.

### `/sys:mcp:token`

Generate a new encrypted MCP bearer token and update `.mcp.json` without touching the Splunk UI.

```
/sys:mcp:token                          # 30-day token for admin, updates .mcp.json
/sys:mcp:token --user admin --expires +90d
/sys:mcp:token --rotate-keys            # rotate RSA keys first, then mint
/sys:mcp:token --no-update --show       # generate and print only
```

Calls the `Splunk_MCP_Server` REST endpoint directly — no browser required.

---

## The Self-Learning Feedback Loop

When `/dash:studio:fix` resolves an issue, it doesn't just fix the JSON and move on. It updates the relevant agent files so the same mistake never recurs:

| Location | What gets added |
|----------|----------------|
| **Agent `.md` file** | Updated build instructions or anti-patterns section |
| **Validator script** | A new automated check (where programmatically possible) |
| **Schema reference** | Corrected documentation with correct/incorrect examples |

This means every bug makes the entire system smarter. The responsible agent learns not to produce the pattern, the Validator learns to catch it, and the documentation explains why.

**Example cycle:**

1. The Builder generates a dashboard with `stackMode: "stacked100"` and `nullValueDisplay: "zero"`
2. Dashboard Studio renders NULL values and misaligns the chart (0÷0 in empty time buckets)
3. `/dash:studio:fix` traces the root cause: stacked100 must use `nullValueDisplay: "gaps"`
4. The fix command:
   - Patches the JSON and redeploys
   - Adds the rule to the Viz Tuner agent's anti-patterns list (auto-fix silently)
   - Adds a check to `validate-dashboard.py`
   - Adds a note to `references/viz-options-guide.md` Part 7
5. Next time the Viz Tuner runs, it automatically catches and fixes this pattern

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

Each theme file contains ~90 color values across 11 sections:

| Section | Contents |
|---------|----------|
| `seriesColors` | 32 chart series colors |
| `status` | healthy, warning, critical, info, unknown |
| `trend` | positive, negative, neutral |
| `backgrounds` | panel, header, border, accent, dashboard, input |
| `text` | primary, secondary, muted, link |
| `vizDefaults` | gauge, sparkline, trend, axis, grid, table |
| `layout` | tab active/inactive, title, description |
| `shapes` | fill, stroke, text |
| `semantic.logLevels` | INFO, WARN, ERROR, FATAL, DEBUG, UNKNOWN, OTHER |
| `semantic.httpStatus` | success, redirect, clientError, serverError |
| `semantic.booleans` | truePositive, trueNegative, falsePositive, falseNegative, unknown, neutral |
| `thresholds` | Default warn/critical values for errorCount, latencyMs, cpuPercent, memPercent, diskPercent, requestRate, errorRate |

Create custom themes interactively with `/dash:studio:theme create "My Theme"`.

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
│   │   ├── dashboard-viz-tuner.md    Visualization options + intent classification
│   │   ├── dashboard-validator.md    Structural analysis
│   │   ├── dashboard-deploy.md       Deployment + reload
│   │   └── theme-builder.md          Semantic color application
│   └── commands/
│       ├── dash/studio/              Dashboard Studio commands
│       │   ├── create.md, fix.md, deploy.md, optimize.md
│       │   ├── theme.md, validate.md, update.md, pull.md
│       └── sys/
│           ├── meta/                 Instance metadata commands
│           │   ├── all.md, indexes.md, fields.md, apps.md
│           └── mcp/
│               └── token.md          MCP token generation
├── apps/<app>/
│   ├── dashboards/                   Generated .json and .xml files
│   └── plans/                        Saved plan files for reproducible builds
├── instance/                         Live Splunk metadata cache (gitignored, 12h refresh)
│   ├── indexes.md                    Index + sourcetype inventory
│   ├── apps.md                       Installed app list
│   └── fields/                       Field summaries per index+sourcetype
├── themes/                           9 color theme JSON files (~90 values each)
├── templates/                        7 proven Dashboard Studio templates
├── references/
│   ├── dashboard-studio-schema.md    Complete Dashboard Studio JSON schema
│   ├── viz-options-guide.md          Visualization intent → options decision guide
│   ├── viz-search-contract.md        Expected data shapes per viz type
│   └── color-semantics-dataviz.md    Color theory and semantic color assignment
├── scripts/
│   ├── validate-dashboard.py         Structural + live validator
│   ├── deploy-dashboard.sh           REST API deployment helper
│   └── apply-theme.py                Utility theme applicator
├── CLAUDE.md                         Project conventions + pipeline reference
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

### 3. Generate an MCP Token

If your MCP token has expired or you need a fresh one:

```
/sys:mcp:token --expires +90d
```

This calls the `Splunk_MCP_Server` REST endpoint directly and updates `.mcp.json`.

### 4. Build Your First Dashboard

```
/dash:studio:create a monitoring dashboard for the _internal index showing event volume, error rates, and top sourcetypes
```

## Deploying Dashboards

### Option A: Deploy Command (recommended)

```
/dash:studio:deploy apps/search/dashboards/my-dashboard.json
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

---

## Changelog

### v0.0.2 — 2026-03-27

Documentation and repository improvements.

#### Documentation

- Fixed distorted screenshot in README by removing mismatched width/height attributes
- Improved image formatting consistency across README

#### Repository

- Added `.gitignore` rules to exclude all `apps/` directories except `apps/splunk_ninja/` — keeps example/reference dashboards in version control while excluding instance-specific generated content

### v0.0.1 — 2026-03-27

Initial release of Splunk Ninja with a full 5-stage dashboard pipeline and CLI command suite.

#### New Agents

- **Dashboard Viz Tuner** (`.claude/agents/dashboard-viz-tuner.md`) — New pipeline stage between Optimizer and Theme Builder. Classifies each panel's intent (error, latency, ranking, trend, volume, detail) and applies all relevant visualization options: stack modes, legend placement, null value handling, axis titles, sparklines, number precision, and data labels. Auto-fixes 14 known anti-patterns including `stackMode: "stacked100"` with `nullValueDisplay: "zero"` (causes 0÷0 rendering artifacts).
- **Dashboard Deploy agent** — Dedicated deployment logic with nav management, reload vs restart guidance, and app creation support.
- **Dashboard Validator agent** — Structural analysis engine surfaced as a standalone agent.

#### Updated Agents

- **Dashboard Builder** — Now outputs `#000000` color placeholders only; all viz option tuning deferred to Viz Tuner. Added XML envelope rebuild script with `&amp;` escaping to prevent silent 404s from titles containing `&`.
- **Theme Builder** — Extended to cover all 11 theme sections including semantic field mappings (`seriesColorsByField` auto-detection from SPL field names), layout/tab colors, shape defaults, and threshold-aware gauge coloring.
- **Dashboard Optimizer** — Now checks `instance/` metadata cache before MCP queries.

#### Commands

Restructured from flat files to a namespaced hierarchy:

- `dash:studio:*` — All dashboard commands (`create`, `fix`, `deploy`, `optimize`, `theme`, `validate`, `update`, `pull`)
- `sys:meta:*` — Instance metadata cache commands (`all`, `indexes`, `fields`, `apps`)
- `sys:mcp:token` — Generate or rotate an encrypted MCP bearer token via the `Splunk_MCP_Server` REST endpoint directly (no browser required)

#### Themes

All 9 themes expanded from ~34 to ~90 color values:
- `seriesColors` extended from 16 to 32 colors
- Added `semantic.logLevels`, `semantic.httpStatus`, `semantic.booleans` mappings for `seriesColorsByField` auto-assignment
- Added `layout` section (tab active/inactive, title, description colors)
- Added `shapes` section (fill, stroke, text)
- Added `thresholds` section with default warn/critical values for `errorCount`, `latencyMs`, `cpuPercent`, `memPercent`, `diskPercent`, `requestRate`, `errorRate`

#### References

- `references/viz-options-guide.md` — New ~600-line intelligence guide for the Viz Tuner covering intent classification, 14 anti-patterns, null value handling rules, semantic inference from SPL fields, and dataviz best practices
- `references/viz-search-contract.md` — Expected data shapes (column names, row structure) for each visualization type
- `references/color-semantics-dataviz.md` — Color theory, pre-attentive attributes, and semantic color assignment principles

#### Bug Fixes

- **`stackMode: "stacked100"` + `nullValueDisplay: "zero"`** — Caused 0÷0 = NULL rendering and chart misalignment at empty time buckets. Fixed: Viz Tuner now auto-corrects to `"gaps"`. Documented in viz-options-guide.md Part 7 and as a Validator check.
- **Unescaped `&` in XML labels** — `<label>Errors & Latency</label>` silently breaks Splunk's XML parser, returning 404 and an epoch-zero `updated` timestamp. Fixed: XML rebuild script now calls `.replace('&', '&amp;')` on title and description. Documented in `references/dashboard-studio-schema.md`.
- **Error KPI incorrect base search** — Error Count KPI was extending a base search that included the `log_level` token filter, causing it to return 0 when a non-error level was selected. Fixed: Error KPI now extends a separate base search that filters only by component.

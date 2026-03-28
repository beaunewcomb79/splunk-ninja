<p align="center">
  <img src="assets/splunk-ninja-banner.png" alt="Splunk Ninja" width="600">
</p>

# Splunk Ninja

A Claude Code project for building Splunk Dashboard Studio dashboards. It runs a pipeline of specialized agents — Builder, Optimizer, Viz Tuner, Theme Builder, Validator, and Deploy — each with a bounded responsibility, connected to a live Splunk instance via MCP.

Each agent only does one thing. The Builder constructs structure and SPL, outputs `#000000` color placeholders, and stops. The Viz Tuner classifies panel intent and applies visualization options, but never touches colors. The Theme Builder assigns colors semantically, but never touches SPL. This separation exists because the decisions each agent makes depend on information the other agents don't have yet — colors can't be assigned correctly until intent is classified, and intent can't be classified until the queries are finalized.

---

## Agents

### Dashboard Builder

The construction agent. Takes a text description (or a plan file) and produces a complete Dashboard Studio JSON + XML deployment envelope.

<p align="center">
  <img src="assets/v14.png" alt="Dashboard Example" width="800">
</p>

**What it does:**

- Checks `instance/` metadata cache before querying Splunk live — avoids redundant MCP round-trips when indexes and fields haven't changed
- Tests every SPL query against the live instance before embedding it — no untested queries in the output
- Builds data sources using the base + chain pattern: expensive queries run once as a base `ds.search`, downstream panels attach as `ds.chain` with lightweight aggregation queries
- Constructs visualizations with sparklines, trend indicators, and `rangeValue` threshold contexts
- Wires interactive inputs (dropdowns, time pickers) with token binding and the `statics` columnar format pattern
- Places `splunk.rectangle` container shapes behind each panel group in absolute layout (required for the neumorphic card depth effect downstream)
- Outputs `#000000` for every color field — no color decisions are made here

**Design note:** Color placeholders are intentional. Assigning semantic colors (error red, success green) requires knowing what each panel measures — and that context isn't fully available until the queries are written and the theme is chosen. Forcing `#000000` at build time makes the contract explicit: the Builder is responsible for structure and data, not presentation.

---

### Dashboard Optimizer

Takes a completed dashboard and restructures its data source layer for efficiency. Runs after the Builder so it can see the full picture across all panels.

**What it does:**

- Maps every `ds_id → consuming viz/input` relationship to understand the full data source graph
- Identifies duplicate base searches hitting the same index/sourcetype and consolidates into a shared base
- Converts per-viz direct searches into chain searches off the shared base
- Removes orphaned data sources — defined but referenced by nothing
- Renames all IDs to meaningful conventions (`ds_baseAudit`, `viz_kpiFailedLogins`, `input_timerange`)
- Validates the viz-search contract for every data source: checks that the output shape (timechart vs. stats) matches what the consuming viz type requires, and fixes mismatches before saving
- Tests every restructured search via MCP to verify the output is unchanged

**Design note:** Search consolidation has to happen as a second pass. The Builder constructs panels independently — it doesn't know that `viz_totalErrors` and `viz_errorTrend` are both querying the same base data. Only after the full dashboard exists can duplicates be identified and merged without risking that in-progress construction leaves the data source graph in an inconsistent state.

---

### Viz Tuner

Configures all visualization options based on each panel's intent and data shape. Runs after the Optimizer (stable search architecture) and before the Theme Builder (colors are applied to a fully configured structure).

**What it does:**

- Classifies every panel's intent: error, latency, availability, volume, ranking, trend, detail, composition — by scanning title text, underLabel, query shape, and viz type
- Applies options matched to that intent: `sparklineDisplay`, `trendDisplay`, `stackMode`, `legendDisplay`, `nullValueDisplay`, axis titles, `numberPrecision`, `useThousandSeparators`, data labels
- Auto-corrects 14 known anti-patterns without prompting, including:
  - `stackMode: "stacked100"` + `nullValueDisplay: "zero"` → changes to `"gaps"` (prevents 0÷0 NULL rendering in empty time buckets)
  - `splunk.scatter` missing both axis titles → infers titles from SPL field names
  - `splunk.pie` missing `collapseThreshold` → sets `2`
- Flags panels that need business context it can't infer: gauge thresholds with no reference point, ambiguous volume panels

**Design note:** Viz options depend on the final, stable search shape. Whether `sparklineDisplay: "below"` is valid depends on whether the data source uses `| timechart` (produces `_time` rows, sparkline works) or `| stats` (produces a single aggregate row, sparkline is blank). The Optimizer must finalize the search architecture before the Viz Tuner commits to options — hence the ordering.

---

### Theme Builder

A color assignment pass with semantic awareness. Reads panel titles, field names, and query output shapes to understand what each panel is measuring, then assigns colors with that meaning.

**What it does:**

- Classifies each panel's semantic intent (negative, positive, latency, neutral) from title keywords and SPL fields
- Assigns colors with meaning: panels measuring failed logins get `status.critical`, panels measuring successful auth get `status.healthy`, response time panels get `status.warning` at threshold
- Applies `seriesColorsByField` on charts where field values have semantic meaning (`log_level`, `http_status`, boolean outcomes) — uses the theme's `semantic.*` mappings rather than positional series colors
- Processes the theme's `instructions` array first — hard override rules that encode design systems (aurora/neumorphic, specific background behaviors) that take precedence over default color logic
- Sets `sparklineStrokeColor`, `trendColor`, and `rangeValue` conditional backgrounds on every panel that needs them
- Guarantees zero `#000000` placeholders remain after application

**Design note:** The semantic color pass has to come last. Assigning ERROR→red requires knowing which panels are error panels, which requires reading the intent classification the Viz Tuner set. Running color assignment earlier would require duplicating that intent logic — and getting it wrong would produce colors that contradict the visualization options already applied.

---

### Validator

Structural analysis. Catches issues that Splunk's REST API silently accepts — problems that only surface as blank panels or broken layouts at runtime.

**What it checks:**

- Valid JSON syntax and all 7 required top-level keys
- 25+ valid visualization, input, and data source types
- Cross-references: every viz references an existing data source; every layout item references an existing viz or input
- `ds.chain` parent references; circular chain detection
- Token syntax validation (malformed `$token$` patterns)
- Anti-patterns: `viz.tab` usage, `encoding` blocks, custom token handlers, `type: "block"` on inputs
- 7MB size limit (Splunk's hard cap on view definitions)
- Missing global time range binding in `defaults`
- Unplaced visualizations or inputs

**Live mode** additionally POSTs the dashboard to Splunk's REST API as a temporary view, checks for server-side errors, and auto-cleans up.

---

## Context Engineering

The pipeline is split into discrete subagents not just for separation of concerns, but to enforce context budgets. Each stage runs as a separate Claude Code subagent — its own system prompt, its own context window, and no memory of prior stages. The context a Builder agent accumulates (the full schema, SPL test results, layout decisions, query logs) doesn't carry forward to the Optimizer. The Theme Builder sees only the finished dashboard JSON and the theme file.

This matters because context contamination degrades output quality in ways that are hard to trace. An agent carrying 40 turns of prior reasoning is more likely to anchor on patterns it already saw than to apply a rule freshly. Isolation prevents it. Every agent in the pipeline starts clean.

### Capability-Matched Reference Loading

Each agent carries only the reference material relevant to its specific task — embedded directly in its system prompt:

| Agent | System prompt | Inlined reference content | Agent instructions | Available context |
|---|---|---|---|---|
| Builder | ~10,900 tokens | ~3,300 (Dashboard Studio schema) | ~7,600 | ~189,000 |
| Optimizer | ~5,800 tokens | ~3,800 (schema + viz-search contract + SPL performance) | ~2,000 | ~194,000 |
| Viz Tuner | ~7,400 tokens | ~4,900 (schema + viz options guide + viz-search contract) | ~2,500 | ~192,500 |
| Theme Builder | ~9,300 tokens | ~1,200 (color semantics + panel classification) | ~8,100 | ~190,700 |
| Validator | — | — | Python script, no LLM | — |

No agent carries everything. Irrelevant reference material doesn't just waste tokens — it shifts attention. An agent deciding whether to set `stackMode: "stacked100"` doesn't benefit from having color semantics theory in context. Scoping each agent's knowledge to its domain keeps attention where it belongs.

The available context column is the practical headroom for task input: the dashboard JSON under construction, SPL test results, tool call responses, and the agent's output. Even the heaviest agent (Builder at ~10,900 tokens) leaves ~189,000 tokens free — enough for a large multi-tab dashboard and a full build session.

### Inter-Agent Contracts

The `#000000` placeholder system is a formal interface between the Builder and the Theme Builder. The Builder emits `#000000` for every color field — no exceptions, even when the correct value is obvious from context. The Theme Builder starts every run knowing it must replace every placeholder, which means it reads every panel with fresh analytical attention rather than skipping panels that already "look fine."

The contract is machine-verifiable: the Validator checks for remaining `#000000` values as a named anti-pattern. An agent that violates the contract — by filling in any color prematurely — produces output that fails validation.

The viz-search contract works the same way. The Optimizer must guarantee that each data source's SPL output shape matches what the consuming visualization requires: timechart output (`_time` rows + field columns) for trend charts; stats output (single aggregate row) for KPI singles. This check runs at the end of every Optimizer pass. The Viz Tuner can safely commit to sparkline and trend options because it knows the output contract has been verified upstream — it doesn't need to re-derive it.

### Data-Driven Design Systems

The Theme Builder's design rules are in theme JSON files, not in the agent's instructions. The `instructions` array in each theme is processed as hard overrides before any default color logic runs. This separates the agent from the design system: the agent is a stable execution engine; the design system is swappable data.

Adding a new design language — the aurora/neumorphic system in Splunk Classic, for example — requires editing a theme file, not the agent. The agent doesn't need to be updated or re-prompted. Any theme can carry its own design language as a self-contained rule set. This also means community themes can ship their own opinionated rules without touching agent code.

### Instance Metadata Caching

Before making any MCP call to Splunk, agents check `instance/` for cached metadata: indexes, sourcetypes, field summaries. Cache entries carry a 12-hour TTL. A warm cache eliminates all MCP round-trips during planning and early build phases.

The metadata cache is also the input for the planning conversation. When `/dash:studio:create` begins an interactive planning session, it reads from `instance/` to enumerate available data — no Splunk calls needed until SPL testing begins. On large environments where MCP queries take several seconds, this is the difference between an instant planning session and a slow one.

---

## Prompt Cache Engineering

Claude Code launches each agent as a subagent with its `.md` definition file as the system prompt. Anthropic's API caches system prompts — if the system prompt is byte-for-byte identical to a recent request from the same account, the prompt tokens are served from cache and not re-processed. The cache hit reduces both latency and cost on every pipeline invocation after the first.

The key design decision: all reference content is embedded directly in each agent's `.md` file rather than fetched at runtime via `Read()` tool calls. Tool call results land in the `messages` array, not the system prompt — they are never cached, and execute as billable, latency-adding operations on every invocation regardless of how recently they last ran.

By embedding reference content in the agent file, it becomes part of the system prompt and enters the cache hit layer:

| Agent | Inlined reference content | In cached system prompt |
|---|---|---|
| Builder | Dashboard Studio JSON schema | ~3,300 tokens |
| Optimizer | Schema + viz-search contract + SPL performance patterns | ~3,800 tokens |
| Viz Tuner | Schema + visualization options guide + viz-search contract | ~4,900 tokens |
| Theme Builder | Color semantics + panel classification rules | ~1,200 tokens |
| **Total** | **7 reference sources, 0 runtime Read() calls** | **~13,200 tokens cached** |

The original `references/` files are kept as canonical human-readable docs and as the source of truth for the `/fix` learning cycle — when a new anti-pattern is discovered, the reference file is updated first, then the agent.

### Other Claude Features Used

**MCP tool integration** — Every live Splunk interaction goes through MCP tools: querying data, testing SPL, reloading views, generating tokens. Agents never shell out or construct HTTP calls directly for data access. MCP keeps all Splunk interactions in-context as structured tool calls, which means the results are part of the agent's reasoning chain, not just side effects.

**Tool use as verification** — Agents use tool calls not just to retrieve data, but to verify assertions before committing to them. The Builder tests every SPL query via `splunk_run_query` before embedding it in a data source. The Optimizer tests every restructured search after consolidation. This is tool use as a correctness gate, not just a data source.

**CLAUDE.md as shared ground truth** — The project's `CLAUDE.md` is loaded into every Claude Code session automatically, without any agent needing to read it. The full pipeline diagram, naming conventions, deployment commands, and anti-pattern rules are available to the main session from the first turn. Agents receive their own scoped instructions; `CLAUDE.md` handles project-wide conventions.

**Subagent spawning** — Claude Code's `Agent` tool launches each pipeline stage as an isolated subprocess. The main session orchestrates; agents execute bounded tasks and return results. This is what makes context isolation possible — the main session can pass only what the next agent needs, rather than forwarding its full accumulated context.

---

## The Self-Learning Feedback Loop

When `/dash:studio:fix` resolves an issue, it updates the relevant agent files so the same mistake doesn't recur:

| Location | What gets added |
|---|---|
| **Agent `.md` file** | Updated build instructions or anti-patterns section |
| **Validator script** | A new automated check (where programmatically possible) |
| **Schema reference** | Corrected documentation with correct/incorrect examples |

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
    Describe ──► Plan ──► Build ──► Optimize ──► Tune ──► Theme ──► Validate ──► Deploy
                  │                                                     │
                  │                                                FAIL │
                  │                                                     ▼
                  │                                            Fix + Learn
                  │                                          (updates 4 locations)
                  │                                                     │
                  └────── saved as .md for ◄───────────────────────────┘
                          reproducible builds
```

---

## Commands

### Dashboard commands

| Command                 | Purpose                                                   |
| ----------------------- | --------------------------------------------------------- |
| `/dash:studio:create`   | Build a new dashboard from a text description             |
| `/dash:studio:update`   | Modify an existing dashboard with specific changes        |
| `/dash:studio:optimize` | Consolidate searches, remove orphans, rename IDs          |
| `/dash:studio:theme`    | Browse, apply, or create color themes                     |
| `/dash:studio:validate` | Run structural + optional live validation                 |
| `/dash:studio:fix`      | Diagnose and fix dashboard issues (with learning loop)    |
| `/dash:studio:deploy`   | Deploy to Splunk with a validation gate                   |
| `/dash:studio:pull`     | Pull a deployed dashboard from Splunk to local files      |

### System commands

| Command               | Purpose                                                    |
| --------------------- | ---------------------------------------------------------- |
| `/sys:meta:all`       | Cache all instance metadata (apps, indexes, top fields)    |
| `/sys:meta:indexes`   | Pull index + sourcetype inventory from the live instance   |
| `/sys:meta:fields`    | Pull field summary for a specific index + sourcetype       |
| `/sys:meta:apps`      | Pull installed app inventory from the live instance        |
| `/sys:mcp:token`      | Generate or rotate an encrypted MCP bearer token           |
| `/sys:git:prepare`    | Pre-push hygiene: secret scan, artifact cleanup, .gitignore audit |

---

### `/dash:studio:create`

Build a Dashboard Studio dashboard from a text description.

```
/dash:studio:create KPI dashboard showing web traffic metrics from access_combined
/dash:studio:create --app Operations --name security-overview failed logins and auth activity
/dash:studio:create --theme themes/ocean-breeze.json monitoring dashboard for _internal
```

**What happens:**

1. Discovers available data by querying Splunk via MCP (checks `instance/` cache first)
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

Diagnose and fix dashboard issues. Entry point for the self-learning feedback loop.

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
6. Documents the lesson in the relevant agent file so the same mistake never recurs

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

Calls the `Splunk_MCP_Server` REST endpoint directly. Requires `SPLUNK_USERNAME` and `SPLUNK_PASSWORD` environment variables.

### `/sys:git:prepare`

Pre-push hygiene. Scans the repository for secrets and artifacts before committing.

```
/sys:git:prepare            # dry run — report only
/sys:git:prepare --fix      # remove artifacts, append missing .gitignore entries
```

**Four phases:**

1. **Secret scan** — scans all tracked files for: credential patterns in URLs, assigned passwords/secrets, base64-encoded literals, IPv4 addresses, long token-like strings near `key`/`token`/`secret` keywords. Skips binary files and gitignored paths.
2. **Artifact cleanup** — reports (or removes with `--fix`): `instance/`, `.firecrawl/`, `__pycache__/`, `*.pyc`
3. **`.gitignore` audit** — verifies that `instance/`, `.firecrawl/`, `__pycache__/`, `*.pyc`, `.env`, `*.key`, `*.pem`, `.mcp.json` are all covered
4. **Git status** — branch, staged/unstaged counts, recent commits

---

## Themes

9 built-in themes in `themes/`, each providing a complete color specification:

| Theme               | Style                                           |
| ------------------- | ----------------------------------------------- |
| **Splunk Slate**    | Professional gray-blue with muted status colors |
| **Splunk Classic**  | Traditional Splunk dark theme with aurora design system |
| **Ocean Breeze**    | Cool blues and teals                            |
| **Arctic Frost**    | Icy whites and light blues                      |
| **Corporate Slate** | Neutral corporate palette                       |
| **Forest Canopy**   | Earth tones and greens                          |
| **Midnight Purple** | Deep purples and magentas                       |
| **Neon Pulse**      | Vibrant neon on dark backgrounds                |
| **Sunset Fire**     | Warm oranges and reds                           |

Each theme file contains ~90 color values across 11 sections:

| Section               | Contents                                                                                             |
| --------------------- | ---------------------------------------------------------------------------------------------------- |
| `seriesColors`        | 32 chart series colors                                                                               |
| `status`              | healthy, warning, critical, info, unknown                                                            |
| `trend`               | positive, negative, neutral                                                                          |
| `backgrounds`         | panel, header, border, accent, dashboard, input                                                      |
| `text`                | primary, secondary, muted, link                                                                      |
| `vizDefaults`         | gauge, sparkline, trend, axis, grid, table                                                           |
| `layout`              | tab active/inactive, title, description                                                              |
| `shapes`              | fill, stroke, text, `cardRadius` (applied to container rectangle `rx`/`ry`)                         |
| `semantic.logLevels`  | INFO, WARN, ERROR, FATAL, DEBUG, TRACE                                                               |
| `semantic.httpStatus` | 2xx, 3xx, 4xx, 5xx                                                                                   |
| `semantic.booleans`   | true/false, success/failure, ok/error                                                                |
| `thresholds`          | Default warn/critical values for errorCount, latencyMs, cpuPercent, memPercent, diskPercent, requestRate, errorRate |

**`instructions` array:** Theme JSON files support an ordered `instructions` array — hard override rules the Theme Builder processes before any other color decisions. This is how design systems are encoded in the theme file rather than hardcoded in the agent. Splunk Classic's `instructions` include the aurora/neumorphic rules: neumorphic card depth stratification, accent-color KPI borders, gossamer border widths (strokeWidth: 1), deep sparkline glow (opacity suffix `44`), ethereal area translucency (areaOpacity: 0.15), aurora header strips, and section heading echo.

Create custom themes interactively with `/dash:studio:theme create "My Theme"`.

---

## Templates

7 proven starting-point templates covering common dashboard patterns:

| Template                        | Pattern                                                 |
| ------------------------------- | ------------------------------------------------------- |
| `01-kpi-single-values.json`     | Single values with sparklines + conditional coloring    |
| `02-timeseries-monitoring.json` | Line/area charts with dynamic host dropdown             |
| `03-table-drilldown.json`       | Table with click-to-filter token drilldown              |
| `04-multi-tab-inputs.json`      | 3 tabs, cascading dropdowns, submit button, global time |
| `05-absolute-layout.json`       | Pixel-perfect executive dashboard with styled sections  |
| `06-skeleton-grid.json`         | Minimal valid grid dashboard (starting point)           |
| `07-skeleton-absolute.json`     | Minimal valid absolute dashboard (starting point)       |

---

## Project Structure

```
splunk-ninja/
├── .claude/
│   ├── agents/
│   │   ├── dashboard-builder.md      Structure + SPL; outputs #000000 placeholders
│   │   ├── dashboard-optimizer.md    Search consolidation + cleanup
│   │   ├── dashboard-viz-tuner.md    Intent classification + visualization options
│   │   ├── dashboard-validator.md    Structural analysis
│   │   ├── dashboard-deploy.md       Deployment + reload
│   │   └── theme-builder.md          Semantic color application
│   └── commands/
│       ├── dash/studio/              Dashboard Studio commands
│       │   ├── create.md, fix.md, deploy.md, optimize.md
│       │   ├── theme.md, validate.md, update.md, pull.md
│       └── sys/
│           ├── git/prepare.md        Pre-push hygiene (secret scan, artifact cleanup)
│           ├── meta/                 Instance metadata commands
│           │   ├── all.md, indexes.md, fields.md, apps.md
│           └── mcp/token.md          MCP token generation + rotation
├── apps/<app>/
│   ├── dashboards/                   Generated .json and .xml files
│   └── plans/                        Saved plan files for reproducible builds
├── instance/                         Live Splunk metadata cache (gitignored, 12h refresh)
│   ├── indexes.md                    Index + sourcetype inventory
│   ├── apps.md                       Installed app list
│   └── fields/                       Field summaries per index+sourcetype
├── themes/                           9 color theme JSON files (~90 values each)
├── templates/                        7 proven Dashboard Studio templates
├── references/                       Canonical schema + guide docs (also embedded in agents)
│   ├── dashboard-studio-schema.md    Complete Dashboard Studio JSON schema
│   ├── viz-options-guide.md          Panel intent → visualization options decision guide
│   ├── viz-search-contract.md        Expected output shapes per viz type
│   ├── color-semantics-dataviz.md    Semantic color assignment principles
│   └── splunk-search-performance.md  SPL performance patterns for the Optimizer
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

This calls the `Splunk_MCP_Server` REST endpoint directly and updates `.mcp.json`. Set `SPLUNK_USERNAME` and `SPLUNK_PASSWORD` environment variables before running.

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
curl -k -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  https://localhost:8089/servicesNS/nobody/search/data/ui/views \
  -d name=my_dashboard \
  --data-urlencode "eai:data@apps/search/dashboards/my_dashboard.xml"
```

### Option C: Filesystem + Reload

```bash
sudo cp apps/search/dashboards/my_dashboard.xml \
  /opt/splunk/etc/apps/search/local/data/ui/views/my_dashboard.xml
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  https://localhost:8089/servicesNS/nobody/search/data/ui/views/_reload -X POST
```

### Option D: Paste in Splunk UI

Open Dashboard Studio, create a new dashboard, switch to the source editor, and paste the contents of the `.json` file.

## Roadmap

### Design Assistant

Send a screenshot of an existing dashboard to a web design assessment service. The service returns visual design feedback — layout issues, readability problems, hierarchy imbalances, color accessibility violations. A new agent translates that feedback into concrete instructions for the Builder and Theme Builder: reposition this panel group, increase contrast on these KPI values, reduce visual noise in the table section.

The pipeline currently has no feedback path from human perception. This closes that loop without requiring the user to translate design critique into technical directives themselves.

---

### Deep Feedback

A command that turns raw, informal comments into structured agent directives.

```
/dash:feedback "the top section feels cluttered and I can't tell what I'm supposed to look at first"
```

Instead of immediately modifying the dashboard, the command runs an interactive session: asks probing questions to understand the underlying concern (visual hierarchy? data relevance? panel count?), then distills the answers into a concrete change specification. That spec becomes either a direct update instruction or a saved plan file. The goal is to make informal feedback as actionable as a formal spec, without losing the nuance in the original comment.

---

### Git CI/CD Integration

Automation that runs on git events without adding manual steps. Candidate triggers:

- **Pre-commit** — runs `/sys:git:prepare --fix` automatically; blocks the commit if secrets are found
- **On push to a designated branch** — validates all dashboards in `apps/` and posts a summary as a commit status check
- **On merge** — auto-deploys dashboards in `apps/` that have changed to a connected Splunk dev instance

The constraint: none of these should require the user to run a command or remember a workflow. The git action is the trigger; the automation is the response.

---

### Prompt-Driven Theme Creation

Themes currently require a structured JSON file with ~90 specific keys. The goal is to make theme creation completely conversational, with the JSON as an optional output rather than an input.

The conversation would cover four areas in sequence:

1. **Color Scheme** — palette direction, brand colors, dark/light preference. Could accept a URL to a color scheme site (Coolors, Realtime Colors, Adobe Color) and extract the palette automatically.
2. **Layout** — card depth style (flat, neumorphic, bordered), accent placement, header treatment
3. **Panel Styling** — KPI card style, table header behavior, chart background opacity
4. **Visual Elements** — sparkline style, border weights, corner radius, status color intensity

Structured JSON input remains accepted — this adds a natural language path on top of it, not a replacement.

---

### The Hive

A community contribution mechanism for sharing agent learning across Splunk Ninja installations.

Three contribution types:

- **Sanitized apps** — dashboard `.json` files with all SPL queries removed (structure and panel layout only, no data, no index names). Useful for seeing layout and organization patterns from real production dashboards.
- **Anti-patterns and memories** — additions to agent anti-pattern lists and CLAUDE.md conventions, sourced from real `/dash:studio:fix` cycles. Structured as a pull request format: problem description, root cause, fix, and the specific rule added to which agent file.
- **Diagnostics** — aggregated, anonymized records of which validator checks fire most often across the community. Informs which agent instructions to strengthen.

The hive is a git repository. Contributing means opening a PR. Pulling means running a command that merges community-sourced anti-patterns into your local agent files.

---

### README Banner

The current banner was the first iteration. It should be replaced with something that reflects the design sensibility of the project — neumorphic, aurora-accented, technical rather than illustrative. Candidate approaches: generated asset that uses the Splunk Classic theme's actual color palette, or a terminal-style render of the pipeline diagram.

---

## Changelog

### v0.0.3 — 2026-03-28

#### Security

- Discovered `admin:Splunk2026` hardcoded in `.claude/commands/sys/mcp/token.md` since the initial commit (present in all historical blobs). Replaced with `$SPLUNK_USERNAME`/`$SPLUNK_PASSWORD` environment variable references and added an env var prerequisite note to the command header.
- Rewrote git history across all three branches (`main`, `v0.0.1`, `v0.0.2`) using `git-filter-repo --replace-text` to purge the credential from all historical blobs. Force-pushed all branches.

#### Agent Optimization

- Eliminated all 7 runtime `Read()` calls across 4 agents by embedding reference content directly in each agent's `.md` file. Agent `.md` files are the Claude system prompt; Anthropic's API caches system prompts. Runtime `Read()` calls are uncached tool calls that execute on every invocation.
  - Builder: removed 1 Read (schema, ~2,470 tokens)
  - Optimizer: removed 3 Reads (schema + contract + performance, ~4,230 tokens)
  - Viz Tuner: removed 3 Reads (schema + viz guide + contract, ~6,826 tokens)
  - Theme Builder: removed 1 Read (color semantics, ~538 tokens)
  - Total: ~14,064 tokens of tool call overhead eliminated per full pipeline invocation
- Original `references/` files retained as canonical docs and source material for the `/fix` learning cycle.

#### New Command

- `/sys:git:prepare` (`.claude/commands/sys/git/prepare.md`) — pre-push hygiene. Phase 1: scans all tracked files for credential patterns, IPv4 addresses, base64-encoded literals, and long token-like strings. Phase 2: removes regenerable artifacts (`instance/`, `.firecrawl/`, `__pycache__/`, `*.pyc`). Phase 3: audits `.gitignore` for required patterns. Phase 4: git status summary. Flags: `--dry-run` (report only), `--fix` (auto-apply safe changes).

---

### v0.0.2 — 2026-03-27

Aurora/neumorphic design system and absolute layout improvements.

#### Theme System

- Added `instructions` array support to theme JSON files. The Theme Builder now processes this array as hard overrides before any other color logic — the mechanism for encoding design systems in the theme file rather than hardcoded in the agent.
- Added 10 aurora/neumorphic design rules to Splunk Classic:
  - **Neumorphic depth stratification** — 3-tier card hierarchy: canvas (`#0D1117`) → content cards (`#171D21`) → KPI cards (`#1C2329`), creating raised/recessed depth without shadows
  - **Aurora accent glow** — KPI card container rectangles use `backgrounds.accent` (`#5C33FF`) as stroke color instead of the default border color
  - **Aurora status override** — On failure/security-focused tabs, KPI card stroke overrides to `status.critical` to communicate section health at a glance
  - **Gossamer borders** — All container rectangles use exactly `strokeWidth: 1` — the hair-thin edge suggests surface boundary rather than declaring a wall
  - **Aurora table headers** — `headerBackgroundColor` uses `backgrounds.accent` for a vivid crown on each table
  - **Deep sparkline glow** — `sparklineAreaColor` uses `majorColor` hex + `44` opacity suffix (doubled from `22`) for deeper luminous halo
  - **Ethereal area translucency** — `splunk.area` charts use `areaOpacity: 0.15` (vs standard 0.3) for aurora-layer depth through luminous overlap
  - **Soft input containers** — `viz_*_bg_inputs` rectangles use `rx: 12`/`ry: 12` and transparent stroke — a distinct shape vocabulary from content cards
  - **Aurora header strip** — Full-width tab header rectangles use accent fill, square edges, transparent stroke
  - **Section heading echo** — `splunk.markdown` section titles use `backgrounds.accent` as text color to thread the accent color through headings
- Added `shapes.cardRadius: 8` to all 9 themes. Applied to `rx`/`ry` on all container `splunk.rectangle` shapes.

#### Builder Changes

- Container rectangle pattern made required for absolute layout. For every logical panel group, the Builder places a `splunk.rectangle` behind the panels in the structure array (named `viz_<tab>_bg_<group>`). All visualizations inside containers must have `"backgroundColor": "transparent"` set explicitly — omitting the property is not equivalent; Splunk renders its dark theme default when the property is absent.

#### Repository

- Added `.gitignore` rules to exclude all `apps/` directories except `apps/splunk_ninja/`

---

### v0.0.1 — 2026-03-27

Initial release with full 5-stage dashboard pipeline and CLI command suite.

#### New Agents

- **Dashboard Viz Tuner** — New pipeline stage between Optimizer and Theme Builder. Classifies each panel's intent and applies all visualization options: stack modes, legend placement, null value handling, axis titles, sparklines, number precision, and data labels. Auto-fixes 14 known anti-patterns including `stackMode: "stacked100"` with `nullValueDisplay: "zero"`.
- **Dashboard Deploy agent** — Deployment logic with nav management, reload vs restart guidance, and app creation support.
- **Dashboard Validator agent** — Structural analysis engine surfaced as a standalone agent.

#### Updated Agents

- **Dashboard Builder** — Now outputs `#000000` color placeholders only; all viz option tuning deferred to Viz Tuner. Added XML envelope rebuild script with `&amp;` escaping to prevent silent 404s from titles containing `&`.
- **Theme Builder** — Extended to cover all 11 theme sections including `seriesColorsByField` auto-detection from SPL field names, layout/tab colors, shape defaults, and threshold-aware gauge coloring.
- **Dashboard Optimizer** — Now checks `instance/` metadata cache before MCP queries.

#### Commands

Restructured from flat files to a namespaced hierarchy:

- `dash:studio:*` — All dashboard commands (`create`, `fix`, `deploy`, `optimize`, `theme`, `validate`, `update`, `pull`)
- `sys:meta:*` — Instance metadata cache commands (`all`, `indexes`, `fields`, `apps`)
- `sys:mcp:token` — Generate or rotate an encrypted MCP bearer token via the `Splunk_MCP_Server` REST endpoint

#### Themes

All 9 themes expanded from ~34 to ~90 color values:

- `seriesColors` extended from 16 to 32 colors
- Added `semantic.logLevels`, `semantic.httpStatus`, `semantic.booleans` for `seriesColorsByField` auto-assignment
- Added `layout`, `shapes`, and `thresholds` sections

#### References

- `references/viz-options-guide.md` — ~600-line intent-to-options decision guide covering 14 anti-patterns, null value handling rules, semantic inference from SPL fields, and dataviz best practices
- `references/viz-search-contract.md` — Expected data shapes per visualization type
- `references/color-semantics-dataviz.md` — Semantic color assignment principles

#### Bug Fixes

- **`stackMode: "stacked100"` + `nullValueDisplay: "zero"`** — Caused 0÷0 = NULL rendering and chart misalignment at empty time buckets. Viz Tuner now auto-corrects to `"gaps"`. Documented in viz-options-guide.md Part 7 and as a Validator check.
- **Unescaped `&` in XML labels** — `<label>Errors & Latency</label>` silently breaks Splunk's XML parser, returning 404. XML rebuild now applies `.replace('&', '&amp;')` on title and description.
- **Error KPI incorrect base search** — Error Count KPI was extending a base search that included the `log_level` token filter, returning 0 when a non-error level was selected. Fixed to extend a separate base search filtered only by component.

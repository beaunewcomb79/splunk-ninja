# Splunk Ninja

Multi-tool Splunk development assistant with specialized agents for building dashboards, validating configurations, and more.

- Target: Splunk 9.4+ (9.4.x-safe values used by default — compatible with all versions including 10.x)
- Connected via MCP tools (`splunk-mcp` and `splunk-remote` servers)

---

## Dashboard Lifecycle

```
                         ┌─────────────────────┐
                         │   User Request or    │
                         │   Plan File (.md)    │
                         └─────────┬───────────┘
                                   │
                    ┌──────────────┴──────────────┐
                    ▼                              ▼
           ┌───────────────┐             ┌────────────────┐
           │  Interactive   │             │  Load Plan     │
           │  Planning      │             │  from file     │
           │                │             │                │
           │ • Discover     │             │ projects/<app>/    │
           │   data (MCP)   │             │  plans/        │
           │ • Ask questions│             │   <name>.md    │
           │ • Pick theme   │             │                │
           │ • Confirm plan │             └───────┬────────┘
           └───────┬───────┘                      │
                   │                              │
                   └──────────────┬───────────────┘
                                  │
                                  ▼
                   ┌──────────────────────────┐
                   │   Dashboard Builder      │
                   │   Agent                  │
                   │                          │
                   │ • Test SPL via MCP       │
                   │ • Build data sources     │
                   │   (base + chain)         │
                   │ • Build visualizations   │
                   │   (sparklines, trends,   │
                   │    rangeValue thresholds) │
                   │ • Build inputs + layout  │
                   │ • Save JSON + XML        │
                   │ • Colors = #000000       │
                   │   (placeholders)         │
                   └────────────┬─────────────┘
                                │
                                ▼
                   ┌──────────────────────────┐
                   │   Optimizer              │
                   │                          │
                   │ • Consolidate duplicate  │
                   │   searches → base+chain  │
                   │ • Remove orphaned data   │
                   │   sources                │
                   │ • Rename IDs to          │
                   │   conventions            │
                   │ • Test queries via MCP   │
                   └────────────┬─────────────┘
                                │
                                ▼
                   ┌──────────────────────────┐
                   │   Viz Tuner              │
                   │                          │
                   │ • Classify panel intent  │
                   │   (error, latency,       │
                   │    ranking, trend, etc.) │
                   │ • Set sparklines, trends │
                   │ • Set stack modes        │
                   │ • Set legends, axes      │
                   │ • Set null handling      │
                   │ • Set number formats     │
                   │ • Fix anti-patterns      │
                   │ • Colors = #000000       │
                   │   (untouched)            │
                   └────────────┬─────────────┘
                                │
                                ▼
                   ┌──────────────────────────┐
                   │   Theme Builder          │
                   │                          │
                   │ • Read every panel       │
                   │ • Classify semantics     │
                   │   (negative, positive,   │
                   │    latency, neutral)     │
                   │ • Tab-aware color        │
                   │   assignment             │
                   │ • Set sparkline colors   │
                   │ • Set trend colors       │
                   │ • Update rangeValue      │
                   │   context colors         │
                   │ • 0 placeholders remain  │
                   └────────────┬─────────────┘
                                │
                                ▼
                   ┌──────────────────────────┐
                   │   Design Consultant      │
                   │   (on-demand review)     │
                   │                          │
                   │ • Screenshot via         │
                   │   Playwright             │
                   │ • DOM color/spacing      │
                   │   extraction             │
                   │ • Python metrics          │
                   │   (WCAG, harmony)        │
                   │ • Claude vision critique │
                   │ • Optional external API  │
                   │ • Generates instructions │
                   │   for Theme Builder and  │
                   │   Viz Tuner              │
                   └────────────┬─────────────┘
                                │
                                ▼
                   ┌──────────────────────────┐
                   │   Validator              │
                   │   validate-dashboard.py  │
                   │                          │
                   │ • Structural checks      │
                   │ • Cross-references       │
                   │ • Type mismatches        │
                   │   (block vs input)       │
                   │ • Token syntax           │
                   │ • Anti-pattern detection │
                   └────────────┬─────────────┘
                                │
                         ┌──────┴──────┐
                         │             │
                    PASS ▼        FAIL ▼
                         │    ┌────────────────┐
                         │    │  Fix Issues    │
                         │    │                │
                         │    │ • Edit JSON    │
                         │    │ • Re-validate  │
                         │    │ • Document     │◄───┐
                         │    │   lesson in    │    │
                         │    │   CLAUDE.md    │    │
                         │    └───────┬────────┘    │
                         │            │             │
                         │            └─────────────┘
                         │              (loop until pass)
                         ▼
                   ┌──────────────────────────┐
                   │   Deploy                 │
                   │                          │
                   │ • Copy XML to Splunk     │
                   │ • Reload views endpoint  │
                   │   (no restart needed)    │
                   │ • Verify at              │
                   │   http://splunk:8000/    │
                   │   app/<app>/<dashboard>  │
                   └──────────────────────────┘
```

### Separation of Concerns

| Agent | Model | Responsibility | Doesn't Do |
|-------|-------|---------------|------------|
| **Dashboard Builder** | opus | Data sources, SPL queries, viz structure, layout skeleton | Colors (uses #000000), viz option tuning |
| **Optimizer** | haiku | Consolidate searches, remove orphans, rename IDs, test via MCP, intent classification, all viz options (sparklines, stack modes, legends, axes, labels, formatting, anti-patterns) | Colors, structural redesign, layout changes |
| **Theme Builder** | haiku | All colors, semantic classification, tab-aware palette, backgrounds, sparkline/trend colors | Structural changes, SPL, layout, viz options |
| **Design Consultant** | sonnet | Visual review via Playwright screenshots, design metrics, generate instructions for other agents | File modifications, SPL, deployment |
| **Validator** | haiku | Structural correctness, cross-references, type checks, anti-patterns | Fixes (reports only) |

### Learning Cycle

When the fix command (`/fix-studio-dashboard`) resolves an issue, it documents the lesson:

1. **CLAUDE.md** anti-patterns section — a new "Never do X" rule
2. **Dashboard Builder agent** — updated build instructions so it doesn't repeat the mistake
3. **Validator script** — new automated check (where possible) so the error is caught before deployment
4. **Schema reference** — corrected documentation with correct/incorrect examples

---

## Commands

| Command | What it does |
|---------|-------------|
| `/dash:studio:create` | Build a Dashboard Studio dashboard from a natural language description |
| `/dash:studio:update` | Update an existing Dashboard Studio dashboard with specific changes |
| `/dash:studio:deploy` | Deploy a dashboard to Splunk (validates first, then pushes via REST API) |
| `/dash:studio:validate` | Validate a Dashboard Studio JSON file for structural errors |
| `/dash:studio:optimize` | Consolidate searches, remove orphans, rename IDs, test via MCP |
| `/dash:studio:theme` | Browse/select/create color themes with ANSI terminal previews |
| `/dash:studio:pull` | Pull a deployed dashboard from Splunk to local files |
| `/dash:studio:review` | Visual design review of a deployed dashboard with actionable feedback |
| `/dash:studio:fix` | Diagnose and fix broken panels, SPL errors, or structural issues |
| `/sys:apps:setup` | Interactive wizard to configure Splunk apps for deployment |
| `/sys:meta:all` | Cache all instance metadata (apps, indexes, fields) to `instance/` |
| `/sys:meta:indexes` | Cache index + sourcetype inventory from the live instance |
| `/sys:meta:fields` | Cache field summary for a specific index+sourcetype |
| `/sys:meta:apps` | Cache installed app list from the live instance |
| `/ml:quality:check` | Run ad-hoc data quality check on an index+sourcetype |
| `/ml:quality:status` | Show quality monitors and recent findings |
| `/ml:model:train` | Interactive ML model training session |
| `/ml:model:list` | List all registered ML models |
| `/ml:model:score` | Score data against a trained model |
| `/ml:es:enrich` | Enrich a notable event with ML context |
| `/ml:es:baseline` | Build/view behavioral baseline for an entity |
| `/ml:feedback:review` | Review findings and execute feedback actions |

---

## Project Structure

```
apps_source/            Splunk app templates with {{PLACEHOLDER}} tokens
  Splunk_Ninja/         Search Head app (dashboards, alert action, KV Store, saved searches)
  TA-Splunk_Ninja_hwf/  HEC add-on template (HWF tier)
  TA-Splunk_Ninja_idx/  Indexer add-on template (index definition)
apps_pkg/               Deployment-ready apps generated by /sys:apps:setup (gitignored)
projects/<app>/             Generated artifacts organized by Splunk app context
  dashboards/           Dashboard Studio .json and .xml files
instance/               Live Splunk instance metadata cache (gitignored, 12h refresh)
  indexes.md            Index + sourcetype inventory
  apps.md               Installed app list
  fields/               Field summaries per index+sourcetype
themes/                 8+ color theme JSON files (16 series colors, status, backgrounds, text, vizDefaults)
references/             Schema docs read by agents (dashboard-studio-schema.md)
templates/              7 proven Dashboard Studio JSON templates (KPIs, timeseries, tables, multi-tab, absolute)
  app-scaffold/         App boilerplate (app.conf, default.meta) — used when creating new Splunk apps
scripts/                validate-dashboard.py, deploy-dashboard.sh, setup-apps.py
.claude/agents/         Specialized agent definitions
.claude/commands/       User-facing slash commands
```

---

## Conventions (all agents follow these)

### ID Naming

- Data sources: `ds_` prefix (e.g., `ds_events`, `ds_hostCount`)
- Visualizations: `viz_` prefix (e.g., `viz_chart1`, `viz_kpiTotal`)
- Inputs: `input_` prefix (e.g., `input_host`, `input_timerange`)

### Output Files

All output follows the naming convention: `<name>--<theme>--v<N>`

Double hyphens (`--`) separate the three parts so they can be parsed unambiguously:

- `<name>`: dashboard base name (lowercase, single hyphens)
- `<theme>`: applied theme name (lowercase, single hyphens), or `default` if unthemed
- `v<N>`: version number (no leading zeroes), auto-incremented per base name + theme pair

Examples:
- JSON: `projects/<app>/dashboards/splunk-usage-stats--liquidglass--v1.json`
- XML: `projects/<app>/dashboards/splunk-usage-stats--liquidglass--v1.xml`

The deploy script (`scripts/deploy-dashboard.sh`) auto-increments the version by querying Splunk REST for existing views matching `<name>-<theme>-v*`.

Future agent outputs will follow the same app-context pattern (e.g., `projects/<app>/saved_searches/`, `projects/<app>/lookups/`).

### App Creation

When deploying to a Splunk app for the first time, always ensure it has a proper `app.conf`. Use the scaffold template:

```bash
sudo mkdir -p /opt/splunk/etc/apps/<app>/default /opt/splunk/etc/apps/<app>/metadata
sed 's/{{APP_LABEL}}/<Label>/g; s/{{APP_DESCRIPTION}}/<Desc>/g' \
  templates/app-scaffold/app.conf | sudo tee /opt/splunk/etc/apps/<app>/default/app.conf > /dev/null
sudo cp templates/app-scaffold/default.meta /opt/splunk/etc/apps/<app>/metadata/default.meta
```

The scaffold ensures `is_visible = true`, a human-readable label, and proper metadata exports. **Never create an app without an app.conf** — apps missing this file are hidden in the Splunk UI.

### Validation

Always run the validator before presenting output as complete:

```bash
python3 scripts/validate-dashboard.py <file>          # Offline structural check
python3 scripts/validate-dashboard.py --live <file>    # Also test against Splunk REST API
```

The validator catches: invalid viz/input/ds types, broken cross-references, circular chains, missing layout items, bad token syntax, 7MB limit, and common anti-patterns (`viz.tab`, `encoding` blocks, custom token handlers).

### Deployment

```bash
SPLUNK_APP=<app> ./scripts/deploy-dashboard.sh projects/<app>/dashboards/<name>.json <base-name> <theme-name> [dark|light]
# or auto-detect from filename:
SPLUNK_APP=<app> ./scripts/deploy-dashboard.sh projects/<app>/dashboards/<name>-<theme>-v<NNNN>.json --auto [dark|light]
```

Or manually via filesystem copy + reload (preferred — no restart needed):
```bash
sudo cp projects/<app>/dashboards/<name>.xml /opt/splunk/etc/apps/<app>/local/data/ui/views/<name>.xml
sudo chmod g+r /opt/splunk/etc/apps/<app>/local/data/ui/views/<name>.xml
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  https://localhost:8089/servicesNS/nobody/<app>/data/ui/views/_reload -X POST
```

Or via REST API (creates/updates + no reload needed):
```bash
curl -k -u user:pass https://localhost:8089/servicesNS/nobody/<app>/data/ui/views \
  -d name=DASH_NAME --data-urlencode "eai:data@dashboard.xml"
```

### Navigation Management

After deploying a dashboard to an app, always ensure it's accessible in the nav bar. Splunk apps default to showing built-in views (Search, Dashboards, Reports) — custom dashboards must be explicitly added.

**Detect missing nav entry:**
```bash
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  https://localhost:8089/servicesNS/nobody/<app>/data/ui/nav/default -d output_mode=json \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['entry'][0]['content']['eai:data'])"
```

**Update nav (make dashboard the default view):**
```bash
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  https://localhost:8089/servicesNS/nobody/<app>/data/ui/nav/default \
  --data-urlencode 'eai:data=<nav search_view="search">
  <view name="<dashboard_name>" default="true" label="<Title>" />
  <view name="dashboards" />
  <view name="search" />
</nav>'
```

**Reload nav** (use views reload endpoint — no restart needed):
```bash
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  https://localhost:8089/servicesNS/nobody/<app>/data/ui/nav/_reload -X POST
```

### Dropdown Lookup Optimization

Dropdown population searches that directly scan an index (`index=X | stats count by field`) are slow on production deployments. The optimizer detects these and converts them to `| inputlookup` searches backed by static CSV files:

- CSV files live in: `projects/<app>/lookups/<field>_list.csv`
- Deployed to: `/opt/splunk/etc/apps/<app>/lookups/`
- Data source uses: `| inputlookup <field>_list.csv | sort 0 <field>` — no `transforms.conf` required when `.csv` extension is included. Do NOT use `| inputcsv` — that reads from `$SPLUNK_HOME/var/run/splunk/csv/` (Splunk's job output dir), not the app's lookups directory.
- Original query is preserved in the data source `name` field for easy refreshing

The Optimizer agent handles this automatically during the optimization pass.

### Configuration Reload vs Restart

**Prefer reload over restart.** A full restart (`splunk restart`) takes 30-60 seconds and disrupts active searches. Most configuration changes only need a targeted reload.

#### Changes that can be RELOADED (no restart)

| Change | Reload endpoint |
|--------|----------------|
| Views/dashboards | `servicesNS/nobody/<app>/data/ui/views/_reload` |
| Saved searches | `servicesNS/nobody/<app>/saved/searches/_reload` |
| Navigation | `servicesNS/nobody/<app>/data/ui/nav/_reload` |
| Lookup definitions | `services/data/transforms/lookups/_reload` |
| Lookup table files | `servicesNS/admin/<app>/data/lookup-table-files/_reload` |
| Field extractions (search-time) | `services/data/props/extractions/_reload` |
| Field aliases | `services/data/props/fieldaliases/_reload` |
| Calculated fields | `services/data/props/calcfields/_reload` |
| Event types | `services/saved/eventtypes/_reload` |
| Tags | `services/saved/ntags/_reload` |
| Macros | `servicesNS/nobody/<app>/admin/macros/_reload` |
| App config | `services/apps/local/_reload` |
| Static assets (CSS/JS) | Web UI: `https://<host>:8000/en-US/_bump` |

All reload endpoints use `POST`:
```bash
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  https://localhost:8089/<endpoint> -X POST
```

**Bulk reload** — `debug/refresh` reloads ALL registered EAI handlers at once:
```
https://<host>:8000/en-US/debug/refresh
```
Selective: `https://<host>:8000/en-US/debug/refresh?entity=admin/transforms-lookup`

#### Changes that REQUIRE a full restart

- `server.conf` — ports, SSL, clustering
- `indexes.conf` — new indexes or fundamental settings
- `inputs.conf` — new/modified data inputs
- `outputs.conf` — forwarding configuration
- `authentication.conf` / `authorize.conf` — auth methods, roles, capabilities
- `limits.conf` — resource limits and performance tuning
- Index-time `props.conf` / `transforms.conf` — TRANSFORMS, SEDCMD at index time
- `web.conf` — Splunk Web settings (or use `server/control/restart_webui` for web-only restart)

**Rule of thumb**: Search-time knowledge objects are reloadable. Index-time configs and core infrastructure require a full restart.

### MCP Data Discovery

Before building anything, discover available data:

1. `mcp__splunk-mcp__get_indexes_and_sourcetypes` — find what data exists
2. `mcp__splunk-remote__splunk_get_metadata` with `type: "sourcetypes"` — per-index detail
3. `mcp__splunk-remote__splunk_run_query` with fieldsummary — discover fields:
   ```spl
   index=<IDX> sourcetype=<ST> | head 1000 | fieldsummary | table field count distinct_count
   ```
4. `mcp__splunk-remote__splunk_get_knowledge_objects` with `type: "saved_searches"` — find reusable searches
5. Test every SPL query via MCP before embedding in any configuration

### SPL Best Practices

- Use `|s$` token filter for string tokens in `search` commands. **CRITICAL: `|s$` already wraps the value in quotes** — write `field=$tok|s$`, NOT `field="$tok|s$"`. Adding literal quotes around a `|s$` token produces double-double quotes (`field=""value""`) which Splunk parses as an empty match plus a stray token, returning zero results.
- For dropdown filters with an "All" (`*`) option, use `field=$tok|s$` (no surrounding quotes) — the `search` command treats `*` as a wildcard natively, no `OR` clause needed. When possible, move the filter into the initial search command (before the first pipe) for index-level pushdown.
- **Never** use `|s$` inside `| where` clauses — `|s$` adds quotes that break `where` evaluation. Use `| where` only for complex boolean logic, calculated expressions, or comparisons that `search` can't express — with plain `$tok$` tokens.
- Use base+chain data source pattern to avoid repeating expensive searches
- Always include `global_time` token binding in `defaults`
- Never use custom token handlers in defaults — use `| where` clauses instead

### Dashboard Studio Anti-Patterns

Anti-patterns are maintained in each agent's own documentation, not here. Each agent accumulates its own lessons and the `/fix` command updates the relevant agent file directly.

- **Builder anti-patterns**: `.claude/agents/dashboard-builder.md` — structural mistakes, search architecture errors, DSL patterns
- **Optimizer anti-patterns**: `.claude/agents/dashboard-optimizer.md` — search consolidation pitfalls, viz-search contract violations
- **Theme Builder anti-patterns**: `.claude/agents/theme-builder.md` — color assignment mistakes

---

## Schema Reference

The complete Dashboard Studio JSON schema (all viz types, input patterns, layout rules, DSL expressions, conditional coloring) is in:

```
references/dashboard-studio-schema.md
```

Agents read this file at startup. It contains ~900 lines covering every visualization type, input DSL pattern, token system, layout rule, and deployment method.

---

## Templates

| File | Pattern |
|------|---------|
| `01-kpi-single-values.json` | Single values with sparklines, trends, conditional coloring |
| `02-timeseries-monitoring.json` | Line/area charts with dynamic host dropdown |
| `03-table-drilldown.json` | Table with setToken drilldown driving a chart |
| `04-multi-tab-inputs.json` | 3 tabs, cascading dropdowns, submit button, global time |
| `05-absolute-layout.json` | Pixel-perfect executive dashboard with styled sections |
| `06-skeleton-grid.json` | Minimal valid grid dashboard (starting point) |
| `07-skeleton-absolute.json` | Minimal valid absolute dashboard (starting point) |

---

## Future Agents (Planned)

- **Saved Search Builder** — Create and optimize saved searches from natural language
- **SPL Query Optimizer** — Analyze queries for performance and suggest improvements
- **Addon/TA Scaffolder** — Generate Technology Add-on boilerplate and configs
- **Alert Configurator** — Set up correlation searches, alert actions, and notable events

### Shipped: ML Suite

The following ML modules are live via the agent gateway and available via slash commands:

- **Drift Detection** (`/ml:drift:watch`, `/ml:drift:status`, `/ml:drift:report`) — Monitor saved searches for statistical drift in field distributions
- **Data Quality** (`/ml:quality:check`, `/ml:quality:status`) — Profile index+sourcetype schema, compare against baselines, surface anomalies
- **ML Model Lifecycle** (`/ml:model:train`, `/ml:model:list`, `/ml:model:score`) — Train, version, and score ML models against Splunk data
- **Enterprise Security Enrichment** (`/ml:es:enrich`, `/ml:es:baseline`) — Enrich notable events with ML risk scores, build behavioral baselines for users/hosts/IPs
- **Feedback Loop** (`/ml:feedback:review`) — Correlate findings across modules, recommend and execute automated actions (retrain, baseline refresh, urgency update)

<!-- GSD:project-start source:PROJECT.md -->
## Project

**Splunk Ninja UI**

A React-based visual control plane for Splunk Ninja, embedded in the Splunk_Ninja search head app. It lets users run the entire dashboard lifecycle from the browser — kicking off workflows, answering agent questions through an interactive UI, watching animated pipeline progress, browsing themes in a 3D carousel, and monitoring system activity through a logs dashboard. A Gateway API brokers between the React frontend and the Claude Code agents.

**Core Value:** Users can execute any dashboard workflow from the Splunk web UI with real-time interactive feedback — no CLI required.

### Constraints

- **Platform**: Must run inside Splunk Enterprise 9.4+ as a Splunk app — React pages served via Splunk Web
- **Separation**: Gateway API and Splunk app may run on different servers — all communication via HTTPS + token auth
- **Agent architecture**: UI must introspect agent/command definitions dynamically rather than hardcoding features — sustainable as agents evolve
- **Real-time**: WebSocket or SSE required for streaming agent status — HTTP polling is not acceptable for the animated pipeline experience
- **Existing patterns**: Follow established conventions (ID naming: `ds_`, `viz_`, `input_` prefixes; output naming: `<name>--<theme>--v<N>`)
<!-- GSD:project-end -->

<!-- GSD:workflow-start source:GSD defaults -->
## GSD Workflow Enforcement

Before using Edit, Write, or other file-changing tools, start work through a GSD command so planning artifacts and execution context stay in sync.

Use these entry points:
- `/gsd-quick` for small fixes, doc updates, and ad-hoc tasks
- `/gsd-debug` for investigation and bug fixing
- `/gsd-execute-phase` for planned phase work

Do not make direct repo edits outside a GSD workflow unless the user explicitly asks to bypass it.
<!-- GSD:workflow-end -->

<!-- GSD:profile-start -->
## Developer Profile

> Profile not yet configured. Run `/gsd-profile-user` to generate your developer profile.
> This section is managed by `generate-claude-profile` -- do not edit manually.
<!-- GSD:profile-end -->

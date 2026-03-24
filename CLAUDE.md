# Splunk Ninja

Multi-tool Splunk development assistant with specialized agents for building dashboards, validating configurations, and more.

- Target: Splunk 10.0.1 with Dashboard Studio v1.20.5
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
           │ • Discover     │             │ apps/<app>/    │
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

| Agent | Responsibility | Doesn't Do |
|-------|---------------|------------|
| **Dashboard Builder** | Data sources, SPL queries, viz structure, sparklines, trends, thresholds, layout | Colors (uses #000000 placeholders) |
| **Theme Builder** | All colors, semantic classification, tab-aware palette, backgrounds, sparkline/trend colors | Structural changes, SPL, layout |
| **Validator** | Structural correctness, cross-references, type checks, anti-patterns | Fixes (reports only) |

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
| `/create-studio-dashboard` | Build a Dashboard Studio dashboard from a natural language description |
| `/validate-studio-dashboard` | Validate a Dashboard Studio JSON file for structural errors |
| `/theme-studio-dashboard` | Browse/select/create color themes with ANSI terminal previews |
| `/optimize-studio-dashboard` | Consolidate searches, remove orphans, rename IDs, test via MCP |
| `/pull-studio-dashboard` | Pull a deployed dashboard from Splunk to local files |
| `/deploy-studio-dashboard` | Deploy a dashboard to Splunk (validates first, then pushes via REST API) |

---

## Project Structure

```
apps/<app>/             Generated artifacts organized by Splunk app context
  dashboards/           Dashboard Studio .json and .xml files
themes/                 8+ color theme JSON files (16 series colors, status, backgrounds, text, vizDefaults)
references/             Schema docs read by agents (dashboard-studio-schema.md)
templates/              7 proven Dashboard Studio JSON templates (KPIs, timeseries, tables, multi-tab, absolute)
scripts/                validate-dashboard.py, deploy-dashboard.sh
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

All output is organized by Splunk app context under `apps/`:

- JSON definition: `apps/<app>/dashboards/<dashboard_name>.json`
- XML deployment file: `apps/<app>/dashboards/<dashboard_name>.xml`

Example: `apps/search/dashboards/splunk-health-monitor.json`

Future agent outputs will follow the same pattern (e.g., `apps/<app>/saved_searches/`, `apps/<app>/lookups/`).

### Validation

Always run the validator before presenting output as complete:

```bash
python3 scripts/validate-dashboard.py <file>          # Offline structural check
python3 scripts/validate-dashboard.py --live <file>    # Also test against Splunk REST API
```

The validator catches: invalid viz/input/ds types, broken cross-references, circular chains, missing layout items, bad token syntax, 7MB limit, and common anti-patterns (`viz.tab`, `encoding` blocks, custom token handlers).

### Deployment

```bash
SPLUNK_APP=<app> ./scripts/deploy-dashboard.sh apps/<app>/dashboards/<name>.json <dashboard_name> [theme]
```

Or manually via filesystem copy + reload (preferred — no restart needed):
```bash
sudo cp apps/<app>/dashboards/<name>.xml /opt/splunk/etc/apps/<app>/local/data/ui/views/<name>.xml
sudo chmod g+r /opt/splunk/etc/apps/<app>/local/data/ui/views/<name>.xml
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  https://localhost:8089/servicesNS/nobody/<app>/data/ui/views/_reload -X POST
```

Or via REST API (creates/updates + no reload needed):
```bash
curl -k -u user:pass https://localhost:8089/servicesNS/nobody/<app>/data/ui/views \
  -d name=DASH_NAME --data-urlencode "eai:data@dashboard.xml"
```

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

- Use `|s$` token filter for string tokens in `search` commands (e.g., `| search field="$tok|s$"`)
- **Never** use `|s$` inside `| where` clauses — the `where` command handles its own quoting via `"..."`, and `|s$` adds extra quotes that break evaluation (causes `'*' only takes numbers` errors)
- Use `| where (field="$tok$" OR "$tok$"="*")` for "All" option filtering — note: plain `$tok$`, not `$tok|s$`
- Use base+chain data source pattern to avoid repeating expensive searches
- Always include `global_time` token binding in `defaults`
- Never use custom token handlers in defaults — use `| where` clauses instead

### Dashboard Studio Anti-Patterns

This section is a living document. When the Dashboard Builder agent encounters a validation
error, fixes it, and the pattern isn't already listed here, it appends a new entry automatically.
This includes structural errors, theme/color application issues, and search architecture mistakes.

- Never use `viz.tab` — tabs go in `layout.tabs`, not as visualizations
- Never use `encoding` blocks on inputs — use the `context` DSL pattern
- Never use `defaults.tokens` with custom handlers — use `| where` in SPL
- Never hardcode hex colors — always pull from the loaded theme file in `themes/`
- Never use SPL regex end-anchors (`$`) inside `match()` or `case()` expressions in query strings — the validator flags them as malformed token syntax. Use `like(field, "prefix%")` for prefix matches and direct equality (`field="value"`) instead of `match(field, "^value$")` (learned: 2026-03-24)
- Never use `$tok|s$` inside `| where` clauses — the `|s$` filter adds extra quoting that breaks `where` evaluation. Use plain `$tok$` since the `where` command's own `"..."` handles quoting. Wrong: `| where (user="$user_tok|s$" OR "$user_tok$"="*")` → Right: `| where (user="$user_tok$" OR "$user_tok$"="*")` (learned: 2026-03-24)
- Never use row format `[["All", "*"]]` for `statics` in dropdown DSL context — Dashboard Studio expects columnar format `[["All"], ["*"]]` where each inner array is a column (labels, values). Row format breaks the `formattedStatics` pipeline and causes dropdowns to render completely blank (learned: 2026-03-24)
- Never use `h: 80` or smaller for tab-local input items in grid layouts — Dashboard Studio needs at least `h: 84` to render the label + dropdown control. Inputs with insufficient height show "Too small to render content" error. Use `h: 84` minimum for inputs, and start subsequent items at `y: 84` (learned: 2026-03-24)
- Never use browser-style URL patterns (`/en-US/app/...`) to match dashboard views in `splunkd_access` — the access log uses REST API paths like `/servicesNS/<user>/<app>/data/ui/views/<name>`. Use `| where like(uri_path, "%/data/ui/views/%") | rex field=uri_path "/data/ui/views/(?<dashboard_name>[^/\\?]+)"` and filter out internal paths like `_reload`, `_admin`, `_test*`, `_validate*` (learned: 2026-03-24)
- Never use `type: "block"` for input items in layout structure — inputs MUST use `type: "input"`. Using `"block"` causes Dashboard Studio to crash with `undefined is not an object (evaluating 'e.title')` because it tries to read viz properties from an input object. This error appears randomly and is hard to diagnose. The validator should check this. (learned: 2026-03-24)
- Never point a pie/chart visualization directly at an unaggregated data source — pie charts need `stats count by field` to have data to plot. Pointing at raw events causes "can't access property 'title', e is undefined" errors. Always create a chain data source with the aggregation (learned: 2026-03-24)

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

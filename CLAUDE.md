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

| Agent | Responsibility | Doesn't Do |
|-------|---------------|------------|
| **Dashboard Builder** | Data sources, SPL queries, viz structure, layout skeleton | Colors (uses #000000), viz option tuning |
| **Optimizer** | Consolidate searches, remove orphans, rename IDs, test via MCP | Colors, viz options, structural redesign |
| **Viz Tuner** | Intent classification, all viz options (sparklines, stack modes, legends, axes, labels, formatting, anti-patterns) | Colors, SPL, layout |
| **Theme Builder** | All colors, semantic classification, tab-aware palette, backgrounds, sparkline/trend colors | Structural changes, SPL, layout, viz options |
| **Design Consultant** | Visual review via Playwright screenshots, design metrics, generate instructions for other agents | File modifications, SPL, deployment |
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

- Use `|s$` token filter for string tokens in `search` commands (e.g., `| search field="$tok|s$"`)
- For dropdown filters with an "All" (`*`) option, use `| search field="$tok|s$"` — the `search` command treats `*` as a wildcard natively, no `OR` clause needed. When possible, move the filter into the initial search command (before the first pipe) for index-level pushdown.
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

<!-- GSD:stack-start source:codebase/STACK.md -->
## Technology Stack

## Languages
- Python 3.11+ - ML analytics, agent gateway, validation scripts, build tooling
- JSON - Dashboard Studio definitions, theme configurations, templates
- Shell (Bash) - Deployment scripts (`deploy-dashboard.sh`)
- YAML - Docker Compose configuration, project metadata
## Runtime
- Python 3.11 (slim Docker image from `python:3.11-slim`)
- Docker - Container orchestration for ML Agent Gateway
- pip - Python dependency management
- Lockfile: `pyproject.toml` with pinned versions in `[project.optional-dependencies]`
## Frameworks
- FastAPI 0.100+ - REST API framework for Agent Gateway (`/opt/projects/splunk-ninja/agent-gateway/src/main.py`)
- Uvicorn 0.23+ - ASGI server hosting FastAPI at port 8443 (`agent-gateway/Dockerfile`)
- scikit-learn 1.3+ - Core ML algorithms (Isolation Forest, KS tests, chi-squared, MAD, DBSCAN, LOF)
- NumPy 1.24+ - Numerical computations
- SciPy 1.11+ - Statistical testing (KS tests, PSI, chi-squared, Wasserstein distance, Jensen-Shannon divergence)
- PyTorch 2.0+ - Neural networks (autoencoder, LSTM sequence models, optional)
- sentence-transformers 2.2+ - Text embeddings for semantic similarity (optional)
- Drain3 0.9+ - Log template mining from raw events (optional)
- NetworkX 3.1+ - Correlation graphs, PageRank analysis (optional)
- pgmpy 0.0.21+ - Bayesian network inference (optional)
- httpx 0.25+ - Async HTTP client for REST API calls to Splunk
- Pydantic 2.0+ - Data validation and type safety (`/opt/projects/splunk-ninja/agent-gateway/src/config.py`)
- pydantic-settings 2.0+ - Environment variable configuration
- Anthropic SDK (anthropic 0.40+) - Claude API integration with tool runner (`/opt/projects/splunk-ninja/agent-gateway/src/agents/base.py`)
- pytest 7.0+ - Test runner
- pytest-asyncio 0.21+ - Async test support
- pytest-cov 4.0+ - Coverage reporting
- setuptools 68.0+ - Python packaging
## Key Dependencies
- anthropic 0.40+ - Why it matters: Enables agentic tool runner for Claude-driven ML analysis. Core to agent decision-making and function invocation.
- fastapi 0.100+ - Why it matters: Powers the ML Agent Gateway REST API that receives Splunk webhooks and routes them to module agents.
- httpx 0.25+ - Why it matters: Async HTTP client for both Splunk REST API calls (jobs/export, KV Store CRUD) and HEC writes.
- numpy 1.24+ - Foundation for all numerical/statistical computations across drift, anomaly, timeseries modules
- scipy 1.11+ - Statistical tests (KS, PSI, chi-squared) critical to drift detection accuracy
- scikit-learn 1.3+ - Isolation Forest, outlier detection, feature engineering
- uvicorn 0.23+ - ASGI server for gateway (single-threaded event loop management critical for asyncio-to-thread task dispatch)
- pydantic 2.0+ - Configuration and payload validation; prevents malformed alerts from crashing the gateway
## Configuration
- `SPLUNK_HOST` (default: "splunk") - Splunk instance hostname/IP
- `SPLUNK_REST_PORT` (default: 8089) - REST API port
- `SPLUNK_HEC_PORT` (default: 8088) - HTTP Event Collector port
- `SPLUNK_USERNAME` (default: "admin") - REST API authentication
- `SPLUNK_PASSWORD` (required) - REST API authentication
- `SPLUNK_HEC_TOKEN` (required) - HEC authorization token
- `ANTHROPIC_API_KEY` (required) - Claude API access
- `GATEWAY_PORT` (default: 8443) - Port the gateway listens on
- `GATEWAY_TOKEN` (optional) - Bearer token for gateway authentication
- `MAX_CONCURRENT_AGENTS` (default: 3) - Semaphore limit for parallel agent execution
- `MAX_PAYLOAD_MB` (default: 10) - Alert payload size limit before rejection
- `LOG_LEVEL` (default: "INFO") - Logging verbosity (DEBUG, INFO, WARNING, ERROR)
- `agent-gateway/Dockerfile` - Two-stage build: `core` (base deps only, ~500MB) and `full` (with deep+nlp+causal extras, ~3GB)
- `agent-gateway/docker-compose.yml` - Service definition with environment variable pass-through
- `agent-gateway/pyproject.toml` - Python project metadata and dependency groups:
## Platform Requirements
- Python 3.11+ installed locally or Docker
- Splunk Enterprise 9.4+ running with REST API and HEC enabled
- Anthropic API key (subscription required)
- Splunk MCP Server app (v2.0+) for query testing in dashboard agents
- Splunk Enterprise 9.4+ (dashboard compatibility target)
- Docker runtime for Agent Gateway container
- Network access to:
- Minimum 512MB RAM for core gateway; 2GB+ recommended with deep learning extras
- SSL/TLS certificates for gateway HTTPS listener (port 8443)
<!-- GSD:stack-end -->

<!-- GSD:conventions-start source:CONVENTIONS.md -->
## Conventions

## Naming Patterns
### Files
- Lowercase with hyphens: `validate-dashboard.py`, `deploy-dashboard.sh`, `apply-theme.py`
- Location: `scripts/` directory
- Modules with underscores in `src/` hierarchy (e.g., `src/ml/drift.py`, `src/agents/base.py`)
- Filename format: `<name>--<theme>--v<N>.json` (double hyphens separate parts, no leading zeros in version)
- Examples: `splunk-usage-stats--liquidglass--v1.json`, `my-dash--default--v2.json`
- Location: `projects/<app>/dashboards/`
- Kebab-case with `.sh` extension: `deploy-dashboard.sh`
- Executable with shebang: `#!/usr/bin/env bash`
### Data Source IDs
- Base searches: `ds_base`, `ds_events`
- Derived/chained: `ds_totalEvents`, `ds_hostCount`, `ds_peakEvents`
- Pattern: Descriptive camelCase suffix (e.g., `ds_byHost`, `ds_areaTotal`)
- Reference: `templates/01-kpi-single-values.json`
### Visualization IDs
- Chart types: `viz_lineChart`, `viz_areaChart`, `viz_table`
- Single values: `viz_totalEvents`, `viz_avgTime`, `viz_peakEvents`
- Supporting: `viz_sparkline`, `viz_trend`
- Pattern: Descriptive camelCase suffix (e.g., `viz_hostLine`, `viz_statusDistribution`)
- Reference: `templates/01-kpi-single-values.json`, `templates/02-timeseries-monitoring.json`
### Input IDs
- Dropdowns: `input_host`, `input_environment`, `input_service`
- Time range: `input_timerange` (if custom, though global_time is preferred)
- Pattern: Descriptive camelCase suffix (e.g., `input_severity`, `input_sourcetype`)
- Reference: `templates/02-timeseries-monitoring.json`
### Python Classes
- Inherit from `BaseModule` (e.g., `DriftModule`, `DataQualityModule`)
- Location: `agent-gateway/src/agents/`
- Required class attributes:
- Reference: `agent-gateway/src/agents/base.py`
- `Settings`, `AlertPayload`, `ModuleResult`, `AlertMetadata` in `src/splunk/models.py`
- Config models: `SplunkConfig`, `GatewayConfig`, `AnthropicConfig` in `src/config.py`
- Descriptive `Test<FunctionName>` naming (e.g., `TestPopulationStabilityIndex`, `TestRegisterModule`)
- Location: `agent-gateway/tests/test_<module>.py`
- Reference: `agent-gateway/tests/test_router.py`, `agent-gateway/tests/test_drift.py`
### Python Functions
- Snake_case: `load_json()`, `save_json()`, `classify_panel()`, `apply_theme()`
- Private/internal: Leading underscore `_update_range_config()`, `_linear()`, `_srgb()`
- Snake_case: `analyze_drift()`, `compute_anomaly_scores()`, `enrich_event()`
- Docstring includes brief tool description for Claude
- Snake_case: `run_query()`, `save_view()`, `get_searches()`
- Location: `agent-gateway/src/splunk/client.py`
- Snake_case, algorithm name prominent: `population_stability_index()`, `isolation_forest()`, `jensen_shannon_divergence()`
- Reference: `agent-gateway/src/ml/drift.py`, `agent-gateway/src/ml/anomaly.py`
### Python Variables
- UPPERCASE_WITH_UNDERSCORES: `MAX_VERSION`, `VALID_VIZ_TYPES`, `VIZ_REQUIRES_DATASOURCE`
- Collections as sets/dicts: `REQUIRED_TOP_KEYS`, `VALID_INPUT_TYPES`, `BINARY_EXTENSIONS`
- Reference: `scripts/validate-dashboard.py` lines 30-102
- Descriptive plural: `errors`, `warnings`, `results`, `visualizations`, `datasources`
- Abbreviations acceptable: `viz` (visualization), `ds` (datasource), `hec` (HTTP Event Collector)
- Reference: `scripts/validate-dashboard.py` functions
- Meaningful when possible: `viz_id`, `ds_id`, `viz_type`, `viz_def`
- Acceptable short: `i`, `n` in mathematical/indexing contexts
- Reference: `agent-gateway/src/ml/anomaly.py`
## Code Style
### Formatting
- No linting config (no `.flake8`, `.pylintrc`, `pyproject.toml[tool.black]`)
- Implicitly follows Python convention: 4-space indents, max ~100-120 line width
- Observed: double newlines between functions, logical sections separated with `# ──` comments
- Reference: `scripts/validate-dashboard.py` (section headers like `# ── Data Sources ──`)
- `set -euo pipefail` at top (exit on error, undefined vars, pipe failures)
- 4-space indentation
- Double-quote all variable expansions: `"${VAR}"` or `"$VAR"`
- Reference: `scripts/deploy-dashboard.sh` line 32
- 4-space indentation in pretty-printed output
- Consistent key ordering (dataSources → visualizations → inputs → defaults → layout)
- Reference: templates and dashboard JSON files use `json.dump(data, indent=4)`
### Docstrings
- Key classes/functions
- Usage examples
- Important notes
- Reference: `scripts/validate-dashboard.py` (lines 1-17), `apply-theme.py` (lines 1-10)
- One-liner summary (imperative mood: "Validate a dashboard" not "Validates")
- Args/Returns sections for non-obvious parameters
- Reference: `scripts/validate-dashboard.py::validate_dashboard()` (line 105-106)
- Explicitly describe what Claude sees: "Detect statistical drift in field distribution"
- Include example return format
- Reference: agent-gateway source (not shown but follows pattern)
### Comments
- Algorithm explanation: OKLCH color math, drift detection formulas
- Non-obvious logic: why a check is done a certain way, workarounds
- Bug notes/TODOs that would be in CONCERNS.md
- Use `# ──────────────────────────────────────────────────────────────────────`
- With label: `# ── Data Sources ──`
- Reference: `scripts/validate-dashboard.py` lines 168, 217, 247, 283, 384, 402, 423
- Obvious comments restating code: `i += 1  # increment i`
- Over-commenting: each line gets a comment
## Import Organization
- Reference: `agent-gateway/tests/test_router.py` (lines 1-16)
- Relative imports within agent-gateway: `from src.agents.base import BaseModule`
- No `sys.path` manipulation — rely on `pyproject.toml` build config
- Reference: `pyproject.toml` defines `testpaths = ["tests"]`
## Error Handling
- Return tuple `(errors: list, warnings: list)` — no exceptions for validation failures
- Validation failures logged/printed, not raised
- Only raise for unrecoverable: file not found, JSON syntax error, cannot connect to service
- Reference: `scripts/validate-dashboard.py::validate_dashboard()` (returns tuple at line 106)
- Raise exceptions during `handle()` — router catches and marks task failed
- Tool functions catch exceptions, format as findings, return result (don't propagate)
- Reference: `agent-gateway/src/router.py` (error handling in dispatch)
- `urllib.error.HTTPError` caught, error message extracted from response body
- SSL verification disabled for localhost (development), enabled for remote
- Reference: `scripts/validate-dashboard.py::live_validate()` (lines 553-562)
- Missing required env vars: log warning, provide sensible defaults where possible
- Invalid config: raise early (e.g., `ValueError`, `pydantic.ValidationError`)
- Reference: `scripts/setup-apps.py::resolve_config()` (lines 59-79)
## Logging
- Python `logging` module (standard library)
- Logger name: `logging.getLogger(f"ninja.{self.name}")` for modules
- Reference: `agent-gateway/src/agents/base.py` line 63
- `info`: Normal operation milestones ("Deploying as: ...", "Copied: ...")
- `warning`: Recoverable issues ("unresolved placeholders", "approaching 7MB limit")
- `error`: Handled errors logged before returning failure
- Reference: `scripts/deploy-dashboard.sh` uses `echo` for non-critical output
- Deployment scripts use stdout (`print()`, `echo`) for user-facing messages
- Module agents use logger (`self.logger.info()`, `self.logger.error()`)
- Keep logs concise — avoid per-iteration logging in loops
## Modules & Imports
- Functions starting with `_` are internal (e.g., `_update_range_config()`, `_linear()`)
- Single module files in `scripts/` are standalone — no internal modules within scripts
- `src/` packages have clear internal (`ml/`, `agents/`) and public API
- Avoid by using `TYPE_CHECKING` guards for type hints
- Reference: `from __future__ import annotations` enables lazy evaluation
## Code Patterns
### Validation Pattern (non-async)
### Data Source Chaining Pattern (Dashboard JSON)
- Base search once, extend with lightweight aggregations
- Reference: `templates/01-kpi-single-values.json`
### Semantic Panel Classification (Theme Builder)
- Used by theme builder to assign appropriate colors to panels
- Reference: `scripts/apply-theme.py::classify_panel()` (lines 28-55)
### Token Syntax Validation Pattern
- Validates token naming and filters
- Reference: `scripts/validate-dashboard.py` (lines 402-421)
### 9.4.x Compatibility Checks
- All Splunk 9.4.x-safe defaults used in generated dashboards
- Reference: `scripts/validate-dashboard.py` (lines 423-473)
<!-- GSD:conventions-end -->

<!-- GSD:architecture-start source:ARCHITECTURE.md -->
## Architecture

## Pattern Overview
- **Separation of Concerns** — Each agent owns a discrete stage (builder, optimizer, tuner, theme, validator)
- **Tool-based Agent Pattern** — Claude agents drive analysis/decisions and call tools for implementation
- **Gateway Architecture** — FastAPI webhook dispatcher coordinates async agent execution with concurrency limits
- **Schema-Driven Generation** — Dashboard Studio JSON/XML generation follows Splunk 9.4+ spec schema
- **ML Module Pattern** — Pluggable statistical/ML modules (drift, anomaly, data quality, causal) execute in agent threads
## Layers
- **Purpose:** Transform natural language requirements into production-ready Dashboard Studio dashboards
- **Location:** `.claude/commands/dash/studio/`, `.claude/agents/dashboard-*.md`
- **Contains:** Agent specifications for builder, optimizer, viz tuner, theme builder, validator
- **Depends on:** Splunk MCP (data discovery), validation script, theme library
- **Used by:** User commands `/dash:studio:create`, `/dash:studio:update`, `/dash:studio:optimize`, `/dash:studio:theme`
- **Purpose:** Receive alert webhooks from Splunk, dispatch to analytical modules, write findings via HEC
- **Location:** `agent-gateway/src/`
- **Contains:** FastAPI app, hook router, module agents (drift, data quality, ML lifecycle, ES, feedback)
- **Depends on:** Anthropic SDK (Claude), Splunk REST client, HEC writer, ML library (numpy/scipy/sklearn)
- **Used by:** Splunk alert actions, scheduled searches, webhook listeners
- **Purpose:** Implement statistical and ML algorithms for anomaly/drift/quality detection
- **Location:** `agent-gateway/src/ml/` (~3,700 lines, 14 modules)
- **Contains:** Core (statistics, drift, anomaly, timeseries, features), Deep Learning (autoencoder, sequence, embeddings), NLP (log clustering, text analysis, similarity), Causal (causality, correlation graph, Bayesian)
- **Depends on:** numpy, scipy, scikit-learn; optional: torch, sentence-transformers, drain3, networkx, pgmpy
- **Used by:** Module agents via tool functions decorated with `@beta_tool`
- **Purpose:** Connect to Splunk REST API, HEC, KV Store, and MCP server
- **Location:** `agent-gateway/src/splunk/`, `.mcp.json`
- **Contains:** REST client, HEC writer, data models (AlertPayload, Finding, Action, ModuleResult), MCP server configuration
- **Depends on:** httpx (async HTTP), Pydantic (validation), Splunk MCP server (remote Splunk queries)
- **Used by:** All agents, dashboard builder for data discovery
- **Purpose:** Manage settings, module registration, task tracking, rate limiting
- **Location:** `agent-gateway/src/config.py`, `agent-gateway/src/main.py`, `agent-gateway/src/router.py`
- **Contains:** Settings (Pydantic), lifespan management, HookRouter with task tracking, module factory functions
- **Depends on:** Pydantic Settings (environment-based config)
- **Used by:** FastAPI lifespan, webhook handlers, status endpoints
- **Purpose:** Standalone utilities for dashboard validation, deployment, theme application, and design analysis
- **Location:** `scripts/`
- **Contains:** `validate-dashboard.py` (700+ lines), `deploy-dashboard.sh`, `color-engine.py`, `design-analyzer.py`, `apply-theme.py`, `setup-apps.py`
- **Depends on:** JSON/XML parsing, subprocess execution, Splunk REST
- **Used by:** Dashboard agents, CI/CD pipelines, manual validation workflows
- **Purpose:** Provide schema specs, design guidelines, and best practices to agents
- **Location:** `references/`, `.claude/agents/`
- **Contains:** Dashboard Studio schema (27KB), design style guide, viz options guide, color semantics, Splunk 9.4 compatibility guide
- **Depends on:** None (read-only knowledge)
- **Used by:** All agents at startup
## Data Flow
- **Dashboard state:** Stored as JSON in `projects/<app>/dashboards/`, XML deployment envelope on Splunk filesystem
- **ML baselines:** KV Store collections (per module) store historical profiles, thresholds, model parameters
- **Task tracking:** In-memory dict in HookRouter, expired entries evicted per max_task_history (default 200)
- **Configuration:** Environment variables, Pydantic Settings, Splunk integration config in `.mcp.json`
## Key Abstractions
- **Purpose:** Define contract for all ML analytical modules
- **Examples:** `DriftAgent`, `DataQualityAgent`, `MLLifecycleAgent`, `ESAgent`, `FeedbackAgent`
- **Pattern:** Implements `get_tools()` (return list of @beta_tool functions) and `build_context()` (transform alert to prompt)
- **Location:** `agent-gateway/src/agents/base.py`
- **Purpose:** Route alerts to correct module, enforce concurrency limits, track task state
- **Pattern:** Registry of BaseModule instances, asyncio.Semaphore for bounded concurrency, in-memory task history
- **Location:** `agent-gateway/src/router.py`
- **Purpose:** Validate incoming payloads and structure findings/actions
- **Examples:** `AlertPayload` (webhook input), `Finding` (analytical result), `Action` (side effect), `ModuleResult` (summary)
- **Location:** `agent-gateway/src/splunk/models.py`
- **Purpose:** Query Splunk REST API for saved searches, KV collections, metadata
- **Pattern:** Async context manager, pooled HTTP connections, automatic retry logic
- **Location:** `agent-gateway/src/splunk/client.py`
- **Purpose:** Batch write findings and logs to Splunk index via HEC
- **Pattern:** Async batch writer, automatic flush on timer, structured JSON events
- **Location:** `agent-gateway/src/splunk/hec.py`
- **Purpose:** Analyze field distribution (numeric, categorical, text, timestamp)
- **Pattern:** Dataclass with computed properties (min, max, mean, stdev, cardinality, entropy)
- **Location:** `agent-gateway/src/ml/features.py`
## Entry Points
- **Location:** `agent-gateway/src/main.py`
- **Triggers:** Docker container startup, `uvicorn src.main:app --host 0.0.0.0 --port 8443`
- **Responsibilities:** Lifespan management, logger setup, module registration, HEC logging handler initialization
- **Location:** `/webhook/{module_id}` route in `agent-gateway/src/main.py`
- **Triggers:** POST from Splunk alert action with AlertPayload JSON
- **Responsibilities:** Validate payload, enqueue task in HookRouter, return task_id immediately
- **Location:** `/status/{task_id}` route in `agent-gateway/src/main.py`
- **Triggers:** GET requests from Splunk or external monitor
- **Responsibilities:** Return TaskInfo dict with current status, result, or error
- **Location:** `.claude/commands/dash/studio/create.md`
- **Triggers:** `/dash:studio:create` user command
- **Responsibilities:** Parse arguments, run planning phase, dispatch to builder → optimizer → tuner → theme → validator chain
- **Location:** `scripts/validate-dashboard.py`
- **Triggers:** `python3 scripts/validate-dashboard.py <file> [--live]`
- **Responsibilities:** Structural checks (JSON parse, ID references, viz types), optional MCP tests, anti-pattern detection
- **Location:** `scripts/deploy-dashboard.sh`
- **Triggers:** `SPLUNK_APP=<app> ./scripts/deploy-dashboard.sh <json_file> <base_name> <theme_name> [dark|light]`
- **Responsibilities:** Copy XML to Splunk filesystem, increment version, reload views endpoint
## Error Handling
- **Agent Tool Failures:** If a tool raises an exception, Claude's tool runner catches it, Claude receives the error, and can retry with a modified approach
- **Splunk Connection Errors:** Async client includes automatic retry with exponential backoff; if all retries fail, exception propagates and is logged to HEC
- **Validation Failures:** Validator script reports all issues (don't fail fast), groups by category, and sends back to offending agent for correction
- **ML Numerical Errors:** Core algorithms gracefully degrade (e.g., if PyTorch unavailable, skip autoencoder, use sklearn alternatives)
- **Missing Fields:** Drift detection skips fields it can't profile and reports in findings; doesn't block the overall run
## Cross-Cutting Concerns
- Gateway logs to stdout (format: `timestamp level name: message`) and HEC simultaneously via `HECLoggingHandler`
- Agent task execution logged with module name, task_id, and timings
- ML algorithm execution logged at debug level (field profiling, test selection, result interpretation)
- Pydantic models validate all input at boundary (AlertPayload, request bodies)
- Dashboard JSON validated against schema (types, required fields, array sizes)
- SPL queries validated via MCP against live Splunk instance (syntax, field existence, time range)
- Splunk REST: Bearer token from `.mcp.json` (Splunk MCP server handles auth)
- HEC: Token from environment `SPLUNK_HEC_TOKEN`, HTTP header `Authorization: Splunk <token>`
- Agent Gateway: No external auth (runs on localhost in Docker, webhook URL kept private)
- Semaphore in HookRouter limits concurrent agents (default 3)
- Task history bounded (default 200 entries) to prevent memory growth
- HEC writer batches events (default 100) with time flush (default 5s)
- Task status tracked in TaskInfo (started_at, finished_at, status string, error field)
- Findings written to `index=ml_analytics` with rich structured data (p-values, test stats, recommendations)
- Actions logged (hec_write, kv_update) so audit trail is complete
- Gateway logs forwarded to `index=_internal` via HEC for operational monitoring
<!-- GSD:architecture-end -->

<!-- GSD:skills-start source:skills/ -->
## Project Skills

No project skills found. Add skills to any of: `.claude/skills/`, `.agents/skills/`, `.cursor/skills/`, or `.github/skills/` with a `SKILL.md` index file.
<!-- GSD:skills-end -->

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

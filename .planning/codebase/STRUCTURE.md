# Codebase Structure

**Analysis Date:** 2026-04-12

## Directory Layout

```
splunk-ninja/
├── .claude/                      # Agent and command definitions
│   ├── agents/                   # Agent system prompts and schemas
│   │   ├── dashboard-builder.md
│   │   ├── dashboard-optimizer.md
│   │   ├── dashboard-validator.md
│   │   ├── dashboard-viz-tuner.md
│   │   ├── theme-builder.md
│   │   ├── design-consultant.md
│   │   └── [6 more agents]
│   └── commands/                 # User-facing command definitions
│       ├── dash/studio/          # Dashboard creation pipeline
│       ├── ml/                   # ML analytics commands
│       └── sys/                  # System/setup commands
├── agent-gateway/                # ML Analytics Gateway (Docker service)
│   ├── src/
│   │   ├── main.py              # FastAPI app, lifespan, routes
│   │   ├── config.py            # Settings (Pydantic)
│   │   ├── router.py            # HookRouter dispatcher
│   │   ├── agents/              # Module agents (drift, quality, lifecycle, es, feedback)
│   │   ├── ml/                  # ML library (14 modules, 3700+ lines)
│   │   └── splunk/              # Splunk integration (client, HEC, models)
│   ├── tests/                   # pytest test suite
│   ├── pyproject.toml           # Python dependencies
│   └── Dockerfile               # Container definition
├── apps/                        # Generated app artifacts
│   └── Splunk_Ninja/            # Generated dashboards, plans, test outputs
│       ├── dashboards/          # Dashboard Studio JSON/XML files
│       ├── plans/               # Dashboard plan markdown files (.md)
│       ├── lookups/             # CSV lookup files
│       └── test/                # Test dashboards, design reviews
├── apps_source/                 # Splunk app templates with {{PLACEHOLDER}} tokens
│   ├── Splunk_Ninja/            # Main app template
│   ├── TA-Splunk_Ninja_hwf/     # HEC add-on template
│   └── TA-Splunk_Ninja_idx/     # Indexer add-on template
├── apps_pkg/                    # Deployment-ready packages (gitignored)
│   ├── Splunk_Ninja/
│   ├── TA-Splunk_Ninja_hwf/
│   └── TA-Splunk_Ninja_idx/
├── scripts/                     # Standalone utility scripts
│   ├── validate-dashboard.py    # Dashboard structural validator (644 lines)
│   ├── deploy-dashboard.sh      # Deploy dashboard to Splunk
│   ├── color-engine.py          # Color science calculations
│   ├── design-analyzer.py       # Design metrics analysis
│   ├── apply-theme.py           # Theme application
│   ├── benchmark-dashboard.py   # Performance profiling
│   └── setup-apps.py            # Interactive app setup wizard
├── templates/                   # Dashboard Studio JSON templates
│   ├── 01-kpi-single-values.json
│   ├── 02-timeseries-monitoring.json
│   ├── 03-table-drilldown.json
│   ├── 04-multi-tab-inputs.json
│   ├── 05-absolute-layout.json
│   ├── 06-skeleton-grid.json
│   ├── 07-skeleton-absolute.json
│   └── app-scaffold/            # App boilerplate (app.conf, default.meta)
├── themes/                      # Color theme JSON files (14 themes)
│   ├── siemens.json
│   ├── modern-slate.json
│   ├── ocean-glass.json
│   ├── a-sunny-beach-day.json
│   ├── arctic-frost.json
│   └── [9 more themes]
├── references/                  # Schema docs and style guides
│   ├── dashboard-studio-schema.md (27KB, complete spec)
│   ├── design-style-guide.md
│   ├── viz-options-guide.md
│   ├── color-semantics-dataviz.md
│   ├── splunk-94x-compat.md
│   ├── design-critique-guide.md
│   ├── viz-search-contract.md
│   └── splunk-search-performance.md
├── .planning/                   # GSD planning (generated)
│   └── codebase/                # Codebase analysis documents
├── CLAUDE.md                    # Project instructions and conventions
├── README.md                    # Main documentation
├── .mcp.json                    # MCP server config (Splunk connection)
└── [other files]                # git, .gitignore, assets, docs, etc.
```

---

## Directory Purposes

**`.claude/agents/`:**
- **Purpose:** Define specialized agent roles with system prompts and tool lists
- **Contains:** 9 agent definitions (dashboard-builder, optimizer, viz-tuner, theme-builder, validator, design-consultant, deploy, plus 2 theme support agents)
- **Key files:** `dashboard-builder.md` (925 lines, complete schema reference), `theme-builder.md` (801 lines)
- **Pattern:** YAML frontmatter (name, model, description, tools) + markdown instructions with embedded schemas and examples

**`.claude/commands/`:**
- **Purpose:** Define user-facing commands that invoke agents in orchestrated pipelines
- **Contains:** 41 command definitions organized by category (dash/studio, ml, sys)
- **Key files:** `dash/studio/create.md` (planning phase, app resolution, naming), `ml/drift/watch.md`, `ml/model/train.md`
- **Pattern:** Step-by-step instructions for Claude to execute when user invokes `/command:name:subcommand`

**`agent-gateway/src/`:**
- **Purpose:** ML Analytics Gateway — FastAPI webhook listener + module agents + ML library
- **Layout:**
  - `main.py`: FastAPI app, lifespan, webhook routes (`/webhook/{module_id}`, `/status/{task_id}`)
  - `router.py`: HookRouter dispatcher (module registry, semaphore, task tracking)
  - `config.py`: Pydantic Settings (read from env, .env file)
  - `agents/`: 5 module agents (base.py, drift_agent.py, data_quality.py, ml_lifecycle.py, es_agent.py, feedback.py)
  - `ml/`: 14 ML modules (statistics, drift, anomaly, autoencoder, sequence, log_clustering, causality, etc.)
  - `splunk/`: SplunkClient, HECWriter, Pydantic models
- **Entry point:** `python -m uvicorn agent-gateway.src.main:app --host 0.0.0.0 --port 8443`

**`apps/Splunk_Ninja/`:**
- **Purpose:** Generated artifacts directory for the Splunk_Ninja app
- **Contains:**
  - `dashboards/`: Output dashboard JSON/XML files (named `<name>--<theme>--v<N>.json/xml`)
  - `plans/`: Dashboard plan markdown files created during interactive planning
  - `lookups/`: CSV lookup files used by dropdown inputs
  - `test/dashboards/`: Test/scratch versions before deployment
  - `test/reviews/`: Design consultant screenshots and feedback
  - `default/data/ui/nav/`: Navigation configuration

**`scripts/`:**
- **Purpose:** Standalone CLI utilities for validation, deployment, theming
- **Key files:**
  - `validate-dashboard.py`: Comprehensive structural/semantic validation (644 lines, checks JSON schema, cross-references, token syntax, viz types, anti-patterns)
  - `deploy-dashboard.sh`: Copies XML to Splunk filesystem, increments version, triggers reload
  - `color-engine.py`: OKLCH color space calculations, perceptual contrast, hue rotation (747 lines)
  - `design-analyzer.py`: DOM color extraction, WCAG metrics, harmony calculations (815 lines)
  - `apply-theme.py`: Apply color theme JSON to dashboard (307 lines)
  - `setup-apps.py`: Interactive wizard for app creation/configuration (234 lines)
- **Usage:** Called by agents or manually in CI/CD

**`templates/`:**
- **Purpose:** Reusable Dashboard Studio JSON patterns
- **Contains:**
  - `01-kpi-single-values.json`: Single values with sparklines, trends, conditional coloring
  - `02-timeseries-monitoring.json`: Line/area charts with dynamic host dropdown
  - `03-table-drilldown.json`: Table with setToken drilldown driving charts
  - `04-multi-tab-inputs.json`: 3 tabs, cascading dropdowns, submit button
  - `05-absolute-layout.json`: Pixel-perfect executive layout
  - `06-skeleton-grid.json` & `07-skeleton-absolute.json`: Minimal starting points
  - `app-scaffold/`: `app.conf` and `default.meta` boilerplate
- **Usage:** Dashboard builder agent uses these as starting points, customizes for user requirements

**`themes/`:**
- **Purpose:** Color palette definitions (14 complete themes)
- **Contains:** JSON files with 16 series colors, status colors (success/warning/error), backgrounds, text colors, viz defaults
- **Examples:** `siemens.json` (corporate), `ocean-glass.json` (modern), `a-sunny-beach-day.json` (vibrant)
- **Pattern:** Each theme is independent; theme builder can generate new ones or modify existing
- **Applied by:** `apply-theme.py` and theme-builder agent

**`references/`:**
- **Purpose:** Knowledge base — read-only schema docs and best practices
- **Key files:**
  - `dashboard-studio-schema.md` (27KB): Complete Splunk Dashboard Studio schema (all viz types, input patterns, layout rules, token DSL)
  - `design-style-guide.md` (60KB): Design principles, typography, color semantics, layout patterns
  - `viz-options-guide.md`: All visualization option settings per type
  - `color-semantics-dataviz.md`: Color meaning (red=error/critical, green=success, yellow=warning)
  - `splunk-94x-compat.md`: Version-specific constraints (no stackMode "none", no 8-char hex colors, etc.)
  - `design-critique-guide.md`: Framework for visual reviews
- **Used by:** All agents at startup (loaded before processing user requests)

---

## Key File Locations

**Entry Points:**
- `agent-gateway/src/main.py`: FastAPI application startup (Docker service)
- `.claude/commands/dash/studio/create.md`: Dashboard creation command entry
- `scripts/deploy-dashboard.sh`: Manual deployment entry
- `scripts/validate-dashboard.py`: Validation entry point

**Configuration:**
- `.mcp.json`: Splunk MCP server connection (Bearer token, host, port)
- `CLAUDE.md`: Project conventions, agent pipeline stages, naming rules, deployment commands
- `agent-gateway/pyproject.toml`: Python dependencies (numpy, scipy, sklearn, fastapi, anthropic, etc.)
- `agent-gateway/src/config.py`: Pydantic Settings (env var mapping)

**Core Logic — Dashboard Creation:**
- `.claude/agents/dashboard-builder.md`: Data source/viz/input construction
- `.claude/agents/dashboard-optimizer.md`: Search consolidation, orphan removal, ID normalization
- `.claude/agents/dashboard-viz-tuner.md`: Intent classification, viz option tuning
- `.claude/agents/theme-builder.md`: Color semantic assignment, perceptual color matching
- `scripts/validate-dashboard.py`: Post-generation validation

**Core Logic — ML Analytics:**
- `agent-gateway/src/main.py`: FastAPI routes, task dispatch
- `agent-gateway/src/router.py`: HookRouter semaphore/concurrency management
- `agent-gateway/src/agents/base.py`: BaseModule abstract class (tool contract)
- `agent-gateway/src/agents/drift_agent.py`: Drift detection module (statistical tests, KV Store baselines)
- `agent-gateway/src/agents/data_quality.py`: Data quality profiling module
- `agent-gateway/src/ml/drift.py`, `anomaly.py`, `timeseries.py`: ML algorithms (numpy/scipy)

**Testing:**
- `agent-gateway/tests/`: pytest test suite (async tests, fixtures, mock Splunk client)
- `apps/Splunk_Ninja/test/dashboards/`: Test dashboards for validation
- `scripts/validate-dashboard.py`: Includes `--live` mode for MCP testing

**Generated Outputs:**
- `apps/Splunk_Ninja/dashboards/<name>--<theme>--v<N>.json`: Dashboard Studio JSON
- `apps/Splunk_Ninja/dashboards/<name>--<theme>--v<N>.xml`: XML deployment envelope
- `apps/Splunk_Ninja/lookups/<field>_list.csv`: Lookup data for dropdowns
- `apps/Splunk_Ninja/plans/<name>.md`: Dashboard plan document (user-visible requirements)

---

## Naming Conventions

**Files:**
- Dashboard output: `<name>--<theme>--v<N>.[json|xml]` (e.g., `splunk-usage-stats--siemens--v2.json`)
  - `<name>`: base name (lowercase, hyphens for word separation, no special chars)
  - `<theme>`: theme name (lowercase, hyphens), or `default` if unthemed
  - `v<N>`: version (no leading zeros), auto-incremented per name+theme pair
- Data sources: `ds_<descriptive_name>` (e.g., `ds_events`, `ds_hostCount`)
- Visualizations: `viz_<descriptive_name>` (e.g., `viz_chart1`, `viz_kpiTotal`)
- Inputs: `input_<descriptive_name>` (e.g., `input_host`, `input_timerange`)
- Lookups: `<field>_list.csv` (e.g., `severity_list.csv`)

**Directories:**
- Agent definitions: `<object>-<action>.md` (e.g., `dashboard-builder.md`, `theme-color-palette.md`)
- Commands: nested path matching CLI structure (e.g., `commands/dash/studio/create.md`)
- Apps: `Splunk_Ninja`, `TA-Splunk_Ninja_hwf`, `TA-Splunk_Ninja_idx` (underscores, no hyphens)
- Themes: lowercase with hyphens (e.g., `ocean-glass.json`, `modern-slate.json`)

---

## Where to Add New Code

**New Dashboard Agent:**
1. Create `.claude/agents/<name>.md` with YAML frontmatter (name, model, description, tools list)
2. Add comprehensive system prompt and schema reference (inline, no file reads)
3. Add tool definitions (step-by-step instructions for Claude)
4. Register agent in command that uses it (e.g., `commands/dash/studio/create.md`)

**New ML Module Agent:**
1. Create `agent-gateway/src/agents/<module_name>.py` inheriting from `BaseModule`
2. Implement `get_tools()` — return list of @beta_tool decorated functions
3. Implement `build_context()` — transform AlertPayload to user message
4. Add system_prompt class attribute with module-specific instructions
5. Create factory function `create_<module_name>_agent(settings, splunk, hec)` returning instance
6. Register in `agent-gateway/src/main.py` lifespan via `router.register()`

**New ML Algorithm:**
1. Create `agent-gateway/src/ml/<algorithm_name>.py`
2. Implement pure functions (input: numpy arrays, output: results dict)
3. No dependencies on Splunk client or HEC — keep stateless
4. Add docstring with algorithm description, parameters, return value
5. Wrap in @beta_tool in the agent module that calls it
6. Add tests in `agent-gateway/tests/test_ml_<algorithm_name>.py`

**New Utility Script:**
1. Create `scripts/<purpose>.py` or `scripts/<purpose>.sh`
2. Follow naming: verb-noun (e.g., `deploy-dashboard.sh`, `validate-dashboard.py`)
3. Include shebang, docstring, argparse/getopts for CLI interface
4. Separate implementation functions from CLI handler
5. Make executable: `chmod +x scripts/<name>.sh`
6. Document usage in CLAUDE.md

**New Color Theme:**
1. Create `themes/<theme-name>.json`
2. Use structure from existing theme (16 series colors, status, backgrounds, text, vizDefaults)
3. Validate hex colors (6-digit, no 8-digit in Splunk 9.4.x)
4. Test with `apply-theme.py` on sample dashboard
5. Add preview to theme selector (optional: update theme browser)

**New Dashboard Template:**
1. Create `templates/NN-<purpose>.json` (increment NN if needed)
2. Use valid Dashboard Studio JSON (test with validator)
3. Use placeholder data source IDs (`ds_events`, `viz_chart1`, `input_host`)
4. Include comprehensive comments explaining structure
5. Add to template list in agent documentation

**New Test Fixture:**
1. Create sample dashboard in `apps/Splunk_Ninja/test/dashboards/`
2. Run validator on it: `python3 scripts/validate-dashboard.py --live <file>`
3. Store alongside actual test results for regression testing

---

## Special Directories

**`.planning/codebase/`:**
- **Purpose:** GSD analysis documents (auto-generated)
- **Generated:** No (created by gsd-map-codebase agent)
- **Committed:** Yes (reference for planning/execution)
- **Contains:** ARCHITECTURE.md, STRUCTURE.md, CONVENTIONS.md, TESTING.md, CONCERNS.md

**`apps_pkg/`:**
- **Purpose:** Deployment-ready app packages
- **Generated:** Yes (via `setup-apps.py`)
- **Committed:** No (in .gitignore)
- **Recreated:** On each `/sys:apps:setup` run

**`agent-gateway/.pytest_cache/`:**
- **Purpose:** pytest cache
- **Generated:** Yes
- **Committed:** No
- **Purpose:** Speed up test discovery

**`themes/.tmp/`:**
- **Purpose:** Temporary theme development workspace
- **Generated:** Yes (user-created)
- **Committed:** No
- **Cleanup:** Manual (rm -rf themes/.tmp/)

---

*Structure analysis: 2026-04-12*

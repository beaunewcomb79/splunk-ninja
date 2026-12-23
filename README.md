<p align="center">
  <img src="assets/splunk-ninja-banner.png" alt="Splunk Ninja" width="600">
</p>

# Splunk Ninja

**Specialized agents for Splunk engineering — dashboards, ML analytics, and data operations.**

Splunk Ninja is a system of highly specialized agents trained on official Splunk specs, guides, and best practices, and working together to help you do more of what you love to do. Engineer. Really. Cool. Stuff.

---

## How It Works

A request starts in a React app inside Splunk, goes to a FastAPI gateway, and is worked on by Claude agents that test every search against your own data. Progress streams back as it happens, and each build is saved with what it cost.

**[Open the interactive version](https://www.autometa.tech/splunk-ninja)** to follow a request step by step, watch a dashboard move through the agents, and send a mistake through the learning loop.

<p align="center">
  <a href="https://www.autometa.tech/splunk-ninja"><img src="assets/how-it-works-architecture.png" alt="Architecture: the Splunk search head runs the React app, KV Store, MCP server and ninja index. It talks to the FastAPI agent gateway over REST, SSE, MCP and HEC. The gateway runs agents on Claude Opus, Haiku and Sonnet. Below, the builds list shows a dashboard that cost $5.21." width="900"></a>
</p>

<p align="center">
  <a href="https://www.autometa.tech/splunk-ninja"><img src="assets/how-it-works-agents.png" alt="The agent pipeline: Builder, Optimizer, Viz Tuner, Theme Builder and Validator, followed by the learning loop, where each fix becomes a written rule the next build reads." width="900"></a>
</p>

---

## ML Analytics Suite

Your Splunk data is already telling you what's wrong. This suite makes sure you hear it.

A Docker-based Agent Gateway sits alongside your Splunk environment and listens for alert webhooks. When a scheduled search fires, the `Splunk_Ninja` alert action ships the results to the gateway, where a hook router dispatches them to the right analytical module. Claude drives a full ML investigation — choosing which statistical tests to run, calling Python functions to do the math, interpreting what the numbers mean, and writing structured findings back into Splunk via HEC. The results land in `index=ml_analytics`, immediately searchable, alertable, and dashboardable alongside everything else. Claude does the thinking. Python does the math.

```
Splunk Scheduled Search → Alert fires → Custom Alert Action (Splunk_Ninja) →
  Agent Gateway (Docker, FastAPI + Claude tool runner) →
    Hook Router dispatches to module agent →
      Claude reasons with ML tools → findings written to Splunk via HEC
```

### Modules

| Module                | What it does                                                                                         |
| --------------------- | ---------------------------------------------------------------------------------------------------- |
| **Drift Detection**   | The foundation module. Watches any saved search for statistical drift in field distributions, volumes, and cardinality over time. Auto-profiles every field (numeric, categorical, text, timestamp) and runs the right test for each — KS tests and PSI for continuous fields, chi-squared for categorical, z-score for volume. Detects changepoints with PELT, spots seasonality shifts with FFT decomposition, and computes Jensen-Shannon divergence and Wasserstein distance to quantify exactly how much a distribution has moved. Baselines roll forward in KV Store so the system adapts to legitimate change while flagging the surprises. |
| **Anomaly Detection** | Profiles your data with Isolation Forest, Z-Score, MAD, DBSCAN, and Local Outlier Factor. For deeper signals, optional autoencoder models catch reconstruction anomalies that statistical methods miss, and LSTM sequence models learn your normal temporal patterns so deviations stand out. Graceful degradation — if PyTorch isn't installed, the core sklearn-based detectors run without it. |
| **Log Intelligence**  | Mines log templates from raw events using Drain3, clusters semantically similar messages with sentence-transformer embeddings, extracts entities (IPs, hostnames, paths, error codes) and regex patterns automatically, and surfaces TF-IDF and vocabulary shifts that indicate something new is happening in your log stream. Template drift detection compares current log structure against baseline — new templates appearing or old ones vanishing is often the earliest signal of a deployment problem. |
| **Causal Analysis**   | Goes beyond correlation. Granger causality tests (implemented with numpy OLS, no statsmodels dependency) establish temporal precedence between metrics. Bayesian networks map probable root-cause chains. NetworkX correlation graphs rank nodes by PageRank to surface the fields most likely *driving* an anomaly rather than just reacting to it. When drift is detected across multiple fields, the causal layer tells you which one started it. |

### Architecture

The gateway is a single Docker container running FastAPI + the Anthropic tool runner. Each module is a Python class that defines a Claude system prompt. When a task arrives, the router spawns a Claude session with that module's prompt and tools. Claude decides which analyses to run, calls them, interprets the results, and writes findings — all in one agentic loop. An asyncio semaphore caps concurrent agents (default 3) so API rate limits are never an issue.

**ML library (14 modules, ~3,700 lines):**

| Layer             | Modules                                          | Dependencies                            |
| ----------------- | ------------------------------------------------ | --------------------------------------- |
| **Core**          | statistics, drift, anomaly, timeseries, features | numpy, scipy, scikit-learn              |
| **Deep Learning** | autoencoder, sequence, embeddings                | torch, sentence-transformers (optional) |
| **NLP**           | log_clustering, text_analysis, similarity        | drain3 (optional)                       |
| **Causal**        | causality, correlation_graph, bayesian           | networkx, pgmpy (optional)              |

Install what you need: `pip install ninja-ml[deep,nlp,causal]` or just `pip install ninja-ml` for the core.

### Commands

```
/ml:gateway:start          # Start the Agent Gateway Docker container
/ml:gateway:status         # Check gateway health and module status
/ml:drift:watch <search>   # Put a saved search under continuous drift monitoring
/ml:drift:status           # Show all active monitors and recent findings
/ml:drift:report <search>  # Generate an ad-hoc drift report on demand
```

---

## Dashboard Creator

A four-agent pipeline that turns a prompt into a deployed, production-ready dashboard:

| Agent             | What it does                                                                                         |
| ----------------- | ---------------------------------------------------------------------------------------------------- |
| **Builder**       | Kicks off with an interactive planning session. Then queries Splunk to discover available indexes and fields, asks focused questions about panels, filters, tabs, and thresholds, then confirms a plan. Provide it specific searches and it'll build on them, or derive its own from your intent. Constructs the initial data layer panel layout. |
| **Viz Tuner**     | Reads every panel's title, underLabel, and query shape to classify its intent — error, latency, volume, ranking, trend, composition — then maps that intent to the right visualization options automatically. A latency KPI gets an absolute trend delta, not a percentage. A stacked status chart becomes stacked100 so proportion isn't buried by volume. Ships with 14 hard-coded anti-pattern fixes that run silently — including the one that catches nearly everyone: sparklines on stats-based single values have no `_time` field and are always blank. Flags the things it can't infer rather than guessing. |
| **Optimizer**     | Holistically analyzes every data source in the dashboard and consolidates into as few as possible, then creates and connects chain searches to each panel. Optimizer then uses an algorithm and live-tests the searches using your live Splunk environment, to set an optimal default time range. The outcome is a dashboard that loads quick and lights up light a christmas tree right out of the gate. Optimizer also removes dead data sources, makes IDs meaningful, and cleans up cruft Dashboard Studio otherwise leaves around. Run your existing dashboards through it and see the difference! |
| **Theme Builder** | Creates production themes from a text description, a hex seed, or a URL to a color palette — via a three-stage pipeline: Color Science (OKLCH hue rotation, perceptual contrast), Design Trend (translates a style like "neumorphic" or "glassmorphic" into a swappable rule set the agent executes, so new design languages are data, not code), and Layout & Panels. When applying, it reads every panel's title and query to semantically match colors to meaning and panel intent. |
| **Validator**     | The heart of the iterative self-improvement loop. Gatekeeps quality through strict spec adherence checks, verifying structural facts against Splunk as a golden source of truth. Validator catches the hallucinations and context drift that accumulate across a long pipeline before they ever reach your environment. If a product fails validation, it gets sent back to the agent that did the work to be fixed. Once it passes validation, the worker is notified and updates it's specialized memory with the correct approach for next time. |

<p align="center">
  <img src="assets/v14.png" alt="Dashboard Example" width="800">
</p>

Run the whole Dashboard Builder pipeline with one command:

```
/dash:studio:create a security overview showing failed logins, auth activity, and top offenders
```

Splunk Ninja confirms a plan with you, then runs build → optimize → tune → theme → validate and hands you deployment-ready dashboards.

---

## Quickstart

**You'll need:** [Claude Code](https://claude.ai/claude-code) · Splunk Enterprise 9.x+ with Dashboard Studio · [Splunk MCP Server](https://splunkbase.splunk.com/app/7931) on your Search Head

### 1. Clone and open

```bash
git clone https://github.com/beaunewcomb79/Splunk_Ninja.git
cd Splunk_Ninja
claude
```

### 2. Connect to Splunk

Add `.mcp.json` to the project root:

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
      "env": { "NODE_TLS_REJECT_UNAUTHORIZED": "0" }
    }
  }
}
```

Get your encrypted token from the Splunk MCP Server app in Splunk Web. Or generate one once Claude Code is open:

```
/sys:mcp:token --expires +90d
```

### 3. Build something

```
/dash:studio:create monitoring dashboard for _internal showing event volume, error rates, and top sourcetypes
```

---

## Documentation

|     |     |
| --- | --- |

| **[Setup & Deployment](docs/setup.md)**  | MCP configuration, all deployment options, and project structure

| **[Agents](docs/agents.md)**             | How each pipeline agent works, how the system improves itself, and the context engineering that keeps agents sharp |

| **[Commands](docs/commands.md)**         | Full command reference — dashboard pipeline, themes, metadata, deployment                                          |

| **[Themes & Templates](docs/themes.md)** | 9 built-in themes including the aurora/neumorphic design system, and 7 starter templates                           |

                                                   |

---

## Roadmap

- **Design Assistant** — Screenshot a dashboard, get visual critique translated into agent directives automatically
- **Deep Feedback** — Turn "this feels off" into a structured change spec through guided probing questions
- **Git CI/CD** — Pre-commit validation, push-triggered testing, merge-triggered deploy — no new manual steps
- **Environment Setup Wizard** — Zero-friction first run: detect environment, configure MCP, warm metadata cache, confirm everything works
- ~~**Prompt-Driven Themes** — Describe a color palette or paste a Coolors URL and get a complete theme~~ ✓ shipped in v0.0.4
- **Positive Pattern Reinforcement** — Rewrite agent anti-pattern rules as positive construction patterns ("stacked percentage charts use `nullValueDisplay: gaps`" instead of "never use zero with stacked100"). Attention-based models represent prohibited patterns to avoid them, and accumulated prohibitions can reintroduce the very mistakes they're trying to prevent. Refactor the `/fix` learning loop to strengthen correct patterns rather than catalog failures, so the system scales without degrading
- **The Hive** — Community-shared patterns, sanitized dashboard layouts, and aggregated diagnostics that improve every installation

---

## Changelog

### v0.0.5 — 2026-03-29

#### ML Analytics Suite

- **Agent Gateway** (`agent-gateway/`) — persistent FastAPI service that receives Splunk alert webhooks and dispatches to analytical module agents via the Anthropic tool runner. Async task queue with configurable concurrency (default 3). Bearer token auth. Docker-ready with multi-stage Dockerfile (core ~500MB, full ~3GB with PyTorch).
- **Drift Detection Agent** — first module. 8 Claude tools wrapping 14 ML library functions. Profiles fields, fetches/updates rolling baselines in KV Store, runs drift tests per field type, writes findings to `index=ml_analytics` via HEC.
- **ML Library** (14 modules, ~3,700 lines):
    - **Core** — statistics (KS, chi², t-test, Mann-Whitney, distribution fitting), drift (PSI, JSD, Wasserstein, categorical drift, volume z-score), anomaly (Isolation Forest, Z-Score, MAD, DBSCAN, LOF), timeseries (STL decomposition, PELT changepoints, FFT seasonality, exponential smoothing), features (auto field profiling, schema hashing, profile comparison).
    - **Deep Learning** — autoencoder anomaly detection, LSTM sequence modeling, sentence-transformer log embeddings. Optional: `pip install ninja-ml[deep]`.
    - **NLP** — Drain3 log template mining, entity extraction, vocabulary drift, TF-IDF similarity. Optional: `pip install ninja-ml[nlp]`.
    - **Causal** — Granger causality (numpy OLS), NetworkX correlation graphs with PageRank root cause ranking, pgmpy Bayesian networks. Optional: `pip install ninja-ml[causal]`.
- **Splunk_Ninja** — Search Head app with custom alert action ("Send to Ninja ML Gateway"), 5 KV Store collections (baselines, watch config, models, findings, gateway connections), 6 pre-built disabled saved searches, dashboards, and search-time props.
- **Slash commands** — `/ml:gateway:start`, `/ml:gateway:status`, `/ml:drift:watch`, `/ml:drift:status`, `/ml:drift:report`.
- **Test suite** — 132 tests across 6 files covering ML library unit tests, router integration, and FastAPI e2e.

### v0.0.4 — 2026-03-28

#### Theme Engine

- `/dash:studio:theme create` — prompt-driven three-stage theme generation pipeline: describe a style (or pass a `--url` or `--hex` seed color) and get a complete production theme in seconds.
    - **Stage 1 — Color Science** (`theme-color-palette` agent): expands a seed into a full 32-color series palette using OKLCH-based hue rotation, semantic role detection, and perceptual contrast enforcement.
    - **Stage 2 — Design Trend** (`theme-design-trend` agent): generates the `instructions` override array and `designSystem` block from curated design language references (neumorphic, glassmorphic, aurora, enterprise, minimal, etc.).
    - **Stage 3 — Layout & Panels** (`theme-layout-panels` agent): produces `shapes`, `layout`, `vizDefaults`, and `panelOverrides` calibrated to the palette's luminance and hue.
- `color-engine.py` — standalone OKLCH color math library used by the pipeline for gamut-safe expansion, contrast checking, and palette serialization.
- `references/design-style-guide.md` — 750-line design reference covering color theory, OKLCH math, Dashboard Studio color binding points, and anti-patterns. Embedded in pipeline agents at startup.
- 2 new themes shipped: **Ocean Glass** (glassmorphic teal/aqua), **A Sunny Beach Day** (warm coastal palette).

### v0.0.3 — 2026-03-28

#### Security

- Replaced hardcoded credentials in `sys/mcp/token.md` with `$SPLUNK_USERNAME`/`$SPLUNK_PASSWORD` environment variable references. Rewrote git history across all branches to purge the credential from all historical blobs.

#### Agent Optimization

- Eliminated 7 runtime `Read()` calls across 4 agents by embedding reference content directly in each agent's system prompt. Total: ~14,064 tokens of uncached tool call overhead removed per full pipeline invocation.

#### New Command

- `/sys:git:prepare` — pre-push hygiene: secret scan, artifact cleanup, `.gitignore` audit, git status summary. Flags: `--dry-run`, `--fix`.

---

### v0.0.2 — 2026-03-27

Aurora/neumorphic design system and absolute layout improvements.

#### Theme System

- Added `instructions` array to theme JSON files — ordered hard-override rules the Theme Builder processes before any default color logic. Encodes design systems in the theme file rather than the agent.
- Added 10 aurora/neumorphic design rules to Splunk Classic: neumorphic depth stratification, aurora accent glow on KPI borders, gossamer `strokeWidth: 1` borders, deep sparkline glow, ethereal area translucency, soft input containers, aurora header strips, and section heading echo.
- Added `shapes.cardRadius: 8` to all 9 themes.

#### Builder Changes

- Container rectangle pattern made required for absolute layout. The Builder places a `splunk.rectangle` behind every logical panel group. All enclosed visualizations must have `"backgroundColor": "transparent"` set explicitly.

---

### v0.0.1 — 2026-03-27

Initial release.

#### Agents

- **Viz Tuner** — New pipeline stage between Optimizer and Theme Builder. Classifies panel intent, applies all visualization options, and auto-corrects 14 known anti-patterns.
- **Deploy agent** — Deployment with nav management, reload vs. restart guidance, and app creation support.
- **Validator agent** — Structural analysis surfaced as a standalone agent.

#### Commands

- Full `dash:studio:`* suite: `create`, `fix`, `deploy`, `optimize`, `theme`, `validate`, `update`, `pull`
- `sys:meta:`* metadata cache commands: `all`, `indexes`, `fields`, `apps`
- `sys:mcp:token` — encrypted MCP token generation and rotation

#### Themes

- All 9 themes expanded from ~34 to ~90 color values. Added `semantic.logLevels`, `semantic.httpStatus`, `semantic.booleans`, `layout`, `shapes`, and `thresholds` sections.

#### Bug Fixes

- `stackMode: "stacked100"` + `nullValueDisplay: "zero"` — caused NULL rendering at empty time buckets. Viz Tuner now auto-corrects to `"gaps"`.
- Unescaped `&` in XML labels — silently broke Splunk's XML parser. XML rebuild now applies `&` escaping.
- Error KPI extending a token-filtered base search — returned 0 when a non-error level was selected. Fixed to extend a separate unfiltered base.
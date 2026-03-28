<p align="center">
  <img src="assets/splunk-ninja-banner.png" alt="Splunk Ninja" width="600">
</p>

# Splunk Ninja

**Build production-ready Splunk dashboards from a single command.**

Splunk Ninja is a system of highly specialized agents trained on official Splunk specs, guides, and best practices, and working together to help you do more of what you love to do. Engineer. Really. Cool. Stuff.

<p align="center">
  <img src="assets/v14.png" alt="Dashboard Example" width="800">
</p>

---

## Dashboard Creator

A four-agent pipeline that turns a prompt into a deployed, production-ready dashboard:

| Agent             | What it does                                                                                         |
| ----------------- | ---------------------------------------------------------------------------------------------------- |
| **Builder**       | Decomposes user prompt, discovers required data via MCP, constructs initial rough searches per panel and the full dashboard structure |
| **Viz Tuner**     | Reads each panel's intent and configures visualization options — sparklines, axes, legends, null handling, number formatting |
| **Optimizer**     | Holistically consolidates searches into as few base searches as possible, then connects 1 panel per chain search pulling from the optimized base. Optimizer then uses an algorithm and and live-testing the searches to set an optimal default time range so the dashboard loads quick out of the box. Removes dead data sources, makes IDs meaningful, and cleans up cruft Dashboard Studio otherwise leaves around. 
| **Theme Builder** | Generates new production themes on demand via a three-stage pipeline: Color Science expands a seed color or text description into a full 32-color palette using OKLCH hue rotation and perceptual contrast math; Design Trend translates a style descriptor into an `instructions` override array that encodes design systems as swappable data — the aurora/neumorphic rules, glassmorphic depth, enterprise clean — so adding a new design language means editing a JSON file, not the agent; Layout & Panels calibrates shapes, card radii, and viz defaults to the palette's luminance profile. When applying a theme, the agent reads every panel's title and SPL to classify semantic intent — error panels get `status.critical`, latency KPIs get inverted trend colors, `log_level` fields get the semantic log-level mapping — then guarantees zero `#000000` placeholders remain. |

Run the whole pipeline with one command:

```
/dash:studio:create a security overview showing failed logins, auth activity, and top offenders
```

Splunk Ninja confirms a plan with you, then runs build → optimize → tune → theme → validate and hands you deployment-ready dashboards. 

<p align="center">
  <img src="assets/diagram-pipeline.svg" alt="Dashboard pipeline" width="900">
</p>

---

## Quickstart

**You'll need:** [Claude Code](https://claude.ai/claude-code) · Splunk Enterprise 9.x+ with Dashboard Studio · [Splunk MCP Server](https://splunkbase.splunk.com/app/7931) on your Search Head

### 1. Clone and open

```bash
git clone https://github.com/beaunewcomb79/splunk-ninja.git
cd splunk-ninja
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

|                                            |                                                                                                      |
| ------------------------------------------ | ---------------------------------------------------------------------------------------------------- |
| [**Agents →**](docs/agents.md)             | How each pipeline agent works, how the system improves itself, and the context engineering that keeps agents sharp |
| [**Commands →**](docs/commands.md)         | Full command reference — dashboard pipeline, themes, metadata, deployment                            |
| [**Themes & Templates →**](docs/themes.md) | 9 built-in themes including the aurora/neumorphic design system, and 7 starter templates             |
| [**Setup & Deployment →**](docs/setup.md)  | MCP configuration, all deployment options, and project structure                                     |

---

## Roadmap

- **Design Assistant** — Screenshot a dashboard, get visual critique translated into agent directives automatically
- **Deep Feedback** — Turn "this feels off" into a structured change spec through guided probing questions
- **Git CI/CD** — Pre-commit validation, push-triggered testing, merge-triggered deploy — no new manual steps
- **Environment Setup Wizard** — Zero-friction first run: detect environment, configure MCP, warm metadata cache, confirm everything works
- ~~**Prompt-Driven Themes** — Describe a color palette or paste a Coolors URL and get a complete theme~~ ✓ shipped in v0.0.4
- **The Hive** — Community-shared anti-patterns, sanitized dashboard layouts, and aggregated diagnostics that improve every installation

---

## Changelog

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

- Full `dash:studio:*` suite: `create`, `fix`, `deploy`, `optimize`, `theme`, `validate`, `update`, `pull`
- `sys:meta:*` metadata cache commands: `all`, `indexes`, `fields`, `apps`
- `sys:mcp:token` — encrypted MCP token generation and rotation

#### Themes

- All 9 themes expanded from ~34 to ~90 color values. Added `semantic.logLevels`, `semantic.httpStatus`, `semantic.booleans`, `layout`, `shapes`, and `thresholds` sections.

#### Bug Fixes

- `stackMode: "stacked100"` + `nullValueDisplay: "zero"` — caused NULL rendering at empty time buckets. Viz Tuner now auto-corrects to `"gaps"`.
- Unescaped `&` in XML labels — silently broke Splunk's XML parser. XML rebuild now applies `&amp;` escaping.
- Error KPI extending a token-filtered base search — returned 0 when a non-error level was selected. Fixed to extend a separate unfiltered base.
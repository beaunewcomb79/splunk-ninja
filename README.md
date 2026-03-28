<p align="center">
  <img src="assets/splunk-ninja-banner.png" alt="Splunk Ninja" width="600">
</p>

# Splunk Ninja

Describe a dashboard in plain English — Splunk Ninja builds it, tests it against live data, optimizes it, themes it, validates it, and deploys it.

You describe what you want. A pipeline of specialized agents handles the rest: the Builder constructs the data sources and SPL queries (tested against your live instance via MCP before anything is written), the Optimizer consolidates redundant searches, the Viz Tuner classifies each panel's intent and configures visualization options, the Theme Builder assigns colors with semantic awareness, and the Validator catches structural issues before they become blank panels in production. Each agent has a strictly bounded scope — Builder never touches colors, Theme Builder never touches SPL — because the decisions each stage makes depend on information that only exists after the previous stage completes.

<p align="center">
  <img src="assets/v14.png" alt="Dashboard Example" width="800">
</p>

---

## Quickstart

### Prerequisites
- [Claude Code](https://claude.ai/claude-code) CLI installed
- Splunk Enterprise 9.x+ or Splunk Cloud with Dashboard Studio
- The [Splunk MCP Server](https://splunkbase.splunk.com/app/7931) app installed on your Search Head

### 1. Clone and open

```bash
git clone https://github.com/beaunewcomb79/splunk-ninja.git
cd splunk-ninja
claude
```

### 2. Configure MCP

Add a `.mcp.json` to the project root with your Splunk connection. Get an encrypted token from the Splunk MCP Server app in Splunk Web, or generate one after connecting:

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

> Set `NODE_TLS_REJECT_UNAUTHORIZED=0` only for self-signed certs in dev.

### 3. Build your first dashboard

```
/dash:studio:create a monitoring dashboard for the _internal index showing event volume, error rates, and top sourcetypes
```

That's it. Splunk Ninja discovers the available data, confirms the plan with you, then runs the full pipeline: build → optimize → tune → theme → validate → deploy.

---

## What's Included

| | |
|---|---|
| **[Agents →](docs/agents.md)** | 5 specialized pipeline agents, each with a bounded scope. Builder handles structure and SPL. Theme Builder handles color. Nothing overlaps. |
| **[Commands →](docs/commands.md)** | Full command reference: `/dash:studio:*` for dashboards, `/sys:meta:*` for instance metadata, `/sys:mcp:token`, `/sys:git:prepare`. |
| **[Themes & Templates →](docs/themes.md)** | 9 built-in color themes (including the aurora/neumorphic design system) and 7 dashboard templates. |
| **[Setup & Deployment →](docs/setup.md)** | MCP configuration, token generation, all 4 deployment options, project structure. |

---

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

### Environment Setup Wizard

A guided first-run experience that detects the environment (Splunk version, available apps, network connectivity to the Search Head), walks through MCP server installation if not present, generates an initial `.mcp.json`, tests the connection, runs `/sys:meta:all` to warm the metadata cache, and confirms everything is working before the user runs their first command. The goal is zero manual steps between `git clone` and a working `/dash:studio:create`.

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

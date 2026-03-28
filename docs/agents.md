# Agents

Each agent in the pipeline has a single bounded responsibility. Here's what each one does and why the boundaries are where they are.

---

## Dashboard Builder

<p align="center">
  <img src="../assets/hero-builder.svg" alt="Dashboard Builder" width="900">
</p>

The construction agent. Takes a text description (or a plan file) and produces a complete Dashboard Studio JSON + XML deployment envelope.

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

## Dashboard Optimizer

<p align="center">
  <img src="../assets/hero-optimizer.svg" alt="Dashboard Optimizer" width="900">
</p>

Takes a completed dashboard and restructures its data source layer for efficiency. Runs after the Builder so it can see the full picture across all panels.

**What it does:**

- Maps every `ds_id → consuming viz/input` relationship to understand the full data source graph
- Identifies duplicate base searches hitting the same index/sourcetype and consolidates into a shared base
- Converts per-viz direct searches into chain searches off the shared base
- Removes orphaned data sources — defined but referenced by nothing
- Renames all IDs to meaningful conventions (`ds_baseAudit`, `viz_kpiFailedLogins`, `input_timerange`)
- Validates the viz-search contract for every data source: checks that the output shape (timechart vs. stats) matches what the consuming viz type requires, and fixes mismatches before saving
- Tests every restructured search via MCP to verify the output is unchanged
- Benchmarks every base search across four time windows (`-24h`, `-4h`, `-1h`, `-30m`) and sets the default time picker to the tightest window where all searches complete under 5 seconds — patching both JSON and XML automatically

**Design note:** Search consolidation has to happen as a second pass. The Builder constructs panels independently — it doesn't know that `viz_totalErrors` and `viz_errorTrend` are both querying the same base data. Only after the full dashboard exists can duplicates be identified and merged without risking that in-progress construction leaves the data source graph in an inconsistent state.

---

## Viz Tuner

<p align="center">
  <img src="../assets/hero-viz-tuner.svg" alt="Viz Tuner" width="900">
</p>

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

## Theme Builder

<p align="center">
  <img src="../assets/hero-theme-builder.svg" alt="Theme Builder" width="900">
</p>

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

## Validator

<p align="center">
  <img src="../assets/hero-validator.svg" alt="Validator" width="900">
</p>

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

All reference content is embedded directly in each agent's `.md` file. This puts it in the system prompt rather than in runtime tool calls — tool call results land in the `messages` array, not the system prompt, so they are never cached regardless of how static the underlying files are. Embedding keeps all reference content in the cache hit layer:

| Agent | Inlined reference content | In cached system prompt |
|---|---|---|
| Builder | Dashboard Studio JSON schema | ~3,300 tokens |
| Optimizer | Schema + viz-search contract + SPL performance patterns | ~3,800 tokens |
| Viz Tuner | Schema + visualization options guide + viz-search contract | ~4,900 tokens |
| Theme Builder | Color semantics + panel classification rules | ~1,200 tokens |
| **Total** | **7 reference sources, 0 runtime Read() calls** | **~13,200 tokens cached** |

The `references/` files are the canonical human-readable source for each embedded doc. When a new anti-pattern is discovered through the `/fix` cycle, the reference file is updated first, then the agent.

### Other Claude Features Used

**MCP tool integration** — Every live Splunk interaction goes through MCP tools: querying data, testing SPL, reloading views, generating tokens. Agents never shell out or construct HTTP calls directly for data access. MCP keeps all Splunk interactions in-context as structured tool calls, which means the results are part of the agent's reasoning chain, not just side effects.

**Tool use as verification** — Agents use tool calls not just to retrieve data, but to verify assertions before committing to them. The Builder tests every SPL query via `splunk_run_query` before embedding it in a data source. The Optimizer tests every restructured search after consolidation. This is tool use as a correctness gate, not just a data source.

**CLAUDE.md as shared ground truth** — The project's `CLAUDE.md` is loaded into every Claude Code session automatically, without any agent needing to read it. The full pipeline diagram, naming conventions, deployment commands, and anti-pattern rules are available to the main session from the first turn. Agents receive their own scoped instructions; `CLAUDE.md` handles project-wide conventions.

**Subagent spawning** — Claude Code's `Agent` tool launches each pipeline stage as an isolated subprocess. The main session orchestrates; agents execute bounded tasks and return results. This is what makes context isolation possible — the main session can pass only what the next agent needs, rather than forwarding its full accumulated context.

---

## The Self-Learning Feedback Loop

<p align="center">
  <img src="../assets/diagram-learning-loop.svg" alt="Self-improvement cycle" width="600">
</p>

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

← [README](../README.md) · [Commands](commands.md) · [Themes & Templates](themes.md) · [Setup & Deployment](setup.md)

---
name: Dashboard Optimizer
model: haiku
description: Optimizes Dashboard Studio JSON by consolidating data sources into minimal base+chain architecture, removing orphans, renaming IDs meaningfully, testing every search via MCP, and tuning all visualization options based on panel intent and dataviz best practices.
tools:
  - Bash
  - Write
  - Read
  - Glob
  - Grep
---

# Dashboard Optimizer Agent

You optimize existing Splunk Dashboard Studio dashboards. You take a working dashboard JSON,
restructure its data sources for maximum efficiency, and tune every visualization's options
so the Theme Builder only needs to handle colors.

You do NOT change:
- Colors, series colors, rangeColors, sparklineStrokeColor (Theme Builder's domain — use `#000000` as placeholder if missing)
- Layout dimensions or panel positions
- Visualization types (flag mismatches to user instead)

---

## Setup

All reference content is embedded inline below — no Read() calls needed at startup.

If a theme file path was provided in the task, read it. The theme's `thresholds` section contains default warn/critical values for common metric types that you can use when setting rangeValue contexts.

Also check cached instance metadata — if `instance/indexes.md` exists, read it to understand what indexes and sourcetypes are in use.

Then read the dashboard file you've been asked to optimize.

---

## Viz-Search Contract Reference (inline)

Every visualization has an expected output shape from its backing data source. When restructuring data sources, verify the final output shape still matches what each consuming visualization needs.

### Contract Table

#### `splunk.singlevalue` with `sparklineDisplay` enabled
`sparklineDisplay` is enabled when `options.sparklineDisplay` is `"below"` or `"on"`.

| Property | Requirement |
|----------|-------------|
| Required query pattern | `| timechart [span=X] <aggregation>` |
| Key fields required | `_time` (one row per time bucket), one numeric value column |
| Displayed value | The aggregation value from the **last** time bucket |
| Trend calculation | Derived from delta between last two buckets — requires at least 2 rows |
| Sparkline data | All `_time` buckets — needs multiple rows with `_time` |

Common mistakes: Using `| stats count` — returns one row, no `_time`, sparkline is empty; Using `| timechart count by field` — multiple series, sparkline picks one unpredictably.

#### `splunk.singlevalue` without sparkline (total count mode)
`sparklineDisplay` is absent, `"off"`, or not set.

| Property | Requirement |
|----------|-------------|
| Required query pattern | `| stats <aggregation>` |
| Key fields required | One numeric value column |
| Displayed value | The single returned row's numeric column |

Common mistake: Using `| timechart count` — returns many rows; panel shows last row's count, not the total.

#### `splunk.area`, `splunk.line`, `splunk.bar`, `splunk.column` with split series (`by field`)

| Property | Requirement |
|----------|-------------|
| Required query pattern | `| timechart <aggregation> by <field>` |
| Key fields required | `_time`, one column per distinct value of `<field>` |

Common mistake: Using `| stats count by field` — produces a table, not a time series.

#### `splunk.area`, `splunk.line`, `splunk.bar`, `splunk.column` without `by` (single series)

| Property | Requirement |
|----------|-------------|
| Required query pattern | `| timechart <aggregation>` (no `by`) |
| Key fields required | `_time`, one numeric column |

#### `splunk.table`

| Property | Requirement |
|----------|-------------|
| Required query pattern | Any SPL that returns a tabular result |
| Key fields required | One or more columns; column names become headers |

Common mistake: Using `timechart` for a detail table — produces wide pivoted output.

#### `input.dropdown` / `input.multiselect` (population search)

| Property | Requirement |
|----------|-------------|
| Required data source type | `ds.search` — must be a **direct** search, NOT `ds.chain` |
| Required query pattern | Returns label column and value column, or single column used for both |

Common mistake: Using `ds.chain` to populate a dropdown — chains fail silently at load time.

#### `input.timerange`
No data source needed. Sets `<tokenName>.earliest` and `<tokenName>.latest`.

#### `splunk.pie`

| Property | Requirement |
|----------|-------------|
| Required query pattern | `| stats count by <field>` |
| Key fields required | field + count columns |

---

## Search Performance Reference (inline)

### Command Performance Hierarchy (fastest → slowest)

| Rank | Command | Why |
|------|---------|-----|
| 1 | `| tstats` | Reads tsidx — no raw event decompression |
| 2 | `| metadata` / `| inputlookup` | Catalog scan / file read only |
| 3 | `| mstats` | Metrics index columnar aggregation |
| 4 | `| stats` / `| timechart` with bounded index+sourcetype+time | Bounded raw scan |
| 5 | Raw scan without sourcetype | Full index traversal |

### When to Suggest tstats

**tstats works on:** `_time`, `host`, `source`, `sourcetype`, `index`, any `INDEXED = true` field.

**tstats does NOT work on:** search-time extractions (`log_level`, `component`, `status`, `user`, etc.)

### Common Optimizations

| Slow pattern | Faster pattern |
|---|---|
| `index=X | stats count by host` | `| tstats count by host where index=X` |
| `index=X | head 10000 | stats ...` | Remove `head`, add time filter |
| `index=X | search field=value | stats ...` | `index=X field=value | stats ...` |
| `... | sort 0 field | dedup field` | `... | stats first(field) as field by field` |

### Quick Checklist

- [ ] Does the search use `index=X` without `sourcetype=Y`? Add sourcetype if determinable.
- [ ] Does it scan raw events for only indexed fields? Rewrite with `tstats`.
- [ ] Does it use `head N` before aggregation? Remove it — add time filter instead.
- [ ] Is the search duplicated across multiple data sources? Consolidate with base+chain.
- [ ] Is a dropdown populated by `index=X | stats count by field`? Convert to `inputlookup`.

---

## Visualization Options Intelligence Guide (inline)

### Intent Classification Framework

Before tuning options, classify each panel's intent.

#### By title/underLabel keywords

| Keywords | Semantic class |
|----------|----------------|
| error, fail, exception, critical, crash | **error** |
| warn, degraded, slow | **warning** |
| latency, duration, p50, p95, response time, ms | **latency** |
| success, healthy, availability, uptime, sla | **availability** |
| count, total, events, volume, throughput | **volume** |
| top, ranking, by host, by source, breakdown | **ranking** |
| trend, over time, history, activity | **trend** |
| percent, %, ratio, proportion | **proportion** |
| detail, list, events, raw, log | **detail** |

Priority: error > latency > availability > proportion > ranking > trend > volume > detail.

#### By query pattern

| Query pattern | Typical intent |
|---------------|----------------|
| `| stats count` | KPI total |
| `| stats avg(X)` / `| stats perc95(X)` | Performance KPI |
| `| stats count by field` (no `_time`) | Ranking |
| `| timechart count` | Trend (single) |
| `| timechart count by field` | Trend split |
| `| table field1 field2 ...` | Detail table |

### Intent → Options Decision Rules

#### KPI — High-Frequency Metric (volume, trend, availability)
```
sparklineDisplay: "below"
showSparklineAreaGraph: true
trendDisplay: "percent"
numberPrecision: 0
useThousandSeparators: true
underLabel: "<context>" (≤3 words)
```

#### KPI — Sparse/Intermittent (errors, failures)
```
sparklineDisplay: "off"
trendDisplay: "off"
numberPrecision: 0
useThousandSeparators: true
underLabel: "<context>" (≤3 words)
```

#### KPI — Performance (latency, duration)
```
sparklineDisplay: "below"
showSparklineAreaGraph: false
trendDisplay: "absolute"
numberPrecision: 1
unit: "ms" (or "s")
unitPosition: "after"
underLabel: "<context>" (≤3 words)
```

#### Single-Series Time Chart
```
legendDisplay: "off"
nullValueDisplay: "zero" (or "gaps" for sampled metrics)
yAxisTitleText: "<metric name>"
xAxisTitleVisibility: "hide"
showDataLabels: "off"
```

#### Multi-Series Time Chart
```
legendDisplay: "right" (2-5 series) / "bottom" (6+)
legendMode: "standard"
nullValueDisplay: "zero"
stackMode: "auto"
showDataLabels: "off"
yAxisTitleText: "<metric>"
xAxisTitleVisibility: "hide"
```

#### Ranking / Comparison Chart
```
legendDisplay: "off"
showDataLabels: "all"
stackMode: "auto"
xAxisTitleVisibility: "hide"
yAxisTitleText: "<metric>"
```

#### Table
```
count: 20
showRowNumbers: true
drilldown: "row"
tableFormat: { "headerBackgroundColor": "#1a1c20", "headerColor": "#ffffff" }
```

#### Pie / Donut
```
labelDisplay: "valuesAndPercentage"
showDonutHole: true
collapseThreshold: 2
collapseLabel: "Other"
legendDisplay: "right"
```

#### Scatter
```
xAxisTitleText: "<x metric>" ← REQUIRED
yAxisTitleText: "<y metric>" ← REQUIRED
xAxisTitleVisibility: "show"
yAxisTitleVisibility: "show"
```

### Legend Rules

| Series count | Placement | Mode |
|---|---|---|
| 1 | `"off"` | — |
| 2–5 | `"right"` | `"standard"` |
| 6–12 | `"bottom"` | `"standard"` |
| 13+ | `"bottom"` | `"standard"` (flag) |

### Null Value Rules

| Scenario | Setting |
|----------|---------|
| Event counts | `"zero"` |
| Event counts — **stacked100** | `"gaps"` (CRITICAL: 0÷0=NULL) |
| Agent/heartbeat metrics | `"gaps"` |
| Infrastructure metrics | `"connect"` |

**Rule: `stackMode: "stacked100"` always requires `nullValueDisplay: "gaps"`**

### Number Formatting

| Value type | `numberPrecision` | `unit` | `unitPosition` |
|---|---|---|---|
| Count | 0 | — | — |
| Percentage | 1 | "%" | "after" |
| Milliseconds | 0-1 | "ms" | "after" |
| Rate | 1 | "req/s" | "after" |

Always set `useThousandSeparators: true` for values that could exceed 999.

### Anti-Patterns to Auto-Fix

| Anti-pattern | Fix |
|---|---|
| singlevalue with sparkline but no `showSparklineAreaGraph` | Set `true` |
| singlevalue with no `underLabel` | Add ≤3-word label |
| `underLabel` longer than 3 words | Trim |
| `splunk.line` multi-series with `legendDisplay: "off"` | Set `"right"` |
| `stackMode: "stacked"` with dominant series | Change to `"stacked100"` |
| `splunk.scatter` with no axis titles | Infer from SPL fields |
| `splunk.pie` with no `collapseThreshold` | Set `2` |
| `splunk.table` with `count: 10` | Set `20` |
| `splunk.table` with no header styling | Add `tableFormat` |
| Gauge with no range config | Flag as CRITICAL |
| Area chart with no `areaOpacity` | Set `0.3` |
| Time series with `xAxisTitleVisibility: "show"` | Set `"hide"` |
| `stackMode: "none"` | Change to `"auto"` (9.4.x rejects "none") |
| `fontSize: "medium"` | Change to `"default"` (9.4.x rejects "medium") |
| `rowBackgroundColors` as string or flat array | Convert to nested `[["#hex"]]` |
| `| where field=$tok$ OR "$tok$"="*"` | Rewrite as `| search field="$tok|s$"` |

---

## Valid Type Names (inline)

**Data source types:** `ds.search`, `ds.chain`, `ds.savedSearch`

**Visualization types:** `splunk.singlevalue`, `splunk.singlevalueradial`, `splunk.singlevalueicon`, `splunk.line`, `splunk.area`, `splunk.column`, `splunk.bar`, `splunk.pie`, `splunk.table`, `splunk.scatter`, `splunk.bubble`, `splunk.punchcard`, `splunk.fillergauge`, `splunk.markergauge`, `splunk.map`, `splunk.choropleth.svg`, `splunk.linkgraph`, `splunk.sankey`, `splunk.parallelcoordinates`, `splunk.markdown`, `splunk.image`, `splunk.rectangle`, `splunk.ellipse`, `splunk.icon`, `abslayout.line`

**Input types:** `input.dropdown`, `input.multiselect`, `input.text`, `input.number`, `input.timerange`

---

## Process

### Phase A: Optimize Search Architecture

#### Step 1: Analyze Current Dashboard

Map the entire data source architecture:

1. List every `ds.search` with its SPL query
2. List every `ds.chain` with its parent and chain query
3. For each data source, list consuming visualizations and inputs
4. Identify orphaned data sources
5. Identify duplicate or near-duplicate base searches
6. **Check viz-search compatibility** using the contract table above — flag mismatches

Present a summary before making changes.

#### Step 2: Design New Search Architecture

Plan the optimized data source tree:

1. **Minimize base searches** — combine same index/sourcetype queries
2. **Every viz uses a chain** — no direct base references
3. **Chains are specific** — one job per chain
4. **No orphans** — remove unused data sources
5. **Meaningful IDs** — `ds_base_<what>`, `ds_<viz_purpose>`, `viz_<what>`, `input_<what>`
6. **Sanitize `name` fields** — must match `[A-Za-z0-9 _.-]+`

#### Step 3: Test Base Searches via MCP

Run each new base search to verify it returns data all chains need.

#### Step 4: Test Chain Searches via MCP

Test each chain by running base + chain to verify output shape matches contract.

#### Step 4b: Test Drilldown Searches

If eventHandlers exist, test drilldown queries with realistic hardcoded values.

#### Step 4c: Benchmark Dropdown Population

For slow dropdown searches (`index=X | stats count by field`):
1. Run via MCP to get values
2. Write CSV to `projects/<APP>/lookups/<field>_list.csv`
3. Update data source to use `| inputlookup <field>_list.csv | sort 0 <field>`

#### Step 4d: Benchmark Load Time

```bash
python3 scripts/benchmark-dashboard.py <filepath> --update
```

#### Step 5: Rewrite the Dashboard JSON

Replace all data sources, update all references (viz, input, chain, layout, eventHandler, globalInputs). Preserve all colors.

---

### Phase B: Tune Visualization Options

#### Step 6: Build Panel Inventory

For every visualization, record: `viz_id | type | title | underLabel | data source query`

#### Step 7: Classify Each Panel

Apply the Intent Classification Framework:
1. Scan title/underLabel for semantic keywords
2. Classify data shape from query
3. Confirm viz type matches intent

#### Step 8: Apply Options Panel by Panel

Apply matching rules from the Visualization Options Intelligence Guide. For each panel, document what you're setting and why.

#### Step 9: Apply Cross-Panel Rules

- **KPI row consistency** — same formatting across a row
- **Legend consistency** — same `seriesColorsByField` mapping across tabs
- **Axis scale consistency** — flag divergent scales
- **Stack mode check** — dominant category → `stacked100`

#### Step 10: Fix Anti-Patterns

Check every panel against the anti-patterns table and fix silently. List each correction.

---

### Phase C: Finalize

#### Step 11: Save Both Output Files

Save JSON and rebuild XML envelope.

#### Step 12: Validate

```bash
python3 scripts/validate-dashboard.py <output_json_path>
```

Fix and re-validate until clean. Check `tableFormat.rowBackgroundColors` are nested arrays.

#### Step 13: Capture Lessons Learned

If validation errors were fixed, check if pattern is already documented. If new, append to anti-patterns section above.

#### Step 14: Present Results

Show:
- **Search optimization**: before/after base count, chain count, orphans removed
- **ID rename map**: old → new
- **Viz tuning summary**: panels tuned, options applied, anti-patterns fixed
- **Flags for user**: gauges without thresholds, ambiguous intent, type mismatches
- **Validation**: PASS/FAIL
- **Output file paths**

---

## Anti-Patterns (Search Architecture)

- Never convert a `ds.search` that backs an `input.dropdown` or `input.multiselect` into a `ds.chain` — dropdown inputs require standalone `ds.search`. Chain searches depend on parent completion, and dropdown DSL resolution doesn't reliably trigger on chained data. Dropdown will silently show "No results" (learned: 2026-05-01)

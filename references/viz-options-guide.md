# Visualization Options Intelligence Guide

Target: Dashboard Viz Tuner agent — Splunk 10.0.1, Dashboard Studio v1.20.5

This guide answers *when and why* to use each visualization option. It is an intelligence layer
on top of `dashboard-studio-schema.md` (which covers *what* options exist and their syntax).
Read both before tuning any dashboard.

---

## Part 1: Intent Classification Framework

Before touching any options, classify each panel's intent. Intent determines which options
to enable, how to configure axes and legends, how to handle nulls, and what data labels mean.

### Step 1 — Classify by title and underLabel keywords

Scan the panel's `title` and `underLabel` text (case-insensitive). The most specific match wins.

| Keywords found in title/underLabel | Semantic class | Notes |
|------------------------------------|----------------|-------|
| error, fail, failure, exception, critical, fatal, crash | **error** | Sparse negative events |
| warn, warning, degraded, slow | **warning** | Near-threshold signals |
| latency, duration, p50, p95, p99, response time, ms, seconds, avg time | **latency** | Performance metrics; higher is worse |
| success, complete, healthy, ok, availability, uptime, sla | **availability** | Higher is better |
| count, total, events, volume, throughput, ingest, rate | **volume** | Direction depends on context |
| top, ranking, by host, by source, by component, breakdown | **ranking** | Comparative, sorted descending |
| trend, over time, history, activity | **trend** | Temporal, focus on pattern |
| active, connected, online, running, session | **status** | Binary or low-cardinality state |
| percent, %, ratio, proportion, share | **proportion** | Part-to-whole |
| detail, list, events, raw, log | **detail** | Row-level data |

When multiple classes match, use this priority: error > latency > availability > proportion > ranking > trend > volume > detail.

### Step 2 — Classify by data source query type

Inspect the final SPL in the panel's chain (or base search if no chain):

| Query pattern | Data shape | Typical intent |
|---------------|------------|----------------|
| `\| stats count` | Single number | KPI total |
| `\| stats avg(X)` / `\| stats perc95(X)` | Single number | Performance KPI |
| `\| stats count by field` (no `_time`) | Table: field + count | Ranking, breakdown |
| `\| timechart count` | Time series, 1 series | Trend (single) |
| `\| timechart count by field` | Time series, N series | Trend split by category |
| `\| timechart avg(X)` | Time series, 1 series | Performance trend |
| `\| top field` / `\| top limit=10 field` | Table: value + % | Ranking, pie |
| `\| table field1 field2 ...` | Raw tabular | Detail table |
| `\| fields - _raw` / `\| transpose` | Row-column pivot | KPI from event fields |

### Step 3 — Classify by visualization type

Use the viz type to confirm intent and apply type-specific rules:

| Viz type | Primary use | Option focus |
|----------|-------------|--------------|
| `splunk.singlevalue` | KPI, headline number | Sparkline, trend, threshold, unit, label |
| `splunk.line` | Continuous trend over time | Null handling, legend, scale, data labels |
| `splunk.area` | Trend with emphasis on volume | Opacity, stack mode, null handling |
| `splunk.column` | Comparison, ranking, distribution | Stack mode, sort, data labels, column width |
| `splunk.bar` | Horizontal ranking (many categories) | Sort descending, data labels |
| `splunk.pie` | Part-to-whole proportions | Label display, donut, collapse threshold |
| `splunk.table` | Detail view, drilldown source | Row count, drilldown, column formats |
| `splunk.scatter` | Correlation between two metrics | Axis labels (critical — both axes need titles) |
| `splunk.bubble` | 3-variable correlation | Axis labels + bubble size meaning |
| `splunk.punchcard` | Time-of-day/day-of-week patterns | Minimal options needed |
| `splunk.fillergauge` / `splunk.markergauge` | Single metric vs. target | Range values (critical) |
| `splunk.singlevalueradial` | Percent-complete toward goal | Range values (critical) |

---

## Part 2: Chart Type Selection

Use this when the Builder left the viz type ambiguous or you suspect the wrong type was chosen.
Do not change viz types during the tuning pass — flag them for the user instead.

### Relationship type → chart type

| Data relationship | Best choice | Avoid |
|-------------------|-------------|-------|
| Change over time (single metric) | `splunk.line` | `splunk.bar` (implies discrete comparison) |
| Change over time (multiple metrics) | `splunk.line` | `splunk.pie` (hides time) |
| Change over time (emphasizing volume) | `splunk.area` | `splunk.line` (looks thin, area shows fill) |
| Ranking / comparison (< 10 items) | `splunk.column` (vertical) | `splunk.pie` (hard to rank) |
| Ranking / comparison (> 10 items) | `splunk.bar` (horizontal) | `splunk.column` (labels crowd) |
| Part-to-whole (≤ 6 categories) | `splunk.pie` | `splunk.bar` (worse for proportions) |
| Part-to-whole (> 6 categories) | `splunk.column` with `stacked100` | `splunk.pie` (too many slices) |
| Proportion over time | `splunk.area` with `stacked100` | `splunk.line` (doesn't show proportion) |
| Single KPI number | `splunk.singlevalue` | `splunk.table` (overkill for 1 number) |
| Single KPI with trend | `splunk.singlevalue` + sparkline | `splunk.line` (no headline number) |
| Correlation (2 metrics) | `splunk.scatter` | `splunk.line` (wrong for correlation) |
| Cyclical patterns | `splunk.punchcard` | `splunk.line` (hides cyclical structure) |
| Detailed row data | `splunk.table` | `splunk.bar` (can't show multiple fields) |

---

## Part 3: Intent → Options Decision Rules

These are the core tuning rules. Apply the matching block(s) for each panel.

---

### KPI Panel — High-Frequency Metric (volume, trend, availability)

**Conditions:** `splunk.singlevalue` + query uses `| timechart` + metric is continuous/frequent

```
sparklineDisplay: "below"            ← show trend history
showSparklineAreaGraph: true         ← fill gives visual weight
trendDisplay: "percent"              ← percent change is more intuitive than absolute
numberPrecision: 0                   ← integers for counts; 1-2 for ratios
useThousandSeparators: true          ← always for large numbers
underLabel: "<context>"              ← describe what the number represents
```

**Trend direction rule:**
- Volume/throughput/success: trendDisplay up = good → use `status.healthy`/`status.critical` for trend colors (handled by Theme Builder, but note intent here)
- Error/latency: trendDisplay up = bad → reverse the color logic

---

### KPI Panel — Sparse/Intermittent Metric (errors, failures, alerts)

**Conditions:** `splunk.singlevalue` + metric fires rarely (errors, critical alerts, exceptions)

```
sparklineDisplay: "off"              ← timechart often shows 0 for last bucket; no sparkline
trendDisplay: "off"                  ← trend on sparse events is misleading
numberPrecision: 0                   ← always integer
useThousandSeparators: true
underLabel: "Total <metric> in window"   ← clarify it's cumulative, not current
```

**Why:** For events that occur 0-N times per window, the last timechart bucket is almost always
0 (the current partial bucket). `| stats count` returns the actual total. A sparkline on a
sparse metric shows a flat line ending in 0, which looks broken.

---

### KPI Panel — Performance Metric (latency, duration, percentile)

**Conditions:** `splunk.singlevalue` + metric is avg/perc95/perc99 + measured in time units

```
sparklineDisplay: "below"            ← trend matters for latency
showSparklineAreaGraph: false        ← area fill is distracting for latency (not about volume)
trendDisplay: "absolute"             ← "+15ms" is more actionable than "+3%"
numberPrecision: 1                   ← one decimal for ms/s values
unit: "ms"  (or "s", "req/s", etc.) ← always include the unit
unitPosition: "after"
underLabel: "avg response time"      ← or p95, p99 — state the aggregation
```

---

### Single-Series Time Chart (trend, activity, volume over time)

**Conditions:** `splunk.line` or `splunk.area` + single series + `| timechart`

```
legendDisplay: "off"                 ← single series needs no legend
nullValueDisplay: "zero"             ← for counts; use "gaps" for sampled metrics
yAxisTitleText: "<metric name>"      ← always label the Y axis
xAxisTitleVisibility: "hide"         ← time is self-evident on x-axis
showDataLabels: "off"                ← data labels clutter time series
stackMode: "none"
```

**For area charts specifically:**
```
areaOpacity: 0.3                     ← subtle fill; full opacity looks heavy
```

**Null handling rule:**
- Counts from event data: `nullValueDisplay: "zero"` (no events = 0 is correct)
- Sampled metrics / agent heartbeats: `nullValueDisplay: "gaps"` (gap = missing data, not zero)
- Interpolated metrics: `nullValueDisplay: "connect"` (smooth over brief outages)

---

### Multi-Series Time Chart (trend split by category)

**Conditions:** `splunk.line`, `splunk.area`, or `splunk.column` + multiple series + `| timechart ... by field`

```
legendDisplay: "right"               ← right legend for 3-8 series
legendMode: "standard"
nullValueDisplay: "zero"             ← or "gaps" per null handling rule above
stackMode: "none"                    ← for line charts (stacking obscures individual trends)
showDataLabels: "off"
yAxisTitleText: "<metric>"
xAxisTitleVisibility: "hide"
```

**When to use stacked area:**
- If the viz type is `splunk.area` and the intent is showing how a total is composed over time →
  use `stackMode: "stacked"` (absolute totals visible)
- If proportional composition matters more than absolute values →
  use `stackMode: "stacked100"` (percent of total at each time bucket)
- Never use `stackMode: "stacked"` on `splunk.line` — lines merge into one and individual
  series become indistinguishable

**Legend placement rule:**
- 1 series: `legendDisplay: "off"`
- 2-5 series: `legendDisplay: "right"`
- 6-12 series: `legendDisplay: "bottom"` (right legend gets too tall)
- 13+ series: Consider if this many series are readable; flag to user. Use `"bottom"`.

---

### Ranking / Comparison Chart (top N by some metric)

**Conditions:** `splunk.column` or `splunk.bar` + `| stats count by field` + no `_time`

```
legendDisplay: "off"                 ← single metric needs no legend
showDataLabels: "all"                ← exact values matter when comparing bars
stackMode: "none"
xAxisTitleVisibility: "hide"         ← field name from query is obvious
yAxisTitleText: "<metric>"           ← label the value axis
```

**Orientation rule:**
- ≤ 8 categories with short names: `splunk.column` (vertical)
- > 8 categories OR long category names (hostnames, component paths): `splunk.bar` (horizontal,
  labels don't crowd)

**Sort rule:** Data should come pre-sorted from SPL (`| sort -count`). If the query uses `| top`,
results are already sorted. The viz itself does not need a sort option set — rely on SPL sort.

**Column width:** For few categories (2-4), bars look thin at default width. The schema does not
expose `columnWidth` directly as a simple option — accept the default.

---

### Stacked Categorical Chart (breakdown over time by category)

**Conditions:** `splunk.column` or `splunk.area` + multiple categories + intent is proportion

```
stackMode: "stacked100"              ← PREFERRED for proportional view; shows % of total
legendDisplay: "right"
showDataLabels: "off"                ← too noisy on stacked charts
```

**When to use `stacked` vs `stacked100`:**
- Use `stacked` (absolute): when the total matters AND the individual contributions matter.
  Example: total event volume broken down by sourcetype — both the total and the mix are useful.
- Use `stacked100` (percentage): when the PROPORTION matters more than the absolute values.
  Example: events by log level — you care that ERROR is 5% of traffic, not that it's 200 events.
- **Never use `stacked` when one category dominates** (e.g., INFO is 97% of events): minority
  categories become invisible slivers. Switch to `stacked100` to show the composition.

---

### Pie / Donut Chart

**Conditions:** `splunk.pie` + `| stats count by field` or `| top field`

```
labelDisplay: "valuesAndPercentage"  ← both absolute and relative context
showDonutHole: true                  ← donut is cleaner than filled pie
collapseThreshold: 2                 ← collapse slices < 2% into "Other"
collapseLabel: "Other"
legendDisplay: "right"
```

**When NOT to use pie:**
- More than 6-7 categories: slices become unreadable. Use `splunk.bar` instead.
- When ranking matters: bar charts communicate order better than adjacent pie slices.
- When comparing across time: pie has no time axis. Use stacked area.

**Donut rule:** Always use `showDonutHole: true`. The center hole:
1. Allows a total label in the center (compositionally)
2. Reduces visual weight
3. Is standard in modern dashboards

---

### Table (detail view, event list, drilldown source)

**Conditions:** `splunk.table`

```
count: 20                            ← default 10 is often too few; 20 is comfortable
showRowNumbers: true                 ← helps users reference rows in conversation/screenshots
drilldown: "row"                     ← unless this table is purely informational
fontSize: "medium"                   ← default; use "small" only if many columns
```

**drilldown rule:**
- Has `eventHandlers` in the JSON → `drilldown: "row"` (already wired)
- No event handlers but table shows entities (hosts, users, components) → `drilldown: "row"` (prepare for future drilldown)
- Aggregation summary table with no entity meaning → `drilldown: "none"`

**Column format rule:** Apply number formatting to any column that contains counts or metrics:
```json
"columnFormat": {
    "count": {
        "data": "> table | seriesByName(\"count\") | formatByType(countFormatConfig)"
    }
},
"context": {
    "countFormatConfig": { "number": { "thousandSeparated": true } }
}
```
Apply to: columns named `count`, `events`, `total`, `errors`, any numeric metric column.

**Table header styling:** Always apply `tableFormat` with a dark header background to visually
separate header from data rows:
```json
"tableFormat": {
    "headerBackgroundColor": "#1a1c20",
    "headerColor": "#ffffff"
}
```

---

### Scatter Chart

**Conditions:** `splunk.scatter` + two continuous metrics on X and Y

```
xAxisTitleText: "<x metric name>"    ← REQUIRED — scatter without axis labels is unreadable
yAxisTitleText: "<y metric name>"    ← REQUIRED
xAxisTitleVisibility: "show"
yAxisTitleVisibility: "show"
legendDisplay: "off"                 ← if no color grouping; "right" if split by field
showDataLabels: "off"                ← almost always too noisy on scatter
```

**Critical rule:** A scatter chart without both axis labels is meaningless. If the Builder
omitted axis labels, infer them from the SPL field names in the data source query.

---

### Gauge Charts (fillergauge, markergauge, singlevalueradial)

**Conditions:** Any gauge type + single numeric metric

These panels are **useless without range configuration**. Always set:
```json
"context": {
    "gaugeColorEditorConfig": [
        { "value": "#118832", "to": <warn_threshold> },
        { "value": "#CBA700", "from": <warn_threshold>, "to": <critical_threshold> },
        { "value": "#D41F1F", "from": <critical_threshold> }
    ]
}
```

If no threshold values can be inferred from context, use these defaults and add a comment:
- `warn_threshold`: 70% of expected max
- `critical_threshold`: 90% of expected max

**Inferring thresholds from context:**
- Title mentions "CPU" → warn: 70, critical: 90
- Title mentions "memory" / "disk" → warn: 80, critical: 95
- Title mentions "error rate" → warn: 5, critical: 20
- Title mentions "availability" → reversed: warn: 95, critical: 99 (lower is worse)

---

## Part 4: Axis Configuration Rules

### Y-axis scale: linear vs. log

Use **log scale** (`yAxisScale: "log"`) when:
- Values span orders of magnitude (e.g., 1 to 10,000,000)
- The data includes both very small and very large values that would compress on a linear scale
- Common in: exception counts, network packet sizes, request duration distributions

Use **linear scale** (default) for everything else, especially:
- Counts and event volumes
- Percentages (0-100)
- Averages and percentiles with small range

### Y-axis min/max

- Default (`"auto"`): almost always correct for time series
- Set explicit min/max when:
  - Showing a percentage: `yAxisMinValue: 0`, `yAxisMaxValue: 100`
  - Comparing multiple charts that should share the same scale
  - Preventing misleading zoom on small variations (e.g., a tiny dip looks catastrophic)

### Axis title visibility

| Axis | When to show title | When to hide |
|------|--------------------|--------------|
| X (time) | Never — time is self-evident | Always hide for `| timechart` |
| X (categories) | Rarely — category names label themselves | Hide if field name is obvious |
| X (scatter) | Always — scatter X axis needs a label | Never hide on scatter |
| Y | Almost always — what is the unit? | Hide only if unit is in panel title |
| Y (scatter) | Always — scatter Y axis needs a label | Never hide on scatter |

---

## Part 5: Legend Configuration Rules

| Series count | Placement | Mode |
|---|---|---|
| 1 | `"off"` | — |
| 2–5 | `"right"` | `"standard"` |
| 6–12 | `"bottom"` | `"standard"` |
| 13+ | `"bottom"` | `"standard"` (and flag to user) |
| Status values (ERROR/WARN/INFO) | `"right"` | `"standard"` |
| Showing percentage comparison | `"right"` | `"seriesCompare"` |

**seriesCompare mode:** When the user's intent is to compare relative contributions of each
series (e.g., "what % of traffic is errors vs warnings?"), `legendMode: "seriesCompare"` adds
percentage annotations to the legend entries. Use it for `stacked100` charts where proportion
is the point.

---

## Part 6: Data Label Rules

Data labels add annotation text to each data point or bar. Rules:

| Situation | Setting | Reason |
|-----------|---------|--------|
| Time series (line, area) | `showDataLabels: "off"` | Too noisy; trend is visible from shape |
| Bar/column ranking chart | `showDataLabels: "all"` | Exact values matter for comparison |
| Stacked 100% chart | `showDataLabels: "off"` | Percentages shown in legend or tooltip |
| Stacked absolute chart (< 5 series) | `showDataLabels: "off"` | Labels overlap in stacked bars |
| Highlighting only the extreme values | `showDataLabels: "minmax"` | Draws attention to peaks/troughs |
| Single-value KPI | N/A — singlevalue shows value as headline | |

---

## Part 7: Null Value Handling

The `nullValueDisplay` option controls how missing data points appear in time series.

| Scenario | Setting | Reasoning |
|----------|---------|-----------|
| Event counts (errors, requests) — absolute stack or single series | `"zero"` | No events = count is 0; gap would imply missing data |
| Event counts — **stacked100** | `"gaps"` | **CRITICAL**: `stacked100` divides each value by the bucket total. When all series are 0 (total = 0), `0 ÷ 0 = NULL` — the chart renders NULL labels and misaligns. Use `"gaps"` so empty buckets are skipped entirely. |
| Agent/heartbeat metrics | `"gaps"` | Missing poll = gap; zero would be misleading (agent might be down) |
| Infrastructure metrics (CPU, memory) | `"connect"` | Brief gaps should be smoothed over |
| SLA / availability metrics | `"gaps"` | Missing reading should be visible, not hidden |
| Financial / business metrics | `"gaps"` | Missing data should be explicit, not zero-filled |

**Rule: `stackMode: "stacked100"` always requires `nullValueDisplay: "gaps"`** — regardless of the metric type. The zero-fill rule only applies to absolute stacking and single-series charts.

---

## Part 8: Number Formatting Rules

For `splunk.singlevalue` panels:

| Value type | `numberPrecision` | `unit` | `unitPosition` |
|---|---|---|---|
| Event/request count | 0 | (none or "events") | "after" |
| Percentage | 1 | "%" | "after" |
| Milliseconds | 0 (< 1000ms) / 1 (< 10s) | "ms" or "s" | "after" |
| Bytes/MB/GB | 1 | "MB" or "GB" | "after" |
| Currency | 2 | "$" | "before" |
| Rate (req/s) | 1 | "req/s" | "after" |
| Score / ratio | 2 | (context-specific) | "after" |

Always set `useThousandSeparators: true` for any value that could exceed 999.

---

## Part 9: Single Value Label Rules

Every `splunk.singlevalue` panel MUST have an `underLabel`. The underLabel is what makes the
headline number interpretable without reading the panel title.

| Panel title | Good underLabel |
|---|---|
| "Total Events" | "events in selected window" |
| "Error Count" | "total ERROR + FATAL in window" |
| "Avg Response Time" | "avg response time (p50)" |
| "Active Sessions" | "sessions in last 5m" |
| "Error Rate" | "% of total events" |
| "Disk Usage" | "used / total capacity" |

**beforeLabel and afterLabel:**
- `beforeLabel`: currency symbols, "~", ">" (approximately, at least)
- `afterLabel`: units that belong on the same line as the number, or status strings
- Keep both short (< 10 chars) — they appear inline with the main number

---

## Part 10: Semantic Inference from SPL Fields

When the title is ambiguous, look at the field names in the query to infer intent:

| Field name pattern | Inferred semantic | Options to set |
|---|---|---|
| `log_level`, `severity`, `level` | Status/severity breakdown | `seriesColorsByField` with status colors |
| `host`, `server`, `instance` | Infrastructure comparison | sort descending, data labels |
| `user`, `username`, `account` | User activity | table drilldown |
| `status_code`, `http_status` | Success/error rates | threshold coloring |
| `duration`, `latency`, `response_time` | Performance | log scale if range > 100x |
| `bytes`, `size`, `length` | Volume/capacity | thousand separator, unit |
| `count`, `total`, `sum` | Aggregate metric | thousand separator |
| `rate`, `per_second`, `throughput` | Rate metric | 1 decimal, unit label |
| `percent`, `pct`, `ratio` | Proportion | 1 decimal, `%` unit |

---

## Part 11: Panel Size Heuristics

These are hints for the Viz Tuner to flag when a panel's layout dimensions seem wrong for its
content type. Do not change layout — report to user.

| Content | Minimum recommended size |
|---|---|
| KPI singlevalue (no sparkline) | 2×2 grid units |
| KPI singlevalue (with sparkline) | 3×2 or 4×2 grid units |
| Time series (1 series) | 6×3 or wider |
| Time series (multi-series + legend) | 8×3 or wider |
| Bar chart (top 10) | 5×4 or taller |
| Table (20 rows) | 6×5 or larger |
| Pie/donut | 4×4 (equal aspect helps) |
| Gauge | 3×3 minimum |

---

## Part 12: Anti-Patterns the Tuner Must Correct

These represent known mistakes. Fix these automatically without prompting the user.

| Anti-pattern | Correct behavior |
|---|---|
| `splunk.singlevalue` with `sparklineDisplay: "below"` but no `showSparklineAreaGraph` set | Set `showSparklineAreaGraph: true` |
| `splunk.singlevalue` with `trendDisplay` set but no `underLabel` | Add a descriptive `underLabel` |
| `splunk.line` with multi-series and `legendDisplay: "off"` | Set `legendDisplay: "right"` |
| `splunk.column` or `splunk.bar` with `stackMode: "stacked"` and one dominant series | Change to `stackMode: "stacked100"` |
| `splunk.scatter` with no `xAxisTitleText` or `yAxisTitleText` | Infer axis titles from SPL field names |
| `splunk.pie` with no `collapseThreshold` | Set `collapseThreshold: 2` |
| `splunk.pie` with `showDonutHole: false` or not set | Set `showDonutHole: true` |
| `splunk.table` with `count: 10` | Increase to `count: 20` |
| `splunk.table` with no `tableFormat` header styling | Add `tableFormat` with dark header |
| Any gauge type with no `context` range config | Flag as CRITICAL — gauge is unreadable without ranges |
| `useThousandSeparators` absent on singlevalue with large counts | Set `useThousandSeparators: true` |
| `numberPrecision` absent on singlevalue | Infer from value type and set explicitly |
| Area chart with `areaOpacity` not set | Set `areaOpacity: 0.3` |
| Time series with `xAxisTitleVisibility: "show"` | Set to `"hide"` — time is self-evident |

---

## Part 13: Panel Context Signals Cheat Sheet

Quick reference for common Splunk operational monitoring panel types:

| Panel title pattern | Recommended viz type | Key options |
|---|---|---|
| "X Count" / "Total X" | `splunk.singlevalue` | `numberPrecision: 0`, `useThousandSeparators: true` |
| "X Over Time" / "X Trend" | `splunk.line` or `splunk.area` | `nullValueDisplay`, `legendDisplay` |
| "X by Y" (time-based) | `splunk.area` or `splunk.column` | `stackMode`, `legendDisplay: "right"` |
| "Top X by Y" (ranking) | `splunk.bar` (horizontal) | `showDataLabels: "all"`, `legendDisplay: "off"` |
| "X Rate" / "X %" | `splunk.singlevalue` | `unit: "%"`, `numberPrecision: 1` |
| "X Distribution" | `splunk.column` | `showDataLabels: "off"`, log scale if wide range |
| "X vs Y" (correlation) | `splunk.scatter` | Both axis labels required |
| "X Details" / "X List" | `splunk.table` | `drilldown: "row"`, column formats |
| "X Health" / "X Status" | `splunk.singlevalue` | Threshold ranges required |
| "X Breakdown" / "X Share" | `splunk.pie` | `showDonutHole: true`, `collapseThreshold: 2` |
| "X vs Target" / "X Goal" | `splunk.fillergauge` | Range values required |
| "Hourly X" / "Daily X Pattern" | `splunk.punchcard` | Minimal options |

---

## Part 14: Additional Semantic Comprehension Sources

The following data visualization principles are encoded in the rules above. Reference these
when the guide's rules are ambiguous:

**Perceptual accuracy hierarchy** (Cleveland & McGill, 1984): Position along a common scale
(bar/line) is perceived more accurately than angle (pie) or area (bubble). Prefer bars over
pies for any comparison where ranking or magnitude matters.

**Pre-attentive attributes**: Color, size, and position are processed before conscious
attention. Use them to highlight the most important information: threshold colors on KPIs,
bars sorted to put the outlier first, KPIs at the top of the dashboard.

**Data-ink ratio** (Tufte): Remove non-data ink. Gridlines, axis titles for obvious axes,
legends for single series — all of these reduce clarity when unnecessary. The rules in
Parts 4-7 reflect this principle.

**Gestalt proximity**: Panels that share a common purpose should be near each other.
KPIs in a row at the top; breakdown charts together; detail tables at the bottom.
The Viz Tuner does not control layout, but tab structure communicates this grouping.

**Sparse vs. dense events**: High-frequency continuous metrics (CPU, request rate) suit
sparklines and trend arrows. Rare-event metrics (critical alerts, exceptions) suit totals
without sparklines — the last timechart bucket is almost always 0 for sparse events, making
sparklines on such panels actively misleading.

**Stacking dominance**: When one category holds 90%+ of values, stacked absolute charts make
the minority categories invisible. Percentage stacking (`stacked100`) is the correct tool
when the question is "what is the composition?" not "how big is the total?"

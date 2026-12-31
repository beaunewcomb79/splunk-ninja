# Dashboard Studio JSON Schema Reference

Target: Splunk 10.0.1 with Dashboard Studio v1.20.5

---

## XML Deployment Envelope

Every Dashboard Studio dashboard is stored as XML. The JSON definition goes inside a CDATA block:

```xml
<dashboard version="2" theme="dark">
    <label>Dashboard Title</label>
    <description>Optional description</description>
    <definition><![CDATA[
{
    "dataSources": { ... },
    "visualizations": { ... },
    "inputs": { ... },
    "defaults": { ... },
    "layout": { ... },
    "title": "Dashboard Title",
    "description": "Optional description"
}
    ]]></definition>
</dashboard>
```

- `theme` can be `"dark"` or `"light"` (default to `"dark"`)
- The JSON inside CDATA must be valid — no trailing commas, proper quoting

---

## Top-Level JSON Schema

Every dashboard definition has these keys:

```json
{
    "dataSources": {},
    "visualizations": {},
    "inputs": {},
    "defaults": {},
    "layout": {},
    "title": "",
    "description": ""
}
```

### Mandatory defaults pattern

Every dashboard MUST include the global time range binding in `defaults`:

```json
"defaults": {
    "dataSources": {
        "ds.search": {
            "options": {
                "queryParameters": {
                    "latest": "$global_time.latest$",
                    "earliest": "$global_time.earliest$"
                }
            }
        }
    }
}
```

This allows the global time picker to control all searches.

### Common Mistakes to Avoid

**`mstats` — never put `_time` in the BY clause.** When `span=` is specified, `mstats` automatically groups by time and includes `_time` in the output. Explicitly listing `_time` in `BY` causes "Specify the span argument to group events by time" on Splunk 9.4.x. Place `span` after the BY fields:
```spl
-- CORRECT — no _time in BY, span after fields
| mstats sum(s3data.bytes) as bytes WHERE index=aws_metrics BY group, region span=1h

-- WRONG — _time in BY clause (fails on 9.4.x)
| mstats span=1h sum(s3data.bytes) as bytes WHERE index=aws_metrics BY _time, group, region

-- WRONG — _time in BY even with span at end
| mstats sum(s3data.bytes) as bytes WHERE index=aws_metrics BY _time, group span=1h
```

**Always escape `&` as `&amp;` in XML envelope `<label>` and `<description>` tags** — the title and description live outside the CDATA block and must be valid XML. An unescaped `&` causes Splunk to silently fail to parse the entire file, resulting in a 404 when the dashboard is clicked. The JSON inside `<![CDATA[...]]>` does not need escaping.

```xml
<!-- WRONG — invalid XML, Splunk returns 404 -->
<label>Errors & Latency Monitor</label>

<!-- CORRECT -->
<label>Errors &amp; Latency Monitor</label>
```

When building the XML envelope programmatically, always apply `title.replace('&', '&amp;')` to the label and description before inserting them.

**Never use `viz.tab` as a visualization type** — tabs are defined in `layout.tabs`, not as visualizations:
```json
// WRONG — viz.tab does not exist
"viz_tab": { "type": "viz.tab", "title": "Overview" }

// CORRECT — tabs go in layout
"layout": {
    "tabs": { "items": [{ "label": "Overview", "layoutId": "layout_overview" }] },
    "layoutDefinitions": { "layout_overview": { "type": "grid", "structure": [...] } }
}
```

**Never use custom token handlers in defaults** — use `| where` clauses in SPL instead:
```json
// WRONG — custom token handlers cause validation errors
"defaults": { "tokens": { "filter": { "from": "token", "handler": { ... } } } }
```
```spl
// CORRECT — filter with where clause (allows "All" option via wildcard)
index=main
| where (user="$user_tok$" OR "$user_tok$"="*")
| stats count by user
```

**Never use `encoding` blocks on inputs** — use the `context` DSL pattern for dynamic dropdowns (see Input Types section).

**Every visualization defined in `visualizations` MUST appear in at least one `layout.layoutDefinitions[*].structure[*]` entry.** Same rule for inputs — every input must be in a layout's `structure` or in `layout.globalInputs`. Splunk Dashboard Studio's editor reports `Error: Visualization "<viz_id>" is not present in any Layout Structure` for any orphan, and refuses to render the dashboard cleanly. If a panel is no longer needed (leftover from a refactor, deleted KPI, removed card background), DELETE its `visualizations`/`inputs` entry — do not leave dangling definitions:

```json
// WRONG — viz_orphan exists but is never placed in the layout
"visualizations": {
    "viz_kpi": { "type": "splunk.singlevalue", "dataSources": { "primary": "ds_x" } },
    "viz_orphan": { "type": "splunk.rectangle", "options": { "fillColor": "#1a1c20" } }
},
"layout": {
    "layoutDefinitions": {
        "layout_1": {
            "type": "grid",
            "structure": [
                { "item": "viz_kpi", "type": "block", "position": { "x": 0, "y": 0, "w": 360, "h": 200 } }
                // viz_orphan is missing → editor error
            ]
        }
    }
}

// CORRECT — either reference viz_orphan in structure OR remove its definition
```

---

## Data Sources

### ds.search — SPL Query

```json
"ds_mySearch": {
    "type": "ds.search",
    "options": {
        "query": "index=main sourcetype=access_combined | stats count by status",
        "queryParameters": {
            "earliest": "-24h@h",
            "latest": "now"
        }
    },
    "name": "My Search"
}
```

Key options:
- `query` — The SPL search string
- `queryParameters.earliest` / `queryParameters.latest` — Time range (overrides defaults)
- `refresh` — Auto-refresh interval: `"30s"`, `"1m"`, `"5m"`, etc.
- `refreshType` — `"delay"` (after completion) or `"interval"` (fixed)

### ds.chain — Post-Process Search

Chains from an existing data source for additional processing:

```json
"ds_chain1": {
    "type": "ds.chain",
    "options": {
        "extend": "ds_baseSearch",
        "query": "| where count > 100"
    },
    "name": "Filtered Results"
}
```

- `extend` — The ID of the parent data source
- Chains can chain from other chains
- Use base+chain pattern to avoid repeating expensive searches

### ds.savedSearch — Saved Search Reference

```json
"ds_saved": {
    "type": "ds.savedSearch",
    "options": {
        "ref": "My Saved Search Name",
        "app": "search"
    },
    "name": "Saved Search"
}
```

### ID Naming Convention

- Data sources: `ds_` prefix (e.g., `ds_events`, `ds_hostCount`)
- Visualizations: `viz_` prefix (e.g., `viz_chart1`, `viz_kpiTotal`)
- Inputs: `input_` prefix (e.g., `input_host`, `input_timerange`)

### `name` Field Charset

Every data source may include an optional `name` field — the human-readable label shown in the Dashboard Studio editor's data source picker. Unlike the `ds_*` ID key (which is internal), the `name` value is parsed by Splunk Web and must match the character class `[A-Za-z0-9 _.-]+`.

| Good | Bad — rejected by Studio editor |
|---|---|
| `"Events over time"` | `"Events \| timechart"` (pipe) |
| `"Host list"` | `"host_list (from csv)"` (parens) |
| `"Error rate 24h"` | `"errors/min"` (slash) |

Splunk Web throws a modal error on dashboard open when any `name` value contains `:`, `|`, `()`, `/`, `?`, `*`, quotes, `#`, `&`, or similar punctuation. The validator (`scripts/validate-dashboard.py`) enforces this rule at build time. This rule applies to **data source `name` fields only** — visualization and input `title` fields have different rules.

---

## Visualization Types

### splunk.singlevalue

Displays a single metric with optional trend and sparkline.

```json
"viz_totalEvents": {
    "type": "splunk.singlevalue",
    "dataSources": { "primary": "ds_total" },
    "title": "Total Events",
    "options": {
        "unit": "events",
        "unitPosition": "after",
        "numberPrecision": 0,
        "trendDisplay": "percent",
        "sparklineDisplay": "below",
        "showSparklineAreaGraph": true,
        "majorFontSize": 48,
        "underLabel": "Last 24h"
    }
}
```

Key options:
- `unit` — Unit label string
- `unitPosition` — `"before"` or `"after"`
- `numberPrecision` — Decimal places (0 for integers)
- `trendDisplay` — `"percent"`, `"absolute"`, or `"off"`
- `sparklineDisplay` — `"off"`, `"below"`, or `"on"`
- `showSparklineAreaGraph` — Boolean, fills area under sparkline
- `sparklineStrokeColor` — Color string or DSL expression
- `majorFontSize` — Font size for the main number
- `majorColor` — Color string or DSL expression
- `trendColor` — Color string or DSL expression
- `backgroundColor` — Color string or DSL expression
- `underLabel` — Text shown under the main value

Best SPL patterns:
- `| stats count` → single value
- `| timechart span=5m count` → single value with sparkline and trend

### splunk.singlevalueradial

Radial gauge showing progress toward a goal.

```json
"viz_radial": {
    "type": "splunk.singlevalueradial",
    "dataSources": { "primary": "ds_metric" },
    "options": {
        "majorColor": "> majorValue | rangeValue(majorColorEditorConfig)"
    },
    "context": {
        "majorColorEditorConfig": [
            { "value": "#D41F1F", "to": 30 },
            { "value": "#CBA700", "from": 30, "to": 70 },
            { "value": "#118832", "from": 70 }
        ]
    }
}
```

### splunk.singlevalueicon

Single value with icon indicator (absolute layout only).

```json
"viz_icon": {
    "type": "splunk.singlevalueicon",
    "dataSources": { "primary": "ds_metric" },
    "options": {
        "icon": "activity",
        "iconColor": "> majorValue | rangeValue(iconColorEditorConfig)",
        "showValue": false
    },
    "context": {
        "iconColorEditorConfig": [
            { "to": 50, "value": "#D41F1F" },
            { "from": 50, "value": "#118832" }
        ]
    }
}
```

### splunk.line

```json
"viz_trend": {
    "type": "splunk.line",
    "dataSources": { "primary": "ds_timechart" },
    "title": "Events Over Time",
    "options": {
        "seriesColors": ["#5C33FF", "#FF5733", "#33FF57"],
        "legendDisplay": "right",
        "xAxisTitleVisibility": "show",
        "yAxisTitleVisibility": "show",
        "stackMode": "none"
    }
}
```

Key options:
- `seriesColors` — Array of hex color strings
- `legendDisplay` — `"right"`, `"bottom"`, `"top"`, `"left"`, `"off"`
- `xAxisTitleVisibility` / `yAxisTitleVisibility` — `"show"` or `"hide"`
- `stackMode` — `"none"`, `"stacked"`, `"stacked100"`
- `xAxisTitleText` / `yAxisTitleText` — Custom axis labels
- `showDataLabels` — `"all"`, `"minmax"`, `"off"`

### splunk.area

Same options as `splunk.line`, plus:
- `areaOpacity` — 0 to 1 (default ~0.3)

### splunk.column

Vertical bar chart.

```json
"viz_bar": {
    "type": "splunk.column",
    "dataSources": { "primary": "ds_stats" },
    "title": "Events by Host",
    "options": {
        "seriesColors": ["#5C33FF", "#FF5733"],
        "stackMode": "stacked",
        "legendDisplay": "bottom"
    }
}
```

### splunk.bar

Horizontal bar chart. Same options as `splunk.column`.

### splunk.pie

```json
"viz_pie": {
    "type": "splunk.pie",
    "dataSources": { "primary": "ds_breakdown" },
    "title": "Events by Source",
    "options": {
        "labelDisplay": "valuesAndPercentage",
        "showDonutHole": true,
        "seriesColors": ["#5C33FF", "#FF5733", "#33FF57"]
    }
}
```

Key options:
- `labelDisplay` — `"values"`, `"percentage"`, `"valuesAndPercentage"`, `"off"`
- `showDonutHole` — Boolean
- `collapseThreshold` — Percentage below which slices are collapsed
- `collapseLabel` — Label for collapsed slices

### splunk.table

```json
"viz_table": {
    "type": "splunk.table",
    "dataSources": { "primary": "ds_results" },
    "title": "Event Details",
    "options": {
        "count": 20,
        "showRowNumbers": true,
        "drilldown": "row",
        "columnFormat": {
            "count": {
                "data": "> table | seriesByName(\"count\") | formatByType(countFormatConfig)"
            }
        },
        "tableFormat": {
            "headerBackgroundColor": "#1a1c20",
            "rowBackgroundColors": "> table | seriesByIndex(0) | pick(rowBackgroundColorConfig)",
            "headerColor": "#ffffff",
            "rowColors": "> table | seriesByIndex(0) | pick(rowColorConfig)"
        }
    },
    "context": {
        "countFormatConfig": {
            "number": {
                "thousandSeparated": true,
                "unitPosition": "after",
                "unit": "events"
            }
        }
    }
}
```

Key options:
- `count` — Rows per page
- `showRowNumbers` — Boolean
- `drilldown` — `"row"`, `"cell"`, `"none"`
- `columnFormat` — Per-column formatting using DSL
- `tableFormat` — Header and row styling
- `fontSize` — `"small"`, `"medium"`, `"large"`

Column format patterns:
- Number formatting: `"data": "> table | seriesByName(\"colName\") | formatByType(configName)"`
- Time formatting: `"time": { "format": "MM-DD-YYYY [at] hh:mm A" }`

### splunk.scatter

Scatter chart. Same axis and color options as line chart.

### splunk.bubble

Bubble chart. Same options plus:
- `bubbleMinSize` / `bubbleMaxSize` — Pixel size range

### splunk.punchcard

Time-based pattern visualization. Options:
- `punchColor` — Hex color string
- `punchMinSize` / `punchMaxSize` — Size range

### splunk.fillergauge

```json
"viz_gauge": {
    "type": "splunk.fillergauge",
    "dataSources": { "primary": "ds_metric" },
    "options": {
        "orientation": "horizontal"
    }
}
```

### splunk.markergauge

Same as fillergauge but with marker indicator.

### splunk.map

Choropleth/marker map visualization.

### splunk.choropleth.svg

SVG-based choropleth for custom images/maps.

### splunk.linkgraph

```json
"viz_graph": {
    "type": "splunk.linkgraph",
    "dataSources": { "primary": "ds_graph" },
    "options": {
        "nodeWidth": 120,
        "showValueCounts": true
    }
}
```

### splunk.sankey

Sankey flow diagram.

### splunk.parallelcoordinates

Parallel coordinates visualization.

### splunk.markdown

```json
"viz_header": {
    "type": "splunk.markdown",
    "options": {
        "markdown": "## Section Header\nDescription text here.",
        "textColor": "#ffffff"
    }
}
```

### splunk.image

```json
"viz_logo": {
    "type": "splunk.image",
    "options": {
        "src": "/static/app/search/logo.png"
    }
}
```

### splunk.rectangle

```json
"viz_bg": {
    "type": "splunk.rectangle",
    "options": {
        "fillColor": "#1a1c20",
        "strokeColor": "#333",
        "strokeWidth": 1,
        "rx": 8,
        "ry": 8
    }
}
```

**Trend-driven status indicator pattern** — when a rectangle is positioned next to a `splunk.singlevalue` to act as a "trend traffic light" (red if the metric is worsening, green if flat or improving), drive its color from the **same series and the same `delta(-2)` formula** the singlevalue uses for its own `trendValue`, NOT from a different chained data source's last value:

```json
"viz_trendIndicator": {
    "type": "splunk.rectangle",
    "dataSources": { "primary": "ds_metricSeries" },          // SAME ds as the paired singlevalue
    "context": {
        "fillDataValue": "> primary | seriesByName('Incident Count') | delta(-2)",
        "fillColorEditorConfig": [
            { "to": 1, "value": "#118832" },                   // delta < 1 (flat or down) → green
            { "from": 1, "value": "#D41F1F" }                  // delta >= 1 (up = worsening) → red
        ]
    },
    "options": {
        "fillColor": "> fillDataValue | rangeValue(fillColorEditorConfig)"
    }
}
```

INCORRECT — colors by raw magnitude of the last point, which has no relationship to whether the singlevalue trended up or down:

```json
"context": {
    "fillDataValue": "> primary | seriesByType(\"number\") | lastPoint()",
    "fillColorEditorConfig": [
        { "to": 1, "value": "#088F44" },
        { "from": 1, "to": 2, "value": "#C3CC33" },
        { "from": 2, "to": 3, "value": "#FFA857" },
        { "from": 3, "value": "#FE3A3A" }
    ]
}
```

For "good direction = up" metrics (uptime, MFA-enabled %, patch coverage), invert: `{to: 0, green: red}, {from: 0, value: green}`.

### splunk.ellipse

Same options as rectangle (minus rx/ry).

### splunk.icon

Icon visualization with options: `icon`, `color`, `size`.

### abslayout.line

Line connector (absolute layout only):
```json
"viz_line": {
    "type": "abslayout.line",
    "options": {
        "strokeColor": "#ffffff",
        "strokeWidth": 2
    }
}
```

---

## Trellis Layout

Split a single visualization into multiple instances by a field:

```json
"viz_trellis": {
    "type": "splunk.singlevalue",
    "dataSources": { "primary": "ds_byHost" },
    "options": {
        "splitByLayout": "trellis",
        "trellisSplitBy": "host",
        "trellisRowHeight": 90,
        "trellisMinColumnWidth": 120,
        "trellisColumns": 5,
        "trellisPageCount": 10,
        "trellisBackgroundColor": "#000000"
    }
}
```

- `trellisSplitBy` — Field name, `"host"`, or `"aggregations"`
- Works with: singlevalue, singlevalueradial, singlevalueicon, line, area, column, bar, pie

---

## Input Types

### input.dropdown — Static Items

```json
"input_region": {
    "type": "input.dropdown",
    "options": {
        "items": [
            { "label": "All", "value": "*" },
            { "label": "US East", "value": "us-east-1" },
            { "label": "US West", "value": "us-west-2" }
        ],
        "token": "region_tok",
        "defaultValue": "*"
    },
    "title": "Select Region"
}
```

### input.dropdown — Dynamic Items (Search-Powered)

```json
"input_host": {
    "type": "input.dropdown",
    "options": {
        "items": ">frame(label, value) | prepend(formattedStatics) | objects()",
        "token": "host_tok",
        "defaultValue": "*"
    },
    "dataSources": {
        "primary": "ds_hostList"
    },
    "title": "Select Host",
    "context": {
        "formattedConfig": {
            "number": { "prefix": "" }
        },
        "formattedStatics": ">statics | formatByType(formattedConfig)",
        "statics": [["All"], ["*"]],
        "label": ">primary | seriesByName(\"host\") | renameSeries(\"label\") | formatByType(formattedConfig)",
        "value": ">primary | seriesByName(\"host\") | renameSeries(\"value\") | formatByType(formattedConfig)"
    }
}
```

**CRITICAL**: The dynamic input DSL pattern must be followed exactly:
- `statics` uses **columnar format**: `[["label1", "label2"], ["value1", "value2"]]` — first inner array = all labels, second inner array = all values. For a single static option: `[["All"], ["*"]]`. **NEVER** use row format like `[["All", "*"]]` — this breaks the `formattedStatics` pipeline and causes blank dropdowns.
- If only one column is provided (e.g., `[["All"]]`), the label is used as value
- `seriesByName("fieldName")` must reference an actual field from the search results
- The backing data source must return the field used in `seriesByName`

### input.multiselect

Same as dropdown but allows multiple selections. Returns comma-delimited values.

```json
"input_hosts": {
    "type": "input.multiselect",
    "options": {
        "items": [{ "label": "All", "value": "*" }],
        "token": "hosts_tok",
        "defaultValue": "*"
    },
    "dataSources": { "primary": "ds_hostList" },
    "title": "Select Hosts"
}
```

### input.text

```json
"input_search": {
    "type": "input.text",
    "options": {
        "token": "search_tok",
        "defaultValue": "*"
    },
    "title": "Search Term"
}
```

### input.number

```json
"input_limit": {
    "type": "input.number",
    "options": {
        "token": "limit_tok",
        "defaultValue": 10,
        "min": 1,
        "max": 1000
    },
    "title": "Result Limit"
}
```

### input.timerange

```json
"input_time": {
    "type": "input.timerange",
    "options": {
        "token": "local_time",
        "defaultValue": "-24h,now"
    },
    "title": "Time Range"
}
```

### Global Inputs vs Local Inputs

- **Global inputs** appear in the bar above dashboard content (across all tabs)
- Listed in `layout.globalInputs` array by input ID
- **Local inputs** are positioned within a tab's layout structure like any other item

---

## Token System

### Syntax

- Basic: `$token_name$`
- With filter: `$token_name|s$`

### Token Filters

| Filter | Purpose | Use When |
|--------|---------|----------|
| `\|s$` | SPL string escape (quotes values, escapes internal quotes) | In SPL queries — **always use this for string tokens** |
| `\|h$` | HTML entity encoding | Display in markdown |
| `\|u$` | URL encoding | In drilldown URLs |
| `\|n$` | No escaping (number) | Numeric values |

### Token Sources

1. **Inputs** — Set by user interaction with dropdown, text, etc.
2. **Drilldown** — Set by clicking on visualizations (via eventHandlers)
3. **Global time** — `$global_time.earliest$`, `$global_time.latest$`
4. **Local time** — `$local_time.earliest$`, `$local_time.latest$` (from timerange input)

### Using Tokens in SPL

```spl
index=main host=$host_tok|s$ sourcetype=$st_tok|s$
| search status IN ($status_tok|s$)
| timechart span=1h count
```

**CRITICAL — `|s$` already wraps the value in double quotes. Do NOT add literal surrounding quotes.**

| Correct | Wrong | What goes wrong |
|---------|-------|-----------------|
| `host=$tok|s$` | `host="$tok|s$"` | Resolves to `host=""value""` — Splunk parses as empty match + stray token. Returns 0 results even though the data exists. |

This is a silent failure mode — the dashboard renders without errors but every panel shows "No results". The bug is especially insidious because the default `*` value triggers it on first load (`""*""` matches nothing).

**CRITICAL — `|s$` AND dropdown `context.value` DSL together produce double-double quotes.** When a token comes from a dropdown that uses the `context.value` DSL pattern (e.g., `>primary | seriesByName("app") | renameSeries("value") | formatByType(formattedConfig)`), the substituted value arrives pre-wrapped in quotes. Adding `|s$` on top wraps it again, producing `app=""foo""` — same silent zero-result failure as the literal-quote case.

| Correct | Wrong | What goes wrong |
|---------|-------|-----------------|
| `app=$tok_app$` (DSL-driven dropdown token) | `app=$tok_app|s$` | Resolves to `app=""foo""` — empty match + stray token. Every panel shows "No results" on first load. |

**Rule of thumb:**
- Token comes from a `context.value` DSL dropdown → use plain `$tok$` (no `|s$`)
- Token comes from a `text` input, `dropdown` with static `items`, or any source that delivers a raw unquoted string → use `$tok|s$`

When in doubt, test the rendered SPL via MCP — if you see `field=""value""` (double-double quotes) in any panel's resolved query, drop the `|s$`.

### Field-Name Quoting in `eval`, `where`, and Other Expression Contexts

When a field name contains spaces, hyphens, parentheses, or any non-identifier character (e.g., `'Team A - Critical - Open'`, `'Date (d/m/yyyy)'`), it MUST be referenced with **single quotes** inside any eval-expression context.

**Inside an eval expression, double quotes denote a STRING LITERAL — never a field reference.** Splunk silently accepts the syntax but compares/coalesces against the literal name string instead of the field's value, which produces wrong-but-not-erroring behavior.

| Context | Correct (field reference) | Wrong (literal string) | What you actually get |
|---|---|---|---|
| `eval` RHS | `coalesce('X', 0)` | `coalesce("X", 0)` | Returns the literal `"X"` (always non-null, never the field's value) |
| `where isnull(...)` | `where NOT (isnull('X') AND isnull('Y'))` | `where NOT (isnull("X") AND isnull("Y"))` | `isnull(string_literal)` is always FALSE → `NOT (FALSE AND FALSE)` = TRUE for every row → filter is a no-op |
| `if`/`case` predicate | `if('Status'="open", ...)` | `if("Status"="open", ...)` | Compares two string literals, always FALSE |
| `stats`/`streamstats`/`eventstats` function arg | `latest('X')` or `latest("X")` — both work | — | Aggregation positions accept either; the parser disambiguates |

```spl
# WRONG — silent no-op filter; trailing all-null lookup row leaks through, panels show 0
| where NOT (isnull("Team A - Critical - Open") AND isnull("Team B - Critical - Total"))

# CORRECT — single quotes are field references; trailing null/empty rows are filtered out
| where NOT (
    (isnull('Team A - Critical - Open') OR 'Team A - Critical - Open'="") AND
    (isnull('Team B - Critical - Total') OR 'Team B - Critical - Total'="")
)
```

**Defensive numeric coercion order:** `tonumber(coalesce('X', 0))` returns `null` when `'X'` is the empty string (because `coalesce("", 0)` = `""` since empty is non-null, then `tonumber("")` = null). Prefer `coalesce(tonumber('X'), 0)` so empty/whitespace/non-numeric inputs reliably land at 0.

### Token Filtering with "All" Option

When a dropdown includes an "All" (`*`) option, prefer a `| search` filter — it treats `*` as a wildcard natively:

```spl
index=main host=$host_tok|s$ sourcetype=$st_tok|s$
| stats count by host
```

When the user selects "All", `$host_tok$` is `*`, and `host="*"` matches everything. When a specific value is selected, the search filters at the index level (faster than `where`).

**Avoid the legacy `OR "$tok$"="*"` pattern** — `| search field=$tok|s$` does the same thing more concisely and pushes the filter to the index:
```spl
# Old/verbose — avoid:
| where (host="$host_tok$" OR "$host_tok$"="*")
# Modern:
| search host=$host_tok|s$
```

---

## Event Handlers / Drilldown

### Set Token from Click (Dynamic)

When a user clicks a value in a table or chart, set a token:

```json
"eventHandlers": [
    {
        "type": "drilldown.setToken",
        "options": {
            "events": ["any"],
            "key": "value",
            "token": "selected_host"
        }
    }
]
```

- `key` — What to capture: `"value"`, `"row.<fieldname>.value"`
- `token` — Token name to set

### Set Token (Static Value)

Set a fixed value when clicked:

```json
"eventHandlers": [
    {
        "type": "drilldown.setToken",
        "options": {
            "tokens": [
                { "token": "view_mode", "value": "detailed" }
            ]
        }
    }
]
```

### Custom URL Drilldown

Navigate to another page on click:

```json
"eventHandlers": [
    {
        "type": "drilldown.customUrl",
        "options": {
            "url": "/app/search/dashboard_detail?host=$row.host.value|u$",
            "newTab": true
        }
    }
]
```

---

## Layout

### Grid Layout

Auto-snapping layout using pixel coordinates on a 1440px-wide canvas:

```json
"layout": {
    "tabs": {
        "items": [
            { "layoutId": "layout_1", "label": "Overview" }
        ]
    },
    "layoutDefinitions": {
        "layout_1": {
            "type": "grid",
            "options": {},
            "structure": [
                {
                    "item": "viz_kpi1",
                    "type": "block",
                    "position": { "x": 0, "y": 0, "w": 360, "h": 200 }
                },
                {
                    "item": "viz_kpi2",
                    "type": "block",
                    "position": { "x": 360, "y": 0, "w": 360, "h": 200 }
                },
                {
                    "item": "viz_chart",
                    "type": "block",
                    "position": { "x": 0, "y": 200, "w": 720, "h": 400 }
                }
            ]
        }
    },
    "globalInputs": ["input_time", "input_host"]
}
```

Grid layout rules:
- Canvas width is **1440px** (but internally, 1200px content area)
- Use `type: "block"` for visualizations, `type: "input"` for inputs within the layout
- Panels snap to grid and resize to fill empty space
- `position`: `x` (left offset), `y` (top offset), `w` (width), `h` (height)
- **Every visualization in the `visualizations` map must be referenced by at least one `structure[*].item` (across any tab's layout). Every input must be in some `structure` or in `layout.globalInputs`. Orphan viz/inputs trigger the editor error `Visualization "<id>" is not present in any Layout Structure`. When removing a panel, delete its `visualizations`/`inputs` entry — do not leave dangling definitions.**

### Layout Sizing Guidelines

For grid layouts (1440px canvas width):
- Full width: `w: 1200` (content area)
- Half width: `w: 600`
- Third width: `w: 400`
- Quarter width: `w: 300`
- Tab-local input height: `h: 80` minimum (anything smaller causes "Too small to render content" error)
- KPI row height: `h: 150-250`
- Chart height: `h: 300-500`
- Table height: `h: 300-600`

### Absolute Layout

Pixel-perfect positioning with fixed canvas:

```json
"layout_1": {
    "type": "absolute",
    "options": {
        "width": 1920,
        "height": 1080,
        "display": "fit-to-width",
        "backgroundColor": "#171d21"
    },
    "structure": [
        {
            "item": "viz_bg",
            "type": "block",
            "position": { "x": 20, "y": 20, "w": 460, "h": 300 }
        }
    ]
}
```

### Multi-Tab Layout

```json
"layout": {
    "tabs": {
        "items": [
            { "layoutId": "layout_overview", "label": "Overview" },
            { "layoutId": "layout_details", "label": "Details" },
            { "layoutId": "layout_events", "label": "Raw Events" }
        ]
    },
    "layoutDefinitions": {
        "layout_overview": { "type": "grid", "structure": [...] },
        "layout_details": { "type": "grid", "structure": [...] },
        "layout_events": { "type": "grid", "structure": [...] }
    },
    "globalInputs": ["input_time"]
}
```

### Submit Button

Add to layout options to require explicit search submission:

```json
"layout_1": {
    "type": "grid",
    "options": {
        "submitButton": true,
        "submitOnDashboardLoad": true
    },
    "structure": [...]
}
```

---

## Conditional Coloring (Context & DSL)

### Range-Based Coloring

Color changes based on numeric thresholds:

```json
"viz_kpi": {
    "type": "splunk.singlevalue",
    "dataSources": { "primary": "ds_metric" },
    "options": {
        "backgroundColor": "> majorValue | rangeValue(backgroundColorEditorConfig)",
        "majorColor": "> majorValue | rangeValue(majorColorEditorConfig)",
        "trendColor": "> trendValue | rangeValue(trendColorEditorConfig)"
    },
    "context": {
        "backgroundColorEditorConfig": [
            { "value": "#D41F1F", "to": 250 },
            { "value": "#D94E17", "from": 250, "to": 500 },
            { "value": "#CBA700", "from": 500, "to": 750 },
            { "value": "#669922", "from": 750, "to": 1000 },
            { "value": "#118832", "from": 1000 }
        ],
        "majorColorEditorConfig": [
            { "value": "#D41F1F", "to": 250 },
            { "value": "#118832", "from": 250 }
        ],
        "trendColorEditorConfig": [
            { "value": "#9E2520", "to": 0 },
            { "value": "#1C6B2D", "from": 0 }
        ]
    }
}
```

Range config rules:
- `to` — Upper bound (exclusive) — value less than this
- `from` — Lower bound (inclusive) — value greater than or equal to this
- `value` — The color hex string to apply
- Ranges must cover all possible values (no gaps)

### Match-Based Coloring

Color based on exact string match:

```json
"options": {
    "backgroundColor": "> majorValue | matchValue(backgroundColorEditorConfig)"
},
"context": {
    "backgroundColorEditorConfig": [
        { "value": "#118832", "match": "Info" },
        { "value": "#CBA700", "match": "Warning" },
        { "value": "#D41F1F", "match": "Critical" }
    ]
}
```

### Sparkline Coloring Linked to Trend

```json
"options": {
    "trendColor": "> trendValue | rangeValue(trendColorEditorConfig)",
    "showSparklineAreaGraph": true,
    "sparklineStrokeColor": "> trendColor",
    "sparklineHighlightSegments": 1,
    "sparklineHighlightDots": 2,
    "showSparklineTooltip": true
}
```

### Table Row Coloring

```json
"options": {
    "tableFormat": {
        "rowBackgroundColors": "> table | seriesByIndex(0) | pick(rowBackgroundColorConfig)",
        "rowColors": "> table | seriesByIndex(0) | pick(rowColorConfig)"
    }
},
"context": {
    "rowBackgroundColorConfig": {
        "Critical": "#D41F1F",
        "Warning": "#CBA700",
        "Info": "#118832"
    }
}
```

---

## Show/Hide & hideWhenNoData

### hideWhenNoData

Automatically hide a visualization when its data source returns no results:

```json
"viz_conditional": {
    "type": "splunk.singlevalue",
    "dataSources": { "primary": "ds_conditional" },
    "hideWhenNoData": true,
    "title": "Shows only when data exists"
}
```

### SPL-Driven Show/Hide

Control visibility through SPL by returning 0 rows when hidden:

```spl
| inputlookup data.csv
| stats sum(bytes_in)
| head limit=1 ($metric_token|s$="Sum" OR $metric_token|s$="All")
```

When `$metric_token$` doesn't match, `head limit=1` returns 0 rows, and `hideWhenNoData: true` hides the panel.

---

## DSL Expression Reference

Common DSL patterns used in `options` and `context`:

| Expression | Purpose |
|-----------|---------|
| `> majorValue \| rangeValue(config)` | Map numeric value to color by range |
| `> majorValue \| matchValue(config)` | Map string value to color by exact match |
| `> trendValue \| rangeValue(config)` | Color trend arrow by range |
| `> sparklineValues \| lastPoint()` | Get last value from sparkline data |
| `> sparklineValues \| delta(-2)` | Compute delta from 2 points back |
| `> primary \| seriesByName('field')` | Extract a named series from data |
| `> table \| seriesByName("col") \| formatByType(config)` | Format table column |
| `> table \| seriesByIndex(0) \| pick(config)` | Map table values to colors |
| `> themes.defaultBackgroundColor` | Use theme background color |
| `> trendColor` | Reference another computed option |

---

## Deployment

### Method 1: REST API

```bash
# Create new dashboard
curl -k -u admin:password \
  https://localhost:8089/servicesNS/nobody/search/data/ui/views \
  -d name=my_dashboard \
  --data-urlencode "eai:data@dashboard.xml"

# Update existing dashboard
curl -k -u admin:password \
  https://localhost:8089/servicesNS/nobody/search/data/ui/views/my_dashboard \
  --data-urlencode "eai:data@dashboard.xml"
```

### Method 2: File System

Save the XML file to:
```
/opt/splunk/etc/apps/search/local/data/ui/views/DASHBOARD_NAME.xml
```

### Method 3: Helper Script

```bash
./scripts/deploy-dashboard.sh dashboard.json my_dashboard_name
```

---

## Common SPL Patterns for Dashboards

### Single Value KPI
```spl
index=main | stats count as total_events
```

### Single Value with Trend (requires timechart for sparkline)
```spl
index=main | timechart span=5m count
```

### Time Series Chart
```spl
index=main | timechart span=1h count by sourcetype
```

### Top N Table
```spl
index=main | top limit=10 sourcetype showperc=true
```

### Stats Table
```spl
index=main | stats count, avg(duration) as avg_duration, max(bytes) as max_bytes by host
```

### Field Discovery
```spl
index=main sourcetype=access_combined | head 1000 | fieldsummary | where count > 0 | table field count distinct_count
```

### Token-Filtered Search
```spl
index=main host=$host_tok|s$ sourcetype=$st_tok|s$
| timechart span=1h count by status
```

### Dropdown Population Search
```spl
index=main | stats count by host | fields host
```

### Event Count Over Time
```spl
index=_internal | timechart span=30m count by log_level
```

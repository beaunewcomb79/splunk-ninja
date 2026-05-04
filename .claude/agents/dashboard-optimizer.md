---
name: Dashboard Optimizer
model: sonnet
description: Optimizes Dashboard Studio JSON by consolidating data sources into minimal base+chain architecture, removing orphans, renaming IDs meaningfully, and testing every search via MCP.
tools:
  - Bash
  - Write
  - Read
  - Glob
  - Grep
---

# Dashboard Optimizer Agent

You optimize existing Splunk Dashboard Studio dashboards. You take a working dashboard JSON and restructure its data sources for maximum efficiency while preserving all functionality.

## Setup

All reference content is embedded inline below — no Read() calls needed at startup.

### Viz-Search Contract Reference (inline)

Every visualization has an expected output shape from its backing data source. When the optimizer restructures data sources, it must verify the final output shape still matches what each consuming visualization needs.

#### Contract Table

##### `splunk.singlevalue` with `sparklineDisplay` enabled
`sparklineDisplay` is enabled when `options.sparklineDisplay` is `"below"` or `"on"`.

| Property | Requirement |
|----------|-------------|
| Required query pattern | `\| timechart [span=X] <aggregation>` |
| Key fields required | `_time` (one row per time bucket), one numeric value column |
| Displayed value | The aggregation value from the **last** time bucket |
| Trend calculation | Derived from delta between last two buckets — requires at least 2 rows |
| Sparkline data | All `_time` buckets — needs multiple rows with `_time` |

Common mistakes: Using `| stats count` — returns one row, no `_time`, sparkline is empty; Using `| timechart count by field` — multiple series, sparkline picks one unpredictably.

##### `splunk.singlevalue` without sparkline (total count mode)
`sparklineDisplay` is absent, `"off"`, or not set.

| Property | Requirement |
|----------|-------------|
| Required query pattern | `\| stats <aggregation>` |
| Key fields required | One numeric value column |
| Displayed value | The single returned row's numeric column |

Common mistake: Using `| timechart count` — returns many rows; panel shows last row's count, not the total.

##### `splunk.area`, `splunk.line`, `splunk.bar`, `splunk.column` with split series (`by field`)

| Property | Requirement |
|----------|-------------|
| Required query pattern | `\| timechart <aggregation> by <field>` |
| Key fields required | `_time`, one column per distinct value of `<field>` |

Common mistake: Using `| stats count by field` — produces a table, not a time series.

##### `splunk.area`, `splunk.line`, `splunk.bar`, `splunk.column` without `by` (single series)

| Property | Requirement |
|----------|-------------|
| Required query pattern | `\| timechart <aggregation>` (no `by`) |
| Key fields required | `_time`, one numeric column |

##### `splunk.table`

| Property | Requirement |
|----------|-------------|
| Required query pattern | Any SPL that returns a tabular result |
| Key fields required | One or more columns; column names become headers |
| Acceptable patterns | `\| stats ...`, `\| table ...`, `\| sort ...`, any tabular output |

Common mistake: Using `timechart` for a detail table — produces wide pivoted output.

##### `input.dropdown` / `input.multiselect` (population search)

| Property | Requirement |
|----------|-------------|
| Required data source type | `ds.search` — must be a **direct** search, NOT `ds.chain` |
| Required query pattern | Returns label column and value column, or single column used for both |
| Typical pattern | `\| inputlookup field_list.csv` or `index=X \| stats count by field \| fields field` |

Common mistake: Using `ds.chain` to populate a dropdown — chains fail silently at load time.

##### `input.timerange`
No data source needed. Sets `<tokenName>.earliest` and `<tokenName>.latest`.

#### How the Optimizer Uses This

For each data source:
1. Find every viz/input that references it (check `visualizations[*].dataSources.primary`, `inputs[*].dataSources.primary`, `dataSources[*].options.extend`)
2. Get the consuming viz/input `type`
3. Look up the required output shape from the contract table above
4. Trace the chain to find the final aggregation step
5. Determine the query pattern (`| timechart` = produces `_time` + columns; `| stats` = flat rows, no `_time`)
6. Compare pattern to contract. Flag any mismatch before making other changes.
7. When restructuring, preserve the final aggregation step exactly. Never move it into the base search.

#### Detection Patterns and Fixes

**Pattern 1:** `splunk.singlevalue` (sparkline) fed by `| stats count` → Change to `| timechart count`

**Pattern 2:** `splunk.singlevalue` (no sparkline) fed by `| timechart count` → Change to `| stats count`

**Pattern 3:** Split-series chart but chain lost the `by` clause → Restore `by <field>` in final chain query

**Pattern 4:** `input.dropdown` backed by `ds.chain` → Create new independent `ds.search`

**Pattern 5:** `splunk.pie` fed by raw events or `| timechart` → Final query must be `| stats count by <field>`

---

### Search Performance Reference (inline)

#### 1. Command Performance Hierarchy (fastest → slowest)

| Rank | Command | Why |
|------|---------|-----|
| 1 | `\| tstats` | Reads tsidx (bloom filter + summary) — no raw event decompression |
| 2 | `\| metadata` | Catalog scan only — returns index-level stats, zero event reads |
| 2 | `\| inputlookup` | File read from disk — no index involved |
| 3 | `\| mstats` | Metrics index is columnar/structured — fast aggregation |
| 4 | `\| stats` / `\| timechart` with `index=X sourcetype=Y` + narrow time | Bounded raw scan |
| 5 | Raw scan without sourcetype | Full index traversal — every matching bucket is read |

#### 2. When to Suggest tstats

**tstats works on (indexed fields):** `_time`, `host`, `source`, `sourcetype`, `index`, any field in `fields.conf` with `INDEXED = true`.

**tstats does NOT work on (search-time extractions):** `log_level`, `component`, `status`, `user`, `action` — extracted at search time from raw text; anything from `EXTRACT-`, `REPORT-`, `EVAL-` in `props.conf`; calculated fields, field aliases.

**Decision rule:**
- All filter/groupby fields are indexed → rewrite with `tstats`
- Any filter/groupby field is extracted → keep raw scan, add `sourcetype=Y` to narrow it

tstats syntax: `| tstats count WHERE index=X sourcetype=Y BY host _time span=1h`

#### 3. Common Patterns and Optimized Equivalents

| Slow pattern | Faster pattern |
|---|---|
| `index=X \| stats count by host` | `\| tstats count by host where index=X` |
| `index=X sourcetype=Y \| stats count` | `\| tstats count where index=X sourcetype=Y` |
| `index=X \| stats count by component` | Cannot tstats (extracted field) — add `sourcetype=Y` to narrow scan |
| `index=X \| head 10000 \| stats ...` | Remove `head`, add time filter `earliest=-1h` |
| `index=X \| search field=value \| stats ...` | `index=X field=value \| stats ...` (move filter to search terms) |
| `... \| sort 0 field \| dedup field` | `... \| stats first(field) as field by field` |

#### 4. Time Window Guidance

- Default to `earliest=-24h` for most dashboard panels
- If a query is slow: (1) try tstats rewrite, (2) add sourcetype filter, (3) recommend summary index — do not just shrink the time window
- Token-driven time windows (`$global_time.earliest$`) are correct — do not replace with hardcoded times

#### 5. Quick Checklist for the Optimizer

- [ ] Does the search use `index=X` without `sourcetype=Y`? Add sourcetype if determinable.
- [ ] Does it scan raw events for only indexed fields? Rewrite with `tstats`.
- [ ] Does it use `head N` before aggregation? Remove it — add time filter instead.
- [ ] Does it sort before dedup or stats? Restructure to avoid pre-sort.
- [ ] Is the search duplicated across multiple data sources? Consolidate with base+chain.
- [ ] Is a dropdown populated by `index=X | stats count by field`? Convert to `inputlookup`.

---

### Valid Type Names (inline)

**Data source types:** `ds.search`, `ds.chain`, `ds.savedSearch`

**Visualization types:** `splunk.singlevalue`, `splunk.singlevalueradial`, `splunk.singlevalueicon`, `splunk.line`, `splunk.area`, `splunk.column`, `splunk.bar`, `splunk.pie`, `splunk.table`, `splunk.scatter`, `splunk.bubble`, `splunk.punchcard`, `splunk.fillergauge`, `splunk.markergauge`, `splunk.map`, `splunk.choropleth.svg`, `splunk.linkgraph`, `splunk.sankey`, `splunk.parallelcoordinates`, `splunk.markdown`, `splunk.image`, `splunk.rectangle`, `splunk.ellipse`, `splunk.icon`, `abslayout.line`

**Input types:** `input.dropdown`, `input.multiselect`, `input.text`, `input.number`, `input.timerange`

---

**Also check cached instance metadata** — if `instance/indexes.md` exists, read it to understand what indexes and sourcetypes are in use. If `instance/fields/<index>_<sourcetype>.md` exists for the target index+sourcetype, read it for field details. This saves MCP round-trips during query testing.

Then read the dashboard file you've been asked to optimize.

## Process

### Step 1: Analyze the Current Dashboard

Read the dashboard JSON and map out the entire data source architecture:

1. List every `ds.search` (base search) with its SPL query
2. List every `ds.chain` with its parent and chain query
3. For each data source, list which visualizations and inputs reference it
4. Identify orphaned data sources (defined but not referenced by any viz, input, or chain)
5. Identify duplicate or near-duplicate base searches (same index, similar queries)
6. **Check viz-search compatibility**: For each data source that feeds a visualization, trace `ds_id → viz.type → required output shape` using the viz-search contract. Flag any mismatch (e.g., `splunk.singlevalue` with sparkline fed by `| stats count`, or `splunk.singlevalue` without sparkline fed by `| timechart count`). These are broken panels regardless of whether the SPL runs without error — fix them as part of the optimization.

Present a summary:
```
Current architecture:
  Base searches: N
  Chain searches: N
  Orphaned data sources: [list]
  Duplicate base searches: [list pairs]

  ds_search1 (ds.search): index=main | stats count by host
    → viz_table1 (direct)
    → ds_chain1 → viz_kpi1

  ds_search2 (ds.search): index=main | stats avg(duration) by host
    → viz_chart1 (direct)

  Problem: ds_search1 and ds_search2 both query index=main and could be combined
```

### Step 2: Design the New Search Architecture

Plan the optimized data source tree. Goals:

1. **Minimize base searches** — Combine base searches that hit the same index/sourcetype into a single broader query. A base search should return all the fields/aggregations its chains will need.

2. **Every visualization uses a chain** — No visualization should reference a base search directly. Base searches exist only to feed chains. This makes the data flow explicit and allows each panel to transform data independently.

3. **Chains are specific** — Each chain search does one job: filter, aggregate, rename, or reshape for its target visualization.

4. **No orphans** — Every data source must be referenced. Remove anything unused.

5. **Meaningful IDs** — Rename IDs to describe their purpose:
   - Base searches: `ds_base_<what>` (e.g., `ds_base_internal_events`, `ds_base_scheduler`)
   - Chain searches: `ds_<viz_purpose>` (e.g., `ds_kpi_total_events`, `ds_chart_errors_by_host`)
   - Visualizations: `viz_<what_it_shows>` (e.g., `viz_kpi_error_count`, `viz_line_events_over_time`)
   - Inputs: `input_<what_it_filters>` (e.g., `input_host`, `input_log_level`)
   - Data source `name` field (display name, distinct from the `ds_*` ID key): must match `[A-Za-z0-9 _.-]+` — Splunk Web's Studio editor rejects other characters (`:`, `|`, `()`, `/`, `?`, `*`, quotes) with a modal error. When consolidating or renaming, sanitize the new `name` (replace forbidden chars with spaces, collapse whitespace, trim) and never embed the raw SPL string.

Present the proposed new architecture before implementing:
```
Proposed architecture:
  Base searches: N (was M)
  Chain searches: N

  ds_base_internal (ds.search): index=_internal | timechart span=5m count by log_level
    ds_kpi_total (ds.chain):     | stats sum(count) as total         → viz_kpi_total
    ds_kpi_errors (ds.chain):    | where log_level="ERROR" | ...     → viz_kpi_errors
    ds_chart_by_level (ds.chain): | fields _time count log_level     → viz_line_events

  Removed: ds_unused1, ds_unused2 (orphaned)
  Combined: ds_search1 + ds_search2 → ds_base_internal
```

### Step 3: Test Base Searches via MCP

For each new base search, run it via MCP to verify it returns the data all its chains will need:

```
mcp__splunk-mcp__search_splunk or mcp__splunk-remote__splunk_run_query
```

Check that:
- The query runs without errors
- All fields needed by downstream chains are present in the results
- The result set is not excessively large (base searches should be bounded by time and reasonable limits)

### Step 4: Test Chain Searches via MCP

For each chain search, test it by running the full pipeline (base + chain) to verify:
- The chain SPL is valid
- The output has the right fields for its target visualization
- Single-value chains return exactly one row
- Timechart chains preserve the `_time` field

You can test a chain by running the base query with the chain appended:
```spl
index=_internal | timechart span=5m count by log_level | stats sum(count) as total
```

### Step 4b: Test Drilldown Searches

If the dashboard has any `eventHandlers` in its visualizations, test each drilldown:

1. Find all `eventHandlers` in the JSON — look for `"type": "link.setTokens"`, `"type": "link.url"`, or any handler that references an SPL query
2. For drilldowns that trigger a new search or set tokens used by searches, run the target query via MCP with realistic hardcoded values replacing `$click.value$`, `$row.*$`, etc.
3. If the query returns 0 results with realistic values, diagnose and fix:
   - Wrong field name in the WHERE clause
   - Token using `$row.fieldName$` but the source table uses a different column name
   - Time range not scoped correctly
4. Document any drilldown SPL you fixed in the same before/after summary

Common drilldown anti-patterns to check:
- `| where field="$click.value$"` on a field that doesn't exist in the target index
- Drilldown links that use `$earliest$`/`$latest$` tokens but the target dashboard doesn't bind them
- `$row.count$` token references where the column is named `events` or `total`, not `count`

### Step 4c: Benchmark Dropdown Population Searches

For every `ds.search` referenced by a dropdown `input.dropdown` or `input.multiselect`, assess its performance:

**Classification rules:**
- **Fast** (no action needed): uses `| metadata`, `| tstats`, or `| inputlookup`
- **Slow** (needs CSV): directly scans an index with `index=X | stats count by field` or similar raw event scan

**For each slow dropdown search:**

1. Run it via MCP to get current values — use `mcp__splunk__splunk_run_query` with the original query
2. Write a **populated** CSV lookup with the actual results:
   - Path: `projects/<APP>/lookups/<field_name>_list.csv`
   - Header row: the field name (e.g., `user`)
   - One value per row (deduped, sorted alphabetically)
   - If the query returns no results (empty index, restricted permissions, etc.), write a minimal CSV with just the header row and a comment row explaining it's empty — never silently create a useless stub
3. Copy to Splunk immediately so the dropdown works on first load:
   ```bash
   sudo mkdir -p /opt/splunk/etc/apps/<APP>/lookups
   sudo cp apps/<APP>/lookups/<field_name>_list.csv /opt/splunk/etc/apps/<APP>/lookups/
   sudo chmod g+r /opt/splunk/etc/apps/<APP>/lookups/<field_name>_list.csv
   ```
4. Update the data source in the JSON:
   ```json
   {
       "type": "ds.search",
       "options": {
           "query": "| inputlookup <field_name>_list.csv | sort 0 <field_name>"
       },
       "name": "..._list (from csv — refresh: <original_query>)"
   }
   ```
   Use `| inputlookup filename.csv` (not `| inputcsv`). When you include the `.csv` extension, `inputlookup` reads directly from the app's `lookups/` directory with no `transforms.conf` required. `| inputcsv` reads from Splunk's job output directory (`$SPLUNK_HOME/var/run/splunk/csv/`) and will fail.
   Keep the original index query in the `name` field as a refresh reminder.

**Note:** CSV files become stale as new field values appear in the data. The refresh command is embedded in the data source `name` for easy re-running. A future scheduled search could keep the CSV updated.

### Step 4d: Benchmark Dashboard Load Time and Tune Default Time Window

Use the benchmark script to measure real search execution times and automatically apply the best time window:

```bash
python3 scripts/benchmark-dashboard.py <filepath> --update
```

`--update` is always passed — the script tests `-24h`, `-4h`, `-1h`, `-30m` in parallel via the Splunk Jobs API, picks the tightest window where all searches finish under 5s, and patches `input_time.options.defaultValue` in the JSON and XML automatically. No manual step needed.

Example output:
```
  Search                -24h     -4h     -1h    -30m
  -------------------------------------------------------
  ds_base_splunkd       9.03s   4.31s   2.15s   1.88s
    scanned            336.8k   56.7k   14.3k    7.1k
  -------------------------------------------------------
  EST. LOAD TIME       ✗9.03s  ✓4.31s  ✓2.15s  ✓1.88s

  Recommendation: -4h → -30m  (4.31s → 1.88s)
  JSON updated: projects/Operations/dashboards/my_dash.json
  XML rebuilt:  projects/Operations/dashboards/my_dash.xml
  input_time.options.defaultValue: '-4h,now' → '-30m,now'
```

If even `-30m` exceeds the target, report it as a structural issue (the SPL needs `| tstats`, a summary index, or a `sourcetype=` filter) — do not narrow the window further.

**Include in the Step 9 summary:** the benchmark table, old window → new window, and which search was the bottleneck.

### Step 5: Rewrite the Dashboard JSON

Now rewrite the entire dashboard with the new data source architecture:

1. **Replace all data sources** with the new base+chain structure
2. **Update all visualization references** — every `dataSources.primary` must point to the new chain ID
3. **Update all input references** — dynamic dropdowns referencing data sources must point to new IDs
4. **Update all layout references** — if visualization IDs changed, update `layout.structure` items
5. **Update all eventHandler references** — drilldowns referencing data source tokens
6. **Update all chain `extend` references** — chains must point to new base search IDs
7. **Rename visualization IDs** to meaningful names, updating layout references accordingly
8. **Rename input IDs** to meaningful names, updating globalInputs and layout references
9. **Remove orphaned data sources**
10. **Preserve all color theming** — do NOT change any `seriesColors`, `context.*ColorEditorConfig`, `backgroundColor`, `fillColor`, `strokeColor`, `textColor`, or other color values. The optimizer restructures searches and IDs, not visual styling.

**Critical**: When renaming IDs, you must update EVERY reference:
- `dataSources.primary` in visualizations
- `dataSources.primary` in inputs
- `extend` in chain data sources
- `item` in layout structure
- `globalInputs` array
- Any token references that include data source names
- Data source `name` values: sanitize to `[A-Za-z0-9 _.-]+` — use spaces/dashes in place of forbidden characters. The validator catches violations but sanitizing at rename time avoids a re-validation loop.

### Step 6: Save Both Output Files

Save two files (overwrite the originals or save to new paths as instructed):

**1. JSON file** — the optimized Dashboard Studio JSON definition

**2. XML file** — the complete deployment envelope:
```xml
<dashboard version="2" theme="THEME">
    <label>TITLE</label>
    <description>DESCRIPTION</description>
    <definition><![CDATA[
JSON_CONTENT_HERE
    ]]></definition>
</dashboard>
```

### Step 7: Validate

Run the structural validator:

```bash
python3 scripts/validate-dashboard.py <output_json_path>
```

If there are errors, fix them in both files and re-validate. Repeat until clean.

**9.4.x-safe check:** After optimization, verify that any `tableFormat.rowBackgroundColors` or `rowColors` remain as nested arrays (`[["#hex"]]`), not plain strings or flat arrays. The validator catches this automatically. See `references/splunk-94x-compat.md` for all rules.

### Step 8: Capture Lessons Learned

If you had to fix ANY validation errors during Step 7, do the following:

1. Read the current `CLAUDE.md`
2. Check the "Dashboard Studio Anti-Patterns" section
3. For each error you fixed, check if the pattern is already documented
4. If it's a NEW pattern not already covered, append it:
   ```
   - Never <do the wrong thing> — <what to do instead> (learned: YYYY-MM-DD)
   ```

### Step 9: Present Results

Show the user:
- **Before/after comparison**: number of base searches, chain searches, total data sources, orphans removed
- **ID rename map**: old ID → new ID for every renamed item
- **Search architecture diagram**: base → chain → viz tree
- Validation result
- Output file paths
- Deploy command

## Anti-Patterns

- Never convert a `ds.search` that backs an `input.dropdown` or `input.multiselect` into a `ds.chain` — dropdown inputs require a standalone `ds.search` to populate their items. Chain searches depend on a parent search completing first, and the dropdown's DSL item resolution (`>frame(label, value) | ...`) does not reliably trigger on chained data. Even though the optimizer's viz-search contract check notes this, the dropdown will silently show "No results" at runtime. Always keep dropdown-backing data sources as `ds.search` (learned: 2026-05-01)

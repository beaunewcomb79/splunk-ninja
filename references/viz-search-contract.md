# Viz-Search Contract Reference

Target: Splunk 10.0.1, Dashboard Studio v1.20.5

---

## Overview

Every visualization has an expected output shape from its backing data source. When the optimizer restructures data sources — consolidating base searches, adding chains, changing aggregation queries — it must verify that the final output shape still matches what each consuming visualization needs.

The optimizer must:

1. Map every `ds_id → consuming viz or input type`
2. Look up the required output shape from the contract table below
3. Inspect the final aggregation step in the chain (the last `ds.chain` query, or the base `ds.search` if no chain)
4. Flag any mismatch as an error before saving

This prevents silent breakage where a dashboard "works" structurally but produces blank or wrong panels because the wrong query type feeds a visualization.

---

## Contract Table

### `splunk.singlevalue` with `sparklineDisplay` enabled

`sparklineDisplay` is enabled when `options.sparklineDisplay` is `"below"` or `"on"`.

| Property | Requirement |
|----------|-------------|
| Required query pattern | `\| timechart [span=X] <aggregation>` |
| Key fields required | `_time` (one row per time bucket), one numeric value column |
| Displayed value | The aggregation value from the **last** time bucket |
| Trend calculation | Derived from delta between last two buckets — requires at least 2 rows |
| Sparkline data | All `_time` buckets — needs multiple rows with `_time` |

Common mistakes:
- Using `| stats count` — returns one row, no `_time`, sparkline is empty, trend arrow cannot be computed
- Using `| stats avg(X)` — same problem as above
- Using `| timechart count by field` — produces multiple series columns; sparkline picks one unpredictably

---

### `splunk.singlevalue` without sparkline (total count mode)

`sparklineDisplay` is absent, `"off"`, or not set.

| Property | Requirement |
|----------|-------------|
| Required query pattern | `\| stats <aggregation>` |
| Key fields required | One numeric value column (e.g., `count`, `avg(duration)`) |
| Displayed value | The single returned row's numeric column |

Common mistakes:
- Using `| timechart count` — returns many rows; the singlevalue displays the last row's count, not the total. For a window total, use `| stats count`
- Using `| timechart count by field` — multiple columns confuse the singlevalue display

---

### `splunk.area`, `splunk.line`, `splunk.bar`, `splunk.column` with split series (`by field`)

| Property | Requirement |
|----------|-------------|
| Required query pattern | `\| timechart <aggregation> by <field>` |
| Key fields required | `_time`, one column per distinct value of `<field>` |
| Series | Each column becomes one series in the chart |

Common mistakes:
- Using `| stats count by field` — produces a table of `(field, count)` pairs, not a time series. Charts over time require `timechart`, not `stats`
- Using `| timechart count` without `by` — only one series; the chart renders but series selection in the viz options doesn't apply
- Missing `by` clause after optimization consolidation — if the optimizer strips a `by field` from the chain query, the chart collapses to a single series

---

### `splunk.area`, `splunk.line`, `splunk.bar`, `splunk.column` without `by` (single series)

| Property | Requirement |
|----------|-------------|
| Required query pattern | `\| timechart <aggregation>` (no `by`) |
| Key fields required | `_time`, one numeric column |

Common mistakes:
- Feeding a `| timechart count by field` result — produces multiple columns; chart renders multiple series when only one was intended

---

### `splunk.table`

| Property | Requirement |
|----------|-------------|
| Required query pattern | Any SPL that returns a tabular result |
| Key fields required | One or more columns; column names become headers |
| Acceptable patterns | `\| stats ...`, `\| table ...`, `\| sort ...`, any tabular output |

Common mistakes:
- Feeding a `| timechart` result to a table works but produces a wide pivoted table with one column per field value — usually not what's intended for detail tables
- Using a chain that inherits a `timechart` base and then adds `| table field1 field2` — if `field1`/`field2` are not in the timechart output, the table is empty

---

### `input.dropdown` / `input.multiselect` (population search)

| Property | Requirement |
|----------|-------------|
| Required data source type | `ds.search` — must be a **direct** search, not `ds.chain` |
| Required query pattern | Any search that returns a two-column result: label column and value column, or a single column used for both |
| Typical pattern | `\| inputlookup field_list.csv` or `index=X \| stats count by field \| fields field` |

Common mistakes:
- Using `ds.chain` to populate a dropdown — chains can fail silently at load time due to execution order dependencies. Dropdowns must use their own independent `ds.search`
- Returning too many rows — dropdown population searches should return a bounded list. Add `| sort 0 field | head 500` if the field has high cardinality
- Using `| stats count by field` without `| fields field` — the `count` column appears as a second column and can confuse the label/value mapping

---

### `input.timerange`

| Property | Requirement |
|----------|-------------|
| Required data source | None — `input.timerange` has no `dataSources` block |
| Token output | Sets `<tokenName>.earliest` and `<tokenName>.latest` |

Common mistakes:
- Assigning a data source to a timerange input — it will be ignored and may confuse the optimizer into thinking the data source is consumed

---

## How the Optimizer Uses This

When analyzing a dashboard, follow these steps for each data source:

**Step 1.** For each `ds_id` in `dataSources`, find every viz and input that references it:
```
Look in: visualizations[*].dataSources.primary
         inputs[*].dataSources.primary
         dataSources[*].options.extend  (other chains referencing this ds)
```

**Step 2.** For each consuming viz/input, get its `type` field.

**Step 3.** Look up the required output shape from the contract table above.

**Step 4.** Find the final aggregation step — trace the chain:
```
ds_id → if ds.search: the query is the final step
         if ds.chain: follow extend links to the root,
                      the last chain's query is the final aggregation
```

**Step 5.** Determine the query pattern:
- Does it use `| timechart`? → produces `_time` + value column(s) per bucket
- Does it use `| stats`? → produces flat aggregate row(s), no `_time`
- Does it include `by <field>`? → produces multi-column output

**Step 6.** Compare the pattern to the contract. If there is a mismatch, report it before making any other changes.

**Step 7.** When restructuring a data source (e.g., converting a `ds.search` to a `ds.chain` off a new base), preserve the final aggregation step exactly. Never move the final aggregation into the base search if doing so would change the output shape seen by the viz.

---

## Detection Patterns and Fixes

### Pattern 1: `splunk.singlevalue` (sparkline) fed by `| stats count`

**Detection:** viz has `sparklineDisplay: "below"` or `"on"`, and its data source's final query contains `| stats` (not `| timechart`).

**Symptom:** Panel shows a number but sparkline is blank; trend arrow is absent or always zero.

**Fix:** Change the final chain query from `| stats count` to `| timechart count`. If a specific span is needed, use `| timechart span=5m count`.

```
Before: "query": "| stats count"
After:  "query": "| timechart count"
```

---

### Pattern 2: `splunk.singlevalue` (no sparkline, total) fed by `| timechart count`

**Detection:** viz has `sparklineDisplay: "off"` or absent, and its data source's final query contains `| timechart`.

**Symptom:** Panel shows only the last time bucket's count rather than the total for the window. Result changes depending on the selected time range's resolution.

**Fix:** Change the final chain query from `| timechart count` to `| stats count`.

```
Before: "query": "| timechart count"
After:  "query": "| stats count"
```

---

### Pattern 3: `splunk.area/line/bar` with split series but chain lost the `by` clause

**Detection:** viz uses `seriesColorsByField` or its title implies multiple series (e.g., "by Host", "by Status"), but the data source's final query is `| timechart count` without a `by` clause.

**Symptom:** Chart renders only one series; the field-based color mapping has no effect.

**Fix:** Restore the `by <field>` clause in the final chain query.

```
Before: "query": "| timechart count"
After:  "query": "| timechart count by status"
```

---

### Pattern 4: `input.dropdown` or `input.multiselect` backed by `ds.chain`

**Detection:** An input's `dataSources.primary` points to a `ds.chain`.

**Symptom:** Dropdown renders empty at load time; works after manual page refresh due to chain execution ordering.

**Fix:** Create a new independent `ds.search` with the population query. Do not use `ds.chain` for input population.

```json
// Before — dropdown points at a chain
"ds_host_list": {
    "type": "ds.chain",
    "options": { "extend": "ds_base", "query": "| stats count by host | fields host" }
}

// After — dropdown has its own direct search
"ds_host_list": {
    "type": "ds.search",
    "options": { "query": "index=main | stats count by host | fields host | sort 0 host" }
}
```

---

### Pattern 5: `splunk.pie` fed by raw events or `| timechart`

**Detection:** viz type is `splunk.pie` and the data source's final query does not contain `| stats count by`.

**Symptom:** Pie chart renders blank or crashes with "can't access property 'title', e is undefined".

**Fix:** The final chain query must aggregate: `| stats count by <field>`.

```
Before: "query": "index=main sourcetype=access"
After:  "query": "| stats count by status"
```

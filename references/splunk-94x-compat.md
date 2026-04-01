# Splunk 9.4.x Dashboard Studio Compatibility

All agents and the validator use this as the single source of truth for safe property values. These values work on **all Splunk versions** (9.4.x through 10.x+), so they are the universal default — no version branching needed.

---

## Always-Safe Property Values

| Property | Always use | Never use | Why |
|----------|-----------|-----------|-----|
| `stackMode` | `"auto"`, `"stacked"`, `"stacked100"` | `"none"` | 9.4.x schema rejects `"none"` |
| `fontSize` | `"default"`, `"small"`, `"large"`, `"extraSmall"` | `"medium"` | 9.4.x schema rejects `"medium"` |
| `tableFormat.rowBackgroundColors` | Nested array `[["#hex"]]` or DSL `"> ..."` | Plain string `"#hex"` or flat array `["#hex"]` | 9.4.x requires each element to be an array |
| `tableFormat.rowColors` | Nested array `[["#hex"]]` or DSL `"> ..."` | Plain string `"#hex"` or flat array `["#hex"]` | 9.4.x requires each element to be an array |
| `headerBackgroundColor` | 6-char hex `#RRGGBB`, `transparent`, `rgb()`, `rgba()` | 8-char hex `#RRGGBBAA` | 9.4.x rejects 8-char hex |
| Alpha colors (`sparklineAreaColor`, etc.) | `rgba(R,G,B,alpha)` | 8-char hex `#RRGGBBAA` | Rejected on all versions |

---

## Correct vs Incorrect Examples

### stackMode

```json
// CORRECT
"stackMode": "auto"

// WRONG — fails on 9.4.x
"stackMode": "none"
```

### fontSize

```json
// CORRECT
"fontSize": "default"

// WRONG — fails on 9.4.x
"fontSize": "medium"
```

### rowBackgroundColors / rowColors

```json
// CORRECT — nested array (single color)
"rowBackgroundColors": [["#23233C"]]

// CORRECT — nested array (alternating)
"rowBackgroundColors": [["#23233C"], ["#2D2D45"]]

// CORRECT — DSL expression
"rowBackgroundColors": "> table | seriesByIndex(0) | pick(rowBgConfig)"

// WRONG — flat array (fails on 9.4.x)
"rowBackgroundColors": ["#23233C"]

// WRONG — plain string (fails on 9.4.x)
"rowBackgroundColors": "#23233C"
```

### Alpha Colors

```json
// CORRECT — rgba format
"sparklineAreaColor": "rgba(0, 153, 153, 0.13)"

// WRONG — 8-char hex (fails on ALL versions)
"sparklineAreaColor": "#00999922"
```

### headerBackgroundColor

```json
// CORRECT — 6-char hex
"headerBackgroundColor": "#333353"

// CORRECT — rgba
"headerBackgroundColor": "rgba(51, 51, 83, 1)"

// WRONG — 8-char hex (fails on 9.4.x)
"headerBackgroundColor": "#333353FF"
```

---

## SPL Command Compatibility

### mstats — never put `_time` in the BY clause

On Splunk 9.4.x, `_time` in the `BY` clause of `mstats` causes: "Error in 'mstats' command: Specify the span argument to group events by time." — even when `span` IS specified.

When `span=` is set, `mstats` automatically groups by time and includes `_time` in the output. Place `span` after the BY fields:

```spl
-- CORRECT
| mstats sum(s3data.bytes) as bytes WHERE index=aws_metrics BY group, region span=1h

-- WRONG (fails on 9.4.x)
| mstats sum(s3data.bytes) as bytes WHERE index=aws_metrics BY _time, group, region span=1h
| mstats span=1h sum(s3data.bytes) as bytes WHERE index=aws_metrics BY _time, group, region
```

---

## Which Agents Need These Rules

| Agent | Properties it sets | Must follow |
|-------|-------------------|-------------|
| **Dashboard Builder** | stackMode, fontSize, rowBackgroundColors (placeholders) | stackMode, fontSize, nested arrays |
| **Theme Builder** | All color properties, rowBackgroundColors, rowColors, headerBackgroundColor, sparklineAreaColor | All rules |
| **Viz Tuner** | stackMode, fontSize, rowBackgroundColors, rowColors | stackMode, fontSize, nested arrays |
| **Optimizer** | May restructure table formats during consolidation | Preserve nested array format |
| **Validator** | Checks all properties | Enforce all rules as errors |

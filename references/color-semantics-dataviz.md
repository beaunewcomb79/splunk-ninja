# Color Semantics & Data Visualization Reference

Target: Theme Builder agent. Use this to assign colors by meaning, not just position in a palette.

---

## 1. The Semantic Color System

### Status colors (highest priority — must be correct)

| State | Color family | Theme key | When to use |
|-------|-------------|-----------|-------------|
| Critical / Error / Fatal | Red | `status.critical` | Error counts, failure rates, SLA violations |
| Warning / Degraded | Amber / Orange | `status.warning` | Near-threshold values, elevated latency |
| Healthy / Normal / OK | Green | `status.healthy` | Rates in range, services up, success |
| Unknown / No data / N/A | Neutral gray | `status.unknown` | Null values, stale data, disabled panels |

### Directional trend colors (for `splunk.singlevalue` trend indicators)

The `trendColor` is determined by whether an increase is good or bad for the metric.

| Trend direction | Metric type | `trendColor` up | `trendColor` down |
|-----------------|-------------|-----------------|-------------------|
| Higher is bad | Errors, latency, failures | `status.critical` (red) | `status.healthy` (green) |
| Higher is good | Throughput, uptime, success rate | `status.healthy` (green) | `status.critical` (red) |
| Neutral | Counts with no inherent direction | `series[0]` (theme accent) | `series[0]` |

Read the panel's `title` and `underLabel` to determine direction before assigning trend colors.

---

## 2. Panel Classification Rules

Classify each panel by scanning its `title` and `underLabel` text (case-insensitive):

| Title contains | Semantic class | Threshold low→high | Trend: up is... |
|----------------|---------------|-------------------|-----------------|
| error, fail, critical, fatal, exception | **error** | green → amber → red | bad |
| latency, duration, p95, p99, response time, ms, seconds | **latency** | green → amber → red | bad |
| availability, uptime, success rate, health score | **availability** | red → amber → green | good |
| count, total, events, throughput, ingest, volume | **volume** | neutral (no threshold) | context-dependent |
| active, connected, online, running | **status** | red → amber → green | good |
| unknown, unclassified, other | **neutral** | no threshold | neutral |

When a panel's title matches multiple categories, the more specific class wins (e.g., "error count" → **error**, not **volume**).

---

## 3. Contrast and Accessibility

- Minimum contrast ratio: **4.5:1** text-on-background (WCAG AA)
- Dark themes: use light text (`#E0E0E0` or similar) on dark panel backgrounds
- Light themes: use dark text (`#1A1A1A` or similar) on light backgrounds
- Never use red vs. green as the **only** differentiator — pair with the `underLabel` field for text context (colorblind accessibility)
- Avoid saturated backgrounds (`#FF0000`, `#00FF00`) — use dark, desaturated variants for panel backgrounds

---

## 4. The `seriesColorsByField` Pattern

When a split-by chart has known categorical values with semantic meaning, use explicit field mapping instead of positional `seriesColors`.

```json
"seriesColorsByField": {
    "ERROR": "<theme.status.critical>",
    "FATAL": "<theme.status.critical>",
    "WARN": "<theme.status.warning>",
    "INFO": "<theme.status.healthy>",
    "DEBUG": "<theme.series[0]>",
    "TRACE": "<theme.series[1]>"
}
```

**Rule**: If the split-by field values ARE status names (ERROR, WARN, INFO, DEBUG, FATAL, CRITICAL, OK, SUCCESS, FAILURE), always use `seriesColorsByField`. For generic categories (host names, sourcetypes, app names), use positional `seriesColors`.

---

## 5. Background Colors for Singlevalue Panels

Use `backgroundColor` sparingly — only when a threshold violation needs immediate attention.

| State | Background | Guidance |
|-------|-----------|----------|
| Healthy / normal | `transparent` or omit | Do not color the background when everything is fine |
| Warning | `#3D3200` (dark amber) | Elevated but not yet critical |
| Critical | `#3D0A0A` (dark red) | Requires immediate action |
| Informational | `#0A1A3D` (dark blue) | For cold/neutral informational callouts |

Keep all backgrounds dark and low-saturation. Bright red (`#FF0000`) backgrounds are visually aggressive and should never be used.

---

## 6. RangeValue Threshold Configuration Checklist

For each `splunk.singlevalue` panel with thresholds:

1. Determine semantic class (section 2 above)
2. Set `rangeValues` in ascending order: `[warn_threshold, critical_threshold]`
3. Map `rangeColors` to match direction:
   - **Error/latency**: `[status.healthy, status.warning, status.critical]`
   - **Availability**: `[status.critical, status.warning, status.healthy]`
4. Set `trendColor` per section 1 direction table
5. Only set `backgroundColor` if panel is in the critical tier (section 5)
6. Confirm `underLabel` contains a text description — do not rely on color alone

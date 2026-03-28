# Themes & Templates

12 built-in color themes, a prompt-driven theme creation pipeline, and 7 dashboard templates.

---

## Themes

12 built-in themes in `themes/`, each providing a complete color specification:

| Theme                  | Style                                                       |
| ---------------------- | ----------------------------------------------------------- |
| **Splunk Slate**       | Professional gray-blue with muted status colors             |
| **Splunk Classic**     | Traditional Splunk dark theme with aurora/neumorphic design |
| **Ocean Breeze**       | Cool blues and teals                                        |
| **Ocean Glass**        | Glassmorphic teal/aqua with translucent panel depth         |
| **Arctic Frost**       | Icy whites and light blues                                  |
| **Corporate Slate**    | Neutral corporate palette                                   |
| **Forest Canopy**      | Earth tones and greens                                      |
| **Midnight Purple**    | Deep purples and magentas                                   |
| **Neon Pulse**         | Vibrant neon on dark backgrounds                            |
| **Sunset Fire**        | Warm oranges and reds                                       |
| **A Sunny Beach Day**  | Warm coastal palette with sandy neutrals and ocean accents  |
| **Siemens**            | Corporate teal and gray enterprise palette                  |

Each theme file contains ~90 color values across 11 sections:

| Section               | Contents                                                                                             |
| --------------------- | ---------------------------------------------------------------------------------------------------- |
| `seriesColors`        | 32 chart series colors                                                                               |
| `status`              | healthy, warning, critical, info, unknown                                                            |
| `trend`               | positive, negative, neutral                                                                          |
| `backgrounds`         | panel, header, border, accent, dashboard, input                                                      |
| `text`                | primary, secondary, muted, link                                                                      |
| `vizDefaults`         | gauge, sparkline, trend, axis, grid, table                                                           |
| `layout`              | tab active/inactive, title, description                                                              |
| `shapes`              | fill, stroke, text, `cardRadius` (applied to container rectangle `rx`/`ry`)                         |
| `semantic.logLevels`  | INFO, WARN, ERROR, FATAL, DEBUG, TRACE                                                               |
| `semantic.httpStatus` | 2xx, 3xx, 4xx, 5xx                                                                                   |
| `semantic.booleans`   | true/false, success/failure, ok/error                                                                |
| `thresholds`          | Default warn/critical values for errorCount, latencyMs, cpuPercent, memPercent, diskPercent, requestRate, errorRate |

**`instructions` array:** Theme JSON files support an ordered `instructions` array — hard override rules the Theme Builder processes before any other color decisions. This is how design systems are encoded in the theme file rather than hardcoded in the agent. Splunk Classic's `instructions` include the aurora/neumorphic rules: neumorphic card depth stratification, accent-color KPI borders, gossamer border widths (strokeWidth: 1), deep sparkline glow (opacity suffix `44`), ethereal area translucency (areaOpacity: 0.15), aurora header strips, and section heading echo.

---

## Theme Creation Pipeline

Generate a complete custom theme from a text description, a seed color, or a palette URL:

```
/dash:studio:theme create ocean glass dark
/dash:studio:theme create --hex "#0D1B2A,#1B4F72" enterprise dark blue
/dash:studio:theme create --url coolors.co/palette/264653-2a9d8f-e9c46a
```

The pipeline runs three specialized agents in sequence:

| Stage | Agent | What it does |
| ----- | ----- | ------------ |
| 1 | **Color Science** | Expands the seed into a 32-color series palette using OKLCH hue rotation, perceptual contrast enforcement, and semantic role assignment (status colors, trend colors, log levels, HTTP status) |
| 2 | **Design Trend** | Generates the `instructions` override array and `designSystem` block from curated design language references — neumorphic, glassmorphic, aurora, enterprise minimal, etc. |
| 3 | **Layout & Panels** | Produces `shapes`, `layout`, `vizDefaults`, and `panelOverrides` calibrated to the palette's luminance and hue profile |

Intermediate pipeline artifacts are saved to `themes/.tmp/` for inspection. The final theme lands at `themes/<name>.json` and is immediately available to `/dash:studio:theme`.

Each theme file contains ~90 color values across 11 sections:

---

## Templates

7 proven starting-point templates covering common dashboard patterns:

| Template                        | Pattern                                                 |
| ------------------------------- | ------------------------------------------------------- |
| `01-kpi-single-values.json`     | Single values with sparklines + conditional coloring    |
| `02-timeseries-monitoring.json` | Line/area charts with dynamic host dropdown             |
| `03-table-drilldown.json`       | Table with click-to-filter token drilldown              |
| `04-multi-tab-inputs.json`      | 3 tabs, cascading dropdowns, submit button, global time |
| `05-absolute-layout.json`       | Pixel-perfect executive dashboard with styled sections  |
| `06-skeleton-grid.json`         | Minimal valid grid dashboard (starting point)           |
| `07-skeleton-absolute.json`     | Minimal valid absolute dashboard (starting point)       |

---

← [README](../README.md) · [Agents](agents.md) · [Commands](commands.md) · [Setup & Deployment](setup.md)

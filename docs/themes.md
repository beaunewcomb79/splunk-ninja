# Themes & Templates

9 built-in color themes and 7 dashboard templates.

---

## Themes

9 built-in themes in `themes/`, each providing a complete color specification:

| Theme               | Style                                           |
| ------------------- | ----------------------------------------------- |
| **Splunk Slate**    | Professional gray-blue with muted status colors |
| **Splunk Classic**  | Traditional Splunk dark theme with aurora design system |
| **Ocean Breeze**    | Cool blues and teals                            |
| **Arctic Frost**    | Icy whites and light blues                      |
| **Corporate Slate** | Neutral corporate palette                       |
| **Forest Canopy**   | Earth tones and greens                          |
| **Midnight Purple** | Deep purples and magentas                       |
| **Neon Pulse**      | Vibrant neon on dark backgrounds                |
| **Sunset Fire**     | Warm oranges and reds                           |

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

Create custom themes interactively with `/dash:studio:theme create "My Theme"`.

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

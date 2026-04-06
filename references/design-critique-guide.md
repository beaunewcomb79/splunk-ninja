# Design Critique Guide — Dashboard Studio Visual Review

**Purpose**: Scoring rubric and anti-pattern catalog for the Design Consultant agent. Every dimension maps to actionable findings with target agents.

---

## 1. Scoring Rubric (7 Dimensions, 1-5 Scale)

### 1.1 Contrast (Weight: 1.5x)

| Score | Criteria |
|-------|----------|
| 5 | All text/background pairs meet WCAG AA (4.5:1 normal, 3:1 large). KPI numbers pop against their containers. |
| 4 | Minor issues: 1-2 secondary labels below threshold. Primary data readable. |
| 3 | Several text elements below WCAG AA. Some KPI numbers blend with backgrounds. |
| 2 | Multiple critical elements (KPI values, table headers) have poor contrast. Data hard to scan. |
| 1 | Widespread readability issues. Primary data values indistinguishable from background. |

**Measured by**: DOM extraction → WCAG contrast computation, vision analysis of text readability.
**Target agent**: Theme Builder (text colors, majorColor, backgrounds).

### 1.2 Color Harmony (Weight: 1.0x)

| Score | Criteria |
|-------|----------|
| 5 | Cohesive palette: 2-4 hue families, consistent saturation, clear semantic intent. Complementary or triadic relationships. |
| 4 | Good palette coherence. Minor saturation inconsistency or 1 stray hue. |
| 3 | Palette is functional but unrefined. 5-6 hues competing for attention. |
| 2 | Rainbow soup: 7+ distinct hue families. Saturation varies wildly. No clear semantic mapping. |
| 1 | Chaotic color usage. Colors fight each other. No intentional palette. |

**Measured by**: Screenshot color extraction → OKLCH hue analysis, theme series color harmony.
**Target agent**: Theme Builder (seriesColors, status colors, accent).

### 1.3 Layout Balance (Weight: 1.0x)

| Score | Criteria |
|-------|----------|
| 5 | Visual weight evenly distributed. Clear information hierarchy (KPIs → charts → tables). Consistent spacing. Intentional whitespace. |
| 4 | Minor balance issues: one quadrant slightly heavier. Spacing mostly consistent. |
| 3 | Noticeable imbalance. Some cramped areas, some dead space. Mixed panel sizes without clear intent. |
| 2 | Lopsided: one area dense with colored elements, another sparse. Inconsistent gaps. |
| 1 | No visual order. Panels placed seemingly at random. Large dead spaces and cramped clusters. |

**Measured by**: Screenshot quadrant brightness analysis, DOM panel position gap consistency.
**Target agent**: Viz Tuner (layout positions, panel sizing), Theme Builder (visual weight via color).

### 1.4 Typography (Weight: 1.0x)

| Score | Criteria |
|-------|----------|
| 5 | Clear size hierarchy (3-4 distinct sizes). Titles > labels > values > annotations. Consistent font usage. |
| 4 | Good hierarchy with minor inconsistency. 4-5 sizes but intentional. |
| 3 | Hierarchy unclear in places. Some competing sizes. 5-6 distinct sizes. |
| 2 | Font salad: 7+ sizes with no clear hierarchy. Titles same size as body text. |
| 1 | No discernible size hierarchy. Text sizes appear random. |

**Measured by**: DOM font size inventory, vision analysis of visual hierarchy.
**Target agent**: Viz Tuner (font sizes, title formatting).

### 1.5 Theme Fidelity (Weight: 1.0x)

| Score | Criteria |
|-------|----------|
| 5 | Every color traces back to the theme definition. Zero placeholders. Zero drift. |
| 4 | 1-2 colors don't match theme (minor drift). No placeholders. |
| 3 | Several drifted colors. Theme partially applied. |
| 2 | Many stale colors from previous themes. Some #000000 placeholders remain. |
| 1 | Theme barely applied. Widespread placeholders and stale colors. |

**Measured by**: Dashboard JSON color extraction → theme definition comparison.
**Target agent**: Theme Builder (re-apply theme to fix drift/placeholders).

### 1.6 Accessibility (Weight: 1.3x)

| Score | Criteria |
|-------|----------|
| 5 | All WCAG AA contrast met. Status colors distinguishable under all 3 CVD types. Logical tab order. |
| 4 | WCAG AA met for primary content. 1 CVD type shows minor confusion (non-critical elements). |
| 3 | Some contrast failures. 1-2 CVD types cause status color confusion. |
| 2 | Multiple contrast failures on critical data. Red/green indistinguishable under protanopia or deuteranopia. |
| 1 | Widespread accessibility failures. Dashboard unusable for colorblind users. |

**Measured by**: WCAG contrast analysis + colorblind simulation of status colors.
**Target agent**: Theme Builder (status colors, text colors).

### 1.7 Design Language (Weight: 1.0x)

| Score | Criteria |
|-------|----------|
| 5 | Perfectly adheres to the intended design language (neumorphic depth hierarchy, glassmorphic translucency, flat minimalism). Every panel follows the language rules. |
| 4 | Strong adherence with 1-2 minor deviations (e.g., one panel missing glass border). |
| 3 | Language recognizable but inconsistently applied. Some panels follow it, others don't. |
| 2 | Language barely recognizable. Mixed depth, borders, and fills contradict the chosen style. |
| 1 | No recognizable design language. Appears as an unstyled default dashboard. |

**Measured by**: Vision analysis against design language rules, DOM extraction of fill/stroke/radius values.
**Target agent**: Theme Builder (shapes, designSystem adherence, panelOverrides).

### Overall Score

Weighted average: `(contrast * 1.5 + accessibility * 1.3 + harmony + layout + typography + fidelity + design_language) / 7.8`

---

## 2. Visual Anti-Patterns

### Critical (Score Impact: -1.5)

| ID | Name | Detection | Fix Agent |
|----|------|-----------|-----------|
| AP-01 | **Ghost Text** | Any text/bg contrast below 3:1 | Theme Builder: lighten text or darken background |
| AP-02 | **Placeholder Residue** | `#000000` colors in dashboard JSON | Theme Builder: re-apply theme |
| AP-03 | **Status Confusion** | Red used for non-error, green for non-success | Theme Builder: fix semantic color mapping |

### Warning (Score Impact: -0.5 to -1.0)

| ID | Name | Detection | Fix Agent |
|----|------|-----------|-----------|
| AP-04 | **Rainbow Soup** | 7+ distinct hue families in series colors | Theme Builder: reduce to 4-5 families |
| AP-05 | **Depth Inversion** | Panel lighter than canvas (neumorphic) | Theme Builder: fix background hierarchy |
| AP-06 | **Opaque Glass** | Solid fills on glassmorphic panels | Theme Builder: add translucent alpha |
| AP-07 | **Border Chaos** | Mixed border radii across panels | Theme Builder: normalize cardRadius |
| AP-08 | **Orphan Accent** | Accent color used once in a 20+ panel dashboard | Theme Builder: either use it consistently or remove |
| AP-09 | **Series Exhaustion** | Chart with 15+ visible series | Viz Tuner: use top-N + "Other" pattern |
| AP-10 | **Lopsided Weight** | Visual weight concentrated in one quadrant | Viz Tuner: redistribute panel positions or Theme Builder: rebalance color intensity |
| AP-11 | **Font Salad** | 5+ distinct font sizes | Viz Tuner: consolidate to 3-4 sizes |
| AP-12 | **Cramped Panels** | Panels with < 4px gaps (no breathing room) | Viz Tuner: increase padding |
| AP-13 | **Dead Space** | Large empty areas (> 25% of viewport) with no content | Viz Tuner: resize or redistribute panels |
| AP-14 | **Invisible Hierarchy** | All panels same size, color, and weight | Theme Builder: add visual weight to primary KPIs; Viz Tuner: vary panel sizes |

### Suggestion (Score Impact: 0)

| ID | Name | Detection | Fix Agent |
|----|------|-----------|-----------|
| AP-15 | **Theme Drift** | Colors present that don't match current theme | Theme Builder: re-apply theme |
| AP-16 | **CVD Unsafe** | Status colors confusable under colorblind simulation | Theme Builder: adjust status hues |

---

## 3. Design Language Conformance Checklists

### Neumorphic

- [ ] Three-tier depth: canvas (darkest) < panel (mid) < input (lightest)
- [ ] `strokeWidth: 1` on all containers (not 0, not 2)
- [ ] Accent color on KPI row borders only (nowhere else)
- [ ] `cardRadius: 8` (consistent, not mixed)
- [ ] Sparkline area suffix: `"22"` (13% opacity — subtle)
- [ ] `areaOpacity: 0.15` on area charts
- [ ] No `backgroundColor` on single-value panels
- [ ] Table header darker than panel (same tier as canvas or between canvas/panel)

### Glassmorphic

- [ ] Panel fills use translucent alpha (e.g., `"#1A104018"` — base + `18` suffix)
- [ ] Panel borders: `#FFFFFF1A` (white at 10%)
- [ ] `plotBackground: "transparent"` on all charts
- [ ] `areaOpacity: 0.12` or lower on area charts
- [ ] Sparkline area suffix: `"15"` (8% opacity — ghostly)
- [ ] `cardRadius: 12` (rounded glass)
- [ ] No solid-fill panels (breaks glass metaphor)
- [ ] Rich, vivid dashboard background (shows through glass)

### Flat Minimal

- [ ] `strokeWidth: 0` or `strokeColor: "transparent"` on all containers
- [ ] `cardRadius: 0-4` (nearly square)
- [ ] Accent color used for exactly ONE purpose per tab
- [ ] No shadows or depth cues
- [ ] Wide spacing between panels (whitespace-driven layout)
- [ ] `areaOpacity: 0.20` (needs presence without depth)
- [ ] Table header: accent color OR recessive (not both)

---

## 4. Instruction Generation Rules

### Mapping Findings to Agent Instructions

Each finding must produce an instruction with:

| Field | Required | Description |
|-------|----------|-------------|
| `target_agent` | Yes | `"Theme Builder"`, `"Viz Tuner"`, or `"manual"` |
| `instruction` | Yes | Natural language instruction the agent can execute |
| `properties` | Yes | `current` value, `suggested` value, `theme_key` or `viz_option` |
| `severity` | Yes | `"critical"`, `"warning"`, `"suggestion"` |

### Agent Routing Rules

| Finding Category | Primary Agent | Fallback |
|-----------------|---------------|----------|
| Contrast (text/bg) | Theme Builder | — |
| Color harmony | Theme Builder | — |
| Spacing/gaps | Viz Tuner | manual |
| Font sizes | Viz Tuner | — |
| Theme drift | Theme Builder | — |
| Border radius | Theme Builder | — |
| Colorblind safety | Theme Builder | — |
| Panel sizing | Viz Tuner | manual |
| Design language adherence | Theme Builder | — |
| Visual hierarchy | Theme Builder + Viz Tuner | Split by what needs changing |

### Instruction Quality Criteria

Good instructions are:
- **Specific**: "Change majorColor on viz_kpi_errors from #62929E to #8DCDD9" not "fix the contrast"
- **Actionable**: Reference the exact property name the agent should modify
- **Evidenced**: Cite the measurement (e.g., "4.1:1 ratio, needs 4.5:1")
- **Self-contained**: The target agent shouldn't need to re-analyze to understand what to do

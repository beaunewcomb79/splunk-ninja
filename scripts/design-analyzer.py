#!/usr/bin/env python3
"""
Design Analyzer — Splunk Ninja Visual Design Metrics
=====================================================
Algorithmic design analysis for Dashboard Studio dashboards.
Computes WCAG contrast ratios, color harmony scores, spacing consistency,
theme drift detection, and colorblind safety simulation.

Usage:
  python3 scripts/design-analyzer.py --screenshot /tmp/dashboard.png
  python3 scripts/design-analyzer.py --theme themes/ocean-glass.json --dashboard projects/X/dashboards/Y.json
  python3 scripts/design-analyzer.py --screenshot /tmp/dash.png --dom-data /tmp/dom.json --theme themes/X.json

All arguments optional — runs whichever analyses have data for.
Output: JSON to stdout with scores (1-5) and findings.
"""

from __future__ import annotations

import sys
import os
import json
import math
import argparse
import re
from collections import Counter
from typing import Optional

# ─── Color Math (inlined from color-engine.py for standalone use) ─────────────

def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip('#')
    if len(h) == 8:
        h = h[:6]  # strip alpha
    if len(h) != 6:
        raise ValueError(f"Invalid hex color: #{h}")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def rgb_to_hex(r: int, g: int, b: int) -> str:
    r = max(0, min(255, round(r)))
    g = max(0, min(255, round(g)))
    b = max(0, min(255, round(b)))
    return f"#{r:02X}{g:02X}{b:02X}"


def _linear(c: float) -> float:
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(r: int, g: int, b: int) -> float:
    return 0.2126 * _linear(r) + 0.7152 * _linear(g) + 0.0722 * _linear(b)


def wcag_contrast(hex1: str, hex2: str) -> float:
    l1 = relative_luminance(*hex_to_rgb(hex1))
    l2 = relative_luminance(*hex_to_rgb(hex2))
    lighter, darker = max(l1, l2), min(l1, l2)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def rgb_to_oklch(r: int, g: int, b: int) -> tuple[float, float, float]:
    lr, lg, lb = _linear(r), _linear(g), _linear(b)
    x = 0.4124 * lr + 0.3576 * lg + 0.1805 * lb
    y = 0.2126 * lr + 0.7152 * lg + 0.0722 * lb
    z = 0.0193 * lr + 0.1192 * lg + 0.9505 * lb
    l = 0.8189330101 * x + 0.3618667424 * y - 0.1288597137 * z
    m = 0.0329845436 * x + 0.9293118715 * y + 0.0361456387 * z
    s = 0.0482003018 * x + 0.2643662691 * y + 0.6338517070 * z
    l_ = abs(l) ** (1/3) * (1 if l >= 0 else -1)
    m_ = abs(m) ** (1/3) * (1 if m >= 0 else -1)
    s_ = abs(s) ** (1/3) * (1 if s >= 0 else -1)
    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    b_ = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    C = math.sqrt(a * a + b_ * b_)
    H = math.degrees(math.atan2(b_, a)) % 360
    return (L, C, H)


def css_color_to_hex(css: str) -> Optional[str]:
    """Parse CSS rgb(r,g,b) or rgba(r,g,b,a) or hex string to #RRGGBB."""
    css = css.strip()
    if css.startswith('#'):
        h = css.lstrip('#')
        if len(h) in (6, 8):
            return '#' + h[:6].upper()
        if len(h) == 3:
            return '#' + ''.join(c * 2 for c in h).upper()
        return None

    m = re.match(r'rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)', css)
    if m:
        return rgb_to_hex(int(m.group(1)), int(m.group(2)), int(m.group(3)))

    if css in ('transparent', 'inherit', 'initial', 'unset', ''):
        return None

    return None


# ─── Colorblind Simulation Matrices ──────────────────────────────────────────
# Standard Brettel/Vie'not transformation matrices for CVD simulation

CVD_MATRICES = {
    "protanopia": [
        [0.56667, 0.43333, 0.00000],
        [0.55833, 0.44167, 0.00000],
        [0.00000, 0.24167, 0.75833],
    ],
    "deuteranopia": [
        [0.62500, 0.37500, 0.00000],
        [0.70000, 0.30000, 0.00000],
        [0.00000, 0.30000, 0.70000],
    ],
    "tritanopia": [
        [0.95000, 0.05000, 0.00000],
        [0.00000, 0.43333, 0.56667],
        [0.00000, 0.47500, 0.52500],
    ],
}


def simulate_cvd(r: int, g: int, b: int, matrix: list[list[float]]) -> tuple[int, int, int]:
    """Apply a color vision deficiency simulation matrix to an RGB color."""
    nr = round(matrix[0][0] * r + matrix[0][1] * g + matrix[0][2] * b)
    ng = round(matrix[1][0] * r + matrix[1][1] * g + matrix[1][2] * b)
    nb = round(matrix[2][0] * r + matrix[2][1] * g + matrix[2][2] * b)
    return (max(0, min(255, nr)), max(0, min(255, ng)), max(0, min(255, nb)))


# ─── Screenshot Analysis (Pillow) ────────────────────────────────────────────

def analyze_screenshot(path: str) -> dict:
    """Extract visual metrics from a dashboard screenshot."""
    try:
        from PIL import Image
    except ImportError:
        return {"error": "Pillow not installed — pip install Pillow"}

    img = Image.open(path).convert('RGB')
    width, height = img.size
    pixels = list(img.getdata())
    total = len(pixels)

    # ── Dominant colors (quantize to reduce noise) ──
    quantized = img.quantize(colors=20, method=Image.Quantize.MEDIANCUT)
    palette_data = quantized.getpalette()[:60]  # 20 colors * 3 channels
    dominant_colors = []
    for i in range(0, len(palette_data), 3):
        dominant_colors.append(rgb_to_hex(palette_data[i], palette_data[i+1], palette_data[i+2]))

    # Count how much area each quantized color occupies
    qpixels = list(quantized.getdata())
    color_counts = Counter(qpixels)
    color_areas = []
    for idx, count in color_counts.most_common(10):
        if idx * 3 + 2 < len(palette_data):
            r, g, b = palette_data[idx*3], palette_data[idx*3+1], palette_data[idx*3+2]
            color_areas.append({
                "color": rgb_to_hex(r, g, b),
                "percentage": round(count / total * 100, 1),
            })

    # ── Distinct hue count ──
    hue_buckets = set()
    sample_step = max(1, total // 5000)  # sample ~5000 pixels
    for i in range(0, total, sample_step):
        r, g, b = pixels[i]
        L, C, H = rgb_to_oklch(r, g, b)
        if C > 0.05:  # only count chromatic pixels
            hue_buckets.add(round(H / 30) * 30)  # 30-degree buckets
    distinct_hues = len(hue_buckets)

    # ── Visual weight distribution (brightness per quadrant) ──
    quadrants = {"top_left": [], "top_right": [], "bottom_left": [], "bottom_right": []}
    mid_x, mid_y = width // 2, height // 2
    for i in range(0, total, sample_step):
        r, g, b = pixels[i]
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        x = (i % width)
        y = (i // width)
        if y < mid_y:
            if x < mid_x:
                quadrants["top_left"].append(lum)
            else:
                quadrants["top_right"].append(lum)
        else:
            if x < mid_x:
                quadrants["bottom_left"].append(lum)
            else:
                quadrants["bottom_right"].append(lum)

    quad_avg = {}
    for k, vals in quadrants.items():
        quad_avg[k] = round(sum(vals) / len(vals), 1) if vals else 0

    # Visual weight imbalance (max difference between any two quadrants)
    quad_values = list(quad_avg.values())
    weight_imbalance = round(max(quad_values) - min(quad_values), 1) if quad_values else 0

    # ── Whitespace ratio (dark pixels that are likely background) ──
    dark_count = sum(1 for r, g, b in pixels[::sample_step]
                     if (0.299 * r + 0.587 * g + 0.114 * b) < 30)
    sampled = total // sample_step
    whitespace_ratio = round(dark_count / sampled * 100, 1) if sampled else 0

    return {
        "dimensions": {"width": width, "height": height},
        "dominant_colors": color_areas[:10],
        "distinct_hues": distinct_hues,
        "visual_weight": quad_avg,
        "weight_imbalance": weight_imbalance,
        "background_ratio": whitespace_ratio,
    }


# ─── Colorblind Simulation ───────────────────────────────────────────────────

def analyze_colorblind_safety(status_colors: dict[str, str]) -> dict:
    """Check if status colors remain distinguishable under CVD simulation."""
    results = {}

    for cvd_type, matrix in CVD_MATRICES.items():
        simulated = {}
        for name, hex_c in status_colors.items():
            try:
                r, g, b = hex_to_rgb(hex_c)
                sr, sg, sb = simulate_cvd(r, g, b, matrix)
                simulated[name] = rgb_to_hex(sr, sg, sb)
            except (ValueError, TypeError):
                continue

        # Check critical vs healthy distinction (most important)
        if "critical" in simulated and "healthy" in simulated:
            contrast = wcag_contrast(simulated["critical"], simulated["healthy"])
            safe = contrast >= 2.0  # need at least 2:1 to distinguish
        else:
            contrast = 0
            safe = False

        results[cvd_type] = {
            "safe": safe,
            "critical_healthy_contrast": contrast,
            "simulated_colors": simulated,
        }

    return results


def simulate_colorblind_screenshot(path: str, output_dir: str) -> dict:
    """Generate colorblind-simulated versions of a screenshot."""
    try:
        from PIL import Image
    except ImportError:
        return {"error": "Pillow not installed"}

    img = Image.open(path).convert('RGB')
    saved = {}

    for cvd_type, matrix in CVD_MATRICES.items():
        sim_img = img.copy()
        pixels = sim_img.load()
        w, h = sim_img.size
        for y in range(h):
            for x in range(w):
                r, g, b = pixels[x, y]
                pixels[x, y] = simulate_cvd(r, g, b, matrix)

        out_path = os.path.join(output_dir, f"cvd-{cvd_type}.png")
        sim_img.save(out_path)
        saved[cvd_type] = out_path

    return saved


# ─── DOM-Based Contrast Analysis ─────────────────────────────────────────────

def analyze_contrast(dom_data: dict) -> list[dict]:
    """Compute WCAG contrast ratios from extracted DOM color data."""
    findings = []
    finding_id = 0

    for item in dom_data.get("colors", []):
        fg_hex = css_color_to_hex(item.get("color", ""))
        bg_hex = css_color_to_hex(item.get("bg", ""))

        if not fg_hex or not bg_hex:
            continue
        if fg_hex == bg_hex:
            continue

        try:
            ratio = wcag_contrast(fg_hex, bg_hex)
        except (ValueError, TypeError):
            continue

        font_size = item.get("fontSize", "16px")
        size_px = float(re.search(r'[\d.]+', font_size).group()) if re.search(r'[\d.]+', font_size) else 16
        is_large = size_px >= 24 or (size_px >= 18.66 and "bold" in item.get("fontWeight", "").lower())
        required_ratio = 3.0 if is_large else 4.5

        if ratio < required_ratio:
            finding_id += 1
            # Suggest a lighter foreground color
            fg_r, fg_g, fg_b = hex_to_rgb(fg_hex)
            fg_L, fg_C, fg_H = rgb_to_oklch(fg_r, fg_g, fg_b)
            severity = "critical" if ratio < 3.0 else "warning"
            findings.append({
                "id": f"CONTRAST-{finding_id:03d}",
                "category": "contrast",
                "severity": severity,
                "description": f"Text '{item.get('text', '')[:30]}' ({fg_hex}) on background ({bg_hex}) = {ratio}:1 ratio (needs {required_ratio}:1 for WCAG AA {'large' if is_large else 'normal'} text)",
                "element": item.get("id", item.get("tag", "unknown")),
                "current_value": fg_hex,
                "suggested_value": None,  # agent will compute better suggestion via vision
                "target_agent": "theme-builder",
                "target_property": "text color or majorColor",
            })

    return findings


# ─── Spacing Consistency ──────────────────────────────────────────────────────

def analyze_spacing(dom_data: dict) -> list[dict]:
    """Analyze panel spacing consistency from DOM extraction data."""
    findings = []
    panels = dom_data.get("panels", [])
    if len(panels) < 2:
        return findings

    # Extract bounding rects
    rects = []
    for p in panels:
        rect = p.get("rect", {})
        if all(k in rect for k in ("x", "y", "width", "height")):
            rects.append({
                "id": p.get("id", "unknown"),
                "x": rect["x"], "y": rect["y"],
                "w": rect["width"], "h": rect["height"],
            })

    if len(rects) < 2:
        return findings

    # Find horizontal gaps between adjacent panels (same row)
    rects.sort(key=lambda r: (round(r["y"] / 20), r["x"]))  # group by ~row
    gaps = []
    border_radii = set()

    for i in range(len(rects) - 1):
        a, b = rects[i], rects[i + 1]
        # Same row if y-coords within 20px
        if abs(a["y"] - b["y"]) < 20:
            gap = b["x"] - (a["x"] + a["w"])
            if 0 < gap < 200:
                gaps.append(gap)

    for p in panels:
        br = p.get("borderRadius", "0")
        br_val = re.search(r'[\d.]+', str(br))
        if br_val:
            border_radii.add(round(float(br_val.group())))

    # Check spacing consistency
    if gaps:
        mean_gap = sum(gaps) / len(gaps)
        std_gap = (sum((g - mean_gap) ** 2 for g in gaps) / len(gaps)) ** 0.5
        if std_gap > mean_gap * 0.3 and std_gap > 5:
            findings.append({
                "id": "SPACING-001",
                "category": "spacing",
                "severity": "warning",
                "description": f"Inconsistent panel gaps: mean={mean_gap:.0f}px, std={std_gap:.0f}px. Gaps range from {min(gaps):.0f}px to {max(gaps):.0f}px.",
                "element": "layout",
                "current_value": f"std={std_gap:.0f}",
                "suggested_value": f"uniform {mean_gap:.0f}px gaps",
                "target_agent": "viz-tuner",
                "target_property": "layout positions",
            })

    # Check border radius consistency
    if len(border_radii) > 1:
        findings.append({
            "id": "SPACING-002",
            "category": "spacing",
            "severity": "warning",
            "description": f"Inconsistent border radii: {sorted(border_radii)}px across panels. Should be uniform per design language.",
            "element": "layout",
            "current_value": str(sorted(border_radii)),
            "suggested_value": f"{max(border_radii)}px (use theme cardRadius)",
            "target_agent": "theme-builder",
            "target_property": "shapes.cardRadius",
        })

    return findings


# ─── Color Harmony Analysis ──────────────────────────────────────────────────

def analyze_harmony(colors: list[str]) -> dict:
    """Score color harmony based on OKLCH hue relationships."""
    if len(colors) < 2:
        return {"score": 5.0, "type": "monochromatic", "findings": []}

    hues = []
    for hex_c in colors:
        try:
            r, g, b = hex_to_rgb(hex_c)
            L, C, H = rgb_to_oklch(r, g, b)
            if C > 0.05:  # only chromatic colors
                hues.append(H)
        except (ValueError, TypeError):
            continue

    if len(hues) < 2:
        return {"score": 4.0, "type": "achromatic", "findings": []}

    # Check for harmony types
    hue_diffs = []
    for i in range(len(hues)):
        for j in range(i + 1, len(hues)):
            diff = abs(hues[i] - hues[j])
            if diff > 180:
                diff = 360 - diff
            hue_diffs.append(diff)

    avg_diff = sum(hue_diffs) / len(hue_diffs) if hue_diffs else 0
    max_diff = max(hue_diffs) if hue_diffs else 0

    findings = []

    # Score based on hue spread
    # Ideal: complementary (150-180), triadic (~120), analogous (15-45)
    if max_diff < 30:
        harmony_type = "analogous"
        score = 4.0
    elif 100 <= avg_diff <= 140:
        harmony_type = "triadic"
        score = 5.0
    elif 150 <= avg_diff <= 180:
        harmony_type = "complementary"
        score = 4.5
    elif max_diff > 300:
        harmony_type = "scattered"
        score = 2.5
        findings.append({
            "id": "HARMONY-001",
            "category": "color_harmony",
            "severity": "warning",
            "description": f"Color palette spans {max_diff:.0f} degrees of the hue wheel — may appear chaotic. Consider constraining to 2-3 hue families.",
            "element": "palette",
            "current_value": f"{len(hues)} distinct hues, {max_diff:.0f}deg spread",
            "suggested_value": "Limit to 3-4 hue families",
            "target_agent": "theme-builder",
            "target_property": "seriesColors",
        })
    else:
        harmony_type = "split-complementary"
        score = 4.0

    # Check for rainbow soup (too many distinct hues)
    hue_30_buckets = set(round(h / 30) * 30 for h in hues)
    if len(hue_30_buckets) > 7:
        score = max(1.0, score - 1.5)
        findings.append({
            "id": "HARMONY-002",
            "category": "color_harmony",
            "severity": "warning",
            "description": f"Rainbow soup: {len(hue_30_buckets)} distinct hue families detected. Dashboards read best with 3-5 hue families.",
            "element": "palette",
            "current_value": f"{len(hue_30_buckets)} hue families",
            "suggested_value": "Reduce to 4-5 hue families",
            "target_agent": "theme-builder",
            "target_property": "seriesColors",
        })

    return {"score": score, "type": harmony_type, "findings": findings}


# ─── Theme Drift Detection ───────────────────────────────────────────────────

def collect_dashboard_colors(dashboard: dict) -> dict[str, list[str]]:
    """Extract all color values from a dashboard JSON, keyed by viz ID."""
    colors_by_viz = {}
    COLOR_KEYS = {
        "majorColor", "backgroundColor", "sparklineStrokeColor", "sparklineAreaColor",
        "trendColor", "fillColor", "strokeColor", "fontColor", "gaugeColor",
        "headerBackgroundColor", "headerColor", "seriesColors",
    }

    for viz_id, viz in dashboard.get("visualizations", {}).items():
        viz_colors = []
        for key in COLOR_KEYS:
            val = viz.get("options", {}).get(key)
            if isinstance(val, str) and val.startswith('#') and len(val) in (7, 9):
                viz_colors.append(val[:7].upper())
            elif isinstance(val, list):
                for v in val:
                    if isinstance(v, str) and v.startswith('#') and len(v) in (7, 9):
                        viz_colors.append(v[:7].upper())
        if viz_colors:
            colors_by_viz[viz_id] = viz_colors

    return colors_by_viz


def collect_theme_colors(theme: dict) -> set[str]:
    """Collect all color values defined in a theme JSON."""
    colors = set()

    def walk(obj):
        if isinstance(obj, str):
            if obj.startswith('#') and len(obj) in (7, 9):
                colors.add(obj[:7].upper())
        elif isinstance(obj, list):
            for item in obj:
                walk(item)
        elif isinstance(obj, dict):
            for v in obj.values():
                walk(v)

    # Walk the relevant theme sections
    for section in ("seriesColors", "status", "trend", "backgrounds", "text",
                     "vizDefaults", "layout", "shapes", "semantic"):
        if section in theme:
            walk(theme[section])

    return colors


def analyze_theme_drift(dashboard: dict, theme: dict) -> list[dict]:
    """Find colors in the dashboard that don't match the theme definition."""
    findings = []
    theme_colors = collect_theme_colors(theme)
    dashboard_colors = collect_dashboard_colors(dashboard)

    # Also add transparent and common non-theme values as acceptable
    acceptable = theme_colors | {"#000000", "TRANSPARENT"}

    drift_count = 0
    placeholder_count = 0

    for viz_id, colors in dashboard_colors.items():
        for color in colors:
            if color == "#000000":
                placeholder_count += 1
            elif color not in acceptable:
                drift_count += 1
                if drift_count <= 5:  # cap findings at 5 to avoid noise
                    findings.append({
                        "id": f"DRIFT-{drift_count:03d}",
                        "category": "theme_fidelity",
                        "severity": "warning",
                        "description": f"Color {color} in {viz_id} does not appear in the applied theme. May be stale from a previous theme.",
                        "element": viz_id,
                        "current_value": color,
                        "suggested_value": "Replace with nearest theme color",
                        "target_agent": "theme-builder",
                        "target_property": "viz color option",
                    })

    if placeholder_count > 0:
        findings.insert(0, {
            "id": "DRIFT-000",
            "category": "theme_fidelity",
            "severity": "critical",
            "description": f"Found {placeholder_count} #000000 placeholder colors that were never themed.",
            "element": "multiple visualizations",
            "current_value": "#000000",
            "suggested_value": "Run Theme Builder to replace placeholders",
            "target_agent": "theme-builder",
            "target_property": "all color properties",
        })

    return findings, drift_count, placeholder_count


# ─── Font Consistency ─────────────────────────────────────────────────────────

def analyze_fonts(dom_data: dict) -> list[dict]:
    """Check font size consistency from DOM data."""
    findings = []
    sizes = []

    for item in dom_data.get("colors", []):
        fs = item.get("fontSize", "")
        m = re.search(r'([\d.]+)', fs)
        if m:
            sizes.append(float(m.group(1)))

    if not sizes:
        return findings

    distinct_sizes = sorted(set(round(s) for s in sizes))
    if len(distinct_sizes) > 5:
        findings.append({
            "id": "FONT-001",
            "category": "typography",
            "severity": "warning",
            "description": f"Font salad: {len(distinct_sizes)} distinct font sizes detected ({distinct_sizes[:8]}). Best practice is 3-4 sizes max.",
            "element": "typography",
            "current_value": f"{len(distinct_sizes)} sizes",
            "suggested_value": "Consolidate to 3-4 sizes",
            "target_agent": "viz-tuner",
            "target_property": "font sizes",
        })

    return findings


# ─── Score Computation ────────────────────────────────────────────────────────

def compute_scores(
    contrast_findings: list,
    harmony_result: dict,
    spacing_findings: list,
    drift_findings: list,
    font_findings: list,
    screenshot_data: Optional[dict],
    colorblind_data: Optional[dict],
) -> dict:
    """Aggregate all findings into 1-5 dimension scores."""

    # Contrast score: start at 5, subtract per finding
    contrast_score = 5.0
    for f in contrast_findings:
        contrast_score -= 1.5 if f["severity"] == "critical" else 0.5
    contrast_score = max(1.0, min(5.0, contrast_score))

    # Harmony score: from harmony analysis
    harmony_score = harmony_result.get("score", 4.0)

    # Layout/spacing score
    spacing_score = 5.0
    for f in spacing_findings:
        spacing_score -= 1.0 if f["severity"] == "critical" else 0.5
    if screenshot_data:
        if screenshot_data.get("weight_imbalance", 0) > 40:
            spacing_score -= 1.0
    spacing_score = max(1.0, min(5.0, spacing_score))

    # Typography score
    typography_score = 5.0
    for f in font_findings:
        typography_score -= 1.0
    typography_score = max(1.0, min(5.0, typography_score))

    # Theme fidelity score
    fidelity_score = 5.0
    for f in drift_findings:
        fidelity_score -= 1.5 if f["severity"] == "critical" else 0.5
    fidelity_score = max(1.0, min(5.0, fidelity_score))

    # Accessibility score
    accessibility_score = 5.0
    critical_contrast = sum(1 for f in contrast_findings if f["severity"] == "critical")
    accessibility_score -= critical_contrast * 1.0
    if colorblind_data:
        unsafe_count = sum(1 for v in colorblind_data.values()
                          if isinstance(v, dict) and not v.get("safe", True))
        accessibility_score -= unsafe_count * 0.5
    accessibility_score = max(1.0, min(5.0, accessibility_score))

    # Overall: weighted average
    weights = {
        "contrast": 1.5,
        "color_harmony": 1.0,
        "layout_balance": 1.0,
        "typography": 1.0,
        "theme_fidelity": 1.0,
        "accessibility": 1.3,
    }
    scores = {
        "contrast": round(contrast_score, 1),
        "color_harmony": round(harmony_score, 1),
        "layout_balance": round(spacing_score, 1),
        "typography": round(typography_score, 1),
        "theme_fidelity": round(fidelity_score, 1),
        "accessibility": round(accessibility_score, 1),
    }
    total_weight = sum(weights.values())
    overall = sum(scores[k] * weights[k] for k in weights) / total_weight
    scores["overall"] = round(overall, 1)

    return scores


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Splunk Ninja Design Analyzer — algorithmic design metrics"
    )
    parser.add_argument("--screenshot", metavar="PATH", help="Path to dashboard screenshot PNG")
    parser.add_argument("--theme", metavar="PATH", help="Path to theme JSON file")
    parser.add_argument("--dashboard", metavar="PATH", help="Path to dashboard JSON file")
    parser.add_argument("--dom-data", metavar="PATH", help="Path to DOM extraction JSON")
    parser.add_argument("--colorblind-sim", action="store_true",
                        help="Generate colorblind simulation screenshots (slow)")
    parser.add_argument("--output-dir", metavar="DIR", default="/tmp",
                        help="Directory for simulation outputs (default: /tmp)")

    args = parser.parse_args()

    if not any([args.screenshot, args.theme, args.dashboard, args.dom_data]):
        parser.error("At least one input is required (--screenshot, --theme, --dashboard, or --dom-data)")

    all_findings = []
    screenshot_data = None
    harmony_result = {"score": 4.0, "type": "unknown", "findings": []}
    colorblind_data = None
    drift_count = 0
    placeholder_count = 0
    contrast_findings = []
    spacing_findings = []
    font_findings = []
    drift_findings = []

    # ── Screenshot analysis ──
    if args.screenshot and os.path.exists(args.screenshot):
        print("[INFO] Analyzing screenshot...", file=sys.stderr)
        screenshot_data = analyze_screenshot(args.screenshot)

        # Harmony from dominant screenshot colors
        dominant_hexes = [c["color"] for c in screenshot_data.get("dominant_colors", [])]
        harmony_result = analyze_harmony(dominant_hexes)
        all_findings.extend(harmony_result.get("findings", []))

    # ── DOM-based analysis ──
    if args.dom_data and os.path.exists(args.dom_data):
        print("[INFO] Analyzing DOM data...", file=sys.stderr)
        with open(args.dom_data) as f:
            dom_data = json.load(f)

        contrast_findings = analyze_contrast(dom_data)
        all_findings.extend(contrast_findings)

        spacing_findings = analyze_spacing(dom_data)
        all_findings.extend(spacing_findings)

        font_findings = analyze_fonts(dom_data)
        all_findings.extend(font_findings)

    # ── Theme + dashboard analysis ──
    dashboard = None
    theme = None

    if args.dashboard and os.path.exists(args.dashboard):
        with open(args.dashboard) as f:
            dashboard = json.load(f)

    if args.theme and os.path.exists(args.theme):
        with open(args.theme) as f:
            theme = json.load(f)

    if dashboard and theme:
        print("[INFO] Checking theme drift...", file=sys.stderr)
        drift_findings, drift_count, placeholder_count = analyze_theme_drift(dashboard, theme)
        all_findings.extend(drift_findings)

        # Also check harmony from theme series colors
        series = theme.get("seriesColors", [])
        if series:
            th = analyze_harmony(series)
            if th["score"] < harmony_result["score"]:
                harmony_result = th
                all_findings.extend(th.get("findings", []))

    # ── Colorblind analysis ──
    if theme:
        status = theme.get("status", {})
        if status:
            colorblind_data = analyze_colorblind_safety(status)

    if args.colorblind_sim and args.screenshot and os.path.exists(args.screenshot):
        print("[INFO] Generating colorblind simulations...", file=sys.stderr)
        sim_paths = simulate_colorblind_screenshot(args.screenshot, args.output_dir)
        if colorblind_data is None:
            colorblind_data = {}
        colorblind_data["simulation_files"] = sim_paths

    # ── Compute scores ──
    scores = compute_scores(
        contrast_findings, harmony_result, spacing_findings,
        drift_findings, font_findings, screenshot_data, colorblind_data,
    )

    # ── Build output ──
    output = {
        "scores": scores,
        "findings": all_findings,
        "metrics": {
            "total_findings": len(all_findings),
            "critical": sum(1 for f in all_findings if f.get("severity") == "critical"),
            "warnings": sum(1 for f in all_findings if f.get("severity") == "warning"),
            "suggestions": sum(1 for f in all_findings if f.get("severity") == "suggestion"),
            "harmony_type": harmony_result.get("type", "unknown"),
            "drift_count": drift_count,
            "placeholder_count": placeholder_count,
        },
    }

    if screenshot_data:
        output["screenshot_analysis"] = screenshot_data
    if colorblind_data:
        output["colorblind_safety"] = colorblind_data

    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()

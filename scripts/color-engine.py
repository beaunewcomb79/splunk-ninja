#!/usr/bin/env python3
"""
Color Engine — Splunk Ninja Theme Generator
============================================
Converts seed colors (from prompt, URL, or API) into a complete Splunk theme palette.

Usage:
  python3 scripts/color-engine.py --url "https://coolors.co/palette/264653-2a9d8f-e9c46a"
  python3 scripts/color-engine.py --hex "#264653,#2a9d8f,#e9c46a,#f4a261,#e76f51"
  python3 scripts/color-engine.py --generate          # Calls Colormind for a palette
  python3 scripts/color-engine.py --generate --style glassmorphic

Output: JSON to stdout (the `palette` block + all existing theme color sections)
"""

from __future__ import annotations

import sys
import json
import math
import re
import argparse
import urllib.request
import urllib.parse
from typing import Optional


# ─── OKLCH Color Math (pure Python, no deps) ────────────────────────────────

def hex_to_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip('#')
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def rgb_to_hex(r: float, g: float, b: float) -> str:
    r = max(0, min(255, round(r)))
    g = max(0, min(255, round(g)))
    b = max(0, min(255, round(b)))
    return f"#{r:02X}{g:02X}{b:02X}"


def _linear(c: float) -> float:
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _srgb(c: float) -> float:
    return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def rgb_to_oklch(r: int, g: int, b: int) -> tuple[float, float, float]:
    """Convert sRGB (0-255) → OKLCH (L: 0-1, C: 0-0.4, H: 0-360)."""
    # sRGB → linear
    lr, lg, lb = _linear(r), _linear(g), _linear(b)

    # linear RGB → XYZ (D65)
    x = 0.4124 * lr + 0.3576 * lg + 0.1805 * lb
    y = 0.2126 * lr + 0.7152 * lg + 0.0722 * lb
    z = 0.0193 * lr + 0.1192 * lg + 0.9505 * lb

    # XYZ → LMS (Oklab M1)
    l = 0.8189330101 * x + 0.3618667424 * y - 0.1288597137 * z
    m = 0.0329845436 * x + 0.9293118715 * y + 0.0361456387 * z
    s = 0.0482003018 * x + 0.2643662691 * y + 0.6338517070 * z

    # Cube root
    l_, m_, s_ = l ** (1/3), m ** (1/3), s ** (1/3)

    # LMS' → Lab (Oklab M2)
    L =  0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    a = +1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    b_ = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_

    # Lab → LCH
    C = math.sqrt(a * a + b_ * b_)
    H = math.degrees(math.atan2(b_, a)) % 360

    return (L, C, H)


def _oklch_to_linear_rgb(L: float, C: float, H: float) -> tuple[float, float, float]:
    """OKLCH → linear RGB (may be out of gamut)."""
    a = C * math.cos(math.radians(H))
    b = C * math.sin(math.radians(H))
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    x = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    y = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    z = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    r = +3.2406 * x - 1.5372 * y - 0.4986 * z
    g = -0.9689 * x + 1.8758 * y + 0.0415 * z
    b_ = 0.0557 * x - 0.2040 * y + 1.0570 * z
    return r, g, b_


def oklch_to_rgb(L: float, C: float, H: float) -> tuple[int, int, int]:
    """
    Convert OKLCH → sRGB (0-255) with gamut mapping.
    Reduces chroma iteratively until all channels are within [0, 1].
    This prevents the orange→red clipping artifact at lower lightnesses.
    """
    c = C
    # Binary-search chroma reduction to fit sRGB gamut
    lo, hi = 0.0, c
    for _ in range(16):  # 16 iterations → precision < 2^-16 of original chroma
        r, g, b_ = _oklch_to_linear_rgb(L, c, H)
        if r <= 1.001 and g >= -0.001 and b_ >= -0.001 and \
           r >= -0.001 and g <= 1.001 and b_ <= 1.001:
            lo = c
            break
        hi = c
        c = (lo + hi) / 2

    r, g, b_ = _oklch_to_linear_rgb(L, lo, H)
    r  = max(0.0, min(1.0, r))
    g  = max(0.0, min(1.0, g))
    b_ = max(0.0, min(1.0, b_))
    return (
        round(_srgb(r)  * 255),
        round(_srgb(g)  * 255),
        round(_srgb(b_) * 255),
    )


def relative_luminance(r: int, g: int, b: int) -> float:
    lr, lg, lb = _linear(r), _linear(g), _linear(b)
    return 0.2126 * lr + 0.7152 * lg + 0.0722 * lb


def wcag_contrast(hex1: str, hex2: str) -> float:
    l1 = relative_luminance(*hex_to_rgb(hex1))
    l2 = relative_luminance(*hex_to_rgb(hex2))
    lighter, darker = max(l1, l2), min(l1, l2)
    return round((lighter + 0.05) / (darker + 0.05), 2)


# ─── URL Parsers ─────────────────────────────────────────────────────────────

def parse_url(url: str) -> list[str]:
    """Extract hex colors from a palette URL. Returns list of '#RRGGBB' strings."""
    url = url.strip()

    # Coolors: coolors.co/palette/264653-2a9d8f-... or coolors.co/264653-2a9d8f-...
    m = re.search(r'coolors\.co(?:/palette)?/([0-9a-fA-F]{6}(?:-[0-9a-fA-F]{6})+)', url)
    if m:
        return ['#' + h.upper() for h in m.group(1).split('-')]

    # Realtime Colors: realtimecolors.com/?colors=264653-2a9d8f-...
    m = re.search(r'[?&]colors=([0-9a-fA-F]{6}(?:-[0-9a-fA-F]{6})+)', url)
    if m:
        return ['#' + h.upper() for h in m.group(1).split('-')]

    # Color Hunt: colorhunt.co/palette/264653... (8-char concatenated pairs)
    m = re.search(r'colorhunt\.co/palette/([0-9a-fA-F]{24,32})', url)
    if m:
        raw = m.group(1)
        return ['#' + raw[i:i+6].upper() for i in range(0, len(raw), 6)]

    # Generic: extract all 6-digit hex strings from any URL
    hexes = re.findall(r'(?<![0-9a-fA-F])([0-9a-fA-F]{6})(?![0-9a-fA-F])', url)
    if hexes:
        return ['#' + h.upper() for h in hexes[:8]]

    raise ValueError(f"Could not extract palette from URL: {url}")


def parse_hex_list(raw: str) -> list[str]:
    """Parse a comma/space separated hex string. '#264653, #2a9d8f ...' """
    hexes = re.findall(r'#?([0-9a-fA-F]{6})', raw)
    if not hexes:
        raise ValueError(f"No valid hex colors found in: {raw}")
    return ['#' + h.upper() for h in hexes[:8]]


# ─── Colormind API ───────────────────────────────────────────────────────────

def colormind_generate(seeds: list[str] | None = None, model: str = "default") -> list[str]:
    """
    Call Colormind API to generate/complete a 5-color palette.
    seeds: list of up to 2 hex colors to anchor the palette (others filled as "N")
    """
    input_colors = []
    for i in range(5):
        if seeds and i < len(seeds):
            r, g, b = hex_to_rgb(seeds[i])
            input_colors.append([r, g, b])
        else:
            input_colors.append("N")

    payload = json.dumps({"input": input_colors, "model": model}).encode()

    try:
        req = urllib.request.Request(
            "http://colormind.io/api/",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
            return ['#' + '%02X%02X%02X' % tuple(c) for c in data["result"]]
    except Exception as e:
        print(f"[WARN] Colormind unavailable ({e}), generating analytically", file=sys.stderr)
        return None


def thecolorapi_scheme(hex_color: str, mode: str = "triad", count: int = 5) -> list[str]:
    """
    Call thecolorapi.com to get a color scheme.
    mode: analogic | complement | analogic-complement | triad | quad
    """
    h = hex_color.lstrip('#')
    url = f"https://www.thecolorapi.com/scheme?hex={h}&mode={mode}&count={count}&format=json"
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            data = json.loads(resp.read())
            return ['#' + c["hex"]["clean"].upper() for c in data["colors"]]
    except Exception as e:
        print(f"[WARN] thecolorapi unavailable ({e})", file=sys.stderr)
        return None


# ─── Semantic Role Detection ─────────────────────────────────────────────────

ROLE_HUE_RANGES = {
    # OKLCH hue angles differ from HSL — empirically calibrated:
    # Red #FF0000 ≈ 29°, Orange #FF8800 ≈ 53°, Yellow ≈ 110°,
    # Green ≈ 142°, Teal ≈ 195°, Blue ≈ 265°, Purple ≈ 310°, Pink ≈ 348°
    "danger":  [(0, 45), (345, 360)],
    "warning": [(45, 95)],
    "success": [(95, 205)],
    "info":    [(205, 285)],
    "accent":  [(285, 345)],
}


def detect_role(L: float, C: float, H: float) -> str:
    """Assign a semantic role to a color based on OKLCH attributes."""
    # Very low chroma → neutral/background
    if C < 0.055:
        return "background" if L < 0.25 else "neutral"

    # Check hue ranges for semantic roles
    for role, ranges in ROLE_HUE_RANGES.items():
        for lo, hi in ranges:
            if lo <= H < hi:
                # Low chroma versions of semantic hues → muted, use as neutral
                if C < 0.10:
                    return "neutral"
                return role

    return "accent"


def assign_roles(colors: list[str]) -> dict[str, list[str]]:
    """
    Assign semantic roles to a list of seed colors.
    Returns dict mapping role → list of hex colors with that role.
    Priority: one color per semantic role; extras go to accent/series.
    """
    groups: dict[str, list[str]] = {
        "danger": [], "warning": [], "success": [], "info": [],
        "accent": [], "neutral": [], "background": [],
    }

    oklch_map = {}
    for h in colors:
        rgb = hex_to_rgb(h)
        oklch_map[h] = rgb_to_oklch(*rgb)

    # Sort by chroma descending — most vivid gets first pick on semantic slots
    sorted_colors = sorted(colors, key=lambda h: oklch_map[h][1], reverse=True)

    for h in sorted_colors:
        L, C, Hue = oklch_map[h]
        role = detect_role(L, C, Hue)
        groups[role].append(h)

    return groups, oklch_map


# ─── Tonal Scale Generation ──────────────────────────────────────────────────

# 9 lightness stops (0=darkest, 8=lightest) — named: 50,100,200,300,500,600,700,800,900
TONE_STOPS = [0.05, 0.11, 0.20, 0.31, 0.45, 0.55, 0.65, 0.77, 0.90]


def generate_scale(base_hex: str) -> list[str]:
    """
    Generate a 9-tone lightness scale from a base color.
    Keeps hue & chroma constant, varies lightness.
    Applies chroma compression near black/white extremes.
    """
    r, g, b = hex_to_rgb(base_hex)
    L, C, H = rgb_to_oklch(r, g, b)

    scale = []
    for tone in TONE_STOPS:
        # Chroma compression: reduce C at very dark/light ends
        t_dist = min(tone, 1 - tone)  # distance from 0 or 1
        chroma_factor = min(1.0, t_dist / 0.15) if t_dist < 0.15 else 1.0
        new_C = C * chroma_factor

        rgb_out = oklch_to_rgb(tone, new_C, H)
        scale.append(rgb_to_hex(*rgb_out))

    return scale


# ─── Missing Role Generator ───────────────────────────────────────────────────

ROLE_TARGET_HUES = {
    # OKLCH-calibrated hue angles for vivid representative colors
    "danger":  30,   # Red (#FF0000 ≈ 29°)
    "warning": 65,   # Amber/Orange (#FF8800 ≈ 53°, use 65 for amber)
    "success": 150,  # Green (#00BB00 ≈ 142°)
    "info":    250,  # Blue (#4488FF ≈ 250°)
    "accent":  310,  # Purple (#9B59B6 ≈ 310°)
}

ROLE_TARGET_CHROMA = 0.18
ROLE_TARGET_L      = 0.55


def synthesize_color(role: str, reference_hex: str | None = None) -> str:
    """
    Generate a synthetic color for a missing semantic role.
    Attempts to match the chroma/lightness of a reference color.
    """
    H = ROLE_TARGET_HUES.get(role, 260)
    C = ROLE_TARGET_CHROMA
    L = ROLE_TARGET_L

    if reference_hex:
        rr, rg, rb = hex_to_rgb(reference_hex)
        rL, rC, _ = rgb_to_oklch(rr, rg, rb)
        # Match lightness and chroma profile of reference
        C = max(0.12, min(0.25, rC))
        L = max(0.35, min(0.65, rL))

    return rgb_to_hex(*oklch_to_rgb(L, C, H))


# ─── Full Palette Builder ─────────────────────────────────────────────────────

def build_palette(seed_colors: list[str], source: str = "") -> dict:
    """
    Build the complete `palette` block from seed colors.
    Fills missing semantic roles synthetically.
    """
    groups, oklch_map = assign_roles(seed_colors)

    # Find a reference color for synthesis (first accent or first seed)
    ref = (groups["accent"] or groups["success"] or groups["info"] or seed_colors)[0]

    # Ensure all semantic roles are covered
    required = ["danger", "warning", "success", "info", "accent"]
    for role in required:
        if not groups[role]:
            synth = synthesize_color(role, ref)
            groups[role] = [synth]
            print(f"[INFO] Synthesized {role}: {synth}", file=sys.stderr)

    # Choose one representative per semantic role (most chromatic)
    role_bases: dict[str, str] = {}
    for role in required:
        best = max(groups[role], key=lambda h: oklch_map.get(h, rgb_to_oklch(*hex_to_rgb(h)))[1])
        role_bases[role] = best

    # Neutral base — use lowest-chroma seed, or synthesize near-black
    neutral_candidates = groups["neutral"] + groups["background"]
    if neutral_candidates:
        neutral_base = min(neutral_candidates,
                          key=lambda h: oklch_map.get(h, rgb_to_oklch(*hex_to_rgb(h)))[1])
    else:
        # Synthesize neutral from hue of accent, desaturated
        aL, aC, aH = oklch_map.get(role_bases["accent"],
                                   rgb_to_oklch(*hex_to_rgb(role_bases["accent"])))
        neutral_base = rgb_to_hex(*oklch_to_rgb(0.15, 0.04, aH))

    # Generate tonal scales
    roles_out = {}
    for role in required:
        base = role_bases[role]
        scale = generate_scale(base)
        roles_out[role] = {"base": base, "scale": scale}

    # Neutral scale
    neutral_scale = generate_scale(neutral_base)
    roles_out["neutral"] = {"base": neutral_base, "scale": neutral_scale}

    # Background hierarchy: tone[0], [1], [2] from neutral scale
    bg = {
        "dark":  neutral_scale[0],
        "mid":   neutral_scale[1],
        "light": neutral_scale[2],
    }

    # Series candidates: mid-tones from each role + hue variants
    series = []
    for role in ["accent", "info", "success", "warning", "danger"]:
        base = role_bases[role]
        scale = roles_out[role]["scale"]
        series.append(scale[5])  # tone[5] = L≈0.55
        # Add a lighter and darker variant
        series.append(scale[6])
        series.append(scale[4])

    # Deduplicate and fill to 32 by rotating hue
    series_hex = []
    seen = set()
    for h in series:
        if h not in seen:
            series_hex.append(h)
            seen.add(h)
        if len(series_hex) >= 32:
            break

    # Fill remaining with hue-shifted variants of accent
    if len(series_hex) < 32:
        aL, aC, aH = rgb_to_oklch(*hex_to_rgb(role_bases["accent"]))
        for shift in range(15, 360, 15):
            if len(series_hex) >= 32:
                break
            h = rgb_to_hex(*oklch_to_rgb(aL, aC * 0.9, (aH + shift) % 360))
            if h not in seen:
                series_hex.append(h)
                seen.add(h)

    series_hex = series_hex[:32]

    # Semantic field hints (standard log/http field value → role scale index)
    field_hints = {
        "FATAL":   f"roles.danger.scale[5]",
        "ERROR":   f"roles.danger.scale[5]",
        "WARN":    f"roles.warning.scale[5]",
        "WARNING": f"roles.warning.scale[5]",
        "INFO":    f"roles.success.scale[4]",
        "DEBUG":   f"roles.info.scale[4]",
        "TRACE":   f"roles.neutral.scale[4]",
        "2xx":     f"roles.success.scale[5]",
        "3xx":     f"roles.info.scale[5]",
        "4xx":     f"roles.warning.scale[5]",
        "5xx":     f"roles.danger.scale[5]",
        "success": f"roles.success.scale[5]",
        "failure": f"roles.danger.scale[5]",
        "true":    f"roles.success.scale[5]",
        "false":   f"roles.danger.scale[5]",
    }

    # Contrast report
    text_on_panel = wcag_contrast(neutral_scale[8], neutral_scale[1])
    label_on_panel = wcag_contrast(neutral_scale[7], neutral_scale[1])

    return {
        "seed": seed_colors,
        "source": source,
        "roles": roles_out,
        "background": bg,
        "seriesCandidates": series_hex,
        "semanticFieldHints": field_hints,
        "contrastReport": {
            "text_on_panel": text_on_panel,
            "label_on_panel": label_on_panel,
            "wcaaPass": text_on_panel >= 4.5,
        },
    }


# ─── Theme Color Section Builder ─────────────────────────────────────────────

def _best_status_color(base_hex: str, scale: list[str]) -> str:
    """
    Choose the best status color for a role.
    Prefer the seed base if it has good saturation and usable lightness (0.40-0.72).
    Otherwise pick the scale index whose tone is closest to L=0.58.
    """
    r, g, b = hex_to_rgb(base_hex)
    L, C, H = rgb_to_oklch(r, g, b)
    if C >= 0.07 and 0.35 <= L <= 0.88:
        return base_hex
    # Find scale index closest to L=0.58
    target_L = 0.58
    best_idx, best_dist = 5, float("inf")
    for i, tone_L in enumerate(TONE_STOPS):
        d = abs(tone_L - target_L)
        if d < best_dist:
            best_dist, best_idx = d, i
    return scale[best_idx]


def _dark_background_from_neutral(neutral_scale: list[str]) -> tuple[str, str, str]:
    """
    Derive a 3-tier dark background hierarchy from the neutral scale.
    Returns (canvas, panel, input) — each slightly lighter than previous.
    Ensures backgrounds are dark enough (L < 0.18) for a dark theme.
    """
    # Use scale[0], [1], [2] but ensure they're dark enough
    canvas = neutral_scale[0]
    panel  = neutral_scale[1]
    inp    = neutral_scale[2]

    # If neutral scale is too light (pale theme), darken via OKLCH
    def ensure_dark(hex_c: str, max_L: float) -> str:
        r, g, b = hex_to_rgb(hex_c)
        L, C, H = rgb_to_oklch(r, g, b)
        if L > max_L:
            return rgb_to_hex(*oklch_to_rgb(max_L, C * 0.5, H))
        return hex_c

    canvas = ensure_dark(canvas, 0.08)
    panel  = ensure_dark(panel,  0.14)
    inp    = ensure_dark(inp,    0.20)
    return canvas, panel, inp


def build_theme_colors(palette: dict) -> dict:
    """
    Generate the full set of existing theme color sections from the palette block.
    Maps palette roles/scales to the Splunk theme JSON structure.
    """
    roles   = palette["roles"]

    danger_base  = roles["danger"]["base"];  danger  = roles["danger"]["scale"]
    warning_base = roles["warning"]["base"]; warning = roles["warning"]["scale"]
    success_base = roles["success"]["base"]; success = roles["success"]["scale"]
    info_base    = roles["info"]["base"];    info    = roles["info"]["scale"]
    accent_base  = roles["accent"]["base"];  accent  = roles["accent"]["scale"]
    neutral      = roles["neutral"]["scale"]

    # Vivid accent for active states / links
    accent_mid = _best_status_color(accent_base, accent)

    # Dark backgrounds — ensure proper dark theme depth
    canvas, panel_bg, input_bg = _dark_background_from_neutral(neutral)

    # Status colors — prefer the user's actual seed color when appropriate
    status = {
        "critical": _best_status_color(danger_base,  danger),
        "warning":  _best_status_color(warning_base, warning),
        "healthy":  _best_status_color(success_base, success),
        "info":     _best_status_color(info_base,    info),
        "unknown":  neutral[3],
    }

    # Trend: deeper/darker variants for use as sparkline tint backgrounds
    trend = {
        "positive": success[3],
        "negative": danger[3],
        "neutral":  neutral[3],
    }

    backgrounds = {
        "dashboard": canvas,
        "panel":     panel_bg,
        "header":    canvas,
        "border":    neutral[2],
        "accent":    accent_mid,
        "input":     input_bg,
    }

    text = {
        "primary":   neutral[8],
        "secondary": neutral[6],
        "muted":     neutral[4],
        "link":      accent_mid,
    }

    viz_defaults = {
        "gaugeColor":            accent_mid,
        "gaugeTrackColor":       neutral[2],
        "sparklineColor":        accent_mid,
        "sparklineAreaColor":    accent_mid + "22",
        "trendPositive":         success[3],
        "trendNegative":         danger[3],
        "linkColor":             accent_mid,
        "axisLabelColor":        neutral[5],
        "axisLineColor":         neutral[2],
        "gridColor":             neutral[1],
        "plotBackground":        "transparent",
        "tableHeaderBackground": canvas,
        "tableHeaderText":       neutral[8],
        "tableRowBackground":    panel_bg,
        "tableRowAlternate":     input_bg,
        "tableRowHover":         neutral[3],
        "tableBorderColor":      neutral[2],
        "annotationColor":       neutral[5],
    }

    layout = {
        "background":       canvas,
        "tabActive":        accent_mid,
        "tabInactive":      panel_bg,
        "tabText":          neutral[8],
        "tabBorder":        neutral[2],
        "titleColor":       neutral[8],
        "descriptionColor": neutral[5],
    }

    shapes = {
        "fill":       panel_bg,
        "stroke":     neutral[2],
        "text":       neutral[8],
        "cardRadius": 8,
    }

    semantic = {
        "logLevels": {
            "FATAL":   status["critical"],
            "ERROR":   status["critical"],
            "WARN":    status["warning"],
            "WARNING": status["warning"],
            "INFO":    status["healthy"],
            "DEBUG":   status["info"],
            "TRACE":   neutral[4],
        },
        "httpStatus": {
            "2xx": status["healthy"],
            "3xx": status["info"],
            "4xx": status["warning"],
            "5xx": status["critical"],
        },
        "booleans": {
            "true":    status["healthy"],
            "false":   status["critical"],
            "success": status["healthy"],
            "failure": status["critical"],
            "ok":      status["healthy"],
            "error":   status["critical"],
        },
    }

    thresholds = {
        "errorCount":          {"warn": 10,   "critical": 50},
        "errorRatePercent":    {"warn": 5,    "critical": 20},
        "latencyMs":           {"warn": 500,  "critical": 2000},
        "cpuPercent":          {"warn": 70,   "critical": 90},
        "diskPercent":         {"warn": 80,   "critical": 95},
        "memoryPercent":       {"warn": 75,   "critical": 90},
        "availabilityPercent": {"warnBelow": 99.0, "criticalBelow": 95.0},
    }

    return {
        "seriesColors": palette["seriesCandidates"],
        "status":       status,
        "trend":        trend,
        "backgrounds":  backgrounds,
        "text":         text,
        "vizDefaults":  viz_defaults,
        "layout":       layout,
        "shapes":       shapes,
        "semantic":     semantic,
        "thresholds":   thresholds,
    }


# ─── ASCII Palette Preview ────────────────────────────────────────────────────

def ansi_swatch(hex_color: str, width: int = 3) -> str:
    r, g, b = hex_to_rgb(hex_color)
    return f"\033[48;2;{r};{g};{b}m{' ' * width}\033[0m"


def print_palette_preview(palette: dict):
    """Print a compact ANSI color preview to stderr."""
    print("\n── Palette Preview ──────────────────────────", file=sys.stderr)
    for role, data in palette["roles"].items():
        swatches = " ".join(ansi_swatch(h, 2) for h in data["scale"])
        print(f"  {role:10s}  {swatches}  base: {data['base']}", file=sys.stderr)

    print(f"\n  Backgrounds:", file=sys.stderr)
    bg = palette["background"]
    print(f"    canvas  {ansi_swatch(bg['dark'])}  panel  {ansi_swatch(bg['mid'])}  "
          f"input  {ansi_swatch(bg['light'])}", file=sys.stderr)

    cr = palette["contrastReport"]
    wcaa = "✓" if cr["wcaaPass"] else "✗"
    print(f"\n  Contrast:  text/panel = {cr['text_on_panel']}:1  "
          f"label/panel = {cr['label_on_panel']}:1  WCAG AA {wcaa}", file=sys.stderr)
    print("─────────────────────────────────────────────\n", file=sys.stderr)


# ─── CLI ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Splunk Ninja Color Engine — generate theme palette from seed colors"
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--url",      metavar="URL",  help="Coolors/ColorHunt/RealTimeColors URL")
    group.add_argument("--hex",      metavar="HEXES", help="Comma-separated hex colors")
    group.add_argument("--generate", action="store_true", help="Generate from Colormind API")

    parser.add_argument("--style",    metavar="STYLE", default="", help="Style hint for generation")
    parser.add_argument("--preview",  action="store_true", help="Show ANSI palette preview")
    parser.add_argument("--colors-only", action="store_true",
                        help="Output only the theme color sections (not palette block)")

    args = parser.parse_args()

    # ── Gather seed colors ────────────────────────────────────────────────────
    source = ""
    if args.url:
        seeds = parse_url(args.url)
        source = args.url
        print(f"[INFO] Parsed {len(seeds)} colors from URL", file=sys.stderr)

    elif args.hex:
        seeds = parse_hex_list(args.hex)
        source = "manual"
        print(f"[INFO] Using {len(seeds)} provided colors", file=sys.stderr)

    else:  # --generate
        print("[INFO] Calling Colormind API...", file=sys.stderr)
        api_result = colormind_generate(model="ui")
        if api_result:
            seeds = api_result
        else:
            # Fallback: a balanced analytic palette
            seeds = ["#5C33FF", "#00CED1", "#E76F51", "#2A9D8F", "#264653"]
        source = "colormind.io"
        print(f"[INFO] Generated palette: {', '.join(seeds)}", file=sys.stderr)

    # ── Build palette ─────────────────────────────────────────────────────────
    palette = build_palette(seeds, source=source)

    if args.preview:
        print_palette_preview(palette)

    # ── Build theme color sections ────────────────────────────────────────────
    theme_colors = build_theme_colors(palette)

    # ── Output ────────────────────────────────────────────────────────────────
    if args.colors_only:
        output = theme_colors
    else:
        output = {
            "palette": palette,
            **theme_colors,
        }

    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()

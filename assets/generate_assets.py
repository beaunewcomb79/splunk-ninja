#!/usr/bin/env python3
"""Generate SVG hero images and diagrams for Splunk Ninja docs."""

import os

ASSETS = os.path.dirname(os.path.abspath(__file__))

# ── Shared palette ───────────────────────────────────────────────────────────
BG      = "#0D1117"
PANEL   = "#171D21"
INPUT   = "#1C2329"
BORDER  = "#30363D"
WHITE   = "#FFFFFF"
GREY    = "#8B949E"
MUTED   = "#484F58"

AGENTS = [
    {
        "id": "builder",
        "label": "Dashboard Builder",
        "tag": "BUILDER",
        "accent": "#5C33FF",
        "glow": "#5C33FF44",
        "description": "Discovers data · Tests SPL · Constructs structure",
        "icon_fn": "icon_builder",
    },
    {
        "id": "optimizer",
        "label": "Dashboard Optimizer",
        "tag": "OPTIMIZER",
        "accent": "#00CED1",
        "glow": "#00CED144",
        "description": "Consolidates searches · Benchmarks windows · Renames IDs",
        "icon_fn": "icon_optimizer",
    },
    {
        "id": "viz-tuner",
        "label": "Viz Tuner",
        "tag": "VIZ TUNER",
        "accent": "#FF5733",
        "glow": "#FF573344",
        "description": "Classifies intent · Configures options · Fixes anti-patterns",
        "icon_fn": "icon_viz_tuner",
    },
    {
        "id": "theme-builder",
        "label": "Theme Builder",
        "tag": "THEME BUILDER",
        "accent": "#9B59B6",
        "glow": "#9B59B644",
        "description": "Semantic classification · Aurora color assignment · Zero placeholders",
        "icon_fn": "icon_theme_builder",
    },
    {
        "id": "validator",
        "label": "Validator",
        "tag": "VALIDATOR",
        "accent": "#118832",
        "glow": "#11883244",
        "description": "25+ structural checks · Cross-references · Anti-pattern detection",
        "icon_fn": "icon_validator",
    },
]

# ── Icon SVG fragments ────────────────────────────────────────────────────────

def icon_builder(x, y, accent, glow):
    """Dashboard grid with glowing active panel."""
    # 3x2 grid of mini panels
    cols, rows = 3, 2
    pw, ph = 32, 22   # panel width/height
    gap = 5
    ox = x - (cols * pw + (cols-1)*gap) / 2
    oy = y - (rows * ph + (rows-1)*gap) / 2

    out = []
    for r in range(rows):
        for c in range(cols):
            px = ox + c * (pw + gap)
            py = oy + r * (ph + gap)
            active = (r == 0 and c == 1)  # centre-top glows
            fill = PANEL if not active else "#1A1060"
            stroke = accent if active else BORDER
            sw = 1.5 if active else 1
            out.append(f'<rect x="{px:.1f}" y="{py:.1f}" width="{pw}" height="{ph}" '
                       f'rx="3" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
            if active:
                # sparkline
                sp = [f"{px+5+i*4:.0f},{py+ph-6-i*1.5:.0f}" for i in range(6)]
                out.append(f'<polyline points="{" ".join(sp)}" fill="none" stroke="{accent}" stroke-width="1.5"/>')
                out.append(f'<text x="{px+pw/2:.1f}" y="{py+10}" text-anchor="middle" '
                           f'font-size="7" fill="{accent}" font-family="monospace">KPI</text>')
            else:
                # faint bar
                bh = [8, 12, 6, 10, 14, 9][r*3+c]
                out.append(f'<rect x="{px+4}" y="{py+ph-4-bh}" width="{pw-8}" height="{bh}" '
                           f'rx="1" fill="{BORDER}" opacity="0.6"/>')
    # glow behind active panel
    gp_x = ox + 1 * (pw + gap)
    gp_y = oy
    out.insert(0, f'<rect x="{gp_x-4:.1f}" y="{gp_y-4:.1f}" width="{pw+8}" height="{ph+8}" '
               f'rx="5" fill="{glow}" filter="url(#blur4)"/>')
    return "\n".join(out)


def icon_optimizer(x, y, accent, glow):
    """Merge arrows: 3 sources → 1 base → 2 chains."""
    out = []
    # source nodes
    sx = x - 70
    sy_offsets = [-28, 0, 28]
    for syo in sy_offsets:
        cy = y + syo
        out.append(f'<circle cx="{sx}" cy="{cy}" r="9" fill="{PANEL}" stroke="{BORDER}" stroke-width="1"/>')
        out.append(f'<text x="{sx}" y="{cy+3}" text-anchor="middle" font-size="6" fill="{GREY}" font-family="monospace">ds</text>')

    # merge point
    mx = x
    out.append(f'<rect x="{mx-4}" y="{y-26}" width="8" height="52" rx="2" fill="{accent}" opacity="0.15"/>')

    # arrows from sources to base
    bx = x + 20
    for syo in sy_offsets:
        cy = y + syo
        out.append(f'<line x1="{sx+9}" y1="{cy}" x2="{bx-18}" y2="{y}" '
                   f'stroke="{BORDER}" stroke-width="1" stroke-dasharray="3,2"/>')

    # base node
    out.append(f'<rect x="{bx-18}" y="{y-14}" width="36" height="28" rx="4" '
               f'fill="{accent}22" stroke="{accent}" stroke-width="1.5"/>')
    out.append(f'<text x="{bx}" y="{y+4}" text-anchor="middle" font-size="7" '
               f'fill="{accent}" font-family="monospace">base</text>')

    # chain nodes
    cx2 = bx + 50
    for cyo in [-18, 18]:
        cy = y + cyo
        out.append(f'<line x1="{bx+18}" y1="{y}" x2="{cx2-14}" y2="{cy}" '
                   f'stroke="{accent}" stroke-width="1" stroke-dasharray="3,2" opacity="0.7"/>')
        out.append(f'<rect x="{cx2-14}" y="{cy-10}" width="28" height="20" rx="3" '
                   f'fill="{PANEL}" stroke="{accent}" stroke-width="1" opacity="0.8"/>')
        out.append(f'<text x="{cx2}" y="{cy+4}" text-anchor="middle" font-size="6" '
                   f'fill="{GREY}" font-family="monospace">chain</text>')

    return "\n".join(out)


def icon_viz_tuner(x, y, accent, glow):
    """Three panel type cards with floating option badges."""
    out = []
    icons = [
        (x - 55, "BAR", "#CBA700"),
        (x,      "KPI", accent),
        (x + 55, "PIE", "#3498DB"),
    ]
    for ix, label, color in icons:
        out.append(f'<rect x="{ix-20}" y="{y-22}" width="40" height="44" rx="4" '
                   f'fill="{PANEL}" stroke="{color}" stroke-width="1.2"/>')
        # mini viz
        if label == "BAR":
            for bi, bh in enumerate([18, 12, 20, 9]):
                bx2 = ix - 14 + bi * 8
                out.append(f'<rect x="{bx2}" y="{y+14-bh}" width="6" height="{bh}" '
                           f'rx="1" fill="{color}" opacity="0.7"/>')
        elif label == "KPI":
            out.append(f'<text x="{ix}" y="{y+2}" text-anchor="middle" font-size="14" '
                       f'fill="{color}" font-family="monospace" font-weight="bold">42</text>')
            out.append(f'<text x="{ix}" y="{y+14}" text-anchor="middle" font-size="6" '
                       f'fill="{GREY}" font-family="monospace">events/s</text>')
        else:  # PIE
            # simple arc suggestion
            out.append(f'<circle cx="{ix}" cy="{y+4}" r="12" fill="none" stroke="{color}" '
                       f'stroke-width="5" stroke-dasharray="28 48" opacity="0.8"/>')
        out.append(f'<text x="{ix}" y="{y-10}" text-anchor="middle" font-size="6" '
                   f'fill="{color}" font-family="monospace">{label}</text>')

    # floating badges
    badges = [("sparkline", x-72, y-32), ("stackMode", x+2, y-36), ("nullValue", x+68, y-30)]
    for btxt, bx2, by in badges:
        out.append(f'<rect x="{bx2-24}" y="{by-8}" width="48" height="14" rx="7" '
                   f'fill="{accent}33" stroke="{accent}" stroke-width="0.8"/>')
        out.append(f'<text x="{bx2}" y="{by+3}" text-anchor="middle" font-size="5.5" '
                   f'fill="{accent}" font-family="monospace">{btxt}</text>')

    return "\n".join(out)


def icon_theme_builder(x, y, accent, glow):
    """#000000 panels → colored semantic panels."""
    out = []
    # arrow
    out.append(f'<line x1="{x-8}" y1="{y}" x2="{x+8}" y2="{y}" '
               f'stroke="{accent}" stroke-width="2" marker-end="url(#arrow_{accent[1:]})"/>')
    out.append(f'<text x="{x}" y="{y-6}" text-anchor="middle" font-size="8" '
               f'fill="{accent}" font-family="monospace">semantic</text>')

    cards = [
        (x-65, "#000000", "#444444", "error", "#D41F1F", "#D41F1F"),
        (x-22, "#000000", "#444444", "health", "#118832", "#118832"),
        (x+22, "#000000", "#444444", "latency", "#CBA700", "#CBA700"),
        (x+65, "#000000", "#444444", "volume", "#3498DB", "#3498DB"),
    ]
    for cx2, before_fill, before_stroke, label, after_fill, after_stroke in cards:
        # before (placeholder)
        out.append(f'<rect x="{cx2-16}" y="{y-32}" width="32" height="24" rx="3" '
                   f'fill="{PANEL}" stroke="{MUTED}" stroke-width="1" opacity="0.5"/>')
        out.append(f'<text x="{cx2}" y="{y-17}" text-anchor="middle" font-size="6" '
                   f'fill="{MUTED}" font-family="monospace">#000</text>')

        # after (colored)
        out.append(f'<rect x="{cx2-16}" y="{y+8}" width="32" height="24" rx="3" '
                   f'fill="{after_fill}22" stroke="{after_stroke}" stroke-width="1.2"/>')
        out.append(f'<text x="{cx2}" y="{y+23}" text-anchor="middle" font-size="6" '
                   f'fill="{after_fill}" font-family="monospace">{label}</text>')

    return "\n".join(out)


def icon_validator(x, y, accent, glow):
    """Checklist with nodes and cross-reference lines."""
    out = []
    checks = [
        (y - 30, "JSON syntax", True),
        (y - 16, "cross-refs", True),
        (y - 2,  "ds types", True),
        (y + 12, "anti-patterns", True),
        (y + 26, "token syntax", True),
    ]
    lx = x - 50
    for cy, label, passed in checks:
        color = accent if passed else "#D41F1F"
        mark = "✓" if passed else "✗"
        out.append(f'<rect x="{lx}" y="{cy-8}" width="100" height="14" rx="3" '
                   f'fill="{PANEL}" stroke="{color}" stroke-width="0.8" opacity="0.7"/>')
        out.append(f'<text x="{lx+8}" y="{cy+3}" font-size="8" '
                   f'fill="{color}" font-family="monospace">{mark}</text>')
        out.append(f'<text x="{lx+20}" y="{cy+3}" font-size="7" '
                   f'fill="{WHITE}" font-family="monospace">{label}</text>')

    # glow circle on right
    out.append(f'<circle cx="{x+62}" cy="{y}" r="22" fill="{glow}" filter="url(#blur4)"/>')
    out.append(f'<circle cx="{x+62}" cy="{y}" r="18" fill="none" stroke="{accent}" stroke-width="2"/>')
    out.append(f'<text x="{x+62}" y="{y-4}" text-anchor="middle" font-size="18" '
               f'fill="{accent}" font-family="monospace">✓</text>')
    out.append(f'<text x="{x+62}" y="{y+12}" text-anchor="middle" font-size="6" '
               f'fill="{accent}" font-family="monospace">PASS</text>')

    return "\n".join(out)


ICON_FNS = {
    "icon_builder": icon_builder,
    "icon_optimizer": icon_optimizer,
    "icon_viz_tuner": icon_viz_tuner,
    "icon_theme_builder": icon_theme_builder,
    "icon_validator": icon_validator,
}

# ── Agent hero builder ────────────────────────────────────────────────────────

def make_agent_hero(agent):
    W, H = 900, 220
    acc = agent["accent"]
    glow = agent["glow"]
    icon_fn = ICON_FNS[agent["icon_fn"]]

    defs = f"""  <defs>
    <radialGradient id="bgGlow" cx="15%" cy="50%" r="55%">
      <stop offset="0%" stop-color="{acc}" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="{BG}" stop-opacity="0"/>
    </radialGradient>
    <filter id="blur4"><feGaussianBlur stdDeviation="4"/></filter>
    <filter id="blur8"><feGaussianBlur stdDeviation="8"/></filter>
    <marker id="arrow_{acc[1:]}" markerWidth="6" markerHeight="6"
            refX="5" refY="3" orient="auto">
      <path d="M0,0 L0,6 L6,3 z" fill="{acc}"/>
    </marker>
  </defs>"""

    # Background
    bg = f'  <rect width="{W}" height="{H}" fill="{BG}"/>'
    bg += f'\n  <rect width="{W}" height="{H}" fill="url(#bgGlow)"/>'

    # Left accent border
    border = f'  <rect x="0" y="0" width="4" height="{H}" fill="{acc}"/>'

    # Tag pill top-left
    tag_txt = agent["tag"]
    tag_w = len(tag_txt) * 7 + 24
    tag = (f'  <rect x="24" y="22" width="{tag_w}" height="20" rx="10" '
           f'fill="{acc}22" stroke="{acc}" stroke-width="1"/>\n'
           f'  <text x="{24 + tag_w/2:.0f}" y="36" text-anchor="middle" '
           f'font-size="9" font-family="monospace" fill="{acc}" '
           f'letter-spacing="1.5">{tag_txt}</text>')

    # Main label
    label = (f'  <text x="24" y="82" font-size="32" font-family="monospace" '
             f'font-weight="bold" fill="{WHITE}">{agent["label"]}</text>')

    # Description
    desc = (f'  <text x="24" y="112" font-size="14" font-family="monospace" '
            f'fill="{GREY}">{agent["description"]}</text>')

    # Horizontal rule
    rule = f'  <line x1="24" y1="130" x2="420" y2="130" stroke="{acc}" stroke-width="0.5" opacity="0.4"/>'

    # Ninja signature bottom-left
    sig = (f'  <text x="24" y="{H-18}" font-size="11" font-family="monospace" '
           f'fill="{MUTED}">splunk-ninja</text>')

    # Icon area (right side, centered at 680, 110)
    icon_svg = icon_fn(680, 110, acc, glow)
    icon_svg = "\n".join("  " + ln for ln in icon_svg.split("\n"))

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
{defs}
{bg}
{border}
{tag}
{label}
{desc}
{rule}
{icon_svg}
{sig}
</svg>"""
    return svg


# ── Pipeline diagram ──────────────────────────────────────────────────────────

def make_pipeline_diagram():
    W, H = 1000, 160
    steps = [
        ("Describe", "#8B949E", "text"),
        ("Build", "#5C33FF", "agent"),
        ("Optimize", "#00CED1", "agent"),
        ("Tune", "#FF5733", "agent"),
        ("Theme", "#9B59B6", "agent"),
        ("Validate", "#118832", "agent"),
        ("Deploy", "#CBA700", "action"),
    ]
    n = len(steps)
    margin = 60
    step_w = (W - 2 * margin) / (n - 1)
    cy = H // 2

    defs = """  <defs>
    <filter id="blur6"><feGaussianBlur stdDeviation="6"/></filter>
  </defs>"""

    bg = f'  <rect width="{W}" height="{H}" fill="{BG}" rx="8"/>'

    parts = [defs, bg]

    # connector line
    parts.append(f'  <line x1="{margin}" y1="{cy}" x2="{W-margin}" y2="{cy}" '
                 f'stroke="{BORDER}" stroke-width="1.5"/>')

    for i, (name, color, kind) in enumerate(steps):
        cx = margin + i * step_w
        r = 28 if kind == "agent" else 20

        # glow
        parts.append(f'  <circle cx="{cx:.1f}" cy="{cy}" r="{r+8}" '
                     f'fill="{color}30" filter="url(#blur6)"/>')
        # ring
        parts.append(f'  <circle cx="{cx:.1f}" cy="{cy}" r="{r}" '
                     f'fill="{PANEL}" stroke="{color}" stroke-width="{2 if kind=="agent" else 1.2}"/>')
        # label inside
        parts.append(f'  <text x="{cx:.1f}" y="{cy+4}" text-anchor="middle" '
                     f'font-size="{9 if kind=="agent" else 8}" font-family="monospace" '
                     f'fill="{color}">{name}</text>')

        # arrow between nodes
        if i < n - 1:
            nx = margin + (i+1) * step_w
            ax1 = cx + r + 2
            ax2 = nx - r - 2
            midx = (ax1 + ax2) / 2
            parts.append(f'  <line x1="{ax1:.1f}" y1="{cy}" x2="{ax2:.1f}" y2="{cy}" '
                         f'stroke="{color}" stroke-width="1.2" opacity="0.5"/>')
            # arrowhead
            parts.append(f'  <polygon points="{ax2:.1f},{cy} {ax2-6:.1f},{cy-3} {ax2-6:.1f},{cy+3}" '
                         f'fill="{color}" opacity="0.6"/>')

    # title
    parts.append(f'  <text x="{W//2}" y="22" text-anchor="middle" font-size="11" '
                 f'font-family="monospace" fill="{GREY}" letter-spacing="2">DASHBOARD PIPELINE</text>')

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
{chr(10).join(parts)}
</svg>"""
    return svg


# ── Learning loop diagram ─────────────────────────────────────────────────────

def make_learning_loop():
    W, H = 700, 700
    import math

    cx_c, cy_c = W // 2, H // 2
    r_orbit = 240

    nodes = [
        ("Issue\nFound",       0,     "#D41F1F", "An anti-pattern\nor broken panel"),
        ("/ fix\nCommand",     60,    "#CBA700", "Diagnoses root\ncause"),
        ("Agent .md\nUpdated", 120,   "#5C33FF", "Build instructions\nupdated"),
        ("Validator\nUpdated", 180,   "#3498DB", "New automated\ncheck added"),
        ("Schema\nUpdated",    240,   "#9B59B6", "Reference docs\ncorrected"),
        ("Next Run\nCatches",  300,   "#118832", "Pattern caught\nautomatically"),
    ]

    defs = """  <defs>
    <radialGradient id="centerGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#5C33FF" stop-opacity="0.15"/>
      <stop offset="100%" stop-color="#0D1117" stop-opacity="0"/>
    </radialGradient>
    <filter id="glow10"><feGaussianBlur stdDeviation="10"/></filter>
    <filter id="glow4"><feGaussianBlur stdDeviation="4"/></filter>
  </defs>"""

    bg = f'  <rect width="{W}" height="{H}" fill="{BG}" rx="12"/>'
    center_glow = f'  <circle cx="{cx_c}" cy="{cy_c}" r="200" fill="url(#centerGlow)"/>'

    # central ring
    center = (f'  <circle cx="{cx_c}" cy="{cy_c}" r="55" fill="{PANEL}" stroke="#5C33FF" stroke-width="1.5"/>\n'
              f'  <text x="{cx_c}" y="{cy_c-8}" text-anchor="middle" font-size="12" '
              f'font-family="monospace" fill="#5C33FF">self-</text>\n'
              f'  <text x="{cx_c}" y="{cy_c+8}" text-anchor="middle" font-size="12" '
              f'font-family="monospace" fill="#5C33FF">learning</text>\n'
              f'  <text x="{cx_c}" y="{cy_c+24}" text-anchor="middle" font-size="9" '
              f'font-family="monospace" fill="{GREY}">loop</text>')

    # orbit arc
    orbit = (f'  <circle cx="{cx_c}" cy="{cy_c}" r="{r_orbit}" fill="none" '
             f'stroke="{BORDER}" stroke-width="1" stroke-dasharray="4,4"/>')

    parts = [defs, bg, center_glow, orbit, center]

    n = len(nodes)
    for i, (name, deg_offset, color, sub) in enumerate(nodes):
        angle = math.radians(-90 + i * 360 / n)
        nx = cx_c + r_orbit * math.cos(angle)
        ny = cy_c + r_orbit * math.sin(angle)

        # arc arrow to next node
        ni = (i + 1) % n
        a2 = math.radians(-90 + ni * 360 / n)
        # control point slightly outward
        mid_a = (angle + a2) / 2
        ctrl_r = r_orbit * 1.18
        qx = cx_c + ctrl_r * math.cos(mid_a)
        qy = cy_c + ctrl_r * math.sin(mid_a)
        # endpoint on rim of next node
        nx2 = cx_c + r_orbit * math.cos(a2)
        ny2 = cy_c + r_orbit * math.sin(a2)
        parts.append(f'  <path d="M{nx:.1f},{ny:.1f} Q{qx:.1f},{qy:.1f} {nx2:.1f},{ny2:.1f}" '
                     f'fill="none" stroke="{color}" stroke-width="1.5" opacity="0.5" '
                     f'marker-end="none"/>')

        # node glow
        parts.append(f'  <circle cx="{nx:.1f}" cy="{ny:.1f}" r="44" '
                     f'fill="{color}20" filter="url(#glow4)"/>')
        # node circle
        parts.append(f'  <circle cx="{nx:.1f}" cy="{ny:.1f}" r="36" '
                     f'fill="{PANEL}" stroke="{color}" stroke-width="2"/>')

        # node label (may have \n)
        lines = name.split("\n")
        for li, line in enumerate(lines):
            yo = ny - 6 + li * 13 - (len(lines)-1)*6
            parts.append(f'  <text x="{nx:.1f}" y="{yo:.1f}" text-anchor="middle" '
                         f'font-size="10" font-family="monospace" fill="{color}" '
                         f'font-weight="bold">{line}</text>')

        # sub-label outside orbit
        sub_r = r_orbit + 62
        sx = cx_c + sub_r * math.cos(angle)
        sy = cy_c + sub_r * math.sin(angle)
        sub_lines = sub.split("\n")
        for li, line in enumerate(sub_lines):
            yo = sy - 6 + li * 12 - (len(sub_lines)-1)*6
            parts.append(f'  <text x="{sx:.1f}" y="{yo:.1f}" text-anchor="middle" '
                         f'font-size="9" font-family="monospace" fill="{GREY}">{line}</text>')

    # title
    parts.append(f'  <text x="{W//2}" y="30" text-anchor="middle" font-size="13" '
                 f'font-family="monospace" fill="{GREY}" letter-spacing="2">SELF-IMPROVEMENT CYCLE</text>')

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
{chr(10).join(parts)}
</svg>"""
    return svg


# ── Write all files ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Agent heroes
    for agent in AGENTS:
        svg = make_agent_hero(agent)
        path = os.path.join(ASSETS, f"hero-{agent['id']}.svg")
        with open(path, "w") as f:
            f.write(svg)
        print(f"Wrote {path}")

    # Pipeline diagram
    svg = make_pipeline_diagram()
    path = os.path.join(ASSETS, "diagram-pipeline.svg")
    with open(path, "w") as f:
        f.write(svg)
    print(f"Wrote {path}")

    # Learning loop
    svg = make_learning_loop()
    path = os.path.join(ASSETS, "diagram-learning-loop.svg")
    with open(path, "w") as f:
        f.write(svg)
    print(f"Wrote {path}")

    print("\nDone — 7 SVGs generated.")

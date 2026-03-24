#!/usr/bin/env python3
"""
Apply a theme to a Dashboard Studio dashboard with full structural awareness.

Instead of find-and-replace, this walks every visualization and sets ALL color
properties from the theme, with semantic awareness of what each panel shows.

Usage:
    python3 scripts/apply-theme.py <dashboard.json> <theme.json>
"""

import json
import sys
import re
import os


def load_json(path):
    with open(path) as f:
        return json.load(f)


def save_json(path, data):
    with open(path, 'w') as f:
        json.dump(data, f, indent=4)


def classify_panel(viz_id, viz, datasources):
    """Determine the semantic meaning of a panel from its title, query, and data source chain."""
    title = viz.get('title', '').lower()
    viz_type = viz.get('type', '')

    # Gather query text by following the data source chain
    query_text = ''
    ds_id = (viz.get('dataSources', {}).get('primary', '') or '')
    visited = set()
    while ds_id and ds_id not in visited:
        visited.add(ds_id)
        ds = datasources.get(ds_id, {})
        query_text += ' ' + ds.get('options', {}).get('query', '')
        ds_id = ds.get('options', {}).get('extend', '')

    query_lower = query_text.lower()
    combined = title + ' ' + query_lower

    # Classify
    if any(w in combined for w in ['fail', 'error', 'critical', 'denied', 'reject']):
        return 'negative'
    if any(w in combined for w in ['success', 'healthy', 'uptime', 'available']):
        return 'positive'
    if any(w in combined for w in ['latency', 'response time', 'duration', 'avg_resp', 'avg_duration', 'avg(spent)', 'avg(run_time)']):
        return 'latency'
    if any(w in combined for w in ['rate', 'percent', 'ratio', 'failure_rate']):
        return 'rate'
    return 'neutral'


def has_timeseries_source(viz, datasources):
    """Check if the viz is backed by a timechart or time-based aggregation."""
    ds_id = (viz.get('dataSources', {}).get('primary', '') or '')
    visited = set()
    while ds_id and ds_id not in visited:
        visited.add(ds_id)
        ds = datasources.get(ds_id, {})
        query = ds.get('options', {}).get('query', '')
        if 'timechart' in query.lower():
            return True
        ds_id = ds.get('options', {}).get('extend', '')
    return False


def apply_theme(dashboard, theme):
    """Apply theme to every visualization in the dashboard."""
    series = theme['seriesColors']
    status = theme['status']
    trend = theme['trend']
    bg = theme['backgrounds']
    text = theme['text']
    viz_defaults = theme.get('vizDefaults', {})

    datasources = dashboard.get('dataSources', {})
    visualizations = dashboard.get('visualizations', {})

    # Track which series color index to assign to neutral single-value panels
    neutral_color_idx = 0

    for viz_id, viz in visualizations.items():
        viz_type = viz.get('type', '')
        title = viz.get('title', '')
        opts = viz.setdefault('options', {})
        semantic = classify_panel(viz_id, viz, datasources)

        # ── Single Value Panels ──────────────────────────────────────
        if viz_type == 'splunk.singlevalue':

            # Determine if it already has conditional coloring (rangeValue DSL)
            has_range_major = isinstance(opts.get('majorColor', ''), str) and 'rangeValue' in opts.get('majorColor', '')

            if has_range_major:
                # Update the rangeValue context colors to match theme
                ctx = viz.setdefault('context', {})
                for config_name, config_val in ctx.items():
                    if isinstance(config_val, list):
                        _update_range_config(config_val, status)
            else:
                # Set static majorColor based on semantic meaning
                if semantic == 'negative':
                    opts['majorColor'] = status['critical']
                elif semantic == 'positive':
                    opts['majorColor'] = status['healthy']
                elif semantic == 'latency':
                    # Add rangeValue for latency panels
                    config_name = f"{viz_id.replace('viz_', '')}ColorConfig"
                    opts['majorColor'] = f"> majorValue | rangeValue({config_name})"
                    viz.setdefault('context', {})[config_name] = [
                        {"value": status['healthy'], "to": 100},
                        {"value": status['warning'], "from": 100, "to": 500},
                        {"value": status['critical'], "from": 500}
                    ]
                else:
                    # Neutral: cycle through series colors, giving each panel a unique color
                    opts['majorColor'] = series[neutral_color_idx % len(series)]
                    neutral_color_idx += 1

            # Sparkline: enable on ALL single value panels with themed colors
            # KPIs backed by aggregations over time-scoped searches benefit from sparklines
            sparkline_color = viz_defaults.get('sparklineColor', series[0])
            if semantic == 'negative':
                sparkline_color = status['critical']
            elif semantic == 'positive':
                sparkline_color = status['healthy']

            opts['sparklineDisplay'] = 'below'
            opts['sparklineStrokeColor'] = sparkline_color
            opts['showSparklineAreaGraph'] = True
            opts['trendDisplay'] = 'percent'

            # Trend color: always set with semantic direction
            trend_config_name = f"{viz_id.replace('viz_', '')}TrendConfig"
            opts['trendColor'] = f"> trendValue | rangeValue({trend_config_name})"
            viz.setdefault('context', {})[trend_config_name] = [
                {"value": trend['negative'], "to": 0},
                {"value": trend['positive'], "from": 0}
            ]

            # Background coloring for negative semantic panels
            if semantic == 'negative':
                if not has_range_major:
                    # Muted alarming background with white text
                    bg_config_name = f"{viz_id.replace('viz_', '')}BgConfig"
                    opts['backgroundColor'] = f"> majorValue | rangeValue({bg_config_name})"
                    opts['majorColor'] = text['primary']  # White text on colored bg
                    viz.setdefault('context', {})[bg_config_name] = [
                        {"value": status['healthy'], "to": 1},
                        {"value": status['critical'], "from": 1}
                    ]
                else:
                    # Already has rangeValue majorColor — add matching background
                    bg_config_name = f"{viz_id.replace('viz_', '')}BgConfig"
                    # Copy ranges from the majorColor config but use muted bg colors
                    ctx = viz.get('context', {})
                    # Find the majorColor config to mirror its thresholds
                    for cn, cv in ctx.items():
                        if isinstance(cv, list) and cn != trend_config_name and cn != bg_config_name:
                            # Clone thresholds with background-appropriate colors
                            bg_ranges = []
                            for entry in cv:
                                new_entry = dict(entry)
                                if new_entry['value'] == status['critical']:
                                    new_entry['value'] = status['critical']
                                elif new_entry['value'] == status['warning']:
                                    new_entry['value'] = status['warning']
                                else:
                                    new_entry['value'] = 'transparent'
                                bg_ranges.append(new_entry)
                            if bg_ranges:
                                opts['backgroundColor'] = f"> majorValue | rangeValue({bg_config_name})"
                                ctx[bg_config_name] = bg_ranges
                            break

        # ── Charts (line, area, column, bar) ─────────────────────────
        elif viz_type in ('splunk.area', 'splunk.line', 'splunk.column', 'splunk.bar'):
            # Always set full series palette
            opts['seriesColors'] = list(series)

            # Area charts: set opacity
            if viz_type == 'splunk.area':
                opts.setdefault('areaOpacity', 0.4)

        # ── Pie Charts ───────────────────────────────────────────────
        elif viz_type == 'splunk.pie':
            opts['seriesColors'] = list(series)

        # ── Tables ───────────────────────────────────────────────────
        elif viz_type == 'splunk.table':
            opts.setdefault('headerBackgroundColor', viz_defaults.get('tableHeaderBackground', bg['header']))

        # ── Gauges ───────────────────────────────────────────────────
        elif viz_type in ('splunk.fillergauge', 'splunk.markergauge'):
            opts['gaugeColor'] = viz_defaults.get('gaugeColor', bg['accent'])

        # ── Markdown ─────────────────────────────────────────────────
        elif viz_type == 'splunk.markdown':
            opts['textColor'] = text['primary']

        # ── Rectangles (absolute layout backgrounds) ─────────────────
        elif viz_type == 'splunk.rectangle':
            # Don't blindly overwrite — these are layout elements
            # Just ensure stroke uses theme border
            if opts.get('strokeColor') and opts['strokeColor'] != 'transparent':
                opts['strokeColor'] = bg['border']

    return dashboard


def _update_range_config(config_list, status):
    """Update a rangeValue config list to use theme status colors.

    Assumes the pattern: low=healthy, mid=warning, high=critical (most common).
    For 2-range configs: low=healthy, high=critical.
    """
    n = len(config_list)
    if n == 2:
        config_list[0]['value'] = status['healthy']
        config_list[1]['value'] = status['critical']
    elif n == 3:
        config_list[0]['value'] = status['healthy']
        config_list[1]['value'] = status['warning']
        config_list[2]['value'] = status['critical']
    elif n > 3:
        # Best effort: first=healthy, last=critical, middle=warning
        config_list[0]['value'] = status['healthy']
        config_list[-1]['value'] = status['critical']
        for i in range(1, n - 1):
            config_list[i]['value'] = status['warning']


def rebuild_xml(json_path):
    """Rebuild the XML deployment envelope from the JSON file."""
    dashboard = load_json(json_path)
    title = dashboard.get('title', '')
    desc = dashboard.get('description', '')
    json_str = json.dumps(dashboard, indent=4)
    xml = f'''<dashboard version="2" theme="dark">
    <label>{title}</label>
    <description>{desc}</description>
    <definition><![CDATA[
{json_str}
    ]]></definition>
</dashboard>'''
    xml_path = json_path.replace('.json', '.xml')
    with open(xml_path, 'w') as f:
        f.write(xml)
    return xml_path


def main():
    if len(sys.argv) < 3:
        print(f"Usage: {sys.argv[0]} <dashboard.json> <theme.json>")
        sys.exit(1)

    dash_path = sys.argv[1]
    theme_path = sys.argv[2]

    dashboard = load_json(dash_path)
    theme = load_json(theme_path)

    print(f"Applying theme '{theme['name']}' to {os.path.basename(dash_path)}")
    print()

    # Count viz types
    viz_counts = {}
    for v in dashboard.get('visualizations', {}).values():
        t = v.get('type', 'unknown')
        viz_counts[t] = viz_counts.get(t, 0) + 1

    dashboard = apply_theme(dashboard, theme)
    save_json(dash_path, dashboard)

    # Count all hex colors after
    content = json.dumps(dashboard)
    colors = set(re.findall(r'#[0-9A-Fa-f]{6}', content))
    theme_colors = set(theme['seriesColors'] + [
        theme['status']['critical'], theme['status']['warning'], theme['status']['healthy'],
        theme['trend']['positive'], theme['trend']['negative'],
        theme['backgrounds']['panel'], theme['backgrounds']['header'],
        theme['backgrounds']['border'], theme['backgrounds']['accent'],
        theme['text']['primary'], theme['text']['secondary']
    ] + list(theme.get('vizDefaults', {}).values()))

    non_theme = colors - theme_colors
    print(f"  Visualizations styled:")
    for vt, cnt in sorted(viz_counts.items()):
        print(f"    {vt}: {cnt}")
    print(f"  Total unique colors: {len(colors)}")
    print(f"  Colors from theme: {len(colors & theme_colors)}")
    if non_theme:
        print(f"  Non-theme colors: {non_theme}")
    print()

    xml_path = rebuild_xml(dash_path)
    print(f"  JSON saved: {dash_path}")
    print(f"  XML rebuilt: {xml_path}")


if __name__ == '__main__':
    main()

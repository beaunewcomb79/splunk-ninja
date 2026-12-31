#!/usr/bin/env python3
"""Validate Splunk Dashboard Studio JSON definitions.

Checks structural correctness, valid types, cross-references between
dataSources/visualizations/inputs/layout, and optionally validates
against a live Splunk instance via REST API.

Usage:
    python validate-dashboard.py <dashboard.json> [<dashboard2.json> ...]
    python validate-dashboard.py --live <dashboard.json>   # Also test against Splunk REST API

Environment variables (for --live mode):
    SPLUNK_HOST  (default: localhost)
    SPLUNK_PORT  (default: 8089)
    SPLUNK_USER  (default: admin)
    SPLUNK_PASS  (required for --live)
"""

import base64
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import ssl


REQUIRED_TOP_KEYS = {"dataSources", "visualizations", "inputs", "defaults", "layout", "title", "description"}
VALID_DS_TYPES = {"ds.search", "ds.chain", "ds.savedSearch"}
VALID_LAYOUT_TYPES = {"grid", "absolute"}

# Splunk Web rejects data source `name` values outside this charset when opening
# the dashboard in the Dashboard Studio editor. Allowed: letters, numbers, spaces,
# underscores, dashes, periods.
DS_NAME_PATTERN = re.compile(r'^[A-Za-z0-9 _.-]+$')

# All valid visualization types in Dashboard Studio v1.20.5
VALID_VIZ_TYPES = {
    "splunk.singlevalue",
    "splunk.singlevalueradial",
    "splunk.singlevalueicon",
    "splunk.line",
    "splunk.area",
    "splunk.column",
    "splunk.bar",
    "splunk.pie",
    "splunk.scatter",
    "splunk.bubble",
    "splunk.punchcard",
    "splunk.table",
    "splunk.events",
    "splunk.fillergauge",
    "splunk.markergauge",
    "splunk.map",
    "splunk.choropleth.svg",
    "splunk.linkgraph",
    "splunk.sankey",
    "splunk.parallelcoordinates",
    "splunk.markdown",
    "splunk.image",
    "splunk.rectangle",
    "splunk.ellipse",
    "splunk.icon",
    "splunk.shape",
    "abslayout.line",
}

# Valid input types
VALID_INPUT_TYPES = {
    "input.dropdown",
    "input.multiselect",
    "input.text",
    "input.number",
    "input.timerange",
}

# Viz types that require a data source
VIZ_REQUIRES_DATASOURCE = {
    "splunk.singlevalue",
    "splunk.singlevalueradial",
    "splunk.singlevalueicon",
    "splunk.line",
    "splunk.area",
    "splunk.column",
    "splunk.bar",
    "splunk.pie",
    "splunk.scatter",
    "splunk.bubble",
    "splunk.punchcard",
    "splunk.table",
    "splunk.events",
    "splunk.fillergauge",
    "splunk.markergauge",
    "splunk.map",
    "splunk.choropleth.svg",
    "splunk.linkgraph",
    "splunk.sankey",
    "splunk.parallelcoordinates",
}

# Viz types that are absolute layout only
VIZ_ABSOLUTE_ONLY = {
    "abslayout.line",
    "splunk.singlevalueicon",
}


def validate_dashboard(filepath):
    """Validate a single dashboard JSON file. Returns (errors, warnings) lists."""
    errors = []
    warnings = []

    # Load JSON
    try:
        with open(filepath, "r") as f:
            raw = f.read()
    except FileNotFoundError:
        return [f"File not found: {filepath}"], []

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        return [f"Invalid JSON: {e}"], []

    if not isinstance(data, dict):
        return ["Root element must be a JSON object"], []

    # Check required top-level keys
    missing = REQUIRED_TOP_KEYS - set(data.keys())
    if missing:
        errors.append(f"Missing required top-level keys: {', '.join(sorted(missing))}")

    # Warn on unknown top-level keys
    known_keys = REQUIRED_TOP_KEYS | {"tokens", "expressions", "applicationProperties"}
    unknown = set(data.keys()) - known_keys
    if unknown:
        warnings.append(f"Unknown top-level keys (may be ignored): {', '.join(sorted(unknown))}")

    ds_ids = set(data.get("dataSources", {}).keys())
    viz_ids = set(data.get("visualizations", {}).keys())
    input_ids = set(data.get("inputs", {}).keys())

    # Check for ID collisions across sections
    for name_a, set_a, name_b, set_b in [
        ("dataSources", ds_ids, "visualizations", viz_ids),
        ("dataSources", ds_ids, "inputs", input_ids),
        ("visualizations", viz_ids, "inputs", input_ids),
    ]:
        overlap = set_a & set_b
        if overlap:
            errors.append(f"ID collision between {name_a} and {name_b}: {overlap}")

    # Collect layout types for absolute-only checks
    layout_types_by_def = {}
    layout = data.get("layout", {})
    if isinstance(layout, dict):
        for lid, ldef in layout.get("layoutDefinitions", {}).items():
            if isinstance(ldef, dict):
                layout_types_by_def[lid] = ldef.get("type", "grid")

    # Determine which layout each viz/input lives in
    item_to_layout_type = {}
    if isinstance(layout, dict):
        for lid, ldef in layout.get("layoutDefinitions", {}).items():
            if isinstance(ldef, dict):
                for struct_item in ldef.get("structure", []):
                    item_id = struct_item.get("item")
                    if item_id:
                        item_to_layout_type[item_id] = ldef.get("type", "grid")

    # ── Data Sources ──
    for ds_id, ds_def in data.get("dataSources", {}).items():
        if not isinstance(ds_def, dict):
            errors.append(f"DataSource '{ds_id}' must be an object")
            continue

        ds_type = ds_def.get("type")
        if ds_type not in VALID_DS_TYPES:
            errors.append(f"DataSource '{ds_id}' has invalid type: '{ds_type}' (expected one of {sorted(VALID_DS_TYPES)})")

        if ds_type == "ds.chain":
            extend_ref = ds_def.get("options", {}).get("extend")
            if not extend_ref:
                errors.append(f"Chain DataSource '{ds_id}' missing 'options.extend'")
            elif extend_ref not in ds_ids:
                errors.append(f"Chain DataSource '{ds_id}' extends non-existent DataSource '{extend_ref}'")
            chain_query = ds_def.get("options", {}).get("query")
            if not chain_query:
                warnings.append(f"Chain DataSource '{ds_id}' has no 'options.query' (empty chain)")

        if ds_type == "ds.search":
            query = ds_def.get("options", {}).get("query")
            if not query:
                errors.append(f"Search DataSource '{ds_id}' missing 'options.query'")

        if ds_type == "ds.savedSearch":
            ref = ds_def.get("options", {}).get("ref")
            if not ref:
                errors.append(f"SavedSearch DataSource '{ds_id}' missing 'options.ref'")

        # ── SPL token-quoting check ──
        # The `|s$` token filter ALREADY wraps the value in double quotes. Wrapping
        # it in literal quotes (e.g., `field="$tok|s$"`) produces `field=""value""`
        # at runtime — Splunk parses this as an empty match plus a stray token and
        # silently returns zero results. This is a recurring bug that breaks
        # dashboards out-of-the-box because the default `*` value triggers it.
        # Correct form: `field=$tok|s$` (no surrounding quotes — |s$ adds them).
        query_str = ds_def.get("options", {}).get("query", "")
        if query_str:
            bad_quote = re.findall(r'"\$[A-Za-z_][A-Za-z0-9_.]*\|s\$"', query_str)
            if bad_quote:
                errors.append(
                    f"DataSource '{ds_id}' query has literal quotes wrapping a |s$ token: "
                    f"{bad_quote[0]} — the |s$ filter already adds quotes, so this resolves "
                    f"to ''value'' (double-double quotes) and returns zero results. "
                    f"Use {bad_quote[0].strip(chr(34))} (no surrounding quotes) instead."
                )

        # Dashboard Studio editor charset: letters, numbers, spaces, underscores,
        # dashes, periods. Other characters (`:`, `|`, `()`, `/`, `?`, `*`, quotes,
        # `#`, `&`) cause Splunk Web to throw a modal error when opening the dashboard
        # in the Studio editor. `name` is optional — skip if absent or empty.
        ds_name = ds_def.get("name")
        if ds_name and not DS_NAME_PATTERN.match(ds_name):
            errors.append(
                f"DataSource '{ds_id}' has invalid characters in name "
                f"'{ds_name}' — only letters, numbers, spaces, underscores, dashes, "
                f"and periods are allowed (Splunk Studio editor rejects others)"
            )

    # Check for circular chain references
    def detect_chain_cycle(ds_id, visited=None):
        if visited is None:
            visited = set()
        if ds_id in visited:
            return True
        visited.add(ds_id)
        ds_def = data.get("dataSources", {}).get(ds_id, {})
        if ds_def.get("type") == "ds.chain":
            parent = ds_def.get("options", {}).get("extend")
            if parent:
                return detect_chain_cycle(parent, visited)
        return False

    for ds_id, ds_def in data.get("dataSources", {}).items():
        if isinstance(ds_def, dict) and ds_def.get("type") == "ds.chain":
            if detect_chain_cycle(ds_id):
                errors.append(f"Circular chain reference detected involving '{ds_id}'")

    # ── Visualizations ──
    for viz_id, viz_def in data.get("visualizations", {}).items():
        if not isinstance(viz_def, dict):
            errors.append(f"Visualization '{viz_id}' must be an object")
            continue

        viz_type = viz_def.get("type")
        if not viz_type:
            errors.append(f"Visualization '{viz_id}' missing 'type'")
        elif viz_type == "viz.tab":
            errors.append(f"Visualization '{viz_id}' uses 'viz.tab' which does not exist — tabs are defined in layout.tabs, not as visualizations")
        elif viz_type not in VALID_VIZ_TYPES:
            errors.append(f"Visualization '{viz_id}' has unknown type: '{viz_type}'")

        # Check data source references
        viz_ds = viz_def.get("dataSources", {})
        for ds_role, ds_ref in viz_ds.items():
            if ds_ref not in ds_ids:
                errors.append(f"Visualization '{viz_id}' references non-existent DataSource '{ds_ref}' (role: {ds_role})")

        # Warn if data-driven viz has no data source
        if viz_type in VIZ_REQUIRES_DATASOURCE and not viz_ds:
            warnings.append(f"Visualization '{viz_id}' ({viz_type}) has no dataSources — will show no data")

        # Check absolute-only types
        if viz_type in VIZ_ABSOLUTE_ONLY:
            lay_type = item_to_layout_type.get(viz_id)
            if lay_type and lay_type != "absolute":
                warnings.append(f"Visualization '{viz_id}' ({viz_type}) is designed for absolute layout but placed in '{lay_type}' layout")

    # ── Inputs ──
    for inp_id, inp_def in data.get("inputs", {}).items():
        if not isinstance(inp_def, dict):
            errors.append(f"Input '{inp_id}' must be an object")
            continue

        inp_type = inp_def.get("type")
        if not inp_type:
            errors.append(f"Input '{inp_id}' missing 'type'")
        elif inp_type not in VALID_INPUT_TYPES:
            errors.append(f"Input '{inp_id}' has unknown type: '{inp_type}'")

        # Check token is defined
        token = inp_def.get("options", {}).get("token")
        if not token:
            warnings.append(f"Input '{inp_id}' has no 'options.token' — won't set any token")

        # Check for encoding block (common mistake — use context DSL instead)
        if "encoding" in inp_def:
            errors.append(f"Input '{inp_id}' uses 'encoding' block which is not supported — use the 'context' DSL pattern with seriesByName/renameSeries instead")

        # Check data source references
        inp_ds = inp_def.get("dataSources", {})
        for ds_role, ds_ref in inp_ds.items():
            if ds_ref not in ds_ids:
                errors.append(f"Input '{inp_id}' references non-existent DataSource '{ds_ref}' (role: {ds_role})")

        # Dynamic dropdown without context DSL
        if inp_type in ("input.dropdown", "input.multiselect"):
            items = inp_def.get("options", {}).get("items")
            if isinstance(items, str) and items.startswith(">"):
                # Dynamic input — check context has label/value
                ctx = inp_def.get("context", {})
                if not ctx.get("label") or not ctx.get("value"):
                    warnings.append(f"Input '{inp_id}' uses dynamic items DSL but context missing 'label' or 'value' expressions")

    # ── Layout ──
    if isinstance(layout, dict):
        # Check globalInputs
        global_inputs = layout.get("globalInputs", [])
        if not isinstance(global_inputs, list):
            errors.append("layout.globalInputs must be an array")
            global_inputs = []
        for gi in global_inputs:
            if gi not in input_ids:
                errors.append(f"globalInputs references non-existent input '{gi}'")

        # Check tabs
        tabs = layout.get("tabs", {})
        if not isinstance(tabs, dict):
            errors.append("layout.tabs must be an object")
            tabs = {}
        tab_items = tabs.get("items", [])
        layout_defs = layout.get("layoutDefinitions", {})

        if not tab_items:
            warnings.append("No tabs defined in layout.tabs.items")

        for tab in tab_items:
            lid = tab.get("layoutId")
            if not lid:
                errors.append("Tab missing 'layoutId'")
            elif lid not in layout_defs:
                errors.append(f"Tab references layoutId '{lid}' not found in layoutDefinitions")
            if not tab.get("label"):
                warnings.append(f"Tab with layoutId '{lid}' has no label")

        # Track which viz/inputs are placed in layout
        placed_items = set()

        for layout_id, layout_def in layout_defs.items():
            if not isinstance(layout_def, dict):
                errors.append(f"Layout '{layout_id}' must be an object")
                continue

            layout_type = layout_def.get("type")
            if layout_type not in VALID_LAYOUT_TYPES:
                errors.append(f"Layout '{layout_id}' has invalid type: '{layout_type}'")

            structure = layout_def.get("structure", [])
            if not isinstance(structure, list):
                errors.append(f"Layout '{layout_id}' structure must be an array")
                continue

            for item in structure:
                item_id = item.get("item")
                if not item_id:
                    errors.append(f"Layout '{layout_id}' has structure item without 'item' field")
                    continue

                if item_id not in viz_ids and item_id not in input_ids:
                    errors.append(f"Layout '{layout_id}' references non-existent item '{item_id}'")

                placed_items.add(item_id)

                # Check position
                pos = item.get("position")
                if not pos or not isinstance(pos, dict):
                    errors.append(f"Layout '{layout_id}' item '{item_id}' missing position")
                else:
                    for coord in ["x", "y", "w", "h"]:
                        if coord not in pos:
                            errors.append(f"Layout '{layout_id}' item '{item_id}' missing position.{coord}")
                        elif not isinstance(pos[coord], (int, float)):
                            errors.append(f"Layout '{layout_id}' item '{item_id}' position.{coord} must be a number")
                        elif pos[coord] < 0:
                            warnings.append(f"Layout '{layout_id}' item '{item_id}' position.{coord} is negative ({pos[coord]})")

                    # Check reasonable dimensions
                    w = pos.get("w", 0)
                    h = pos.get("h", 0)
                    if isinstance(w, (int, float)) and w <= 0:
                        errors.append(f"Layout '{layout_id}' item '{item_id}' has zero/negative width")
                    if isinstance(h, (int, float)) and h <= 0:
                        errors.append(f"Layout '{layout_id}' item '{item_id}' has zero/negative height")

                # Check type field
                item_type = item.get("type")
                if item_type not in ("block", "input"):
                    warnings.append(f"Layout '{layout_id}' item '{item_id}' has unusual type: '{item_type}' (expected 'block' or 'input')")

                # Check block/input type matches what the item actually is
                if item_type == "block" and item_id in input_ids:
                    errors.append(f"Layout '{layout_id}' item '{item_id}' is an input but declared as type='block' — must be type='input' (causes 'e.title' crash)")
                elif item_type == "input" and item_id in viz_ids:
                    errors.append(f"Layout '{layout_id}' item '{item_id}' is a visualization but declared as type='input' — must be type='block'")

        # Warn about unplaced items (not in any layout and not in globalInputs)
        all_placed = placed_items | set(global_inputs)
        unplaced_viz = viz_ids - placed_items
        unplaced_inputs = input_ids - all_placed

        # Orphan visualizations and inputs are an ERROR, not a warning — Splunk Dashboard
        # Studio's editor rejects them with "Visualization '<id>' is not present in any
        # Layout Structure" and the dashboard fails to render cleanly. If a viz/input is
        # no longer needed, delete its definition; don't leave it dangling.
        if unplaced_viz:
            errors.append(
                f"Visualization(s) not present in any Layout Structure: {', '.join(sorted(unplaced_viz))} "
                f"— every viz in 'visualizations' must be referenced by at least one "
                f"layout.layoutDefinitions[*].structure[*].item (or remove the viz definition)"
            )
        if unplaced_inputs:
            errors.append(
                f"Input(s) not in any layout or globalInputs: {', '.join(sorted(unplaced_inputs))} "
                f"— every input must be referenced in a layout structure or layout.globalInputs "
                f"(or remove the input definition)"
            )

    # ── Defaults ──
    defaults = data.get("defaults", {})
    if isinstance(defaults, dict):
        # Check for custom token handlers (common mistake)
        if "tokens" in defaults:
            errors.append("defaults.tokens with custom handlers is not supported — use '| where' clauses in SPL queries for token filtering instead")

        ds_defaults = defaults.get("dataSources", {})
        if isinstance(ds_defaults, dict):
            ds_search_defaults = ds_defaults.get("ds.search", {})
            if not ds_search_defaults:
                warnings.append("No defaults for ds.search — global time range picker won't bind to searches")
            else:
                qp = ds_search_defaults.get("options", {}).get("queryParameters", {})
                if "$global_time.earliest$" not in qp.get("earliest", "") or \
                   "$global_time.latest$" not in qp.get("latest", ""):
                    warnings.append("defaults.dataSources.ds.search missing global_time token binding — time picker may not work")

    # ── Token syntax check ──
    # Note: regex runs on the full serialized JSON, so a bare $ in SPL (e.g. in a
    # match() regex anchor like "^foo$") can cross-match with a nearby $token$ and
    # produce a false positive. Skip tokens longer than 64 chars — they're always
    # cross-field matches, not real tokens.
    json_str = json.dumps(data)
    tokens = re.findall(r'\$([^$]+)\$', json_str)
    for token in tokens:
        if len(token) > 64:
            continue  # cross-field match, not a real token
        # Skip cross-boundary matches from SPL where clauses — they contain
        # quotes, spaces, OR/AND operators, or = which are clearly not tokens
        if re.search(r'[" =]', token) or ' OR ' in token or ' AND ' in token:
            continue
        clean = re.sub(r'\|[shun]$', '', token)
        if clean in ("global_time.earliest", "global_time.latest",
                      "local_time.earliest", "local_time.latest"):
            continue
        if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_.]*$', clean):
            errors.append(f"Suspicious token syntax: '${token}$'")

    # ── 9.4.x-safe property checks ──
    # These values work on ALL Splunk versions. See references/splunk-94x-compat.md
    HEX8_PATTERN = re.compile(r'^#[0-9a-fA-F]{8}$')

    for viz_id, viz_def in data.get("visualizations", {}).items():
        if not isinstance(viz_def, dict):
            continue
        opts = viz_def.get("options", {})
        if not isinstance(opts, dict):
            continue

        # stackMode: "none" is rejected by 9.4.x — use "auto"
        if opts.get("stackMode") == "none":
            errors.append(f"Visualization '{viz_id}' uses stackMode=\"none\" — use \"auto\" instead (9.4.x rejects \"none\")")

        # fontSize: "medium" is rejected by 9.4.x — use "default"
        if opts.get("fontSize") == "medium":
            errors.append(f"Visualization '{viz_id}' uses fontSize=\"medium\" — use \"default\" instead (9.4.x rejects \"medium\")")

        # tableFormat checks
        tf = opts.get("tableFormat", {})
        if isinstance(tf, dict):
            for prop in ("rowBackgroundColors", "rowColors"):
                val = tf.get(prop)
                if val is None:
                    continue
                if isinstance(val, str) and not val.startswith(">"):
                    errors.append(f"Visualization '{viz_id}' tableFormat.{prop} is a plain string — must be nested array [[\"#hex\"]] or DSL expression (9.4.x rejects strings)")
                elif isinstance(val, list) and len(val) > 0 and isinstance(val[0], str):
                    errors.append(f"Visualization '{viz_id}' tableFormat.{prop} is a flat array — must be nested array [[\"#hex\"]] (9.4.x requires each element to be an array)")

            hdr_bg = tf.get("headerBackgroundColor")
            if isinstance(hdr_bg, str) and HEX8_PATTERN.match(hdr_bg):
                errors.append(f"Visualization '{viz_id}' tableFormat.headerBackgroundColor uses 8-char hex — use 6-char hex or rgba() (9.4.x rejects 8-char hex)")

        # 8-char hex in color fields
        color_fields = [
            "sparklineAreaColor", "sparklineStrokeColor", "backgroundColor",
            "majorColor", "trendColor", "gaugeColor", "gaugeTrackColor",
        ]
        for cf in color_fields:
            val = opts.get(cf)
            if isinstance(val, str) and HEX8_PATTERN.match(val):
                errors.append(f"Visualization '{viz_id}' options.{cf} uses 8-char hex \"{val}\" — use rgba() format instead")

        # Check seriesColors array for 8-char hex
        sc = opts.get("seriesColors")
        if isinstance(sc, list):
            for i, c in enumerate(sc):
                if isinstance(c, str) and HEX8_PATTERN.match(c):
                    errors.append(f"Visualization '{viz_id}' seriesColors[{i}] uses 8-char hex \"{c}\" — use rgba()")

    # ── Size check ──
    size_bytes = len(raw.encode("utf-8"))
    max_size = 7 * 1024 * 1024  # 7MB Dashboard Studio limit
    if size_bytes > max_size:
        errors.append(f"Dashboard JSON is {size_bytes:,} bytes — exceeds 7MB limit ({max_size:,} bytes)")
    elif size_bytes > max_size * 0.8:
        warnings.append(f"Dashboard JSON is {size_bytes:,} bytes — approaching 7MB limit")

    return errors, warnings


def live_validate(filepath):
    """Validate by attempting to save to Splunk REST API as a temp dashboard.
    Returns (errors, info) lists."""
    errors = []
    info = []

    host = os.environ.get("SPLUNK_HOST", "localhost")
    port = os.environ.get("SPLUNK_PORT", "8089")
    user = os.environ.get("SPLUNK_USER", "admin")
    password = os.environ.get("SPLUNK_PASS", "")

    if not password:
        return ["--live requires SPLUNK_PASS environment variable"], []

    # Read and wrap in XML
    try:
        with open(filepath, "r") as f:
            json_content = f.read()
        # Verify it's valid JSON first
        data = json.loads(json_content)
        title = data.get("title", "validation_test")
    except (json.JSONDecodeError, FileNotFoundError) as e:
        return [f"Cannot read file: {e}"], []

    dash_name = f"_validate_test_{os.getpid()}"
    xml_content = f'''<dashboard version="2" theme="dark">
    <label>{title}</label>
    <description>Temporary validation test</description>
    <definition><![CDATA[
{json_content}
    ]]></definition>
</dashboard>'''

    base_url = f"https://{host}:{port}"
    endpoint = f"/servicesNS/nobody/search/data/ui/views"

    # Disable SSL verification for localhost
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    # Try to create the dashboard
    try:
        post_data = urllib.parse.urlencode({
            "name": dash_name,
            "eai:data": xml_content,
            "output_mode": "json"
        }).encode("utf-8")

        req = urllib.request.Request(f"{base_url}{endpoint}", data=post_data)
        auth_str = base64.b64encode(f"{user}:{password}".encode()).decode()
        req.add_header("Authorization", f"Basic {auth_str}")

        resp = urllib.request.urlopen(req, context=ctx)
        resp_body = resp.read().decode("utf-8")
        info.append(f"Splunk accepted the dashboard (HTTP {resp.status})")

        # Clean up — delete the temp dashboard
        try:
            del_req = urllib.request.Request(f"{base_url}{endpoint}/{dash_name}?output_mode=json",
                                              method="DELETE")
            del_req.add_header("Authorization", f"Basic {auth_str}")
            urllib.request.urlopen(del_req, context=ctx)
            info.append("Temp dashboard cleaned up")
        except Exception:
            info.append(f"Warning: could not delete temp dashboard '{dash_name}' — delete it manually")

    except urllib.error.HTTPError as e:
        resp_body = e.read().decode("utf-8")
        try:
            msg = json.loads(resp_body)
            for m in msg.get("messages", []):
                errors.append(f"Splunk REST API ({e.code}): {m.get('text', 'Unknown error')}")
        except json.JSONDecodeError:
            errors.append(f"Splunk REST API returned HTTP {e.code}: {resp_body[:500]}")
    except Exception as e:
        errors.append(f"Could not connect to Splunk at {base_url}: {e}")

    return errors, info


def main():
    args = sys.argv[1:]
    live_mode = False

    if "--live" in args:
        live_mode = True
        args.remove("--live")

    if not args:
        print(f"Usage: {sys.argv[0]} [--live] <dashboard.json> [<dashboard2.json> ...]")
        print()
        print("Flags:")
        print("  --live    Also validate against Splunk REST API (requires SPLUNK_PASS env var)")
        print()
        print("Checks performed:")
        print("  - Valid JSON syntax")
        print("  - Required top-level keys present")
        print("  - Valid visualization types (splunk.line, splunk.table, etc.)")
        print("  - Valid input types (input.dropdown, input.timerange, etc.)")
        print("  - Valid data source types (ds.search, ds.chain, ds.savedSearch)")
        print("  - Data source 'name' charset (letters, digits, spaces, _ . -)")
        print("  - Cross-references: viz→dataSource, input→dataSource, layout→viz/input")
        print("  - Chain data source parent references and circular chain detection")
        print("  - Layout tab→layoutDefinition references")
        print("  - globalInputs→input references")
        print("  - Position fields (x, y, w, h) present and valid")
        print("  - Token syntax validation")
        print("  - 7MB size limit check")
        print("  - Unplaced visualizations/inputs warnings")
        print("  - Missing global time range binding warnings")
        print("  - Absolute-only viz type placement warnings")
        print("  - 9.4.x-safe: stackMode 'none' → error (use 'auto')")
        print("  - 9.4.x-safe: fontSize 'medium' → error (use 'default')")
        print("  - 9.4.x-safe: rowBackgroundColors/rowColors must be nested arrays")
        print("  - 9.4.x-safe: 8-char hex in color fields → error (use rgba())")
        sys.exit(1)

    total_errors = 0
    total_warnings = 0

    for filepath in args:
        errs, warns = validate_dashboard(filepath)

        if live_mode:
            live_errs, live_info = live_validate(filepath)
            errs.extend(live_errs)
            for info_msg in live_info:
                warns.append(f"[live] {info_msg}")

        if errs:
            print(f"\n{filepath}: FAILED ({len(errs)} error(s), {len(warns)} warning(s))")
            for err in errs:
                print(f"  ERROR: {err}")
            for warn in warns:
                print(f"  WARN:  {warn}")
            total_errors += len(errs)
        elif warns:
            print(f"\n{filepath}: OK ({len(warns)} warning(s))")
            for warn in warns:
                print(f"  WARN:  {warn}")
        else:
            print(f"{filepath}: OK")

        total_warnings += len(warns)

    print()
    if total_errors:
        print(f"Result: {total_errors} error(s), {total_warnings} warning(s)")
        sys.exit(1)
    elif total_warnings:
        print(f"Result: OK with {total_warnings} warning(s)")
        sys.exit(0)
    else:
        print("All dashboards valid.")
        sys.exit(0)


if __name__ == "__main__":
    main()

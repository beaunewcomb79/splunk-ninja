#!/usr/bin/env python3
"""Benchmark real Splunk search performance for a Dashboard Studio dashboard.

Tests time windows from narrowest to widest via the Splunk Jobs REST API,
stopping as soon as load time exceeds the target. Recommends the widest window
that stays under the target — typically only 2–4 real search jobs.

Usage:
    python3 scripts/benchmark-dashboard.py projects/Operations/dashboards/my_dash.json
    python3 scripts/benchmark-dashboard.py projects/Operations/dashboards/my_dash.json --target 3
    python3 scripts/benchmark-dashboard.py projects/Operations/dashboards/my_dash.json --update

Environment variables (credentials):
    SPLUNK_USER or SPLUNK_USERNAME  (default: admin)
    SPLUNK_PASS or SPLUNK_PASSWORD  (required)
    SPLUNK_HOST                     (default: localhost)
    SPLUNK_PORT                     (default: 8089)
"""

import argparse
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Default progression: narrowest → widest. Testing stops when load time
# exceeds the target, so most runs use only 2–5 of these windows.
DEFAULT_WINDOWS = [
    "-1m", "-5m", "-15m", "-30m",
    "-1h", "-4h", "-12h", "-24h",
    "-3d", "-7d", "-14d", "-30d",
]
DEFAULT_TARGET_SECONDS = 3.0
POLL_INTERVAL = 0.3       # seconds between job status polls
JOB_TIMEOUT = 120.0       # seconds before a job is considered timed out

# Queries starting with these pipeline commands are inherently fast —
# they hit catalog/lookup data, not raw index events, so we skip them.
FAST_QUERY_PREFIXES = (
    "| inputlookup",
    "| inputcsv",
    "| metadata",
    "| tstats",
)


# ---------------------------------------------------------------------------
# Window size helpers
# ---------------------------------------------------------------------------

def window_to_minutes(window):
    """Convert a relative time string to approximate minutes.

    Supports: -Nm (minutes), -Nh (hours), -Nd (days), -Nw (weeks).
    Returns None if the format is unrecognised.
    """
    m = re.match(r"^-(\d+(?:\.\d+)?)(m|h|d|w)$", window.strip().lower())
    if not m:
        return None
    value, unit = float(m.group(1)), m.group(2)
    multipliers = {"m": 1, "h": 60, "d": 1440, "w": 10080}
    return value * multipliers[unit]


def sort_windows_narrowest_first(windows):
    """Sort windows from narrowest (fewest minutes) to widest."""
    def key(w):
        mins = window_to_minutes(w)
        return mins if mins is not None else 0
    return sorted(windows, key=key)


# ---------------------------------------------------------------------------
# Splunk REST helpers
# ---------------------------------------------------------------------------

def _no_verify_ctx():
    """Return an SSL context that skips certificate verification."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def _basic_auth(user, password):
    """Return a base64-encoded Basic Auth header value."""
    import base64
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return f"Basic {token}"


def splunk_post(base_url, path, params, auth_header):
    """POST form-encoded data to a Splunk REST endpoint. Returns parsed JSON."""
    url = f"{base_url}{path}"
    data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Authorization", auth_header)
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    with urllib.request.urlopen(req, context=_no_verify_ctx()) as resp:
        return json.loads(resp.read().decode())


def splunk_get(base_url, path, auth_header):
    """GET a Splunk REST endpoint. Returns parsed JSON."""
    url = f"{base_url}{path}?output_mode=json"
    req = urllib.request.Request(url, method="GET")
    req.add_header("Authorization", auth_header)
    with urllib.request.urlopen(req, context=_no_verify_ctx()) as resp:
        return json.loads(resp.read().decode())


def splunk_delete(base_url, path, auth_header):
    """DELETE a Splunk REST endpoint (best-effort, swallows errors)."""
    url = f"{base_url}{path}"
    req = urllib.request.Request(url, method="DELETE")
    req.add_header("Authorization", auth_header)
    try:
        urllib.request.urlopen(req, context=_no_verify_ctx())
    except Exception:
        pass  # cleanup is best-effort


# ---------------------------------------------------------------------------
# Credential / config loading
# ---------------------------------------------------------------------------

def load_credentials():
    """Read Splunk connection details from environment variables.

    Returns a dict with keys: user, password, host, port, base_url.
    Exits with a clear message if required vars are missing.
    """
    user = (
        os.environ.get("SPLUNK_USER")
        or os.environ.get("SPLUNK_USERNAME")
        or "admin"
    )
    password = (
        os.environ.get("SPLUNK_PASS")
        or os.environ.get("SPLUNK_PASSWORD")
        or ""
    )
    host = os.environ.get("SPLUNK_HOST", "localhost")
    port = os.environ.get("SPLUNK_PORT", "8089")

    if not password:
        print(
            "Error: Splunk password not set.\n"
            "Set SPLUNK_PASS or SPLUNK_PASSWORD environment variable.",
            file=sys.stderr,
        )
        sys.exit(1)

    return {
        "user": user,
        "password": password,
        "host": host,
        "port": port,
        "base_url": f"https://{host}:{port}",
    }


# ---------------------------------------------------------------------------
# Dashboard parsing
# ---------------------------------------------------------------------------

def infer_app(filepath):
    """Infer Splunk app name from path pattern projects/<app>/dashboards/."""
    parts = filepath.replace("\\", "/").split("/")
    try:
        idx = parts.index("projects")
    except ValueError:
        try:
            idx = parts.index("apps")  # backward compat
        except ValueError:
            return "search"
    try:
        return parts[idx + 1]
    except IndexError:
        return "search"


def is_fast_query(query):
    """Return True if the query is inherently fast (catalog/lookup, no index scan)."""
    stripped = query.strip().lower()
    return any(stripped.startswith(prefix) for prefix in FAST_QUERY_PREFIXES)


def extract_base_searches(data):
    """Return a list of (ds_id, query) for benchmarkable ds.search entries.

    Skips ds.chain and ds.savedSearch entries, and any ds.search whose query
    is a fast catalog query (inputlookup, tstats, metadata, etc.).
    """
    candidates = []
    for ds_id, ds_def in data.get("dataSources", {}).items():
        if ds_def.get("type") != "ds.search":
            continue
        query = ds_def.get("options", {}).get("query", "").strip()
        if not query:
            continue
        if is_fast_query(query):
            continue
        candidates.append((ds_id, query))
    return candidates


def get_current_default_window(data):
    """Return the current defaultValue of input_time, or None if not found."""
    inputs = data.get("inputs", {})
    time_input = inputs.get("input_time", {})
    return time_input.get("options", {}).get("defaultValue")


def build_spl(query):
    """Ensure the query has the required 'search ' prefix for index-based queries."""
    stripped = query.strip()
    if stripped.startswith("|"):
        return stripped
    if stripped.lower().startswith("search "):
        return stripped
    return f"search {stripped}"


# ---------------------------------------------------------------------------
# Job submission and polling
# ---------------------------------------------------------------------------

def submit_job(base_url, app, auth_header, query, earliest, latest="now"):
    """Submit a search job to Splunk. Returns the SID string."""
    spl = build_spl(query)
    result = splunk_post(
        base_url,
        f"/servicesNS/nobody/{app}/search/jobs",
        {
            "search": spl,
            "earliest_time": earliest,
            "latest_time": latest,
            "output_mode": "json",
            "exec_mode": "normal",
        },
        auth_header,
    )
    sid = result.get("sid")
    if not sid:
        raise RuntimeError(f"No SID in response: {result}")
    return sid


def poll_job(base_url, auth_header, sid):
    """Poll a job until done or timed out.

    Returns a dict with keys:
        done (bool), failed (bool), run_duration (float|None),
        scan_count (int|None), event_count (int|None),
        error_message (str|None), timed_out (bool)
    """
    deadline = time.monotonic() + JOB_TIMEOUT
    while time.monotonic() < deadline:
        try:
            result = splunk_get(
                base_url,
                f"/services/search/jobs/{sid}",
                auth_header,
            )
        except urllib.error.URLError:
            time.sleep(POLL_INTERVAL)
            continue

        entry = result.get("entry", [{}])[0]
        content = entry.get("content", {})

        is_done = content.get("isDone") in (True, "1", 1)
        is_failed = content.get("isFailed") in (True, "1", 1)

        if is_done or is_failed:
            run_duration = content.get("runDuration")
            scan_count = content.get("scanCount")
            event_count = content.get("eventCount")

            error_message = None
            if is_failed:
                messages = content.get("messages", [])
                if messages:
                    error_message = "; ".join(
                        m.get("text", "") for m in messages if isinstance(m, dict)
                    )
                else:
                    error_message = "Job failed (no message)"

            return {
                "done": is_done,
                "failed": is_failed,
                "run_duration": float(run_duration) if run_duration is not None else None,
                "scan_count": int(scan_count) if scan_count is not None else None,
                "event_count": int(event_count) if event_count is not None else None,
                "error_message": error_message,
                "timed_out": False,
            }

        time.sleep(POLL_INTERVAL)

    return {
        "done": False,
        "failed": False,
        "run_duration": None,
        "scan_count": None,
        "event_count": None,
        "error_message": None,
        "timed_out": True,
    }


def format_count(n):
    """Format a large integer with k/M suffix for compact display."""
    if n is None:
        return "?"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}k"
    return str(n)


# ---------------------------------------------------------------------------
# Benchmarking engine
# ---------------------------------------------------------------------------

def _submit_and_poll_window(searches, window, app, creds):
    """Submit all searches for a single window in parallel. Returns raw results dict.

    Keys: ds_id -> job result dict
    """
    base_url = creds["base_url"]
    auth_header = _basic_auth(creds["user"], creds["password"])

    submitted = {}
    for ds_id, query in searches:
        try:
            sid = submit_job(base_url, app, auth_header, query, window)
            submitted[ds_id] = sid
        except Exception as exc:
            print(f"  ✗ Failed to submit {ds_id}: {exc}", file=sys.stderr)

    if not submitted:
        return {ds_id: {"run_duration": None, "scan_count": None, "event_count": None,
                        "failed": True, "timed_out": False, "error_message": "Submit failed"}
                for ds_id, _ in searches}

    raw = {}
    def poll_one(ds_sid):
        ds_id, sid = ds_sid
        return ds_id, poll_job(base_url, auth_header, sid)

    with ThreadPoolExecutor(max_workers=min(32, len(submitted))) as executor:
        futures = {
            executor.submit(poll_one, (ds_id, sid)): ds_id
            for ds_id, sid in submitted.items()
        }
        for future in as_completed(futures):
            ds_id, result = future.result()
            raw[ds_id] = result

    for ds_id, sid in submitted.items():
        splunk_delete(base_url, f"/services/search/jobs/{sid}", auth_header)

    return raw


def _window_load_time(searches, results, window):
    """Return the load time for a window (max run_duration across all searches).

    Returns None if any search failed, timed out, or has no duration.
    """
    durations = []
    for ds_id, _ in searches:
        r = results[ds_id].get(window, {})
        if r.get("failed") or r.get("timed_out") or r.get("run_duration") is None:
            return None
        durations.append(r["run_duration"])
    return max(durations) if durations else 0.0


def run_benchmark(searches, windows, app, creds, target):
    """Sequential narrow-to-wide benchmark. Stops at the first window that
    exceeds the target load time.

    Tests windows from narrowest to widest. Within each window, all base searches
    run in parallel. Stops (and does not test wider windows) as soon as load time
    exceeds the target — or all windows pass.

    Returns:
        results[ds_id][window]  — job result dicts (only for tested windows)
        tested_windows          — ordered list of windows actually run
        errors                  — list of (ds_id, window, message)
    """
    sorted_windows = sort_windows_narrowest_first(windows)
    results = {ds_id: {} for ds_id, _ in searches}
    tested_windows = []
    errors = []

    for window in sorted_windows:
        print(f"\nTesting {window}...", end=" ", flush=True)
        raw = _submit_and_poll_window(searches, window, app, creds)
        tested_windows.append(window)

        for ds_id, _ in searches:
            r = raw.get(ds_id, {
                "run_duration": None, "scan_count": None, "event_count": None,
                "failed": True, "timed_out": False, "error_message": "No result"
            })
            results[ds_id][window] = r
            if r.get("failed") or r.get("timed_out"):
                msg = r.get("error_message") or ("TIMEOUT" if r.get("timed_out") else "FAIL")
                errors.append((ds_id, window, msg))

        load_time = _window_load_time(searches, results, window)
        if load_time is None:
            print(f"FAIL")
            print(f"  Search failed at {window} — stopping.")
            break
        elif load_time > target:
            print(f"{load_time:.2f}s  ✗ exceeded {target:.1f}s target — stopping")
            break
        else:
            print(f"{load_time:.2f}s  ✓")

    return results, tested_windows, errors


# ---------------------------------------------------------------------------
# Output formatting
# ---------------------------------------------------------------------------

LABEL_WIDTH = 22
COL_WIDTH = 8
CHECK = "\u2713"
CROSS = "\u2717"


def format_duration(r, target):
    """Format a single duration cell."""
    if r is None:
        return "  N/A  "
    if r.get("timed_out"):
        return "TIMEOUT"
    if r.get("failed"):
        return "  FAIL "
    d = r.get("run_duration")
    if d is None:
        return "  N/A  "
    text = f"{d:.2f}s"
    return text.rjust(COL_WIDTH - 1)


def print_results(title, app, current_default, searches, tested_windows, results, target, errors):
    """Print the benchmark results table for tested windows only."""

    # Compute per-window load time
    load_times = {}
    failed_windows = set()
    for window in tested_windows:
        lt = _window_load_time(searches, results, window)
        if lt is None:
            failed_windows.add(window)
            load_times[window] = None
        else:
            load_times[window] = lt

    print()
    print(f"Benchmarking: {title}")
    print(f"App: {app} | Current default: {current_default or '(not set)'}")
    print(f"Base searches: {len(searches)} | Target: \u2264{target:.1f}s")
    print()

    # Search queries legend
    max_id_len = max(len(ds_id) for ds_id, _ in searches)
    for ds_id, query in searches:
        truncated = query if len(query) <= 60 else query[:57] + "..."
        print(f"  {ds_id:<{max_id_len}} : {truncated}")
    print()

    # Header
    header = f"  {'Search':<{LABEL_WIDTH}}"
    for w in tested_windows:
        header += f"  {w:>{COL_WIDTH - 1}}"
    print(header)
    sep_width = LABEL_WIDTH + len(tested_windows) * (COL_WIDTH + 1) + 4
    print("-" * sep_width)

    # Duration + scanned rows per search
    for ds_id, query in searches:
        row = f"  {ds_id:<{LABEL_WIDTH}}"
        for w in tested_windows:
            r = results[ds_id][w]
            cell = format_duration(r, target)
            row += f"  {cell:>{COL_WIDTH - 1}}"
        print(row)

        scan_row = f"  {'  scanned':<{LABEL_WIDTH}}"
        for w in tested_windows:
            r = results[ds_id][w]
            sc = r.get("scan_count") if r else None
            cell = format_count(sc)
            scan_row += f"  {cell:>{COL_WIDTH - 1}}"
        print(scan_row)

    print("-" * sep_width)

    # EST. LOAD TIME row
    load_row = f"  {'EST. LOAD TIME':<{LABEL_WIDTH}}"
    for w in tested_windows:
        lt = load_times[w]
        failed = w in failed_windows
        if failed or lt is None:
            cell = "  FAIL "
        elif lt > target:
            cell = f"{CROSS}{lt:.2f}s".rjust(COL_WIDTH - 1)
        else:
            cell = f"{CHECK}{lt:.2f}s".rjust(COL_WIDTH - 1)
        load_row += f"  {cell:>{COL_WIDTH - 1}}"
    print(load_row)
    print()

    if errors:
        print("Errors:")
        for ds_id, window, msg in errors:
            print(f"  {ds_id} @ {window}: {msg}")
        print()

    return load_times, failed_windows


def print_recommendation(current_default, tested_windows, load_times, failed_windows, target, update_flag):
    """Print recommendation: the widest window tested that met the target."""

    # Find the widest passing window (last in tested_windows that passed)
    best_window = None
    for w in reversed(tested_windows):
        if w not in failed_windows and load_times.get(w) is not None:
            if load_times[w] <= target:
                best_window = w
                break

    current_norm = (current_default or "").split(",")[0].strip() if current_default else None

    if best_window is None:
        # Even the narrowest window was too slow
        first = tested_windows[0] if tested_windows else "?"
        print(f"Even {first} exceeds the \u2264{target:.1f}s target.")
        print("Consider optimising the SPL, adding tstats/summary indexes, or a sourcetype= filter.")
        return None

    # All tested windows passed — note that wider windows weren't tested
    last_tested = tested_windows[-1]
    all_passed = last_tested == best_window and last_tested not in failed_windows

    if all_passed and load_times.get(last_tested, 999) <= target:
        wider_available = window_to_minutes(last_tested) < window_to_minutes(DEFAULT_WINDOWS[-1])
        if wider_available:
            print(f"All tested windows passed. Widest tested: {last_tested} ({load_times[last_tested]:.2f}s).")
            print(f"Wider windows may also be acceptable — add them to --windows to test further.")
        else:
            print(f"All windows passed. Widest: {last_tested} ({load_times[last_tested]:.2f}s).")

    current_load = None
    if current_norm and current_norm in load_times and current_norm not in failed_windows:
        current_load = load_times[current_norm]

    if current_norm == best_window:
        print(f"Current default ({current_default}) is already the widest passing window. No change needed.")
        return None

    if current_load is not None:
        print(
            f"Recommendation: {current_norm} \u2192 {best_window}  "
            f"({current_load:.2f}s \u2192 {load_times[best_window]:.2f}s)"
        )
    else:
        print(f"Recommendation: use {best_window}  ({load_times[best_window]:.2f}s)")

    if update_flag:
        print(f"  Patching dashboard with --update...")
    else:
        print(f"  Run with --update to patch the dashboard.")

    return best_window


# ---------------------------------------------------------------------------
# Dashboard patching (--update)
# ---------------------------------------------------------------------------

def rebuild_xml(title, description, json_str, theme="dark"):
    """Reconstruct the Splunk dashboard XML envelope from JSON content."""
    def xml_escape(s):
        return (
            s.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )

    safe_title = xml_escape(title or "")
    safe_desc = xml_escape(description or "")
    return (
        f'<dashboard version="2" theme="{theme}">\n'
        f"    <label>{safe_title}</label>\n"
        f"    <description>{safe_desc}</description>\n"
        f"    <definition><![CDATA[\n"
        f"{json_str}\n"
        f"    ]]></definition>\n"
        f"</dashboard>"
    )


def patch_dashboard(filepath, best_window, data):
    """Patch input_time.options.defaultValue and rewrite JSON + XML files."""
    new_default = f"{best_window},now"

    inputs = data.get("inputs", {})
    if "input_time" not in inputs:
        print("Warning: input_time not found in dashboard inputs. Cannot patch.")
        return False

    old_default = inputs["input_time"].get("options", {}).get("defaultValue", "(not set)")
    inputs["input_time"].setdefault("options", {})["defaultValue"] = new_default

    json_str = json.dumps(data, indent=4)
    with open(filepath, "w") as f:
        f.write(json_str)

    xml_path = filepath[:-5] + ".xml" if filepath.endswith(".json") else filepath + ".xml"
    title = data.get("title", "")
    description = data.get("description", "")
    xml_content = rebuild_xml(title, description, json_str)
    with open(xml_path, "w") as f:
        f.write(xml_content)

    print(f"  JSON updated : {filepath}")
    print(f"  XML rebuilt  : {xml_path}")
    print(f"  input_time.options.defaultValue: {old_default!r} \u2192 {new_default!r}")
    return True


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(
        description="Benchmark Splunk search performance for a Dashboard Studio dashboard.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
Progression (narrowest → widest, stops when target is exceeded):
  {' '.join(DEFAULT_WINDOWS)}

Examples:
  python3 scripts/benchmark-dashboard.py projects/Operations/dashboards/my_dash.json
  python3 scripts/benchmark-dashboard.py projects/Operations/dashboards/my_dash.json --target 3
  python3 scripts/benchmark-dashboard.py projects/Operations/dashboards/my_dash.json --update
        """,
    )
    parser.add_argument("dashboard", help="Path to dashboard JSON file")
    parser.add_argument(
        "--target",
        metavar="SECONDS",
        type=float,
        default=DEFAULT_TARGET_SECONDS,
        help=f"Max acceptable load time in seconds (default: {DEFAULT_TARGET_SECONDS})",
    )
    parser.add_argument(
        "--windows",
        metavar="WINDOWS",
        default=",".join(DEFAULT_WINDOWS),
        help="Comma-separated time windows to test, narrowest to widest "
             f"(default: {','.join(DEFAULT_WINDOWS)})",
    )
    parser.add_argument(
        "--update",
        action="store_true",
        help="Patch input_time.options.defaultValue in the JSON (and rebuild XML) "
             "if a better window is found",
    )
    parser.add_argument(
        "--app",
        default=None,
        help="Splunk app context (overrides path inference from projects/<app>/dashboards/)",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    filepath = args.dashboard
    if not os.path.isfile(filepath):
        print(f"Error: File not found: {filepath}", file=sys.stderr)
        sys.exit(1)

    try:
        with open(filepath, "r") as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        print(f"Error: Invalid JSON in {filepath}: {exc}", file=sys.stderr)
        sys.exit(1)

    app = args.app or infer_app(filepath)
    searches = extract_base_searches(data)
    if not searches:
        print(
            f"No benchmarkable base searches found in {filepath}.\n"
            "All ds.search queries are fast catalog queries (inputlookup, tstats, etc.) "
            "or there are no ds.search entries.\n"
            "Nothing to benchmark."
        )
        sys.exit(0)

    windows = [w.strip() for w in args.windows.split(",") if w.strip()]
    if not windows:
        print("Error: --windows must contain at least one time window.", file=sys.stderr)
        sys.exit(1)

    creds = load_credentials()
    current_default = get_current_default_window(data)
    title = data.get("title", os.path.basename(filepath))

    results, tested_windows, errors = run_benchmark(searches, windows, app, creds, args.target)

    load_times, failed_windows = print_results(
        title, app, current_default, searches, tested_windows, results, args.target, errors
    )

    best_window = print_recommendation(
        current_default, tested_windows, load_times, failed_windows, args.target, args.update
    )

    if args.update and best_window:
        current_norm = (current_default or "").split(",")[0].strip() if current_default else None
        if current_norm == best_window:
            print("Dashboard is already using the recommended window. No changes made.")
        else:
            patch_dashboard(filepath, best_window, data)
    elif args.update and best_window is None:
        print("No recommendation available; --update has nothing to apply.")


if __name__ == "__main__":
    main()

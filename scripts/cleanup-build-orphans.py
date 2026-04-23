#!/usr/bin/env python3
"""Delete filesystem-only orphan builds from the Build List.

Filesystem orphans are rows returned by GET /ui/builds where `source == "filesystem"`,
`cost_usd` is null, and no `hash_id` is set. They exist as JSON/XML files under
`projects/<app>/dashboards/` but have no KV Store record, so the regular
DELETE /ui/builds/{hash_id} endpoint cannot address them.

This script:
  1. Fetches the current build list from the gateway.
  2. Filters for filesystem-only orphans.
  3. (Dry-run by default) Deletes each orphan's .json + paired .xml on disk,
     and best-effort DELETEs the matching Splunk view.
  4. Reloads Splunk views once at the end.

Usage:
    python3 scripts/cleanup-build-orphans.py                 # dry run (default, safe)
    python3 scripts/cleanup-build-orphans.py --yes           # actually delete
    python3 scripts/cleanup-build-orphans.py -y --verbose    # delete + chatty

Environment variables:
    GATEWAY_URL      (default: http://localhost:8443)
    PROJECT_ROOT     (default: auto-detected by walking up from this script
                      to find a directory containing agent-gateway/src/main.py)
    SPLUNK_HOST      (default: localhost)
    SPLUNK_PORT      (default: 8089)
    SPLUNK_USERNAME / SPLUNK_USER   (default: admin)
    SPLUNK_PASSWORD / SPLUNK_PASS   (required for destructive mode)

Exit codes:
    0  success (including dry-run)
    1  one or more filesystem deletes failed
    2  missing credentials or config error
    3  gateway unreachable
"""

import argparse
import base64
import json
import os
import pathlib
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request


# ── Module constants ──
DEFAULT_GATEWAY_URL = "http://localhost:8443"
DEFAULT_SPLUNK_HOST = "localhost"
DEFAULT_SPLUNK_PORT = "8089"
DEFAULT_SPLUNK_USER = "admin"
REQUEST_TIMEOUT = 10.0

# Gateway's canonical anchor: any directory containing this relative path is
# considered a valid project root (matches agent-gateway/src/main.py's own
# `parent.parent.parent` detection).
GATEWAY_ANCHOR = pathlib.Path("agent-gateway") / "src" / "main.py"


# ── Config helpers ──
def detect_project_root() -> pathlib.Path:
    """Find the project root the gateway is actually serving from.

    Precedence:
      1. PROJECT_ROOT env var (explicit override).
      2. Walk up from this script's location; stop at first ancestor containing
         agent-gateway/src/main.py.
      3. Walk up from cwd using the same anchor check.
    Exits with code 2 if none match — the script must know where projects/ lives.
    """
    env_override = os.environ.get("PROJECT_ROOT")
    if env_override:
        root = pathlib.Path(env_override).resolve()
        if (root / GATEWAY_ANCHOR).is_file():
            return root
        print(
            f"ERROR: PROJECT_ROOT={env_override!r} does not contain {GATEWAY_ANCHOR}",
            file=sys.stderr,
        )
        sys.exit(2)

    for start in (pathlib.Path(__file__).resolve(), pathlib.Path.cwd().resolve()):
        for candidate in [start, *start.parents]:
            if (candidate / GATEWAY_ANCHOR).is_file():
                return candidate

    print(
        "ERROR: could not locate project root. Set PROJECT_ROOT or run from "
        "within the project tree (must contain agent-gateway/src/main.py).",
        file=sys.stderr,
    )
    sys.exit(2)


def load_config() -> dict:
    """Read env vars and return a normalized config dict."""
    host = os.environ.get("SPLUNK_HOST", DEFAULT_SPLUNK_HOST)
    port = os.environ.get("SPLUNK_PORT", DEFAULT_SPLUNK_PORT)
    project_root = detect_project_root()
    return {
        "gateway_url": os.environ.get("GATEWAY_URL", DEFAULT_GATEWAY_URL).rstrip("/"),
        "splunk_base": f"https://{host}:{port}",
        "splunk_user": os.environ.get("SPLUNK_USERNAME")
            or os.environ.get("SPLUNK_USER")
            or DEFAULT_SPLUNK_USER,
        "splunk_password": os.environ.get("SPLUNK_PASSWORD")
            or os.environ.get("SPLUNK_PASS")
            or "",
        "project_root": project_root,
        "projects_root": (project_root / "projects").resolve(),
    }


def make_ssl_context() -> ssl.SSLContext:
    """SSL context that tolerates localhost self-signed certs."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def make_auth_header(user: str, password: str) -> str:
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return f"Basic {token}"


# ── Orphan predicate ──
def is_orphan(row: dict) -> bool:
    """Filesystem-only orphan: no KV record, no cost, no hash_id."""
    return (
        row.get("source") == "filesystem"
        and row.get("cost_usd") is None
        and not row.get("hash_id")
    )


# ── HTTP helpers ──
def fetch_builds(gateway_url: str, verbose: bool = False) -> list:
    """GET /ui/builds and return the parsed JSON list. Exits on connection error."""
    url = f"{gateway_url}/ui/builds"
    if verbose:
        print(f"  GET {url}")
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            body = resp.read().decode("utf-8")
    except (urllib.error.URLError, ConnectionError, TimeoutError) as exc:
        print(f"ERROR: gateway unreachable at {url}: {exc}", file=sys.stderr)
        sys.exit(3)
    try:
        data = json.loads(body)
    except json.JSONDecodeError as exc:
        print(f"ERROR: gateway returned non-JSON body: {exc}", file=sys.stderr)
        sys.exit(3)
    if not isinstance(data, list):
        print(f"ERROR: expected list from {url}, got {type(data).__name__}", file=sys.stderr)
        sys.exit(3)
    return data


def delete_splunk_view(
    splunk_base: str,
    app: str,
    view_name: str,
    auth_header: str,
    ctx: ssl.SSLContext,
    verbose: bool = False,
) -> tuple:
    """DELETE a Splunk view. Returns (success, detail). 404 is tolerated as success."""
    encoded_view = urllib.parse.quote(view_name, safe="")
    encoded_app = urllib.parse.quote(app, safe="")
    url = (
        f"{splunk_base}/servicesNS/nobody/{encoded_app}"
        f"/data/ui/views/{encoded_view}?output_mode=json"
    )
    if verbose:
        print(f"    DELETE {url}")
    req = urllib.request.Request(url, method="DELETE")
    req.add_header("Authorization", auth_header)
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT, context=ctx) as resp:
            if resp.status in (200, 201):
                return True, "deleted"
            return False, f"http {resp.status}"
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return True, "not_found"
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:200]
        except Exception:
            pass
        return False, f"http {exc.code}: {detail}"
    except (urllib.error.URLError, ConnectionError, TimeoutError) as exc:
        return False, f"connection error: {exc}"


def reload_splunk_views(
    splunk_base: str,
    app: str,
    auth_header: str,
    ctx: ssl.SSLContext,
    verbose: bool = False,
) -> tuple:
    """POST to views/_reload. Returns (success, detail)."""
    encoded_app = urllib.parse.quote(app, safe="")
    url = f"{splunk_base}/servicesNS/nobody/{encoded_app}/data/ui/views/_reload"
    if verbose:
        print(f"  POST {url}")
    req = urllib.request.Request(url, data=b"", method="POST")
    req.add_header("Authorization", auth_header)
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT, context=ctx) as resp:
            if resp.status in (200, 201):
                return True, "reloaded"
            return False, f"http {resp.status}"
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:200]
        except Exception:
            pass
        return False, f"http {exc.code}: {detail}"
    except (urllib.error.URLError, ConnectionError, TimeoutError) as exc:
        return False, f"connection error: {exc}"


# ── Filesystem delete (mirrors router.py delete_build Step 3) ──
def delete_orphan_files(
    file_path: str,
    project_root: pathlib.Path,
    projects_root: pathlib.Path,
) -> dict:
    """Remove the orphan's JSON + paired XML on disk.

    Guards:
      - file_path must resolve under projects_root (path traversal protection).
      - file_path must have .json suffix.
      - Missing files are NOT errors (idempotent).

    Returns {"json": bool, "xml": bool, "skipped": [str, ...], "errors": [str, ...]}.
    """
    result = {"json": False, "xml": False, "skipped": [], "errors": []}

    if not file_path:
        result["errors"].append("empty file_path")
        return result

    target = (project_root / file_path).resolve()
    # Path-traversal guard: follow symlinks was implicit in resolve(); final
    # location must stay inside projects/.
    if not target.is_relative_to(projects_root):
        result["errors"].append(f"path outside projects/: {target}")
        return result
    if target.suffix != ".json":
        result["errors"].append(f"not a .json path: {target}")
        return result

    # JSON
    if target.exists():
        try:
            target.unlink()
            result["json"] = True
        except OSError as exc:
            result["errors"].append(f"unlink json failed: {exc}")
    else:
        result["skipped"].append(f"json missing: {target}")

    # XML sibling (same stem, .xml suffix)
    xml_path = target.with_suffix(".xml")
    if not xml_path.is_relative_to(projects_root):
        result["errors"].append(f"xml path outside projects/: {xml_path}")
        return result
    if xml_path.exists():
        try:
            xml_path.unlink()
            result["xml"] = True
        except OSError as exc:
            result["errors"].append(f"unlink xml failed: {exc}")
    else:
        result["skipped"].append(f"xml missing: {xml_path}")

    return result


# ── Main orchestrator ──
def cleanup(args: argparse.Namespace, config: dict) -> int:
    gateway_url = config["gateway_url"]
    splunk_base = config["splunk_base"]
    project_root = config["project_root"]
    projects_root = config["projects_root"]
    verbose = args.verbose

    if verbose:
        print(f"  project root : {project_root}")
        print(f"  projects dir : {projects_root}")

    print(f"Fetching build list from {gateway_url} ...")
    builds = fetch_builds(gateway_url, verbose=verbose)
    orphans = [b for b in builds if is_orphan(b)]
    kv_kept = [b for b in builds if not is_orphan(b)]

    print("")
    print("Build List audit:")
    print(f"  total       : {len(builds)}")
    print(f"  kv-backed   : {len(kv_kept)}   (kept — have cost/hash_id)")
    print(f"  fs-orphans  : {len(orphans)}   (candidates for removal)")
    print("")

    if not orphans:
        print("No orphans to clean up.")
        return 0

    # Dry-run path (default) — list only, no mutation.
    if not args.yes:
        print("Planned actions (dry run — no changes will be made):")
        for i, row in enumerate(orphans, 1):
            view_name = row.get("view_name") or "<unknown>"
            file_path = row.get("file_path") or "<unknown>"
            project = row.get("project") or "<unknown>"
            app = row.get("splunk_app_target") or "Splunk_Ninja"
            print(f"  [{i}/{len(orphans)}] {view_name}")
            print(f"      project       : {project}")
            print(f"      splunk_app    : {app}")
            print(f"      unlink json   : {file_path}")
            xml_sibling = str(pathlib.Path(file_path).with_suffix(".xml")) if file_path else "?"
            print(f"      unlink xml    : {xml_sibling}")
            print(f"      splunk view   : DELETE {app}/{view_name}")
        print("")
        print("DRY RUN — no changes made. Re-run with --yes to execute.")
        return 0

    # Destructive path — requires password.
    if not config["splunk_password"]:
        print(
            "ERROR: SPLUNK_PASSWORD (or SPLUNK_PASS) must be set for --yes mode.",
            file=sys.stderr,
        )
        return 2

    auth_header = make_auth_header(config["splunk_user"], config["splunk_password"])
    ctx = make_ssl_context()

    fs_failures = 0
    splunk_failures = 0
    deleted = 0
    splunk_residual = []  # view_names that failed to DELETE (for manual follow-up)
    apps_touched = set()

    for i, row in enumerate(orphans, 1):
        view_name = row.get("view_name") or ""
        file_path = row.get("file_path") or ""
        app = row.get("splunk_app_target") or "Splunk_Ninja"
        print(f"[{i}/{len(orphans)}] {view_name}")

        # Filesystem
        fs_result = delete_orphan_files(file_path, project_root, projects_root)
        any_local_removed = fs_result["json"] or fs_result["xml"]
        if fs_result["json"]:
            print(f"    unlink json : OK ({file_path})")
        if fs_result["xml"]:
            xml_sibling = pathlib.Path(file_path).with_suffix(".xml")
            print(f"    unlink xml  : OK ({xml_sibling})")
        if verbose:
            for note in fs_result["skipped"]:
                print(f"    skipped     : {note}")
        for err in fs_result["errors"]:
            print(f"    fs ERROR    : {err}", file=sys.stderr)
        if fs_result["errors"]:
            fs_failures += 1

        # Splunk view delete (best-effort)
        view_ok = False
        if view_name:
            success, detail = delete_splunk_view(
                splunk_base, app, view_name, auth_header, ctx, verbose=verbose,
            )
            apps_touched.add(app)
            if success:
                print(f"    splunk view : {detail}")
                view_ok = detail == "deleted"
            else:
                print(f"    splunk view : FAILED ({detail})", file=sys.stderr)
                splunk_failures += 1
                splunk_residual.append(f"{app}/{view_name}")
        else:
            print("    splunk view : skipped (no view_name)")

        if any_local_removed or view_ok:
            deleted += 1

    # Single bulk reload per app touched (not per-orphan — avoids wasted round trips)
    print("")
    for app in sorted(apps_touched):
        success, detail = reload_splunk_views(splunk_base, app, auth_header, ctx, verbose=verbose)
        if success:
            print(f"Reload views for '{app}': OK")
        else:
            print(f"Reload views for '{app}': FAILED ({detail})", file=sys.stderr)

    # Summary
    print("")
    print("Summary:")
    print(f"  orphans processed : {len(orphans)}")
    print(f"  fully cleaned     : {deleted}")
    print(f"  filesystem errors : {fs_failures}")
    print(f"  splunk errors     : {splunk_failures}")
    if splunk_residual:
        print("  splunk residual   :")
        for name in splunk_residual:
            print(f"    - {name}")

    # Splunk delete failures are best-effort — do NOT fail the script.
    return 1 if fs_failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Delete filesystem-only orphan builds from the Build List.",
        epilog="Defaults to dry-run. Pass --yes (or -y) to actually delete.",
    )
    parser.add_argument(
        "--yes", "-y", action="store_true",
        help="confirm destructive action (required to delete)",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="explicitly request dry run (already the default)",
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true",
        help="print per-request debug details",
    )
    args = parser.parse_args()

    # Explicit --dry-run wins over --yes (defensive safety net).
    if args.dry_run:
        args.yes = False

    config = load_config()
    return cleanup(args, config)


if __name__ == "__main__":
    sys.exit(main())

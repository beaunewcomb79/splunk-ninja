#!/usr/bin/env python3
"""
Update a Splunk saved search's settings via REST API.

Updates an EXISTING saved search — never creates a new one.
Uses the owner/app namespace from the search's own ACL to avoid
creating a private duplicate in a different context.

Usage:
    python3 scripts/update-saved-search.py <app> <search_name> <key=value> [key=value ...]

Examples:
    python3 scripts/update-saved-search.py search "My Alert" dispatch.max_count=1
    python3 scripts/update-saved-search.py zenith "Nightly Sync" dispatch.ttl=60 dispatch.max_count=1
    python3 scripts/update-saved-search.py baymax "AV Devices" disabled=1

Environment:
    SPLUNK_TOKEN_RETAILTECH  — Bearer token for retailtech.splunk.apple.com
"""

import json
import os
import sys
import urllib.parse
import urllib.request
import ssl


BASE_URL = "https://retailtech.splunk.apple.com:8089"
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def api(method, path, data=None):
    token = os.environ.get("SPLUNK_TOKEN_RETAILTECH")
    if not token:
        print("ERROR: SPLUNK_TOKEN_RETAILTECH not set", file=sys.stderr)
        sys.exit(1)

    url = f"{BASE_URL}{path}"
    headers = {"Authorization": f"Bearer {token}"}
    body = None
    if data:
        body = urllib.parse.urlencode(data).encode()

    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, context=CTX) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def find_search(app_hint, name):
    """Find the saved search and return its actual owner and app from the ACL."""
    encoded = urllib.parse.quote(name, safe="")

    # Try with the provided app hint first, using wildcard owner
    for owner in ["-", "nobody"]:
        status, body = api("GET", f"/servicesNS/{owner}/{app_hint}/saved/searches/{encoded}?output_mode=json")
        if status == 200 and body.get("entry"):
            entry = body["entry"][0]
            acl = entry.get("acl", {})
            return {
                "owner": acl.get("owner", "nobody"),
                "app": acl.get("app", app_hint),
                "sharing": acl.get("sharing", "unknown"),
                "content": entry["content"],
            }

    # Fallback: search across all apps
    status, body = api("GET", f"/servicesNS/-/-/saved/searches/{encoded}?output_mode=json")
    if status == 200 and body.get("entry"):
        for entry in body["entry"]:
            acl = entry.get("acl", {})
            if acl.get("app") == app_hint:
                return {
                    "owner": acl.get("owner", "nobody"),
                    "app": acl.get("app", app_hint),
                    "sharing": acl.get("sharing", "unknown"),
                    "content": entry["content"],
                }

    return None


def update_search(owner, app, name, settings, sharing="user"):
    """POST settings to the existing search using the correct namespace.

    Global/app-shared searches must be updated via nobody/<app> to avoid
    creating a private duplicate under the owner's namespace.
    """
    encoded = urllib.parse.quote(name, safe="")
    if sharing in ("global", "app"):
        ns_owner = "nobody"
    else:
        ns_owner = owner
    path = f"/servicesNS/{ns_owner}/{app}/saved/searches/{encoded}"

    data = dict(settings)
    data["output_mode"] = "json"

    status, body = api("POST", path, data)
    return status, body


def main():
    if len(sys.argv) < 4:
        print("Usage: update-saved-search.py <app> <search_name> <key=value> [key=value ...]")
        print("Example: update-saved-search.py search \"My Alert\" dispatch.max_count=1")
        sys.exit(1)

    app = sys.argv[1]
    name = sys.argv[2]
    raw_settings = sys.argv[3:]

    settings = {}
    for kv in raw_settings:
        if "=" not in kv:
            print(f"ERROR: Invalid setting '{kv}' — must be key=value", file=sys.stderr)
            sys.exit(1)
        k, v = kv.split("=", 1)
        settings[k] = v

    # Step 1: Find the search and its real namespace
    print(f"Looking up: '{name}' in app={app}")
    info = find_search(app, name)
    if not info:
        print(f"ERROR: Saved search '{name}' not found in app '{app}'")
        sys.exit(1)

    owner = info["owner"]
    real_app = info["app"]
    sharing = info["sharing"]

    print(f"Found: owner={owner}, app={real_app}, sharing={sharing}")

    # Show current values
    for k in settings:
        current = info["content"].get(k, "N/A")
        print(f"  {k}: {current} -> {settings[k]}")

    # Step 2: Update using the correct namespace
    status, body = update_search(owner, real_app, name, settings, sharing)

    if status == 200:
        print(f"OK: Updated '{name}'")
    else:
        msgs = body.get("messages", [])
        err = msgs[0]["text"] if msgs else f"HTTP {status}"
        print(f"FAILED ({status}): {err}")
        sys.exit(1)

    # Step 3: Verify
    info2 = find_search(real_app, name)
    if info2:
        for k, v in settings.items():
            actual = str(info2["content"].get(k, ""))
            expected = str(v)
            status_sym = "OK" if actual == expected else "MISMATCH"
            print(f"  Verify {k}: {actual} [{status_sym}]")


if __name__ == "__main__":
    main()

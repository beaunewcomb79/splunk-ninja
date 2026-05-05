#!/usr/bin/env python3
"""Generate v=3 mock dashboard-access data into rti_uf via HEC.

Shape mirrors v=2 (power-law users, one dominant app, long-tail dashboards)
but with a richer cast of realistic Splunk-environment values.

Env: SPLUNK_HOST, NINJA_HEC_TOKEN (HEC port defaults to 8088).
"""
from __future__ import annotations

import json
import os
import random
import sys
import time
import urllib.request
import ssl

USERS = [
    ("sarah.chen", 1.0), ("admin", 0.55), ("mwilson", 0.40), ("jpatel", 0.32),
    ("rgarcia", 0.25), ("lchen", 0.20), ("dthompson", 0.16), ("abrown", 0.12),
    ("nrodriguez", 0.10), ("svaughn", 0.08), ("tnguyen", 0.06), ("bcooper", 0.05),
    ("oncall", 0.04), ("svc-monitor", 0.03),
]

APPS_DASHBOARDS = {
    "search": (1.0, [
        ("search", 1.0), ("data_summary", 0.35), ("alerts", 0.20),
        ("reports", 0.15), ("datasets", 0.10),
    ]),
    "splunk_monitoring_console": (0.85, [
        ("health_check", 1.0), ("indexing_performance", 0.6),
        ("license_usage", 0.55), ("search_activity", 0.5),
        ("resource_usage", 0.4), ("forwarder_status", 0.35),
        ("deployment_overview", 0.25), ("scheduler_activity", 0.2),
        ("workload_management", 0.15),
    ]),
    "splunk_app_for_infrastructure": (0.45, [
        ("infra_overview", 1.0), ("host_metrics", 0.7),
        ("kubernetes_overview", 0.5), ("aws_overview", 0.35),
    ]),
    "Splunk_TA_nix": (0.20, [
        ("ta_nix_setup", 1.0), ("nix_overview", 0.4),
    ]),
    "splunk_secure_gateway": (0.15, [
        ("sg_overview", 1.0), ("sg_registration", 0.3),
    ]),
    "splunk_instrumentation": (0.10, [
        ("instrumentation", 1.0),
    ]),
    "splunk_archiver": (0.08, [
        ("archiver_status", 1.0),
    ]),
    "Splunk_Ninja": (0.30, [
        ("control_plane", 1.0), ("dashboard_builder", 0.5),
        ("ml_data_monitoring", 0.3), ("splunk_health_command_center", 0.25),
    ]),
}


def weighted_pick(items):
    total = sum(w for _, w in items)
    r = random.random() * total
    upto = 0.0
    for value, w in items:
        upto += w
        if upto >= r:
            return value
    return items[-1][0]


def generate_rows(target_rows: int = 80) -> list[dict]:
    """Build (user, app, dashboard) -> access_count rows with realistic skew."""
    counts: dict[tuple[str, str, str], int] = {}
    # Number of "events" before aggregation — drives access_count magnitudes.
    n_events = target_rows * 25
    for _ in range(n_events):
        user = weighted_pick(USERS)
        app = weighted_pick([(a, w) for a, (w, _) in APPS_DASHBOARDS.items()])
        dashboards = APPS_DASHBOARDS[app][1]
        dash = weighted_pick(dashboards)
        # Heavy-hitter combos get an extra boost occasionally.
        bump = 1
        if user == "sarah.chen" and app == "search" and dash == "search":
            bump = random.randint(1, 6)
        counts[(user, app, dash)] = counts.get((user, app, dash), 0) + bump

    rows = [
        {"user": u, "app": a, "dashboard_name": d, "access_count": c, "v": 3}
        for (u, a, d), c in counts.items()
    ]
    rows.sort(key=lambda r: -r["access_count"])
    return rows


def post_via_rest(rows: list[dict]) -> None:
    """Post events via /services/receivers/simple (admin auth, any index)."""
    import base64
    from urllib.parse import urlencode

    host = os.environ.get("SPLUNK_HOST", "localhost")
    port = os.environ.get("SPLUNK_REST_PORT", "8089")
    user = os.environ.get("SPLUNK_USERNAME") or os.environ.get("SPLUNK_USER")
    pwd = os.environ.get("SPLUNK_PASSWORD") or os.environ.get("SPLUNK_PASS")
    if not (user and pwd):
        sys.exit("SPLUNK_USERNAME/SPLUNK_PASSWORD not set")

    qs = urlencode({
        "index": "rti_uf",
        "sourcetype": "rti_uf:mock",
        "source": "rti_uf_mock_generator",
        "host": host,
    })
    url = f"https://{host}:{port}/services/receivers/simple?{qs}"
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    auth = base64.b64encode(f"{user}:{pwd}".encode()).decode()

    # Each line gets a unique timestamp so Splunk doesn't merge them.
    from datetime import datetime, timedelta, timezone
    base_ts = datetime.now(timezone.astimezone(datetime.now()).tzinfo) \
        if False else datetime.now().astimezone()
    lines = []
    for i, r in enumerate(rows):
        ts = (base_ts - timedelta(seconds=i)).strftime("%m/%d/%Y %H:%M:%S %z")
        lines.append(
            f"{ts}, v={r['v']}, user={r['user']}, app={r['app']}, "
            f"dashboard_name={r['dashboard_name']}, access_count={r['access_count']}"
        )
    body = ("\n".join(lines) + "\n").encode()

    req = urllib.request.Request(
        url, data=body,
        headers={
            "Authorization": f"Basic {auth}",
            "Content-Type": "text/plain",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, context=ctx, timeout=30) as resp:
        print(f"REST {resp.status}: posted {len(rows)} events to rti_uf")


def main() -> int:
    random.seed(int(os.environ.get("SEED", "20260505")))
    target = int(sys.argv[1]) if len(sys.argv) > 1 else 80
    rows = generate_rows(target)
    print(f"Generated {len(rows)} rows | "
          f"users={len({r['user'] for r in rows})} "
          f"apps={len({r['app'] for r in rows})} "
          f"dashboards={len({r['dashboard_name'] for r in rows})} "
          f"total_access={sum(r['access_count'] for r in rows)} "
          f"max_access={max(r['access_count'] for r in rows)}")
    if "--dry-run" in sys.argv:
        for r in rows[:15]:
            print(" ", r)
        print(f"  ... ({len(rows)} total)")
        return 0
    post_via_rest(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())

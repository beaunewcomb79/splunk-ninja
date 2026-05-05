#!/usr/bin/env python3
"""Generate v=4 mock dashboard-access events into rti_uf via REST.

Unlike v=3 (pre-aggregated rows), v=4 emits one event per access,
spread realistically across a time window (default 30 days) with
business-hour weighting. This makes `| timechart` queries work.

Each event still carries access_count=1 so existing v=2/v=3 queries
that sum access_count remain compatible.

Env: SPLUNK_HOST, SPLUNK_USERNAME, SPLUNK_PASSWORD.
"""
from __future__ import annotations

import base64
import math
import os
import random
import ssl
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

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

# Hour-of-day weights (0-23). Heavy 9am-5pm, near-zero overnight.
HOUR_WEIGHTS = [
    0.05, 0.03, 0.02, 0.02, 0.02, 0.04,  # 0-5
    0.10, 0.30, 0.70, 1.00, 1.00, 0.95,  # 6-11
    0.70, 0.90, 1.00, 1.00, 0.85, 0.55,  # 12-17
    0.30, 0.20, 0.15, 0.12, 0.10, 0.07,  # 18-23
]
# Day-of-week weights (Mon=0 .. Sun=6).
DOW_WEIGHTS = [1.0, 1.0, 1.0, 1.0, 0.9, 0.25, 0.20]


def weighted_pick(items):
    total = sum(w for _, w in items)
    r = random.random() * total
    upto = 0.0
    for value, w in items:
        upto += w
        if upto >= r:
            return value
    return items[-1][0]


def random_business_timestamp(window_days: int) -> datetime:
    now = datetime.now().astimezone()
    while True:
        day_offset = random.random() * window_days
        ts = now - timedelta(days=day_offset)
        dow_w = DOW_WEIGHTS[ts.weekday()]
        hr_w = HOUR_WEIGHTS[ts.hour]
        if random.random() < dow_w * hr_w:
            # Randomize seconds within the hour for spread.
            ts = ts.replace(
                minute=random.randint(0, 59),
                second=random.randint(0, 59),
                microsecond=random.randint(0, 999999),
            )
            return ts


def generate_events(n_events: int, window_days: int, version: int) -> list[dict]:
    events = []
    for _ in range(n_events):
        user = weighted_pick(USERS)
        app = weighted_pick([(a, w) for a, (w, _) in APPS_DASHBOARDS.items()])
        dash = weighted_pick(APPS_DASHBOARDS[app][1])
        ts = random_business_timestamp(window_days)
        events.append({
            "_time": ts,
            "user": user,
            "app": app,
            "dashboard_name": dash,
            "access_count": 1,
            "v": version,
        })
    events.sort(key=lambda e: e["_time"])
    return events


def post_via_rest(events: list[dict], batch: int = 500) -> None:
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

    posted = 0
    for i in range(0, len(events), batch):
        chunk = events[i:i + batch]
        lines = []
        for e in chunk:
            ts = e["_time"].strftime("%m/%d/%Y %H:%M:%S %z")
            lines.append(
                f"{ts}, v={e['v']}, user={e['user']}, app={e['app']}, "
                f"dashboard_name={e['dashboard_name']}, access_count={e['access_count']}"
            )
        body = ("\n".join(lines) + "\n").encode()
        req = urllib.request.Request(
            url, data=body,
            headers={"Authorization": f"Basic {auth}", "Content-Type": "text/plain"},
            method="POST",
        )
        with urllib.request.urlopen(req, context=ctx, timeout=60) as resp:
            assert resp.status == 200
            posted += len(chunk)
            print(f"  batch {i//batch + 1}: posted {posted}/{len(events)}")


def main() -> int:
    random.seed(int(os.environ.get("SEED", "20260505")))
    n_events = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
    window_days = int(os.environ.get("WINDOW_DAYS", "30"))
    version = int(os.environ.get("VERSION", "4"))

    events = generate_events(n_events, window_days, version)
    users = {e["user"] for e in events}
    apps = {e["app"] for e in events}
    dashboards = {e["dashboard_name"] for e in events}
    span_hours = (events[-1]["_time"] - events[0]["_time"]).total_seconds() / 3600
    print(
        f"Generated {len(events)} events | v={version} window={window_days}d "
        f"users={len(users)} apps={len(apps)} dashboards={len(dashboards)} "
        f"span={span_hours:.1f}h"
    )

    if "--dry-run" in sys.argv:
        for e in events[:8]:
            print(" ", e["_time"].isoformat(), e["user"], e["app"], e["dashboard_name"])
        print(f"  ... ({len(events)} total)")
        return 0

    post_via_rest(events)
    print(f"Done — query with: index=rti_uf v={version} source=rti_uf_mock_generator")
    return 0


if __name__ == "__main__":
    sys.exit(main())

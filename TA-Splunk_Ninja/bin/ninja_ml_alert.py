#!/usr/bin/env python3
"""
Ninja ML Gateway Alert Action

Splunk calls this script when a saved search with the "Send to Ninja ML Gateway"
alert action fires. The script:
1. Reads search results from stdin (Splunk provides gzip-compressed CSV)
2. Reads alert action parameters from the payload
3. POSTs JSON to the Agent Gateway webhook endpoint
4. Logs status back to Splunk's _internal index
"""

import sys
import os
import json
import csv
import gzip
import urllib.request
import urllib.error
import ssl
import logging

# Splunk alert action scripts receive:
# - sys.stdin: the payload (JSON with settings, results_file path, etc.)
# - Environment variables with configuration

def main():
    # Read the alert payload from stdin
    payload = json.loads(sys.stdin.read())

    # Extract configuration
    config = payload.get("configuration", {})
    gateway_url = config.get("gateway_url", "https://agent-gateway:8443")
    module = config.get("module", "drift")
    severity_threshold = config.get("severity_threshold", "medium")

    # Read search results
    results_file = payload.get("results_file", "")
    results = read_results(results_file)

    # Build gateway payload
    search_name = payload.get("search_name", "Unknown Search")
    app = payload.get("app", "TA-Splunk_Ninja")
    sid = payload.get("sid", "")

    # Generate a stable report_id from the search name
    report_id = search_name.lower().replace(" ", "_").replace("-", "_")
    # Remove the "Ninja ML - " prefix if present
    report_id = report_id.replace("ninja_ml___", "").replace("ninja_ml_", "")

    gateway_payload = {
        "module": module,
        "report_id": report_id,
        "search_name": search_name,
        "app": app,
        "results": results,
        "metadata": {
            "sid": sid,
            "earliest_time": payload.get("search_earliest_time", ""),
            "latest_time": payload.get("search_latest_time", ""),
            "result_count": len(results),
            "server_host": payload.get("server_host", ""),
        },
        "params": {
            "severity_threshold": severity_threshold,
        }
    }

    # POST to gateway
    send_to_gateway(gateway_url, gateway_payload, config)


def read_results(results_file):
    """Read search results from the results file (gzip CSV)."""
    if not results_file or not os.path.exists(results_file):
        return []

    results = []
    try:
        with gzip.open(results_file, "rt", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                # Filter out internal fields
                clean_row = {k: v for k, v in row.items() if not k.startswith("__mv_")}
                results.append(clean_row)
    except Exception:
        # Try without gzip (some versions don't compress)
        try:
            with open(results_file, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    clean_row = {k: v for k, v in row.items() if not k.startswith("__mv_")}
                    results.append(clean_row)
        except Exception:
            pass

    return results


def send_to_gateway(url, payload, config):
    """POST the payload to the Agent Gateway."""
    endpoint = f"{url.rstrip('/')}/hooks/alert"
    data = json.dumps(payload).encode("utf-8")

    # Build request
    req = urllib.request.Request(
        endpoint,
        data=data,
        headers={
            "Content-Type": "application/json",
        },
        method="POST",
    )

    # Add auth token if configured
    token = config.get("gateway_token", "") or os.environ.get("GATEWAY_TOKEN", "")
    if token:
        req.add_header("Authorization", f"Bearer {token}")

    # Disable SSL verification for self-signed certs (common in dev)
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    try:
        with urllib.request.urlopen(req, context=ctx, timeout=30) as resp:
            response_body = resp.read().decode("utf-8")
            logging.info("Ninja ML Gateway accepted: %s", response_body)
    except urllib.error.HTTPError as e:
        logging.error("Ninja ML Gateway HTTP error %d: %s", e.code, e.read().decode())
    except Exception as e:
        logging.error("Ninja ML Gateway connection error: %s", e)


if __name__ == "__main__":
    main()

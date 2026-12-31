#!/usr/bin/env python3
"""
Ninja ML Gateway Alert Action

Splunk calls this script when a saved search with the "Send to Ninja ML Gateway"
alert action fires. The script:
1. Reads the selected connection config from KV Store
2. Reads the auth token from storage/passwords
3. Reads search results from the results file (gzip CSV)
4. Builds a payload including HEC return path settings
5. POSTs JSON to the appropriate gateway webhook endpoint
6. Logs status to index=_internal sourcetype=ninja:alert_action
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
import time

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
APP_NAME = "Splunk_Ninja"
REALM = "Splunk_Ninja"
SPLUNK_REST = "https://localhost:8089"
KV_COLLECTION = "ninja_gateway_connections"
LOG_PREFIX = "ninja_ml_alert"

# Module-to-endpoint mapping. Routes are defined in agent-gateway/src/main.py;
# agent-gateway/tests/test_alert_action_routes.py checks that they match.
MODULE_ENDPOINTS = {
    "auto": "/hooks/auto",
    "drift": "/hooks/drift",
    "data_quality": "/hooks/quality",
    "ml_lifecycle": "/hooks/retrain",
    "es": "/hooks/es",
    "feedback": "/hooks/feedback",
}


# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------
def setup_logging():
    """Configure logging to stderr (Splunk captures this in _internal)."""
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s [%(name)s] %(message)s"
    ))
    logger = logging.getLogger(LOG_PREFIX)
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    return logger


log = setup_logging()


# ---------------------------------------------------------------------------
# Splunk REST helpers (stdlib only, using session key from payload)
# ---------------------------------------------------------------------------
def _ssl_context():
    """Return an SSL context that skips verification for localhost REST."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def splunk_rest_get(session_key, path):
    """GET a Splunk REST endpoint, return parsed JSON."""
    url = f"{SPLUNK_REST}{path}"
    req = urllib.request.Request(url, headers={
        "Authorization": f"Splunk {session_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    })
    try:
        with urllib.request.urlopen(req, context=_ssl_context(), timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        log.error("REST GET %s failed (%d): %s", path, e.code, body)
        return None
    except Exception as e:
        log.error("REST GET %s error: %s", path, e)
        return None


# ---------------------------------------------------------------------------
# Connection + credential resolution
# ---------------------------------------------------------------------------
def get_connection(session_key, connection_name):
    """
    Read a gateway connection record from the KV Store.

    Returns a dict with gateway_url, verify_ssl, timeout, hec_url, etc.
    Falls back to defaults if the named connection is not found.
    """
    path = (
        f"/servicesNS/nobody/{APP_NAME}"
        f"/storage/collections/data/{KV_COLLECTION}"
        f"?query=%7B%22name%22%3A%22{connection_name}%22%7D"
        f"&output_mode=json"
    )
    data = splunk_rest_get(session_key, path)
    if data and isinstance(data, list) and len(data) > 0:
        return data[0]

    # If no explicit match, try the record marked is_default=true
    if connection_name != "default":
        log.warning("Connection '%s' not found, trying default", connection_name)

    path_default = (
        f"/servicesNS/nobody/{APP_NAME}"
        f"/storage/collections/data/{KV_COLLECTION}"
        f"?query=%7B%22is_default%22%3A%22true%22%7D"
        f"&output_mode=json"
    )
    data = splunk_rest_get(session_key, path_default)
    if data and isinstance(data, list) and len(data) > 0:
        return data[0]

    log.warning(
        "No connection found in KV Store; falling back to ninja_gateway.conf defaults"
    )
    return _conf_defaults()


def _conf_defaults():
    """Return hardcoded defaults matching default/ninja_gateway.conf [default]."""
    return {
        "name": "default",
        "gateway_url": "https://localhost:8443",
        "verify_ssl": "false",
        "timeout": "30",
        "hec_url": "https://localhost:8088",
        "hec_token_ref": "",
        "hec_index": "ml_analytics",
        "hec_verify_ssl": "false",
        "is_default": "true",
    }


def get_credential(session_key, username):
    """
    Read an auth token from storage/passwords for the given username.

    Pattern: realm=Splunk_Ninja, username=<connection_name>
    Returns the clear_password string, or empty string if not found.
    """
    path = (
        f"/servicesNS/nobody/{APP_NAME}/storage/passwords"
        f"?search={REALM}%3A{username}%3A"
        f"&output_mode=json&count=1"
    )
    data = splunk_rest_get(session_key, path)
    if data and "entry" in data:
        for entry in data["entry"]:
            content = entry.get("content", {})
            if content.get("realm") == REALM and content.get("username") == username:
                return content.get("clear_password", "")
    return ""


# ---------------------------------------------------------------------------
# Search results reader
# ---------------------------------------------------------------------------
def read_results(results_file):
    """Read search results from the results file (gzip CSV or plain CSV)."""
    if not results_file or not os.path.exists(results_file):
        return []

    results = []

    # Try gzip first
    try:
        with gzip.open(results_file, "rt", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                clean = {k: v for k, v in row.items() if not k.startswith("__mv_")}
                results.append(clean)
        return results
    except Exception:
        pass

    # Fall back to plain CSV
    try:
        with open(results_file, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                clean = {k: v for k, v in row.items() if not k.startswith("__mv_")}
                results.append(clean)
    except Exception as e:
        log.error("Failed to read results file %s: %s", results_file, e)

    return results


# ---------------------------------------------------------------------------
# Gateway communication
# ---------------------------------------------------------------------------
def send_to_gateway(connection, token, module, payload_data):
    """
    POST the payload to the gateway endpoint for the given module.

    Returns True on success, False on failure.
    """
    gateway_url = connection.get("gateway_url", "https://localhost:8443").rstrip("/")
    endpoint_path = MODULE_ENDPOINTS.get(module, MODULE_ENDPOINTS["auto"])
    url = f"{gateway_url}{endpoint_path}"

    verify_ssl = connection.get("verify_ssl", "false").lower() == "true"
    timeout = int(connection.get("timeout", "30"))

    data = json.dumps(payload_data).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    if token:
        req.add_header("Authorization", f"Bearer {token}")

    ctx = ssl.create_default_context()
    if not verify_ssl:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE

    try:
        with urllib.request.urlopen(req, context=ctx, timeout=timeout) as resp:
            body = resp.read().decode("utf-8")
            log.info(
                "Gateway accepted: url=%s status=%d module=%s",
                url, resp.status, payload_data.get("module", "?"),
            )
            return True
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        log.error("Gateway HTTP error: url=%s code=%d body=%s", url, e.code, body)
        return False
    except Exception as e:
        log.error("Gateway connection error: url=%s error=%s", url, e)
        return False


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    if len(sys.argv) < 2:
        log.error("No payload received (expected > 1 arg)")
        sys.exit(1)

    # Alert action payload arrives on stdin as JSON
    try:
        payload = json.loads(sys.stdin.read())
    except Exception as e:
        log.error("Failed to parse payload: %s", e)
        sys.exit(1)

    session_key = payload.get("session_key", "")
    if not session_key:
        log.error("No session_key in payload; cannot read connection config")
        sys.exit(1)

    # ---- Configuration from alert action params ----
    config = payload.get("configuration", {})
    connection_name = config.get("connection", "default")
    module = config.get("module", "auto")
    severity_threshold = config.get("severity_threshold", "medium")

    log.info(
        "Alert fired: search=%s connection=%s module=%s",
        payload.get("search_name", "?"), connection_name, module,
    )

    # ---- Resolve connection from KV Store ----
    connection = get_connection(session_key, connection_name)
    log.info(
        "Using connection: name=%s url=%s",
        connection.get("name", "?"), connection.get("gateway_url", "?"),
    )

    # ---- Resolve auth token from storage/passwords ----
    gateway_token = get_credential(session_key, connection_name)
    if not gateway_token:
        log.warning("No auth token found for connection '%s'", connection_name)

    # ---- Resolve HEC token from storage/passwords ----
    # Use the resolved record's own name: get_connection() may have fallen back
    # to the default connection, and a token must only go with its own URL.
    # Convention: <connection_name>_hec
    hec_url = connection.get("hec_url", "")
    hec_token = ""
    if hec_url:
        hec_token_ref = (
            connection.get("hec_token_ref") or f"{connection.get('name') or connection_name}_hec"
        )
        hec_token = get_credential(session_key, hec_token_ref)
        if not hec_token:
            log.warning(
                "No HEC token found for connection '%s'; findings go to the gateway's own HEC",
                connection_name,
            )

    # ---- Read search results ----
    results_file = payload.get("results_file", "")
    results = read_results(results_file)

    # ---- Build report_id ----
    search_name = payload.get("search_name", "Unknown Search")
    report_id = search_name.lower().replace(" ", "_").replace("-", "_")
    report_id = report_id.replace("ninja_ml___", "").replace("ninja_ml_", "")

    # ---- Build gateway payload ----
    results_json = json.dumps(results)
    payload_size_bytes = len(results_json.encode("utf-8"))

    gateway_payload = {
        "module": module,
        "report_id": report_id,
        "search_name": search_name,
        "app": payload.get("app", APP_NAME),
        "results": results,
        "metadata": {
            "sid": payload.get("sid", ""),
            "earliest_time": payload.get("search_earliest_time", ""),
            "latest_time": payload.get("search_latest_time", ""),
            "result_count": len(results),
            "server_host": payload.get("server_host", ""),
            "connection": connection_name,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "payload_size_bytes": payload_size_bytes,
        },
        "params": {
            "severity_threshold": severity_threshold,
        },
    }

    # Without both a URL and a token the gateway uses its own HEC settings
    if hec_token:
        gateway_payload["hec"] = {
            "url": hec_url,
            "token": hec_token,
            "index": connection.get("hec_index", "ml_analytics"),
            "verify_ssl": str(connection.get("hec_verify_ssl", "")).lower() == "true",
        }

    # ---- Send to gateway ----
    success = send_to_gateway(connection, gateway_token, module, gateway_payload)

    if not success:
        log.error("Failed to deliver alert to gateway for search=%s", search_name)
        sys.exit(2)

    log.info("Alert delivered: search=%s module=%s results=%d", search_name, module, len(results))


if __name__ == "__main__":
    main()

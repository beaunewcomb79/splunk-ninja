#!/usr/bin/env bash
#
# Deploy a Dashboard Studio JSON file to Splunk via REST API.
#
# Usage:
#   ./deploy-dashboard.sh <dashboard.json> <name> <theme> [dark|light]
#   ./deploy-dashboard.sh <dashboard.json> --auto [dark|light]
#
# Arguments:
#   dashboard.json   - Path to the Dashboard Studio JSON definition
#   name             - Dashboard base name (lowercase, hyphens)
#   theme            - Theme name (lowercase, hyphens) or "default"
#   --auto           - Auto-generate versioned name from JSON filename
#                      (filename must follow <name>-<theme>-v<N>.json convention)
#   dark|light       - Optional XML theme attribute (default: dark)
#
# The script auto-increments the version number by querying Splunk for existing
# views matching <name>-<theme>-v*. If --auto is used, the name and theme are
# parsed from the JSON filename.
#
# Naming convention: <name>--<theme>--v<N>  (double hyphens separate parts)
#   e.g., splunk-usage-stats--liquidglass--v1
#
# Environment variables:
#   SPLUNK_HOST  - Splunk host (default: localhost)
#   SPLUNK_PORT  - Splunk management port (default: 8089)
#   SPLUNK_USER  - Splunk username (default: admin)
#   SPLUNK_PASS  - Splunk password (required, or will prompt)
#   SPLUNK_APP   - Target app (default: Splunk_Ninja)
#

set -euo pipefail

# --- Arguments ---
if [[ $# -lt 2 ]]; then
    echo "Usage: $0 <dashboard.json> <name> <theme> [dark|light]"
    echo "       $0 <dashboard.json> --auto [dark|light]"
    echo ""
    echo "Examples:"
    echo "  $0 projects/Splunk_Ninja/dashboards/my-dash.json my-dash liquidglass"
    echo "  $0 projects/Splunk_Ninja/dashboards/my-dash--liquidglass--v1.json --auto"
    exit 1
fi

JSON_FILE="$1"
shift

# --- Config ---
SPLUNK_HOST="${SPLUNK_HOST:-localhost}"
SPLUNK_PORT="${SPLUNK_PORT:-8089}"
SPLUNK_USER="${SPLUNK_USER:-admin}"
SPLUNK_APP="${SPLUNK_APP:-Splunk_Ninja}"

# Derive app lookups dir from JSON file path (projects/<app>/dashboards/<name>.json)
JSON_DIR=$(dirname "$JSON_FILE")
APP_DIR=$(dirname "$JSON_DIR")
LOOKUPS_SRC="${APP_DIR}/lookups"

if [[ -z "${SPLUNK_PASS:-}" ]]; then
    # Password manager helper if this machine has one, then AWS SSM.
    if [[ -x "$HOME/bin/lp" ]]; then
        SPLUNK_PASS=$("$HOME/bin/lp" get Infra/splunk/SPLUNK_PASS 2>/dev/null) || true
    fi
    if [[ -z "${SPLUNK_PASS:-}" ]] && command -v aws &>/dev/null; then
        SPLUNK_PASS=$(aws ssm get-parameter --name /splunk/SPLUNK_PASS --with-decryption --query Parameter.Value --output text 2>/dev/null) || true
    fi
    if [[ -z "${SPLUNK_PASS:-}" ]]; then
        echo -n "Splunk password for ${SPLUNK_USER}: "
        read -rs SPLUNK_PASS
        echo
    fi
fi

BASE_URL="https://${SPLUNK_HOST}:${SPLUNK_PORT}"
ENDPOINT="/servicesNS/nobody/${SPLUNK_APP}/data/ui/views"

# --- Parse name/theme or --auto ---
# Lineage-v2 filenames already contain the build seq (`--b<N>--<hash>`); we
# deploy them VERBATIM. Legacy `--v<N>` filenames trigger the old
# auto-increment path that queries Splunk for the next version.
USE_FILENAME_VERBATIM=0
if [[ "$1" == "--auto" ]]; then
    shift
    XML_THEME="${1:-dark}"
    BASENAME=$(basename "$JSON_FILE" .json)
    if [[ "$BASENAME" =~ ^(.+)--([a-z][a-z0-9-]*)--b([0-9]+)(--[a-f0-9]+)?$ ]]; then
        # Lineage v2 — use as-is
        DASH_NAME="$BASENAME"
        USE_FILENAME_VERBATIM=1
        echo "Lineage-v2 filename detected — deploying verbatim as: $DASH_NAME"
    elif [[ "$BASENAME" =~ ^(.+)--([a-z][a-z0-9-]*)--v([0-9]+)$ ]]; then
        DASH_BASE="${BASH_REMATCH[1]}"
        DASH_THEME="${BASH_REMATCH[2]}"
        echo "Legacy v<N> filename detected: base=$DASH_BASE theme=$DASH_THEME — auto-incrementing"
    else
        echo "Error: Filename '$BASENAME' doesn't match a known convention."
        echo "Expected: <name>--<theme>--b<N>[--<hash>] or <name>--<theme>--v<N>"
        echo "Or use explicit: $0 <file> <name> <theme>"
        exit 1
    fi
else
    DASH_BASE="$1"
    DASH_THEME="${2:-default}"
    XML_THEME="${3:-dark}"
    shift; shift 2>/dev/null || true; shift 2>/dev/null || true
fi

# --- Auto-increment version (legacy v<N> path only) ---
if [[ "$USE_FILENAME_VERBATIM" -eq 0 ]]; then
    echo "Checking existing versions for ${DASH_BASE}--${DASH_THEME}--v* ..."
    EXISTING=$(curl -sk -u "${SPLUNK_USER}:${SPLUNK_PASS}" \
        "${BASE_URL}${ENDPOINT}" \
        -d output_mode=json -d search="name=${DASH_BASE}--${DASH_THEME}--v*" -d count=0 2>/dev/null)

    MAX_VERSION=$(echo "$EXISTING" | python3 -c "
import json, sys, re
try:
    data = json.load(sys.stdin)
    entries = data.get('entry', [])
    versions = []
    pattern = re.compile(r'--v(\d+)$')
    for e in entries:
        m = pattern.search(e['name'])
        if m:
            versions.append(int(m.group(1)))
    print(max(versions) if versions else 0)
except:
    print(0)
" 2>/dev/null)

    NEXT_VERSION=$((MAX_VERSION + 1))
    DASH_NAME=$(printf "%s--%s--v%d" "$DASH_BASE" "$DASH_THEME" "$NEXT_VERSION")
    echo "Deploying as: ${DASH_NAME} (version v${NEXT_VERSION})"
fi

# --- Validate input ---
if [[ ! -f "$JSON_FILE" ]]; then
    echo "Error: File not found: $JSON_FILE"
    exit 1
fi

# Validate JSON
if ! python3 -c "import json; json.load(open('$JSON_FILE'))" 2>/dev/null; then
    echo "Error: Invalid JSON in $JSON_FILE"
    exit 1
fi

# --- Read JSON and extract title ---
JSON_CONTENT=$(cat "$JSON_FILE")
TITLE=$(python3 -c "import json; print(json.load(open('$JSON_FILE')).get('title', '$DASH_NAME'))")
DESC=$(python3 -c "import json; print(json.load(open('$JSON_FILE')).get('description', ''))")

# --- Build XML envelope ---
XML_CONTENT="<dashboard version=\"2\" theme=\"${XML_THEME}\">
    <label>${TITLE}</label>
    <description>${DESC}</description>
    <definition><![CDATA[
${JSON_CONTENT}
    ]]></definition>
</dashboard>"

# --- Deploy lookups (if any) ---
if [[ -d "$LOOKUPS_SRC" ]] && compgen -G "${LOOKUPS_SRC}/*.csv" > /dev/null 2>&1; then
    SPLUNK_LOOKUPS_DIR="/opt/splunk/etc/apps/${SPLUNK_APP}/lookups"
    echo "Deploying lookups from ${LOOKUPS_SRC}/ ..."
    sudo mkdir -p "$SPLUNK_LOOKUPS_DIR"
    for csv in "${LOOKUPS_SRC}"/*.csv; do
        sudo cp "$csv" "$SPLUNK_LOOKUPS_DIR/"
        sudo chmod g+r "${SPLUNK_LOOKUPS_DIR}/$(basename "$csv")"
        echo "  Copied: $(basename "$csv")"
    done
    # Reload lookup table files
    curl -sk -u "${SPLUNK_USER}:${SPLUNK_PASS}" \
        "${BASE_URL}/servicesNS/admin/${SPLUNK_APP}/data/lookup-table-files/_reload" -X POST > /dev/null
    echo "  Lookups reloaded."
fi

# --- Check if dashboard already exists ---
HTTP_CODE=$(curl -sk -o /dev/null -w "%{http_code}" \
    -u "${SPLUNK_USER}:${SPLUNK_PASS}" \
    "${BASE_URL}${ENDPOINT}/${DASH_NAME}")

if [[ "$HTTP_CODE" == "200" ]]; then
    echo "Updating existing dashboard: ${DASH_NAME}"
    RESPONSE=$(curl -sk -w "\n%{http_code}" \
        -u "${SPLUNK_USER}:${SPLUNK_PASS}" \
        "${BASE_URL}${ENDPOINT}/${DASH_NAME}" \
        --data-urlencode "eai:data=${XML_CONTENT}")
else
    echo "Creating new dashboard: ${DASH_NAME}"
    RESPONSE=$(curl -sk -w "\n%{http_code}" \
        -u "${SPLUNK_USER}:${SPLUNK_PASS}" \
        "${BASE_URL}${ENDPOINT}" \
        -d "name=${DASH_NAME}" \
        --data-urlencode "eai:data=${XML_CONTENT}")
fi

# Extract HTTP code (last line)
RESP_CODE=$(echo "$RESPONSE" | tail -1)
RESP_BODY=$(echo "$RESPONSE" | sed '$d')

if [[ "$RESP_CODE" == "200" || "$RESP_CODE" == "201" ]]; then
    echo "Success! Dashboard deployed."
    echo ""
    echo "  Name:    ${DASH_NAME}"
    echo "  Version: v${NEXT_VERSION}"
    echo "  View at: http://${SPLUNK_HOST}:8000/app/${SPLUNK_APP}/${DASH_NAME}"
else
    echo "Error (HTTP ${RESP_CODE}):"
    echo "$RESP_BODY"
    exit 1
fi

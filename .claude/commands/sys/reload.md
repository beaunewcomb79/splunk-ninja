---
description: "Reload Splunk configurations via REST API — targeted or full refresh: $ARGUMENTS"
---

# sys:reload — Reload Splunk Configurations via REST API

Reloads Splunk search-time configurations without a full restart. Equivalent to
hitting `debug/refresh` in the web UI, but uses the REST management port (8089)
so it works from the CLI, remotely, and inside automation.

## Parse Arguments

Extract from `$ARGUMENTS`:

- **Target** (optional): Which configs to reload. One of:
  - `all` (default) — full debug/refresh of all EAI handlers
  - `views` — dashboards/views only
  - `nav` — navigation bar only
  - `lookups` — lookup definitions + table files
  - `searches` — saved searches
  - `props` — field extractions, aliases, calculated fields
  - `macros` — search macros
  - `apps` — app configs
  - `static` — bump the static asset cache (CSS/JS)
- **--app** (optional): Scope to a specific Splunk app (default: reload globally)

Examples:
- `/sys:reload` — full reload of everything
- `/sys:reload views` — reload dashboards only
- `/sys:reload views --app api_consumers` — reload views in api_consumers
- `/sys:reload static` — bump browser cache for CSS/JS
- `/sys:reload lookups` — reload lookup definitions and table files

## Authentication

Use Splunk REST credentials. Try in order:
1. `$SPLUNK_USERNAME` + `$SPLUNK_PASSWORD` env vars
2. `$SPLUNK_TOKEN_RETAILTECH` bearer token (for retailtech)
3. Ask the user

For local dev, the common pattern is: `curl -sk -u admin:PASSWORD https://localhost:8089/...`

## Endpoint Map

| Target | Endpoint(s) | Notes |
|--------|------------|-------|
| `all` | `https://<host>:8089/services/admin/conf-refresh` | Reloads all registered EAI handlers |
| `views` | `servicesNS/nobody/<app>/data/ui/views/_reload` | Dashboard XML changes |
| `nav` | `servicesNS/nobody/<app>/data/ui/nav/_reload` | Nav bar changes |
| `lookups` | `services/data/transforms/lookups/_reload` AND `servicesNS/admin/<app>/data/lookup-table-files/_reload` | Both definition + CSV |
| `searches` | `servicesNS/nobody/<app>/saved/searches/_reload` | Saved search changes |
| `props` | `services/data/props/extractions/_reload` AND `services/data/props/fieldaliases/_reload` AND `services/data/props/calcfields/_reload` | All search-time props |
| `macros` | `servicesNS/nobody/<app>/admin/macros/_reload` | Macro changes |
| `apps` | `services/apps/local/_reload` | app.conf changes |
| `static` | Bump push-version.txt + `_bump` endpoint | Browser cache only |

All endpoints use `POST` via `https://localhost:8089/`.

## Execution

### Step 1: Determine auth

```bash
# Check for env vars
echo $SPLUNK_USERNAME $SPLUNK_PASSWORD
```

If both are set, use `-u $SPLUNK_USERNAME:$SPLUNK_PASSWORD`. Otherwise ask.

### Step 2: Determine Splunk host

Default to `localhost`. If `$SPLUNK_HOST` is set, use that.

### Step 3: Execute reload

**For `all` target:**
```bash
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  https://localhost:8089/services/admin/conf-refresh -X POST
```

**For specific targets**, iterate the endpoints from the table above. When `--app` is
specified, substitute `<app>` in the URL. When no `--app`, use `system` or iterate
all apps as appropriate.

**For `static` target:**
```bash
# Bump push-version.txt
PUSH_FILE="/Applications/Splunk/var/run/splunk/push-version.txt"
CURRENT=$(cat "$PUSH_FILE" 2>/dev/null || echo "0")
NEXT=$((CURRENT + 1))
echo "$NEXT" > "$PUSH_FILE"
echo "Static cache bumped: v${CURRENT} → v${NEXT}"
```

### Step 4: Report results

For each endpoint called, show:
- Endpoint URL
- HTTP status code
- Pass/fail

```
Reload results:
  ✓ views/_reload              → 200 OK
  ✓ nav/_reload                → 200 OK
  ✗ saved/searches/_reload     → 403 Forbidden

2/3 succeeded. Check credentials for failed endpoints.
```

## What CANNOT be reloaded

These require `splunk restart` — warn the user if they ask:

- `server.conf` — ports, SSL, clustering
- `indexes.conf` — new indexes or fundamental settings
- `inputs.conf` — new/modified data inputs
- `outputs.conf` — forwarding configuration
- `authentication.conf` / `authorize.conf` — auth methods, roles
- `limits.conf` — resource limits
- Index-time `props.conf` / `transforms.conf`
- `web.conf` — Splunk Web settings

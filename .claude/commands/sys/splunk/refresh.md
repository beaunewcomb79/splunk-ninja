---
description: "Reload Splunk configurations and bump static asset cache"
---

# Splunk Refresh

Reload all Splunk EAI handlers (views, nav, lookups, transforms, saved searches) and bump the static asset cache. No restart needed.

## What it does

1. **debug/refresh** — Reloads all registered EAI handlers (equivalent to visiting `debug/refresh` in the browser)
2. **Selective refresh** — Optionally reload specific entities (views, transforms, nav)
3. **_bump** — Bumps the static asset cache version so browsers pick up new CSS/JS (requires auth)

## Usage

Run after deploying dashboard changes, updating configs, or building the React UI.

### Arguments

- No arguments: full refresh (all EAI handlers)
- `views` — reload only dashboard views
- `nav` — reload only navigation
- `transforms` — reload only lookup definitions
- `app` — reload app config
- `all` — explicit full refresh

## Execution

```bash
SPLUNK_WEB="http://localhost:8000"

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo " Splunk Refresh"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
```

Parse `$ARGUMENTS` for the target:

**If "views":**
```bash
curl -sk "${SPLUNK_WEB}/en-US/debug/refresh?entity=data/ui/views" -o /dev/null -w "%{http_code}"
```

**If "nav":**
```bash
curl -sk "${SPLUNK_WEB}/en-US/debug/refresh?entity=data/ui/nav" -o /dev/null -w "%{http_code}"
```

**If "transforms":**
```bash
curl -sk "${SPLUNK_WEB}/en-US/debug/refresh?entity=admin/transforms-lookup" -o /dev/null -w "%{http_code}"
```

**If "app":**
```bash
curl -sk "${SPLUNK_WEB}/en-US/debug/refresh?entity=apps/local" -o /dev/null -w "%{http_code}"
```

**If no arguments or "all":**
```bash
curl -sk "${SPLUNK_WEB}/en-US/debug/refresh" -o /dev/null -w "%{http_code}"
```

Report the result:

- HTTP 303 → `✓ Refresh successful`
- HTTP 200 → `✓ Refresh successful`
- Any other code → `✗ Refresh failed (HTTP {code})`

Then always attempt the static asset bump:

```bash
# _bump requires Splunk Web session — may return 403 without auth
BUMP_CODE=$(curl -sk "${SPLUNK_WEB}/en-US/_bump" -o /dev/null -w "%{http_code}" 2>&1)
if [ "$BUMP_CODE" = "200" ] || [ "$BUMP_CODE" = "303" ]; then
  echo "✓ Static asset cache bumped"
else
  echo "⚠ Static cache bump returned $BUMP_CODE (may need browser hard-refresh)"
fi
```

Display final summary:

```
✓ Splunk configurations reloaded
⚠ For React UI changes, also do a hard-refresh in the browser (Ctrl+Shift+R)
```

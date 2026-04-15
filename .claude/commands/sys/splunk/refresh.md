---
description: "Reload Splunk configurations and bump static asset cache"
---

# Splunk Refresh

Reload all Splunk EAI handlers AND bump the static asset cache so browsers pick up new JS/CSS.

## What it does

1. **Increment push-version.txt** — Bumps the cache-bust version number. Splunk's Mako templates append `?v=<N>` to all static asset URLs via `appendcachebust=True`. Incrementing this number forces browsers to fetch new files.
2. **debug/refresh** — Reloads all registered EAI handlers (views, nav, lookups, transforms, saved searches).

Both steps are required after a UI build. `debug/refresh` alone does NOT bust the static asset cache.

## Usage

Run after any change to the Splunk app (UI build, config changes, nav updates).

## Execution

**Always run both steps:**

```bash
# Step 1: Bump the static asset cache version
CURRENT=$(cat /opt/splunk/var/run/splunk/push-version.txt 2>/dev/null || echo "0")
NEXT=$((CURRENT + 1))
echo "$NEXT" | sudo tee /opt/splunk/var/run/splunk/push-version.txt > /dev/null
echo "✓ Static cache bumped: v${CURRENT} → v${NEXT}"

# Step 2: Reload EAI handlers (views, nav, transforms, etc.)
REFRESH_CODE=$(curl -sk "http://localhost:8000/en-US/debug/refresh" -o /dev/null -w "%{http_code}" 2>&1)
if [ "$REFRESH_CODE" = "303" ] || [ "$REFRESH_CODE" = "200" ]; then
  echo "✓ EAI handlers reloaded"
else
  echo "⚠ debug/refresh returned HTTP $REFRESH_CODE"
fi

echo "✓ Reload the page in your browser to pick up changes"
```

## Why debug/refresh alone doesn't work

- `debug/refresh` reloads Splunk knowledge objects (views, saved searches, nav, transforms)
- It does NOT change the `?v=` cache-bust parameter on static asset URLs
- Browsers cache `main.js?v=1` — even after rebuild, they keep serving the cached v=1
- Incrementing `push-version.txt` changes it to `main.js?v=2` — cache miss, fresh file loaded
- The `_bump` web endpoint does this same thing but requires Splunk Web session auth (403 from curl)

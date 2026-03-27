Pull installed Splunk app inventory from the live instance: $ARGUMENTS

## What this does

Queries the Splunk instance via MCP and writes a cached inventory of installed apps
to `instance/apps.md`. Agents read this when they need to know available app contexts
for deploying dashboards or saving knowledge objects.

Refresh threshold: 12 hours.

## Steps

### Step 1: Check freshness

```bash
python3 -c "
import os, datetime
f = 'instance/apps.md'
if os.path.exists(f):
    age = datetime.datetime.now() - datetime.datetime.fromtimestamp(os.path.getmtime(f))
    print('fresh' if age.total_seconds() < 43200 else 'stale')
else:
    print('missing')
"
```

If result is `fresh`, report "instance/apps.md is up to date (< 12h old). Run with --force to refresh." and stop.

Unless `--force` was passed in arguments.

### Step 2: Get installed apps

Use `mcp__splunk__splunk_get_knowledge_objects` with `type: "apps"` to list all installed apps.

Filter out noise apps (system internals that aren't useful for dashboard development):
- Names starting with: `_`, `splunk_`, `learned`, `launcher`
- Exact names: `alert_logevent`, `alert_webhook`, `appsbrowser`, `introspection_generator_addon`,
  `journald_input`, `legacy`, `splunk_httpinput`

### Step 3: Write instance/apps.md

```markdown
# Splunk Instance: App Inventory
<!-- generated: <ISO timestamp> -->
Splunk <version> | updated: <human date>

Refresh with: `/sys:meta:apps --force`

## User-Facing Apps

| App Name | Label | Version | Enabled |
|----------|-------|---------|---------|
| search | Search & Reporting | 10.0.1 | true |
| Operations | Operations | 1.0.0 | true |

## All Apps (including system)

| App Name | Label | Version | Enabled |
|----------|-------|---------|---------|
| search | Search & Reporting | 10.0.1 | true |
| ...      | ...   | ...     | ...     |
```

Save to `instance/apps.md`.

### Step 4: Report

Tell the user what was saved and suggest next steps:
- "Run `/sys:meta:indexes` to cache the index inventory"
- "Run `/sys:meta:all` to cache all instance metadata at once"

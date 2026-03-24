Deploy a Dashboard Studio dashboard to Splunk: $ARGUMENTS

## Parse Arguments

Extract from the arguments:
- **File path** (optional): Path to a `.json` file in `apps/<app>/dashboards/`. If not provided, show available dashboards.
- **--app** (optional): Splunk app context to deploy into. If the file path is `apps/<app>/dashboards/name.json`, infer the app from the path. Otherwise ask.
- **--name** (optional): Dashboard name/ID in Splunk. If not provided, derive from the filename.
- **--theme** (optional): `dark` (default) or `light`
- **--update** (optional): If specified, update an existing dashboard instead of creating new

If no arguments provided, list available dashboards in `apps/**/dashboards/*.json` (organized by app subdirectory) and ask which to deploy.

If the file path follows the `apps/<app>/dashboards/<name>.json` convention, infer the app from the path automatically — no need to ask.

Examples:
- `/deploy-studio-dashboard apps/search/dashboards/splunk-health-monitor.json` → deploys to "search" app (inferred from path)
- `/deploy-studio-dashboard apps/my_app/dashboards/my-dashboard.json --name custom_name`
- `/deploy-studio-dashboard apps/search/dashboards/my-dashboard.json` → legacy flat path with explicit app

## Steps

### Step 1: Find the Dashboard File

If no path provided, list `apps/**/dashboards/*.json` files (organized by app subdirectory) and ask the user which one to deploy. If the path doesn't exist, check if the user forgot the `apps/` prefix.

### Step 2: Determine App Context

If `--app` was specified, use that app. Otherwise, ask the user which Splunk app to deploy into.

Use `mcp__splunk-remote__splunk_get_knowledge_objects` with `type: "apps"` to get installed apps. Filter out system/internal apps (those starting with `_`, `splunk_`, `learned`, `launcher`, `alert_logevent`, `alert_webhook`, `appsbrowser`, `introspection_generator_addon`, `journald_input`, `legacy`) and present user-facing apps.

Use AskUserQuestion to present choices:
- List available apps (e.g., "search", "my_custom_app")
- Include an option to "Create a new app"

If the user chooses "Create a new app", ask for the app name and label, then create it:
```python
python3 -c "
import os, subprocess
os.environ['SPLUNK_USER'] = os.environ.get('SPLUNK_USERNAME', 'admin')
os.environ['SPLUNK_PASS'] = os.environ.get('SPLUNK_PASSWORD', '')
result = subprocess.run([
    'curl', '-sk', '-u', os.environ['SPLUNK_USER']+':'+os.environ['SPLUNK_PASS'],
    'https://localhost:8089/services/apps/local',
    '-d', 'name=<APP_NAME>',
    '-d', 'label=<APP_LABEL>',
    '-d', 'visible=true',
    '-d', 'output_mode=json'
], capture_output=True, text=True)
print(result.stdout[:500])
if result.stderr:
    print(result.stderr[:200])
"
```

### Step 3: Run Validation

Always validate before deploying:
```python
python3 -c "
import os, subprocess
os.environ['SPLUNK_USER'] = os.environ.get('SPLUNK_USERNAME', 'admin')
os.environ['SPLUNK_PASS'] = os.environ.get('SPLUNK_PASSWORD', '')
result = subprocess.run(['python3', 'scripts/validate-dashboard.py', '--live', '<filepath>'],
                       capture_output=True, text=True, env=os.environ)
print(result.stdout)
if result.stderr:
    print(result.stderr)
"
```

If validation fails, report errors and stop. Do NOT deploy an invalid dashboard.

### Step 4: Determine the Dashboard Name

From `--name` flag, or derive from the JSON filename (strip path and `.json`, keep hyphens).

### Step 5: Deploy

Deploy using the script with the app context set via `SPLUNK_APP`:
```python
python3 -c "
import os, subprocess
os.environ['SPLUNK_USER'] = os.environ.get('SPLUNK_USERNAME', 'admin')
os.environ['SPLUNK_PASS'] = os.environ.get('SPLUNK_PASSWORD', '')
os.environ['SPLUNK_APP'] = '<APP_NAME>'
result = subprocess.run(['./scripts/deploy-dashboard.sh', '<filepath>', '<dashboard_name>', '<theme>'],
                       capture_output=True, text=True, env={**os.environ})
print(result.stdout)
if result.stderr:
    print(result.stderr)
"
```

### Step 6: Report Result

- If successful: show the URL `http://localhost:8000/app/<APP_NAME>/<dashboard_name>`
- If it failed with "ID already in use": tell the user the dashboard already exists and offer to update it
- If other error: show the error message

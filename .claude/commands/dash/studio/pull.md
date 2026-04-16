Pull a deployed Dashboard Studio dashboard from Splunk: $ARGUMENTS

## Parse Arguments

Extract from the arguments:
- **app** (optional): Splunk app context (e.g., `search`, `Operations`)
- **dashboard** (optional): Dashboard name/ID (e.g., `splunk_usage_stats`)

Examples:
- `/dashboard:pull search splunk_usage_monitor`
- `/dashboard:pull Operations splunk_usage_stats`
- `/dashboard:pull splunk_usage_stats` → app is ambiguous, will ask

## App Resolution

1. **Both app and dashboard provided**: use them directly
2. **Only dashboard name provided**: ask — "Which app is this dashboard in?" — list deployed apps with dashboards via filesystem or REST API discovery
3. **Nothing provided**: discover all deployed dashboards and ask the user to pick

If app is ambiguous, use this to discover deployed dashboards:
```bash
for app_dir in /opt/splunk/etc/apps/*/local/data/ui/views; do
    app=$(echo "$app_dir" | sed 's|.*/apps/\([^/]*\)/.*|\1|')
    for xml in "$app_dir"/*.xml; do
        [ -f "$xml" ] && name=$(basename "$xml" .xml) && echo "  $app/$name"
    done
done
```

## Steps

### Step 1: Resolve App and Dashboard

Per App Resolution above — discover what's deployed if needed, then use AskUserQuestion to let the user pick.

### Step 2: Pull the Dashboard

Read the deployed XML from the Splunk filesystem:

```bash
sudo cat /opt/splunk/etc/apps/<app>/local/data/ui/views/<dashboard>.xml
```

If the file doesn't exist on the filesystem, try the REST API:

```bash
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  "https://localhost:8089/servicesNS/nobody/<app>/data/ui/views/<dashboard>?output_mode=json" \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['entry'][0]['content']['eai:data'])"
```

### Step 3: Extract JSON from XML

Parse the `<definition><![CDATA[ ... ]]></definition>` block to get the raw JSON:

```python
python3 -c "
import re, json, sys

xml_content = open('/opt/splunk/etc/apps/<app>/local/data/ui/views/<dashboard>.xml').read()

# Extract JSON from CDATA
match = re.search(r'<!\[CDATA\[(.*?)\]\]>', xml_content, re.DOTALL)
if match:
    json_str = match.group(1).strip()
    # Validate it's proper JSON
    dashboard = json.loads(json_str)
    print(f'Title: {dashboard.get(\"title\", \"untitled\")}')
    print(f'Data sources: {len(dashboard.get(\"dataSources\", {}))}')
    print(f'Visualizations: {len(dashboard.get(\"visualizations\", {}))}')
    print(f'Inputs: {len(dashboard.get(\"inputs\", {}))}')
    tabs = dashboard.get('layout', {}).get('tabs', {}).get('items', [])
    print(f'Tabs: {len(tabs)}')
    for t in tabs:
        print(f'  - {t.get(\"label\", \"?\")}')
else:
    print('ERROR: No CDATA block found in XML')
    sys.exit(1)
"
```

### Step 4: Save Local Copies

Create the app directory if needed and save both files:

```bash
mkdir -p projects/<app>/dashboards
```

- Save the JSON: `projects/<app>/dashboards/<dashboard>.json`
- Save the XML: `projects/<app>/dashboards/<dashboard>.xml`

### Step 5: Compare with Local (if exists)

If a local version already exists, show what changed:

```bash
diff <(python3 -m json.tool projects/<app>/dashboards/<dashboard>.json.bak) \
     <(python3 -m json.tool projects/<app>/dashboards/<dashboard>.json) | head -50
```

Or just note that the local file was overwritten.

### Step 6: Validate

Run the validator on the pulled dashboard:

```bash
python3 scripts/validate-dashboard.py projects/<app>/dashboards/<dashboard>.json
```

### Step 7: Report

Show the user:
- Dashboard title and description
- Panel count, data source count, tab names
- Local file paths saved
- Validation result
- Whether any local changes were overwritten

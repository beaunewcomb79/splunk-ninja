Pull a deployed Dashboard Studio dashboard from Splunk: $ARGUMENTS

## Parse Arguments

Extract from the arguments:
- **app** (required): Splunk app context (e.g., `search`, `Operations`)
- **dashboard** (required): Dashboard name/ID (e.g., `splunk-usage-stats`)

If arguments are missing, list deployed dashboards and ask.

Examples:
- `/pull-studio-dashboard search splunk-usage-monitor`
- `/pull-studio-dashboard Operations splunk-usage-stats`

## Steps

### Step 1: Parse Arguments

If app or dashboard name not provided, discover what's deployed:

```bash
# List all Dashboard Studio views across apps
for app_dir in /opt/splunk/etc/apps/*/local/data/ui/views; do
    app=$(echo "$app_dir" | sed 's|.*/apps/\([^/]*\)/.*|\1|')
    for xml in "$app_dir"/*.xml; do
        [ -f "$xml" ] && name=$(basename "$xml" .xml) && echo "  $app/$name"
    done
done
```

Use AskUserQuestion if needed to let the user pick.

### Step 2: Pull the Dashboard

Read the deployed XML from the Splunk filesystem:

```bash
sudo cat /opt/splunk/etc/apps/<app>/local/data/ui/views/<dashboard>.xml
```

If the file doesn't exist on the filesystem, try the REST API:

```bash
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  "https://localhost:8089/servicesNS/nobody/<app>/data/ui/views/<dashboard>" \
  -o /dev/null -w "%{http_code}"
```

If 200, extract the XML content:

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
mkdir -p apps/<app>/dashboards
```

- Save the JSON: `apps/<app>/dashboards/<dashboard>.json`
- Save the XML: `apps/<app>/dashboards/<dashboard>.xml`

### Step 5: Compare with Local (if exists)

If a local version already exists, show what changed:

```bash
diff <(python3 -m json.tool apps/<app>/dashboards/<dashboard>.json.bak) \
     <(python3 -m json.tool apps/<app>/dashboards/<dashboard>.json) | head -50
```

Or just note that the local file was overwritten.

### Step 6: Validate

Run the validator on the pulled dashboard:

```bash
python3 scripts/validate-dashboard.py apps/<app>/dashboards/<dashboard>.json
```

### Step 7: Report

Show the user:
- Dashboard title and description
- Panel count, data source count, tab names
- Local file paths saved
- Validation result
- Whether any local changes were overwritten

Fix a Splunk Dashboard Studio dashboard: $ARGUMENTS

## Parse Arguments

Extract from the arguments:
- **Problem description** (required): What's wrong — error messages, broken panels, visual issues, etc.
- **File path** (optional): Path to the dashboard JSON file. If not provided, look for recently modified dashboards in `projects/**/dashboards/*.json`.

If no problem description is provided, ask the user what's wrong.

Examples:
- `/dashboard:fix All panels show "Error in where command" in projects/search/dashboards/my_dashboard.json`
- `/dashboard:fix the pie chart on the Searches tab is empty`
- `/dashboard:fix projects/search/dashboards/my_dashboard.json KPI panels show no data`

## App Resolution

If a file path is provided, infer app from `projects/<app>/dashboards/` automatically.

If no file path is provided:
1. List all `projects/**/dashboards/*.json` files
2. If only one exists, use it
3. If multiple exist, ask the user which one to fix

App context (for redeployment) is always derived from the file path.

## Steps

### Step 1: Find the Dashboard

Per App Resolution above — identify the file and read it completely.

### Step 2: Understand the Problem

Based on the user's description, categorize the issue:

**SPL/Data errors** (panels show errors or no data):
- Read the error message carefully — it tells you exactly what's wrong
- Extract the failing SPL queries from the JSON
- Test them via `mcp__splunk__splunk_run_query` to reproduce the error
- Check token substitution: try the query with hardcoded values replacing tokens

**Structural errors** (layout broken, panels missing, tabs not rendering):
- Run `python3 scripts/validate-dashboard.py <filepath>` to catch structural issues
- Check cross-references: does every layout item reference a real viz/input ID?
- Check tab structure: are `layoutDefinitions` and `tabs.items` consistent?

**Visual/styling issues** (wrong colors, sizing, alignment):
- Check if theme colors are applied correctly
- Check layout dimensions (w, h, x, y values)
- Check viz options against the schema in `references/dashboard-studio-schema.md`

**Input/filter issues** (dropdowns not populating, filters not working):
- Test the input's backing data source query via MCP
- Check DSL context pattern (must use `seriesByName`, not `encoding`)
- Check token names match between input definition and SPL queries
- Check the `| where` pattern uses plain `$tok$` (NOT `$tok|s$`)

### Step 3: Diagnose Root Cause

Before making any changes, identify and state the root cause clearly:
- What exactly is broken
- Why it's broken (the underlying cause, not just the symptom)
- What the fix is

Present this diagnosis to the user before proceeding with the fix.

### Step 4: Apply the Fix

Edit the dashboard JSON to fix the issue. Be surgical — change only what's needed to fix the problem. Do not refactor or "improve" unrelated parts of the dashboard.

After editing the JSON, rebuild the XML envelope:
```python
python3 -c "
import json
with open('<filepath>') as f:
    dashboard = json.load(f)
title = dashboard.get('title', '<dashboard_name>')
desc = dashboard.get('description', '')
json_str = json.dumps(dashboard, indent=4)
xml = '''<dashboard version=\"2\" theme=\"dark\">
    <label>{}</label>
    <description>{}</description>
    <definition><![CDATA[
{}
    ]]></definition>
</dashboard>'''.format(title, desc, json_str)
xml_path = '<filepath>'.replace('.json', '.xml')
with open(xml_path, 'w') as f:
    f.write(xml)
print('XML rebuilt')
"
```

### Step 5: Validate

Run the validator to confirm the fix didn't introduce new issues:
```bash
python3 scripts/validate-dashboard.py <filepath>
```

If validation fails, fix the new errors and re-validate until clean.

### Step 6: Redeploy

If the dashboard was previously deployed (check if the XML exists in `/opt/splunk/etc/apps/<app>/local/data/ui/views/`), redeploy it:

```bash
sudo cp <xml_filepath> /opt/splunk/etc/apps/<app>/local/data/ui/views/<dashboard_name>.xml
sudo chmod g+r /opt/splunk/etc/apps/<app>/local/data/ui/views/<dashboard_name>.xml
```

Then reload views (no restart needed — dashboard changes are reloadable):
```bash
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  https://localhost:8089/servicesNS/nobody/<app>/data/ui/views/_reload -X POST
```

Only use a full restart (`sudo /opt/splunk/bin/splunk restart`) if the reload doesn't pick up the changes, or if the fix involved non-reloadable configs (see "Configuration Reload vs Restart" in CLAUDE.md).

### Step 7: Document the Lesson

This is the most important step. Every fix is a lesson for the Dashboard Builder agent.

1. Read `CLAUDE.md` and check the "Dashboard Studio Anti-Patterns" section
2. Read `.claude/agents/dashboard-builder.md` and check the validation checklist
3. Determine if this is a **new pattern** not already documented

**If it's a new anti-pattern, update ALL THREE locations:**

**a) CLAUDE.md anti-patterns section** — append:
```
- Never <do the wrong thing> — <what to do instead> (learned: YYYY-MM-DD)
```

**b) `.claude/agents/dashboard-builder.md`** — add to:
- The relevant section (e.g., "Token Filters" for token issues, "Search Optimization" for SPL issues)
- The validation checklist at the bottom (add a new `- [ ]` item)

**c) `references/dashboard-studio-schema.md`** — if the fix involves a structural pattern (viz options, DSL syntax, layout rules), add a note in the relevant section with a correct/incorrect example.

**If the pattern is already documented**, note that it was encountered again — this means the builder agent isn't following the guidance and the documentation may need to be made more prominent (e.g., moved to a "CRITICAL" callout or added to the checklist).

### Step 8: Present Results

Show the user:
- **Root cause**: What was wrong and why
- **Fix applied**: What was changed (be specific — show the before/after SPL or JSON diff)
- **Validation**: Pass/fail result
- **Redeployed**: Yes/no, with URL if applicable
- **Lesson captured**: What was added to the documentation to prevent recurrence

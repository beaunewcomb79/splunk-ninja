Review a deployed Splunk Dashboard Studio dashboard visually: $ARGUMENTS

## Parse Arguments

Extract from the arguments:
- **Dashboard** (required): Path to a dashboard JSON file, or a deployed dashboard name
- **--project** (optional): Splunk app context (auto-detected from file path if not specified)
- **--deploy** (optional): Deploy/redeploy the dashboard before reviewing
- **--depth** (optional): `quick`, `standard` (default), or `deep`
- **--external** (optional): Force external API review even at standard depth

If no dashboard is provided, ask which dashboard to review. Look in `projects/*/dashboards/*.json` for candidates.

Examples:
- `/dash:studio:review projects/Splunk_Ninja/dashboards/splunk-usage-stats--modern-slate--v1.json`
- `/dash:studio:review splunk-usage-stats --project Splunk_Ninja`
- `/dash:studio:review projects/Ops/dashboards/my-dash.json --depth deep --deploy`

## Step 1: Resolve Dashboard

**If a file path was given:**
- Verify the file exists
- Extract the app name from the path (e.g., `projects/Splunk_Ninja/dashboards/...` → `Splunk_Ninja`)
- Read the dashboard JSON to get the title and tab structure

**If a dashboard name was given:**
- Search for matching files: `projects/*/dashboards/*{name}*.json`
- If multiple matches, ask the user which one
- Extract the app from the matched path

**Determine the theme:**
- From the filename convention: `<name>--<theme>--v<N>` → extract `<theme>`
- Look for theme file: first `projects/<app>/themes/<theme>.json`, then `themes/<theme>.json`
- If theme name is `default` or no theme file found, set theme_path to empty

**Determine the dashboard view name** (what it's called in Splunk):
- From the XML filename (strip `.json`, use `.xml` version)
- Or derive from the JSON filename: `<name>--<theme>--v<N>` → view name is the full base (no extension)

**Determine tabs:**
- Read the dashboard JSON
- Check `layout.options.display` for `"tabs"` mode
- If tabs exist, extract tab labels from `layout.structure[*].label`

## Step 2: Check Deployment Status

```bash
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASS \
  "https://localhost:8089/servicesNS/nobody/<APP>/data/ui/views/<VIEW_NAME>?output_mode=json" \
  2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print('deployed')" 2>/dev/null || echo "not_deployed"
```

**If not deployed:**
- If `--deploy` flag: invoke the Dashboard Deploy agent to deploy it first
- If no flag: ask the user — "Dashboard is not deployed. Deploy it first? (Required for visual review)"

## Step 3: Invoke Design Consultant Agent

Use the Agent tool with `subagent_type: "Design Consultant"`:

Build the prompt with all context:

```
Review this deployed dashboard:

DASHBOARD_JSON_PATH: <path to JSON file>
DASHBOARD_URL: http://localhost:8000/en-US/app/<APP>/<VIEW_NAME>
THEME_PATH: <path to theme JSON, or "none">
APP: <APP>
SPLUNK_USERNAME: admin (or $SPLUNK_USERNAME)
SPLUNK_PASS: (available as $SPLUNK_PASS environment variable)
DEPTH: <quick|standard|deep>
TABS: <comma-separated tab labels, or "none" for single-tab>

Return your complete review as JSON output.
```

## Step 4: Capture and Save Review

The agent returns a JSON review report. Save it:

```bash
mkdir -p projects/<APP>/reviews
```

Write the review JSON to: `projects/<APP>/reviews/<dashboard-name>-review.json`

## Step 5: Display Summary

Present the review to the user in a readable format:

### Scores
Show the dimension scores as a table:

```
Design Review: <dashboard-name>
Theme: <theme-name>  |  Depth: <depth>  |  Overall: <score>/5

Contrast:        ████░  4.2/5
Color Harmony:   ███░░  3.8/5
Layout Balance:  ████░  4.5/5
Typography:      ████░  4.0/5
Theme Fidelity:  ████░  4.5/5
Accessibility:   ███░░  3.5/5
Design Language: ████░  4.0/5
```

### Critical & Warning Findings
List each finding with its severity, description, and target agent:

```
CRITICAL (2 issues)
  DC-001  [contrast] KPI majorColor #62929E has 4.1:1 contrast (needs 4.5:1)
          → Theme Builder: Lighten to #8DCDD9 for 5.5:1 ratio

  DC-002  [theme_fidelity] 3 #000000 placeholder colors remain
          → Theme Builder: Re-apply theme to replace placeholders

WARNING (1 issue)
  DC-003  [design_language] Glass panels have solid fills (should be translucent)
          → Theme Builder: Add '18' alpha suffix to panel fillColor
```

### Colorblind Safety
If colorblind data is available, show a brief summary:
```
Colorblind Safety:  protanopia ✓  deuteranopia ✗  tritanopia ✓
  Issue: Red/green status colors confusable under deuteranopia
```

## Step 6: Dispatch Instructions

Group the instructions by target agent and ask the user which groups to apply:

Use AskUserQuestion:
```
The review generated N instructions. Which should I dispatch?
- Apply Theme Builder instructions (X items)
- Apply Viz Tuner instructions (Y items)
- Save report only (no changes)
```

**For each approved group:**

Filter the instructions by `target_agent`, then invoke the appropriate agent with the collected instructions.

**For Theme Builder:**
```
Agent(subagent_type: "Theme Builder")

Apply these design review changes to:
  Dashboard: <DASHBOARD_JSON_PATH>
  Theme: <THEME_PATH>

Instructions from Design Consultant review:

1. DC-001: <instruction text>
   Properties: current=<X>, suggested=<Y>, theme_key=<Z>

2. DC-002: <instruction text>
   Properties: ...

Apply each instruction. For theme-level changes, update both the theme file and the dashboard.
For dashboard-specific changes, update only the dashboard JSON and rebuild the XML.
```

**For Viz Tuner:**
```
Agent(subagent_type: "Dashboard Viz Tuner")

Apply these design review changes to:
  Dashboard: <DASHBOARD_JSON_PATH>

Instructions from Design Consultant review:

1. DC-003: <instruction text>
   Properties: viz_ids=[...], option=<X>, suggested=<Y>

Apply each instruction to the specified visualizations.
Rebuild the XML envelope after changes.
```

## Step 7: Post-Dispatch

After any agents have applied their changes:
1. Run the validator: `python3 scripts/validate-dashboard.py <DASHBOARD_JSON_PATH>`
2. Report any validation issues
3. If `--deploy` was used, offer to redeploy the updated dashboard

Report the review file location and any changes made:
```
Review saved: projects/<APP>/reviews/<dashboard-name>-review.json
Screenshots: /tmp/design-review-*.png

Changes applied:
  Theme Builder: 2 instructions applied
  Viz Tuner: 1 instruction applied
  Validation: PASS
```

Validate Splunk Dashboard Studio JSON: $ARGUMENTS

## Parse Arguments

Parse the arguments to extract:
- **File path** (required): Path to a Dashboard Studio JSON file to validate
- **--live** (optional): If the user says "live", "against splunk", "rest api", or "deploy test", also run live validation against the Splunk REST API

Examples:
- `/validate-studio-dashboard apps/search/dashboards/my_dashboard.json` → offline validation only
- `/validate-studio-dashboard apps/search/dashboards/my_dashboard.json live` → offline + live REST API validation
- `/validate-studio-dashboard templates/01-kpi-single-values.json` → validate a template

If no file path is provided, ask the user which file to validate.

## Steps

1. **Verify the file exists** using the Read tool. If it doesn't exist, tell the user and stop.

2. **Run the offline validator** using Bash:
   ```
   python3 scripts/validate-dashboard.py <filepath>
   ```

3. **If live mode was requested**, run with `--live` flag. The Splunk credentials are available via the MCP server config — use these environment variables:
   ```
   SPLUNK_USER="$SPLUNK_USERNAME" SPLUNK_PASS="$SPLUNK_PASSWORD" python3 scripts/validate-dashboard.py --live <filepath>
   ```

4. **If validation passes**, report success and remind the user they can deploy with:
   ```
   ./scripts/deploy-dashboard.sh <filepath> <dashboard_name>
   ```

5. **If validation fails**, report each error clearly. For each error:
   - Explain what's wrong
   - Suggest how to fix it
   - If you can fix it automatically (e.g., missing required key, broken cross-reference), offer to do so

6. **If there are only warnings** (no errors), report them but confirm the dashboard is structurally valid.

## What the Validator Checks

The validator (`scripts/validate-dashboard.py`) performs these checks:

**Errors (will prevent proper rendering):**
- Invalid JSON syntax
- Missing required top-level keys (dataSources, visualizations, inputs, defaults, layout, title, description)
- Unknown visualization types (not in the Studio v1.20.5 catalog)
- Unknown input types
- Invalid data source types
- Broken cross-references: viz→dataSource, input→dataSource, layout→viz/input, chain→parent
- Circular chain data source references
- Tab referencing non-existent layoutDefinition
- globalInputs referencing non-existent input
- Missing/invalid position fields in layout structure
- Invalid token syntax
- Exceeds 7MB size limit

**Warnings (may cause unexpected behavior):**
- Data-driven viz with no dataSources assigned
- Absolute-only viz type placed in grid layout
- Input with no token defined
- Dynamic dropdown missing label/value context expressions
- Unplaced visualizations or inputs (defined but not in any layout)
- Missing global time range token binding in defaults
- Approaching 7MB size limit

**Live mode (`--live`) additionally:**
- POSTs dashboard to Splunk REST API as a temp dashboard
- Catches server-side JSON parse errors
- Auto-deletes the temp dashboard after validation

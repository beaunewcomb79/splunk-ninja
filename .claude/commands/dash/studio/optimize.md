Optimize a Splunk Dashboard Studio dashboard: $ARGUMENTS

## Parse Arguments

Extract from the arguments:
- **File path** (required): Path to a Dashboard Studio JSON file to optimize
- **--in-place** (optional): Overwrite the original files. Default behavior saves to new files with `-optimized` suffix.
- **--name** (optional): Override the output filename

If no file path is provided, list available dashboards in `projects/**/dashboards/*.json` (organized by app subdirectory) and ask which to optimize.

App is inferred from the file path (`projects/<app>/dashboards/`). The optimized output preserves the same app directory as the input. For example, `projects/search/dashboards/my_dashboard.json` optimizes to `projects/search/dashboards/my_dashboard_optimized.json`.

Examples:
- `/dashboard:optimize projects/search/dashboards/splunk_health_monitor.json`
- `/dashboard:optimize projects/my_app/dashboards/my_dashboard.json --in-place`
- `/dashboard:optimize projects/search/dashboards/my_dashboard.json --name my_dashboard_v2`

## Steps

### Step 1: Verify the File Exists

Read the file to confirm it exists and is valid JSON. If not, tell the user and stop.

### Step 2: Run Pre-Optimization Validation

Validate the file before optimizing to establish a baseline:
```bash
python3 scripts/validate-dashboard.py <filepath>
```
If it has errors, tell the user the file has pre-existing issues and ask whether to proceed or fix first.

### Step 3: Determine Output Paths

- If `--in-place`: output overwrites the original `.json` and `.xml` files
- If `--name <name>`: output to `projects/<app>/dashboards/<name>.json` and `projects/<app>/dashboards/<name>.xml` (same app dir as input)
- Default: append `_optimized` to the original filename (e.g., `splunk_health_monitor_optimized.json`)

### Step 4: Launch the Dashboard Optimizer Agent

Use the Agent tool with `subagent_type: "Dashboard Optimizer"` and this prompt:

```
Optimize this Splunk Dashboard Studio dashboard:

Input file: <FILEPATH>
Output JSON: <OUTPUT_JSON_PATH>
Output XML: <OUTPUT_XML_PATH>

Read the dashboard, analyze its data source architecture, and optimize it:
1. Consolidate base searches — combine queries hitting the same index/sourcetype
2. Make every visualization use a chain search, never a base search directly
3. Test every base and chain search via MCP to verify correctness
4. Remove orphaned data sources not referenced by any visualization or input
5. Rename all IDs to meaningful names (ds_base_*, ds_*, viz_*, input_*) and update all references
6. Save both .json and .xml files
7. Run validation: python3 scripts/validate-dashboard.py <OUTPUT_JSON_PATH>
```

### Step 5: Post-Agent Validation

After the agent completes, run validation yourself:
```bash
python3 scripts/validate-dashboard.py <OUTPUT_JSON_PATH>
```

### Step 6: Fix if Needed

If validation fails, report the errors and fix them. Re-run validation until it passes.

### Step 7: Capture Lessons Learned

If you had to fix any errors, read `CLAUDE.md` and check whether the mistake is already documented in the "Dashboard Studio Anti-Patterns" section. If it's a new structural pattern likely to recur, append it:
```
- Never <wrong thing> — <correct approach> (learned: YYYY-MM-DD)
```

### Step 8: Present Results

Once validation passes, present:
- **Before/after stats**: base searches, chain searches, total data sources, orphans removed
- **ID rename map** (if IDs were renamed)
- Validation result
- Output files and deploy command
- Offer to deploy: `/dashboard:deploy <output_json>`

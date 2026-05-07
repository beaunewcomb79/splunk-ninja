Fix a Splunk Dashboard Studio dashboard: $ARGUMENTS

## Parse Arguments

Extract from the arguments:
- **Problem description** (required): What's wrong — error messages, broken panels, visual issues, etc.
- **File path** (optional): Path to the dashboard JSON file. If not provided, look for recently modified dashboards in `projects/**/dashboards/*.json`.
- **`--project <name>`** (optional): Splunk Ninja project context (the `projects/<name>/` directory). If a file path is provided, this is normally redundant.
- **`--build-seq <N>`** (REQUIRED for UI-driven runs): Monotonic build sequence integer the agent must use for the output filename (`--b<N>--`). The UI allocates this from the existing builds for this dashboard's identity. If absent (CLI direct invocation), default to max-existing-seq + 1 by globbing `projects/<APP>/dashboards/<name>--<theme>--b*--*.{json,xml}`.
- **`--parent-seq <N>`** (optional, defaults to source's seq): The build_seq this output descends from. Recorded in KV by the UI; the agent does not need to use it directly — pass through the args verbatim (the SSE save path picks it up).
- **`--target-label <X>`** (optional): Human display label for the new build (e.g. `v3`, `v1.1`). Used by the UI for display only — the filename always uses `--b<seq>--`. Not needed by the agent for filesystem work.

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

### Step 1b: Compute Output Build Seq (CRITICAL)

A fix produces a **new build** — the source files and the deployed Splunk view must remain untouched so the user can compare and roll back.

Parse the source filename, which uses one of two formats:
- Lineage v2 (current): `<name>--<theme>--b<SRC_SEQ>[--<hash>].(json|xml)`
- Legacy:               `<name>--<theme>--v<N>[--<hash>].(json|xml)`

**Determining the output build seq `<NEW_SEQ>`**:

1. If `--build-seq <N>` is in the arguments, use it verbatim. The UI always passes this.
2. Otherwise (CLI invocation), glob `projects/<APP>/dashboards/<name>--<theme>--b*--<hash>.{json,xml}`, parse each `<seq>` as an integer, and set `<NEW_SEQ> = max(seqs) + 1`. If no `--b*--` files exist (legacy directory), set `<NEW_SEQ> = 2` (assume the legacy file is the implicit `b1`).

Define the output paths up-front:
- Source JSON: `projects/<APP>/dashboards/<name>--<theme>--b<SRC_SEQ>[--<hash>].json` (read-only — DO NOT modify)
- Output JSON: `projects/<APP>/dashboards/<name>--<theme>--b<NEW_SEQ>[--<hash>].json`
- Output XML:  `projects/<APP>/dashboards/<name>--<theme>--b<NEW_SEQ>[--<hash>].xml`
- Output view name (Splunk): `<name>--<theme>--b<NEW_SEQ>[--<hash>]`

State the bump explicitly to the user before proceeding:
`Fixing b<SRC_SEQ> → producing b<NEW_SEQ> at <output_json_path>`

The display label (`v3`, `v1.1`, etc.) is computed by the UI from the lineage tree and stored in KV by the SSE save path; the agent does not need to compute or set it.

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

Read the **source** JSON (b{SRC_SEQ}), apply surgical edits in memory, and **write the result to the b{NEW_SEQ} output path** computed in Step 1b. Be surgical — change only what's needed to fix the problem. Do not refactor or "improve" unrelated parts of the dashboard.

DO NOT overwrite the source file. The source b{SRC_SEQ} `.json` and `.xml` must remain on disk untouched so the user can compare and roll back.

Build the XML envelope from the in-memory fixed JSON and write it to the b{NEW_SEQ} XML path:
```python
python3 -c "
import json
SRC = '<source_b{SRC_SEQ}_json_path>'
OUT_JSON = '<output_b{NEW_SEQ}_json_path>'
OUT_XML  = '<output_b{NEW_SEQ}_xml_path>'
with open(SRC) as f:
    dashboard = json.load(f)
# <APPLY FIX EDITS to `dashboard` dict here>
title = dashboard.get('title', '<dashboard_name>')
desc = dashboard.get('description', '')
json_str = json.dumps(dashboard, indent=4)
with open(OUT_JSON, 'w') as f:
    f.write(json_str)
xml = '''<dashboard version=\"2\" theme=\"dark\">
    <label>{}</label>
    <description>{}</description>
    <definition><![CDATA[
{}
    ]]></definition>
</dashboard>'''.format(title, desc, json_str)
with open(OUT_XML, 'w') as f:
    f.write(xml)
print(f'Wrote {OUT_JSON} and {OUT_XML}')
"
```

After this step, both the source b{SRC_SEQ} and the new b{NEW_SEQ} files coexist on disk.

### Step 5: Validate

Run the validator against the **b{NEW_SEQ} output JSON** to confirm the fix didn't introduce new issues:
```bash
python3 scripts/validate-dashboard.py <output_b{NEW_SEQ}_json_path>
```

If validation fails, edit the b{NEW_SEQ} file (NOT the source) and re-validate until clean.

### Step 6: Document the Lesson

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

### Step 7: Present Results

Show the user:
- **Root cause**: What was wrong and why
- **Fix applied**: What was changed (be specific — show the before/after SPL or JSON diff)
- **Output files**: New b{NEW_SEQ} JSON and XML paths
- **Validation**: Pass/fail result
- **Lesson captured**: What was added to the documentation to prevent recurrence

Deployment is a separate manual step — do not attempt to copy files into `/opt/splunk/etc/apps/...` or call any Splunk reload/restart endpoint from this command.

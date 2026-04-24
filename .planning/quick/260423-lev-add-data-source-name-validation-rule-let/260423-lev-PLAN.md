---
phase: 260423-lev
plan: 01
type: execute
wave: 1
depends_on: []
files_modified:
  - scripts/validate-dashboard.py
  - .claude/agents/dashboard-builder.md
  - .claude/agents/dashboard-optimizer.md
  - references/dashboard-studio-schema.md
autonomous: true
requirements:
  - QUICK-260423-lev
must_haves:
  truths:
    - "Validator errors when a dashboard contains a data source with a `name` field outside the [A-Za-z0-9 _.-] charset"
    - "Validator passes dashboards whose data source `name` fields use only allowed characters (including absent `name` fields)"
    - "Dashboard Builder agent's conventions and quality checklist teach it to produce compliant `name` values when generating data sources"
    - "Dashboard Optimizer agent's rename step and anti-patterns teach it to preserve the charset constraint when renaming/consolidating"
    - "Schema reference documents the charset rule on the `name` field so agents reading the schema directly don't miss it"
  artifacts:
    - path: "scripts/validate-dashboard.py"
      provides: "Charset check over every dataSources[*].name"
      contains: "DS_NAME_PATTERN"
    - path: ".claude/agents/dashboard-builder.md"
      provides: "Name-sanitization guidance in build order + quality checklist item"
      contains: "A-Za-z0-9"
    - path: ".claude/agents/dashboard-optimizer.md"
      provides: "Name-charset rule in rename step + anti-patterns"
      contains: "A-Za-z0-9"
    - path: "references/dashboard-studio-schema.md"
      provides: "Name-charset note on data source `name` field"
      contains: "A-Za-z0-9"
  key_links:
    - from: "scripts/validate-dashboard.py (Data Sources section)"
      to: "DS_NAME_PATTERN regex"
      via: "per-ds .get('name') regex test inside existing data sources loop"
      pattern: "DS_NAME_PATTERN\\.match"
    - from: ".claude/agents/dashboard-builder.md (Build Order step 1 + Quality Checklist)"
      to: "Sanitization examples"
      via: "embedded good/bad table alongside existing naming rule at line ~749"
      pattern: "A-Za-z0-9 _\\.-"
    - from: ".claude/agents/dashboard-optimizer.md (Step 5 rename rules + inline anti-patterns)"
      to: "Charset constraint reminder"
      via: "added to meaningful IDs bullet list in Step 2 design + Step 5 rewrite step"
      pattern: "A-Za-z0-9 _\\.-"
---

<objective>
Add a preventive validation rule that catches Dashboard Studio data source `name` fields containing characters outside `[A-Za-z0-9 _.-]` (Splunk Web rejects such names when opening the dashboard in the Studio editor). Teach the Builder and Optimizer agents to produce compliant names so the validator failure becomes an edge case, not the norm.

Purpose: Eliminate the "modal error on Studio open" failure mode that comes from SPL-string-as-name or descriptive phrases with punctuation.

Output: One new regex check in `validate-dashboard.py`, anti-pattern guidance embedded in the two affected agent files, and a one-line charset note in the schema reference.
</objective>

<execution_context>
@/home/ec2-user/.claude/get-shit-done/workflows/execute-plan.md
@/home/ec2-user/.claude/get-shit-done/templates/summary.md
</execution_context>

<context>
@CLAUDE.md
@scripts/validate-dashboard.py
@.claude/agents/dashboard-builder.md
@.claude/agents/dashboard-optimizer.md
@references/dashboard-studio-schema.md

<interfaces>
<!-- Key contracts the executor will touch. All existing — no new interfaces created. -->

From scripts/validate-dashboard.py:
```python
# Existing function signature — do NOT change
def validate_dashboard(filepath) -> tuple[list, list]:
    """Returns (errors, warnings). Errors fail the run; warnings are informational."""

# Existing module-level constants pattern (lines 30-102): UPPERCASE, grouped by concern
REQUIRED_TOP_KEYS = {...}
VALID_DS_TYPES = {"ds.search", "ds.chain", "ds.savedSearch"}

# Existing data sources loop (lines 168-196) — the new check lives here, as the LAST
# per-ds check after the existing type/extend/query checks:
for ds_id, ds_def in data.get("dataSources", {}).items():
    if not isinstance(ds_def, dict):
        errors.append(f"DataSource '{ds_id}' must be an object")
        continue
    ds_type = ds_def.get("type")
    # ... existing type-specific checks ...
    # >>> NEW CHECK GOES HERE — inspect ds_def.get("name") if present <<<

# Existing error message style — two idioms used throughout:
#   errors.append(f"DataSource '{ds_id}' has invalid type: '{ds_type}' (expected one of {...})")
#   errors.append(f"Visualization '{viz_id}' uses fontSize=\"medium\" — use \"default\" instead (9.4.x rejects \"medium\")")
# New error should follow the second idiom (the "— use X instead (Splunk rejects Y)" pattern).
```

From .claude/agents/dashboard-builder.md (existing naming rule at line ~749, Build Order step 1):
```
1. **dataSources** — Base searches first, then chains. ... **Naming rule**: Data source
`name` values (the display name, not the ID key) can only contain letters, numbers, spaces,
dashes, underscores, and periods. No colons, slashes, parentheses, or special characters —
Dashboard Studio silently fails or shows errors with invalid name characters.
```
The rule exists but is buried in a run-on paragraph. Expand it with a good/bad table and a
sanitization snippet, matching the style of other mini-tables in the file (see "underLabel
brevity — 3 words MAX" table around line 582 and the "Always use / Never use" table at
line 912 for formatting reference).

From .claude/agents/dashboard-optimizer.md:
- No existing name-charset rule. Step 2 "Design the New Search Architecture" bullet 5
  (line ~225, "Meaningful IDs") is the natural home for a charset constraint.
- Step 5 "Rewrite the Dashboard JSON" bullet 7 ("Rename visualization IDs to meaningful
  names") is where rename-time enforcement goes.
- There is no existing anti-patterns list in this agent file — one will be added at the
  bottom, matching the builder's structure.

From references/dashboard-studio-schema.md:
- Data sources section starts at line 126. Each subsection (ds.search, ds.chain,
  ds.savedSearch) shows a JSON example with a `name` field. The "Key options" lists
  describe `query`, `earliest`, etc., but do NOT describe the `name` field at all.
- Add a new "Name field charset" subsection after line 179 (the ID Naming Convention
  bullet) so agents reading the schema see the rule alongside the ID rule.
</interfaces>
</context>

<tasks>

<task type="auto" tdd="false">
  <name>Task 1: Add data source name charset validator</name>
  <files>scripts/validate-dashboard.py</files>
  <behavior>
    - Given a dashboard with `dataSources.ds_x.name = "Get events | filter host"`, the validator returns an error referencing `ds_x` and the offending name.
    - Given a dashboard with `dataSources.ds_x.name = "Events over time"`, the validator passes that data source (no error, no warning).
    - Given a dashboard with `dataSources.ds_x.name = "My_Search v1.2-beta"`, the validator passes (underscores, periods, dashes, spaces, digits all allowed).
    - Given a dashboard with `dataSources.ds_x` that has no `name` key at all, the validator passes (name is optional).
    - Given a dashboard with `dataSources.ds_x.name = ""`, the validator passes (empty string is treated as absent — `.match` on empty input would fail the `+` quantifier so skip via truthy check).
    - Given a dashboard with `dataSources.ds_x.name = "Errors (prod)"`, the validator returns an error (parentheses forbidden).
    - Given a dashboard with `dataSources.ds_x.name = "http://example.com/metric"`, the validator returns an error (colon and slashes forbidden).
  </behavior>
  <action>
    Edit `scripts/validate-dashboard.py`:

    1. Add a new module-level constant alongside `VALID_DS_TYPES` (near lines 31-32), following the existing UPPERCASE naming style:

       ```python
       # Splunk Web rejects data source `name` values outside this charset when opening
       # the dashboard in the Dashboard Studio editor. Allowed: letters, numbers, spaces,
       # underscores, dashes, periods.
       DS_NAME_PATTERN = re.compile(r'^[A-Za-z0-9 _.-]+$')
       ```

    2. Extend the existing Data Sources loop (`# ── Data Sources ──`, starting at line 168). After the existing `ds.savedSearch` `ref` check (line 196 — the last per-ds check before the loop closes), add the name-charset block:

       ```python
           # Dashboard Studio editor charset: letters, numbers, spaces, underscores,
           # dashes, periods. Other characters (`:`, `|`, `()`, `/`, `?`, `*`, quotes,
           # `#`, `&`) cause Splunk Web to throw a modal error when opening the dashboard
           # in the Studio editor. `name` is optional — skip if absent or empty.
           ds_name = ds_def.get("name")
           if ds_name and not DS_NAME_PATTERN.match(ds_name):
               errors.append(
                   f"DataSource '{ds_id}' has invalid characters in name "
                   f"'{ds_name}' — only letters, numbers, spaces, underscores, dashes, "
                   f"and periods are allowed (Splunk Studio editor rejects others)"
               )
       ```

       Place it inside the main `for ds_id, ds_def in data.get("dataSources", {}).items():` loop, at the same indentation level as the existing `ds_type` / `ds.chain` / `ds.search` / `ds.savedSearch` blocks — NOT inside any of those type-specific branches (the charset rule applies regardless of data source type).

    3. Update the CLI `--help` text in `main()` (around lines 582-600) to document the new check. Add one line to the "Checks performed" list, positioned near the existing data source checks:

       ```python
       print("  - Data source 'name' charset (letters, digits, spaces, _ . -)")
       ```

    Do NOT change the function signature, the `(errors, warnings)` return tuple shape, or the existing data source checks. Do NOT modify any dashboards in `projects/<app>/dashboards/` — this task adds a rule, not a migration.

    Sanity-test the patch locally:
    - Run the validator against `projects/*/dashboards/*.json` to confirm it doesn't crash and to surface any pre-existing non-compliant names (expected — those are out of scope for this task but document the count in the summary).
    - Craft a small inline JSON with a bad name (`"name": "Get events | filter host"`) and pipe it into the validator via `python3 -c` + a temp file to confirm the error fires.
    - Confirm a known-good dashboard (e.g., the most recent `projects/*/dashboards/*--v1.json`) passes without new errors from this check.
  </action>
  <verify>
    <automated>cd /opt/projects/splunk-ninja &amp;&amp; python3 -c "
import json, tempfile, subprocess, os, sys

def run(name_val):
    dash = {'title':'T','description':'D','dataSources':{'ds_x':{'type':'ds.search','options':{'query':'index=_internal | head 1'},'name':name_val}},'visualizations':{},'inputs':{},'defaults':{},'layout':{'tabs':{'items':[]},'layoutDefinitions':{},'globalInputs':[]}}
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
        json.dump(dash, f); p = f.name
    try:
        r = subprocess.run(['python3','scripts/validate-dashboard.py',p], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr
    finally:
        os.unlink(p)

# Bad names — MUST fail
for bad in ['Get events | filter host', 'Errors (prod)', 'http://example.com/x', 'name:with:colons']:
    rc, out = run(bad)
    assert rc != 0 and 'invalid characters in name' in out, f'Expected fail for {bad!r}, got rc={rc}, out={out[:200]}'

# Good names — MUST pass (return 0 or 0 with warnings)
for good in ['Events over time', 'My_Search v1.2-beta', 'simple', 'a.b-c_d 1.2.3']:
    rc, out = run(good)
    assert 'invalid characters in name' not in out, f'Unexpected charset error for {good!r}: {out[:200]}'

# No name field — MUST pass
dash2 = {'title':'T','description':'D','dataSources':{'ds_x':{'type':'ds.search','options':{'query':'index=_internal | head 1'}}},'visualizations':{},'inputs':{},'defaults':{},'layout':{'tabs':{'items':[]},'layoutDefinitions':{},'globalInputs':[]}}
with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
    json.dump(dash2, f); p = f.name
try:
    r = subprocess.run(['python3','scripts/validate-dashboard.py',p], capture_output=True, text=True)
    assert 'invalid characters in name' not in r.stdout + r.stderr, 'Missing name field should not trigger charset error'
finally:
    os.unlink(p)

print('OK — all validator name charset scenarios pass')
"</automated>
  </verify>
  <done>
    - `DS_NAME_PATTERN` constant defined at module level next to the other validation constants.
    - New check emits an error (not warning) for any `dataSources[*].name` failing the regex.
    - Check is skipped when `name` is absent, None, or empty string.
    - CLI `--help` output lists the new check.
    - Existing tests/checks remain unchanged; all previously-passing dashboards still pass (pre-existing non-compliant names may newly fail — that's the point of the rule).
    - The verification script above passes all assertions.
  </done>
</task>

<task type="auto" tdd="false">
  <name>Task 2: Teach Builder, Optimizer, and schema reference the charset rule</name>
  <files>.claude/agents/dashboard-builder.md, .claude/agents/dashboard-optimizer.md, references/dashboard-studio-schema.md</files>
  <behavior>
    - Builder's Build Order step 1 contains a concise good/bad table for data source `name` values and a one-line sanitization recipe.
    - Builder's Quality Checklist (end of file) has a new checkbox referencing the charset rule, matching the style of existing checklist items.
    - Optimizer's Step 2 "Meaningful IDs" bullet mentions the `name` field charset alongside the ID prefix rules.
    - Optimizer's Step 5 "Rewrite the Dashboard JSON" step explicitly calls out charset compliance when renaming, matching the style of existing "critical" reminders in that section.
    - Schema reference documents the `name` charset in a short subsection immediately following the "ID Naming Convention" bullets.
  </behavior>
  <action>
    Make three surgical edits. Do NOT restructure existing content — only add the new material.

    ### Edit A — `.claude/agents/dashboard-builder.md`

    **A1. Expand the existing Naming rule at line ~749** (Build Order, step 1):

    The existing rule is a dense run-on sentence. Replace it with a cleaner form that includes a sanitization recipe. Find the existing block:
    > `**Naming rule**: Data source \`name\` values (the display name, not the ID key) can only contain letters, numbers, spaces, dashes, underscores, and periods. No colons, slashes, parentheses, or special characters — Dashboard Studio silently fails or shows errors with invalid name characters.`

    Replace with:

    ```
    **`name` field charset rule**: Data source `name` values (the human-readable
    display name shown in the Studio picker — NOT the `ds_*` ID key) must match
    `[A-Za-z0-9 _.-]+` only. Splunk Web throws a modal error when opening the
    dashboard in the Studio editor if a `name` contains `:`, `|`, `()`, `/`, `?`,
    `*`, quotes, `#`, `&`, or other punctuation.

    | Good `name` | Bad `name` — why |
    |---|---|
    | `"Events over time"` | `"Events | timechart"` — pipe rejected |
    | `"Error count 24h"` | `"Errors (prod)"` — parens rejected |
    | `"splunkd_log_level"` | `"splunkd:log_level"` — colon rejected |
    | `"API v1.2 requests"` | `"API v1.2 requests/sec"` — slash rejected |

    When auto-generating a `name` (e.g., from a descriptive phrase), sanitize:
    replace any character outside `[A-Za-z0-9 _.-]` with a space, collapse runs
    of whitespace, and trim. Never embed the SPL string as the name.
    ```

    Keep the leading "Base searches first, then chains." sentence and the trailing sentence of the paragraph ("Every visualization should use a chain search where possible.") intact — only the naming rule portion changes.

    **A2. Add a Quality Checklist item** in the "Quality Checklist" section at the end of the file (the bulleted list starting at line ~923). Insert a new checkbox alongside the other structural-rule items (e.g., just above the "No `viz.tab` ..." line):

    ```
    - [ ] All data source `name` fields match `[A-Za-z0-9 _.-]+` — Studio editor
      rejects other characters with a modal error
    ```

    ### Edit B — `.claude/agents/dashboard-optimizer.md`

    **B1. Augment Step 2 bullet 5 ("Meaningful IDs")** at line ~225. The current bullet lists `ds_*`, `viz_*`, `input_*` prefix rules. Append a sub-bullet specifically about the `name` field (which is separate from the ID key and governed by a different rule):

    ```
       - Data source `name` field (display name, distinct from the `ds_*` ID key):
         must match `[A-Za-z0-9 _.-]+` — Splunk Web's Studio editor rejects other
         characters (`:`, `|`, `()`, `/`, `?`, `*`, quotes) with a modal error.
         When consolidating or renaming, sanitize the new `name` (replace
         forbidden chars with spaces, collapse whitespace, trim) and never embed
         the raw SPL string.
    ```

    Match the indentation and leading-dash style of the surrounding sub-bullets in that block.

    **B2. Add a reminder to Step 5 "Rewrite the Dashboard JSON"** around line ~367. In the "Critical:" block that enumerates what must be updated when renaming, insert a new bullet:

    ```
    - Data source `name` values: sanitize to `[A-Za-z0-9 _.-]+` — use
      spaces/dashes in place of forbidden characters. The validator catches
      violations but sanitizing at rename time avoids a re-validation loop.
    ```

    Insert it as the last bullet in that list, just before the "**Critical**: When renaming IDs..." closing sentence.

    ### Edit C — `references/dashboard-studio-schema.md`

    Add a new subsection immediately after the "ID Naming Convention" bullet list (currently ends at line ~185, just before the `---` separator and the `## Visualization Types` header). Insert:

    ```markdown
    ### `name` Field Charset

    Every data source may include an optional `name` field — the human-readable
    label shown in the Dashboard Studio editor's data source picker. Unlike the
    `ds_*` ID key (which is internal), the `name` value is parsed by Splunk Web
    and must match the character class `[A-Za-z0-9 _.-]+`.

    | Good | Bad — rejected by Studio editor |
    |---|---|
    | `"Events over time"` | `"Events \| timechart"` (pipe) |
    | `"Host list"` | `"host_list (from csv)"` (parens) |
    | `"Error rate 24h"` | `"errors/min"` (slash) |

    Splunk Web throws a modal error on dashboard open when any `name` value
    contains `:`, `|`, `()`, `/`, `?`, `*`, quotes, `#`, `&`, or similar
    punctuation. The validator (`scripts/validate-dashboard.py`) enforces this
    rule at build time. This rule applies to **data source `name` fields only** —
    visualization and input `title` fields have different rules.
    ```

    Do NOT modify existing data source subsections (`ds.search`, `ds.chain`, `ds.savedSearch`) — only add the new subsection between the ID Naming Convention block and the `---` separator that precedes Visualization Types.
  </action>
  <verify>
    <automated>cd /opt/projects/splunk-ninja &amp;&amp; python3 -c "
import re

b = open('.claude/agents/dashboard-builder.md').read()
o = open('.claude/agents/dashboard-optimizer.md').read()
s = open('references/dashboard-studio-schema.md').read()

# Builder: expanded naming rule with table
assert '\`name\` field charset rule' in b, 'Builder: expanded rule heading missing'
assert '[A-Za-z0-9 _.-]+' in b, 'Builder: charset regex missing'
assert 'Good \`name\`' in b and 'Bad \`name\`' in b, 'Builder: good/bad table missing'
assert 'sanitize' in b.lower(), 'Builder: sanitization guidance missing'

# Builder: quality checklist entry
assert re.search(r'- \[ \] All data source \`name\` fields match', b), 'Builder: checklist entry missing'

# Optimizer: meaningful IDs sub-bullet
assert 'Data source \`name\` field' in o, 'Optimizer: name field sub-bullet missing'
assert '[A-Za-z0-9 _.-]+' in o, 'Optimizer: charset regex missing'

# Optimizer: rename step reminder
# Count occurrences — must appear at least twice (Step 2 + Step 5)
occurrences = o.count('[A-Za-z0-9 _.-]+')
assert occurrences >= 2, f'Optimizer: expected >=2 charset mentions (Step 2 + Step 5), got {occurrences}'

# Schema reference: new subsection
assert '### \`name\` Field Charset' in s, 'Schema: name charset subsection missing'
assert '[A-Za-z0-9 _.-]+' in s, 'Schema: charset regex missing'
# Must appear AFTER the ID Naming Convention block and BEFORE Visualization Types
id_idx = s.find('### ID Naming Convention')
charset_idx = s.find('### \`name\` Field Charset')
viz_idx = s.find('## Visualization Types')
assert id_idx < charset_idx < viz_idx, f'Schema: charset subsection misplaced (id={id_idx}, charset={charset_idx}, viz={viz_idx})'

print('OK — all agent-doc and schema edits present and well-placed')
"</automated>
  </verify>
  <done>
    - Builder file: existing naming rule replaced with expanded version including good/bad table and sanitization recipe; new checklist item added to Quality Checklist.
    - Optimizer file: Step 2 "Meaningful IDs" gains a `name`-field sub-bullet; Step 5 rename step gains a charset reminder bullet.
    - Schema reference file: new `### \`name\` Field Charset` subsection placed between "ID Naming Convention" and the Visualization Types separator.
    - No existing content restructured or deleted — only additions and the one targeted replacement of the pre-existing terse rule in the builder.
    - The verification script above passes all assertions.
  </done>
</task>

</tasks>

<verification>
After both tasks complete, run the validator against the repo's existing dashboards to surface any pre-existing non-compliant names (out of scope to fix, but useful to report):

```bash
cd /opt/projects/splunk-ninja
python3 scripts/validate-dashboard.py projects/*/dashboards/*.json 2>&1 | grep -c "invalid characters in name" || echo 0
```

Record the count in the summary. Existing dashboards with bad names will now fail validation — the user can address them via `/dash:studio:fix` or re-running the builder with the new rules. This task delivers the rule, not the backfill.

Sanity check the combined behavior:
1. The validator rejects a crafted bad-name dashboard.
2. The validator accepts a crafted good-name dashboard.
3. The builder agent doc now contains both the expanded rule (Build Order step 1) AND the checklist item (Quality Checklist).
4. The optimizer agent doc now contains the rule in both Step 2 (design) and Step 5 (rewrite).
5. The schema reference documents the rule in a dedicated subsection.
</verification>

<success_criteria>
- `python3 scripts/validate-dashboard.py` on a crafted bad-name JSON exits non-zero with the expected error message.
- `python3 scripts/validate-dashboard.py` on a crafted good-name JSON does not emit the charset error.
- `.claude/agents/dashboard-builder.md` contains: good/bad table, sanitization recipe, checklist item.
- `.claude/agents/dashboard-optimizer.md` contains: charset rule in meaningful-IDs bullet, charset reminder in rewrite step.
- `references/dashboard-studio-schema.md` contains: `### \`name\` Field Charset` subsection placed correctly.
- No existing dashboards in `projects/` are modified.
- Verification scripts in both tasks pass all assertions.
</success_criteria>

<output>
After completion, create `.planning/quick/260423-lev-add-data-source-name-validation-rule-let/260423-lev-SUMMARY.md` documenting:
- Files modified (4 total)
- Number of pre-existing non-compliant names surfaced by the new check (run command above)
- Any follow-up recommendation (e.g., "run `/dash:studio:fix` on N dashboards with legacy non-compliant names")
</output>

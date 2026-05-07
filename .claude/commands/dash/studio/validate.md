Validate a Splunk Dashboard Studio JSON file: $ARGUMENTS

## Parse Arguments

- **File path** (required): Path to a Dashboard Studio JSON file
- **--live** (optional): Also validate against the Splunk REST API

If no file path is provided, ask the user which file to validate.

## Execution

Run the validator script directly:

```bash
python3 scripts/validate-dashboard.py <FILEPATH>
```

With live Splunk checks (if `--live` was specified):

```bash
python3 scripts/validate-dashboard.py --live <FILEPATH>
```

## Report Results

Parse the output and report to the user:

- **PASS**: Show the summary (viz count, input count, data source count)
- **FAIL**: Show categorized issues (Structural, Cross-Reference, SPL/Token Syntax, Anti-Pattern) with fix suggestions

Do NOT attempt to fix issues — just report them. If the user wants fixes, suggest `/dash:studio:fix`.

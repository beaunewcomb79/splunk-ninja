Validate a Splunk Dashboard Studio JSON file: $ARGUMENTS

## Parse Arguments

- **File path** (required): Path to a Dashboard Studio JSON file
- **live** (optional): Also validate against the Splunk REST API

If no file path is provided, ask the user which file to validate.

## Steps

Use the Agent tool with `subagent_type: "Dashboard Validator"`:

```
Validate this dashboard: <FILEPATH>
<if live>Also run live validation against the Splunk REST API.</if>
```

Report the result back to the user.

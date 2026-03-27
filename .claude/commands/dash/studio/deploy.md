Deploy a Dashboard Studio dashboard to Splunk: $ARGUMENTS

## Parse Arguments

- **File path** (optional): Path to a `.json` file in `apps/<app>/dashboards/`
- **--name** (optional): Override the dashboard ID (defaults to filename)

If no file path provided, list `apps/**/dashboards/*.json` and ask which to deploy.

## Steps

Use the Agent tool with `subagent_type: "Dashboard Deploy"`:

```
Deploy this dashboard: <FILEPATH>
<if --name>Dashboard name: <NAME></if>
```

Report the live URL back to the user when done.

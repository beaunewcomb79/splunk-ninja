Deploy a Dashboard Studio dashboard to Splunk: $ARGUMENTS

## Parse Arguments

- **File path** (optional): Path to a `.json` file in `projects/<app>/dashboards/`
- **--name** (optional): Override the dashboard base name (defaults to filename-derived name)
- **--theme** (optional): Override the theme name (defaults to filename-derived theme)

If no file path provided, list `projects/**/dashboards/*.json` and ask which to deploy.

## Naming Convention

Dashboard names follow the format: `<name>--<theme>--v<N>` (double hyphens separate the three parts)

- `<name>`: dashboard base name (lowercase, single hyphens)
- `<theme>`: theme name (lowercase, single hyphens), or "default" if unthemed
- `v<N>`: auto-incremented version number (no leading zeroes) per name+theme pair

The deploy script auto-increments the version by querying Splunk REST for existing views.

## Steps

Use the Agent tool with `subagent_type: "Dashboard Deploy"`:

```
Deploy this dashboard: <FILEPATH>
<if --name>Dashboard base name: <NAME></if>
<if --theme>Theme: <THEME></if>

The deploy script handles version auto-increment. Use:
  SPLUNK_APP=<app> ./scripts/deploy-dashboard.sh <FILEPATH> <name> <theme>
  or if the filename follows the convention:
  SPLUNK_APP=<app> ./scripts/deploy-dashboard.sh <FILEPATH> --auto
```

Report the live URL (including the versioned name) back to the user when done.

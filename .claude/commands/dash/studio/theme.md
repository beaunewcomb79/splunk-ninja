Choose or apply a color theme for a Dashboard Studio dashboard: $ARGUMENTS

Use the **Theme Builder** agent (`.claude/agents/theme-builder.md`) to handle this request.

Pass the full arguments to the agent: `$ARGUMENTS`

The agent handles all modes:
- **No arguments**: Browse and select a theme (ANSI color preview + selector)
- **Theme name** (e.g., `ocean-breeze`): Select that theme directly
- **`--list`**: List available themes as a table
- **`create <name>`**: Create a new custom theme interactively
- **`app=<app> dashboard=<dashboard>`**: Apply the selected theme to a specific dashboard with semantic awareness

## App Resolution

If a dashboard file path is provided (e.g., `apps/<app>/dashboards/<name>.json`), infer app and dashboard name from the path automatically.

If only a dashboard name or description is given, confirm: `App: <app> | Dashboard: <name> — proceed?`

The agent knows the complete Dashboard Studio color specification and applies colors with content awareness — it reads panel titles and queries to determine semantic meaning (e.g., a "Failed Logins" panel gets alarming colors, not neutral ones).

Choose, apply, or create a color theme for a Dashboard Studio dashboard: $ARGUMENTS

## Routing

### `create` — Prompt-driven theme generation pipeline

If `$ARGUMENTS` starts with `create` or contains `--url`, `--hex`, or `--generate`, route to the **theme creation pipeline**:

→ Use `.claude/commands/dash/studio/theme/create.md`

Examples that route to create:
- `create ocean glass dark`
- `create --url coolors.co/palette/264653-2a9d8f-e9c46a`
- `create --hex "#264653,#2a9d8f" --style neumorphic`
- `create --generate --style aurora`

### All other modes — Use the Theme Builder agent

Use the **Theme Builder** agent (`.claude/agents/theme-builder.md`) for:

- **No arguments**: Browse and select a theme (ANSI color preview + selector)
- **Theme name** (e.g., `ocean-breeze`): Select that theme directly
- **`--list`**: List available themes as a table
- **`app=<app> dashboard=<dashboard>`**: Apply the selected theme to a specific dashboard with semantic awareness

Pass the full arguments to the agent: `$ARGUMENTS`

## App Resolution

If a dashboard file path is provided (e.g., `projects/<app>/dashboards/<name>.json`), infer app and dashboard name from the path automatically.

If only a dashboard name or description is given, confirm: `App: <app> | Dashboard: <name> — proceed?`

The agent knows the complete Dashboard Studio color specification and applies colors with content awareness — it reads panel titles and queries to determine semantic meaning (e.g., a "Failed Logins" panel gets alarming colors, not neutral ones).

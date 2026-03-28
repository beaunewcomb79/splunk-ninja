# Setup & Deployment

Requirements, MCP configuration, and deployment options.

---

## Requirements

- [Claude Code](https://claude.ai/claude-code) CLI
- Splunk Enterprise 9.x+ or Splunk Cloud with Dashboard Studio
- A Splunk MCP server configured in your Claude Code settings (see [Setup](#setup))

---

## Setup

### 1. Install the Official Splunk MCP Server

Install the [Splunk MCP Server](https://splunkbase.splunk.com/app/7931) app on your Search Head, then generate an encrypted token from the app's UI in Splunk Web.

Add a `.mcp.json` to the project root (or `~/.claude/mcp.json` for global):

```json
{
  "mcpServers": {
    "splunk": {
      "command": "npx",
      "args": [
        "-y", "mcp-remote",
        "https://YOUR-SPLUNK-HOST:8089/services/mcp",
        "--header", "Authorization: Bearer YOUR_ENCRYPTED_TOKEN",
        "--timeout", "120000"
      ],
      "env": {
        "NODE_TLS_REJECT_UNAUTHORIZED": "0"
      }
    }
  }
}
```

> Set `NODE_TLS_REJECT_UNAUTHORIZED=0` only for self-signed certs in dev. Use a real cert in production.

### 2. Open the Project in Claude Code

```bash
cd /path/to/splunk-ninja
claude
```

Claude Code automatically loads the `CLAUDE.md` conventions and makes all commands available.

### 3. Generate an MCP Token

If your MCP token has expired or you need a fresh one:

```
/sys:mcp:token --expires +90d
```

This calls the `Splunk_MCP_Server` REST endpoint directly and updates `.mcp.json`. Set `SPLUNK_USERNAME` and `SPLUNK_PASSWORD` environment variables before running.

### 4. Build Your First Dashboard

```
/dash:studio:create a monitoring dashboard for the _internal index showing event volume, error rates, and top sourcetypes
```

---

## Deploying Dashboards

### Option A: Deploy Command (recommended)

```
/dash:studio:deploy apps/search/dashboards/my-dashboard.json
```

Validates first, then deploys via REST API. Handles app creation if needed.

### Option B: REST API

```bash
curl -k -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  https://localhost:8089/servicesNS/nobody/search/data/ui/views \
  -d name=my_dashboard \
  --data-urlencode "eai:data@apps/search/dashboards/my_dashboard.xml"
```

### Option C: Filesystem + Reload

```bash
sudo cp apps/search/dashboards/my_dashboard.xml \
  /opt/splunk/etc/apps/search/local/data/ui/views/my_dashboard.xml
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  https://localhost:8089/servicesNS/nobody/search/data/ui/views/_reload -X POST
```

### Option D: Paste in Splunk UI

Open Dashboard Studio, create a new dashboard, switch to the source editor, and paste the contents of the `.json` file.

---

## Project Structure

```
splunk-ninja/
├── .claude/
│   ├── agents/
│   │   ├── dashboard-builder.md      Structure + SPL; outputs #000000 placeholders
│   │   ├── dashboard-optimizer.md    Search consolidation + cleanup
│   │   ├── dashboard-viz-tuner.md    Intent classification + visualization options
│   │   ├── dashboard-validator.md    Structural analysis
│   │   ├── dashboard-deploy.md       Deployment + reload
│   │   └── theme-builder.md          Semantic color application
│   └── commands/
│       ├── dash/studio/              Dashboard Studio commands
│       │   ├── create.md, fix.md, deploy.md, optimize.md
│       │   ├── theme.md, validate.md, update.md, pull.md
│       └── sys/
│           ├── git/prepare.md        Pre-push hygiene (secret scan, artifact cleanup)
│           ├── meta/                 Instance metadata commands
│           │   ├── all.md, indexes.md, fields.md, apps.md
│           └── mcp/token.md          MCP token generation + rotation
├── apps/<app>/
│   ├── dashboards/                   Generated .json and .xml files
│   └── plans/                        Saved plan files for reproducible builds
├── instance/                         Live Splunk metadata cache (gitignored, 12h refresh)
│   ├── indexes.md                    Index + sourcetype inventory
│   ├── apps.md                       Installed app list
│   └── fields/                       Field summaries per index+sourcetype
├── themes/                           9 color theme JSON files (~90 values each)
├── templates/                        7 proven Dashboard Studio templates
├── references/                       Canonical schema + guide docs (also embedded in agents)
│   ├── dashboard-studio-schema.md    Complete Dashboard Studio JSON schema
│   ├── viz-options-guide.md          Panel intent → visualization options decision guide
│   ├── viz-search-contract.md        Expected output shapes per viz type
│   ├── color-semantics-dataviz.md    Semantic color assignment principles
│   └── splunk-search-performance.md  SPL performance patterns for the Optimizer
├── scripts/
│   ├── validate-dashboard.py         Structural + live validator
│   ├── deploy-dashboard.sh           REST API deployment helper
│   └── apply-theme.py                Utility theme applicator
├── CLAUDE.md                         Project conventions + pipeline reference
└── README.md
```

---

← [README](../README.md) · [Agents](agents.md) · [Commands](commands.md) · [Themes & Templates](themes.md)

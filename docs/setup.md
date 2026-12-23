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
cd /path/to/Splunk_Ninja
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

## ML Analytics Suite Setup

The ML suite runs as a separate Docker service. It's optional — the dashboard pipeline works without it.

### 1. Start the Agent Gateway

```
/ml:gateway:start
```

Or manually:

```bash
cd agent-gateway
docker compose up -d
```

### 2. Configure Environment

The gateway needs these environment variables (set in `agent-gateway/.env` or `docker-compose.yml`):

| Variable | Required | Description |
| -------- | -------- | ----------- |
| `SPLUNK_PASSWORD` | Yes | Splunk admin password |
| `SPLUNK_HEC_TOKEN` | Yes | HEC token for writing to `index=ml_analytics` |
| `ANTHROPIC_API_KEY` | Yes | Claude API key for agent reasoning |
| `SPLUNK_HOST` | No | Splunk hostname (default: `splunk`) |
| `GATEWAY_TOKEN` | No | Bearer token for gateway auth |
| `GATEWAY_HEC_ALLOWED_HOSTS` | No | Comma-separated hosts (or `host:port`) that alert connections may send findings to. Empty allows any host when `GATEWAY_TOKEN` is set, otherwise only the gateway's own Splunk HEC |
| `MAX_CONCURRENT_AGENTS` | No | Max parallel agents (default: 3) |

**Create the HEC token in Splunk:**

```
Settings → Data Inputs → HTTP Event Collector → New Token
Name: ninja_ml_gateway
Allowed Indexes: ml_analytics
Source Type: _json
```

**Create the `ml_analytics` index:**

```
Settings → Indexes → New Index
Index Name: ml_analytics
```

### 3. Configure and Deploy Apps

Run the interactive setup wizard to configure all apps for your environment:

```
/sys:apps:setup
```

This asks for your HEC token, gateway URL, index settings, etc., then writes deployment-ready apps to `apps_pkg/`. Deploy them:

```bash
# Indexer (restart required)
sudo cp -r apps_pkg/TA-Splunk_Ninja_idx /opt/splunk/etc/apps/
/opt/splunk/bin/splunk restart

# HEC receiver (restart required)
sudo cp -r apps_pkg/TA-Splunk_Ninja_hwf /opt/splunk/etc/apps/
/opt/splunk/bin/splunk restart

# Search Head (reload only)
sudo cp -r apps_pkg/Splunk_Ninja /opt/splunk/etc/apps/
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  https://localhost:8089/services/apps/local/_reload -X POST
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  https://localhost:8089/servicesNS/nobody/Splunk_Ninja/data/ui/views/_reload -X POST
```

Or use the setup script directly with a config JSON:

```bash
python3 scripts/setup-apps.py --print-defaults > my-config.json
# Edit my-config.json with your values...
python3 scripts/setup-apps.py my-config.json
```

### 4. Start Monitoring

```
/ml:drift:watch "My Saved Search"
```

Or enable one of the pre-built searches in the app (they ship disabled):

```
Settings → Searches, reports, and alerts → filter by "Ninja ML"
→ Enable the search → Edit alert action parameters
```

### 5. Install Optional ML Extras

The core install includes scipy, scikit-learn, and all statistical tests. For deep learning, NLP, or causal analysis:

```bash
# Inside the container or virtualenv:
pip install ninja-ml[deep]    # PyTorch + sentence-transformers
pip install ninja-ml[nlp]     # Drain3 log template mining
pip install ninja-ml[causal]  # NetworkX + pgmpy
pip install ninja-ml[all]     # Everything
```

Or build the full Docker image:

```bash
docker compose build --build-arg TARGET=full
```

---

## Deploying Dashboards

### Option A: Deploy Command (recommended)

```
/dash:studio:deploy projects/search/dashboards/my-dashboard.json
```

Validates first, then deploys via REST API. Handles app creation if needed.

### Option B: REST API

```bash
curl -k -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  https://localhost:8089/servicesNS/nobody/search/data/ui/views \
  -d name=my_dashboard \
  --data-urlencode "eai:data@projects/search/dashboards/my_dashboard.xml"
```

### Option C: Filesystem + Reload

```bash
sudo cp projects/search/dashboards/my_dashboard.xml \
  /opt/splunk/etc/apps/search/local/data/ui/views/my_dashboard.xml
curl -sk -u $SPLUNK_USERNAME:$SPLUNK_PASSWORD \
  https://localhost:8089/servicesNS/nobody/search/data/ui/views/_reload -X POST
```

### Option D: Paste in Splunk UI

Open Dashboard Studio, create a new dashboard, switch to the source editor, and paste the contents of the `.json` file.

---

## Project Structure

```
Splunk_Ninja/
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
│       ├── ml/                       ML Analytics Suite commands
│       │   ├── drift/                watch, status, report
│       │   ├── quality/              check, status
│       │   ├── model/                train, list, score
│       │   ├── es/                   enrich, baseline
│       │   ├── feedback/             review
│       │   └── gateway/              start, status
│       └── sys/
│           ├── apps/setup.md         Interactive app setup wizard
│           ├── git/prepare.md        Pre-push hygiene
│           ├── meta/                 Instance metadata commands
│           └── mcp/token.md          MCP token generation + rotation
│
├── agent-gateway/                    ML Analytics Agent Gateway (Docker service)
│   ├── Dockerfile                    Multi-stage: core (~500MB) / full (~3GB)
│   ├── docker-compose.yml
│   ├── pyproject.toml                ninja-ml package with optional extras
│   ├── src/
│   │   ├── main.py                   FastAPI app + endpoints
│   │   ├── router.py                 Hook router + async task dispatch
│   │   ├── config.py                 Environment-based configuration
│   │   ├── splunk/                   Splunk REST client, HEC writer, Pydantic models
│   │   ├── ml/                       14-module ML library (~3,700 lines)
│   │   │   ├── statistics.py         KS, chi², t-test, Mann-Whitney, distribution fitting
│   │   │   ├── drift.py              PSI, JSD, Wasserstein, categorical drift
│   │   │   ├── anomaly.py            Isolation Forest, Z-Score, MAD, DBSCAN, LOF
│   │   │   ├── timeseries.py         STL decomposition, PELT changepoints, FFT
│   │   │   ├── features.py           Auto field profiling, schema hashing
│   │   │   ├── autoencoder.py        [torch] Reconstruction-error anomaly detection
│   │   │   ├── sequence.py           [torch] LSTM temporal patterns
│   │   │   ├── embeddings.py         [torch] Sentence-transformer log embeddings
│   │   │   ├── log_clustering.py     [drain3] Drain log template mining
│   │   │   ├── text_analysis.py      Entity extraction, vocabulary drift, TF-IDF
│   │   │   ├── similarity.py         Jaccard, cosine, event set distance
│   │   │   ├── causality.py          Granger causality (numpy OLS)
│   │   │   ├── correlation_graph.py  [networkx] PageRank root cause ranking
│   │   │   └── bayesian.py           [pgmpy] Bayesian networks
│   │   ├── agents/                   Module agents (BaseModule subclasses)
│   │   │   ├── base.py               Abstract base with tool runner integration
│   │   │   ├── drift_agent.py        Drift detection (8 tools)
│   │   │   ├── data_quality.py       Data quality monitoring (8 tools)
│   │   │   ├── ml_lifecycle.py       Model lifecycle management (10 tools)
│   │   │   ├── es_agent.py           Enterprise Security (9 tools)
│   │   │   └── feedback.py           Feedback loops (8 tools)
│   │   └── reports/                  Report rendering templates
│   └── tests/                        132 unit/integration/e2e tests
│
├── apps_source/                      App templates with {{PLACEHOLDER}} tokens
│   ├── Splunk_Ninja/                 Search Head app template
│   │   ├── bin/ninja_ml_alert.py     Alert action script (stdlib only)
│   │   ├── default/
│   │   │   ├── alert_actions.conf    "Send to Ninja ML Gateway" action
│   │   │   ├── collections.conf      KV Store collection definitions
│   │   │   ├── transforms.conf       KV Store lookup definitions
│   │   │   ├── savedsearches.conf    Pre-built drift/quality/ES searches
│   │   │   ├── props.conf            Search-time field extractions
│   │   │   └── ninja_gateway.conf    Gateway connection defaults (parameterized)
│   │   ├── README/                   .conf.spec files
│   │   └── metadata/default.meta
│   ├── TA-Splunk_Ninja_idx/          Indexer add-on template (parameterized)
│   └── TA-Splunk_Ninja_hwf/          HEC add-on template (parameterized)
│
├── apps_pkg/                         Deployment-ready apps (gitignored, generated by /sys:apps:setup)
│
├── projects/<app>/
│   ├── dashboards/                   Generated .json and .xml files
│   └── plans/                        Saved plan files for reproducible builds
├── instance/                         Live Splunk metadata cache (gitignored, 12h refresh)
├── themes/                           Color theme JSON files
├── templates/                        Dashboard Studio templates
├── references/                       Schema + guide docs (embedded in agents)
├── scripts/                          Validation, deployment, color engine
├── CLAUDE.md                         Project conventions + pipeline reference
└── README.md
```

---

← [README](../README.md) · [Agents](agents.md) · [Commands](commands.md) · [Themes & Templates](themes.md)

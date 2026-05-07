---
description: "Start the AI gateway with uvicorn (dev mode — no Docker): $ARGUMENTS"
---

# gateway:start:dev — Start Gateway in Dev Mode

Starts the Ninja AI Gateway directly via uvicorn on the host machine. This is
the development workflow — no Docker, no containers, just Python + uvicorn.

## Parse Arguments

- **--port** (optional): Override port (default: 8443)
- **--log-level** (optional): DEBUG, INFO, WARNING, ERROR (default: INFO)

## Prerequisites

The gateway requires these Python packages:
```
fastapi, uvicorn, anthropic, claude-agent-sdk, pydantic-settings,
scipy, scikit-learn, httpx, numpy
```

If any are missing, show the install command and stop.

## Execution

### Step 1: Kill any existing gateway process

```bash
pkill -f "uvicorn src.main:app" 2>/dev/null && echo "Killed existing gateway" || echo "No existing gateway running"
sleep 1
```

### Step 2: Verify dependencies

```bash
cd agent-gateway && python3 -c "import fastapi, uvicorn, anthropic, claude_agent_sdk, pydantic_settings, httpx" 2>&1
```

If this fails, show:
```
Missing dependencies. Install with:
  pip3 install fastapi uvicorn anthropic claude-agent-sdk pydantic-settings scipy scikit-learn httpx numpy
```

### Step 3: Determine environment variables

Build the env from available context:

| Variable | Source | Default |
|----------|--------|---------|
| `SPLUNK_HOST` | env or `localhost` | `localhost` |
| `SPLUNK_HEC_TOKEN` | env or ask user | *(required for telemetry)* |
| `SPLUNK_HEC_PORT` | env | `8088` |
| `SPLUNK_REST_PORT` | env | `8089` |
| `LOG_LEVEL` | `--log-level` arg | `INFO` |

If `SPLUNK_HEC_TOKEN` is not set in the environment, the gateway still starts
but HEC telemetry writes will fail silently (DEBUG log only). This is acceptable
for development.

### Step 4: Start the gateway

```bash
cd agent-gateway && SPLUNK_HOST=${SPLUNK_HOST:-localhost} \
  SPLUNK_HEC_TOKEN=${SPLUNK_HEC_TOKEN:-} \
  python3 -m uvicorn src.main:app --host 127.0.0.1 --port ${PORT:-8443} &
```

Wait 3 seconds, then check health:

```bash
sleep 3 && curl -s http://127.0.0.1:${PORT:-8443}/health
```

### Step 5: Report

```
Gateway started (dev mode):
  URL:    http://127.0.0.1:8443
  PID:    <pid>
  HEC:    <enabled|disabled>
  Model:  claude-sonnet-4-20250514

Logs streaming to this terminal. Use /gateway:stop to shut down.
```

## Notes

- Uses the system `claude` CLI (Apple auth) — not the bundled SDK CLI
- No TLS in dev mode — plain HTTP on localhost
- The React UI connects to this URL via the gateway settings in Splunk
- HEC telemetry is optional — gateway works fine without it
- Interview agent uses Claude Code subscription auth (no API key needed)

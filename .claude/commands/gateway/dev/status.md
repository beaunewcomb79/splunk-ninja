---
description: "Check AI gateway health and show registered modules (dev mode)"
---

# gateway:status:dev — Gateway Status (Dev Mode)

Checks the locally-running uvicorn gateway for health, registered modules, and active sessions.

## Execution

### Step 1: Check if running

```bash
UVICORN_PID=$(pgrep -f "uvicorn src.main:app" 2>/dev/null)
```

If no PID found:
```
Gateway is not running (dev mode).
Use /gateway:start:dev to start it.
```

### Step 2: Health check

```bash
curl -s http://127.0.0.1:8443/health
```

### Step 3: Get status details

```bash
curl -s http://127.0.0.1:8443/status
curl -s http://127.0.0.1:8443/modules
```

### Step 4: Report

```
Gateway (dev mode):
  PID:       <pid>
  URL:       http://127.0.0.1:8443
  Status:    healthy
  Uptime:    <from process start time>

Modules:
  • drift         — Monitor Splunk reports for statistical drift
  • data_quality  — Monitor structural health of data streams
  • ml_lifecycle  — Train, version, deploy ML models
  • es            — ML-powered threat scoring and enrichment
  • feedback      — Cross-module correlation and automated responses

Active tasks: <count>
Recent tasks: <last 5 with status>
```

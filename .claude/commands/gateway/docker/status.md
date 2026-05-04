---
description: "Check AI gateway health and show registered modules (Docker mode)"
---

# gateway:status:docker — Gateway Status (Docker Mode)

Checks the Docker-based gateway for health, container state, and registered modules.

## Execution

### Step 1: Check container state

```bash
docker compose -f agent-gateway/docker-compose.yml ps 2>/dev/null
```

If no container running:
```
Gateway is not running (Docker mode).
Use /gateway:start:docker to start it.
```

### Step 2: Health check

```bash
curl -sk https://localhost:8443/health
```

### Step 3: Get status details

```bash
curl -sk https://localhost:8443/status
curl -sk https://localhost:8443/modules
```

### Step 4: Container details

```bash
docker compose -f agent-gateway/docker-compose.yml logs --tail=10 2>/dev/null
```

### Step 5: Report

```
Gateway (Docker):
  Container: <name>
  Status:    <running/stopped>
  URL:       https://localhost:8443
  Image:     <image:tag>
  Uptime:    <container uptime>

Modules:
  • drift         — Monitor Splunk reports for statistical drift
  • data_quality  — Monitor structural health of data streams
  • ml_lifecycle  — Train, version, deploy ML models
  • es            — ML-powered threat scoring and enrichment
  • feedback      — Cross-module correlation and automated responses

Active tasks: <count>
Recent tasks: <last 5 with status>

Last 10 log lines:
  <logs>
```

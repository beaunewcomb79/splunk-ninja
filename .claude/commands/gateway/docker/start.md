---
description: "Start the AI gateway in a Docker container: $ARGUMENTS"
---

# gateway:start:docker — Start Gateway via Docker Compose

Starts the Ninja AI Gateway using Docker Compose. This is the production-like
mode — containerized, with TLS, and proper process isolation.

## Parse Arguments

- **--rebuild** (optional): Force a Docker image rebuild before starting
- **--port** (optional): Override the gateway port (default: 8443)

## Prerequisites

- Docker must be installed and running
- `agent-gateway/docker-compose.yml` must exist

## Execution

### Step 1: Check Docker

```bash
docker info 2>&1 | head -5
```

If Docker is not available:
```
Error: Docker is not available or not running.
Use /gateway:start:local for dev mode without Docker.
```

### Step 2: Check if already running

```bash
curl -sk --max-time 3 https://localhost:${PORT:-8443}/health 2>&1
```

If reachable, report status and ask if user wants to restart.

### Step 3: Build (if --rebuild)

```bash
docker compose -f agent-gateway/docker-compose.yml build --no-cache 2>&1
```

### Step 4: Start

```bash
docker compose -f agent-gateway/docker-compose.yml up -d 2>&1
```

### Step 5: Wait for health

Poll health endpoint up to 30 seconds:
```bash
for i in $(seq 1 10); do
  response=$(curl -sk --max-time 3 https://localhost:${PORT:-8443}/health 2>&1)
  if echo "$response" | grep -q '"status"'; then
    echo "HEALTHY: $response"
    break
  fi
  sleep 3
done
```

If not healthy after 30s, show `docker compose logs --tail=50`.

### Step 6: Report

```
Gateway started (Docker):
  URL:      https://localhost:8443
  Status:   healthy
  Container: <container name>

Use /gateway:stop to shut down.
```

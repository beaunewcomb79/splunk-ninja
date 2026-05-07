---
description: "Restart the AI gateway (stop + start, preserves mode): $ARGUMENTS"
---

# gateway:restart — Restart the AI Gateway

Stops the running gateway and starts it again in the same mode (local or Docker).
If neither is running, starts in local mode by default.

## Parse Arguments

- **--mode** (optional): Force a specific mode: `local` or `docker`
- All other args are passed through to the start command

## Execution

### Step 1: Detect current mode

```bash
UVICORN_PID=$(pgrep -f "uvicorn src.main:app" 2>/dev/null)
DOCKER_RUNNING=$(docker compose -f agent-gateway/docker-compose.yml ps --status running -q 2>/dev/null)
```

Determine mode:
- If `--mode` specified, use that
- If uvicorn PID found → `local`
- If Docker container found → `docker`
- If neither → default to `local`

### Step 2: Stop

Run `/gateway:stop` logic (kill process or docker compose down).

### Step 3: Start

Based on determined mode:
- `local` → run `/gateway:start:local` logic
- `docker` → run `/gateway:start:docker` logic

### Step 4: Report

```
Gateway restarted (local mode):
  URL:    http://127.0.0.1:8443
  PID:    <new pid>
  HEC:    enabled
```

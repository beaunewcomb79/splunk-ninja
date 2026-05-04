---
description: "Stop the AI gateway (detects Docker or local mode automatically)"
---

# gateway:stop — Stop the AI Gateway

Detects how the gateway is running (Docker or local uvicorn) and stops it.

## Execution

### Step 1: Detect running mode

Check both:

```bash
# Check for local uvicorn process
UVICORN_PID=$(pgrep -f "uvicorn src.main:app" 2>/dev/null)

# Check for Docker container
DOCKER_RUNNING=$(docker compose -f agent-gateway/docker-compose.yml ps --status running -q 2>/dev/null)
```

### Step 2: Stop based on mode

**If local uvicorn is running:**
```bash
kill $UVICORN_PID
echo "Gateway stopped (local mode, PID $UVICORN_PID)"
```

**If Docker container is running:**
```bash
docker compose -f agent-gateway/docker-compose.yml down 2>&1
echo "Gateway stopped (Docker mode)"
```

**If both are running** (shouldn't happen):
Stop both and warn the user.

**If neither is running:**
```
Gateway is not running.
```

### Step 3: Verify

```bash
sleep 1
curl -s --max-time 2 http://127.0.0.1:8443/health 2>&1 && echo "WARNING: still reachable" || echo "Confirmed stopped"
```

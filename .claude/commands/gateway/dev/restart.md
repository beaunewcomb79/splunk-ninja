---
description: "Restart the AI gateway in dev mode (kill + start uvicorn): $ARGUMENTS"
---

# gateway:dev:restart — Restart Gateway (Dev Mode)

Kills the running uvicorn gateway process and starts it fresh. Picks up any
code changes in `agent-gateway/src/`.

## Execution

### Step 1: Kill existing process

```bash
pkill -f "uvicorn src.main:app" 2>/dev/null && echo "Killed existing gateway" || echo "No existing gateway running"
sleep 1
```

### Step 2: Start fresh

Follow the same startup as `/gateway:dev:start`:

```bash
cd agent-gateway && SPLUNK_HOST=${SPLUNK_HOST:-localhost} \
  SPLUNK_HEC_TOKEN=${SPLUNK_HEC_TOKEN:-} \
  python3 -m uvicorn src.main:app --host 127.0.0.1 --port 8443 &
```

### Step 3: Verify health

```bash
sleep 3 && curl -s http://127.0.0.1:8443/health
```

### Step 4: Report

```
Gateway restarted (dev mode):
  URL:    http://127.0.0.1:8443
  PID:    <new pid>
  Status: healthy
```

If health check fails, show the last few lines of output for diagnosis.

---
description: "Check AI gateway health, readiness and recent builds (PM2)"
---

# gateway:dev:status: Gateway Status

### Step 1: The service

```bash
pm2 describe splunk-ninja-gateway | grep -E "status|restarts|uptime|script path"
curl -s --max-time 5 http://127.0.0.1:8443/ui/health
```

### Step 2: Readiness

The token stays inside the command; never print it.

```bash
curl -s --max-time 20 -H "Authorization: Bearer $(grep ^GATEWAY_TOKEN= agent-gateway/.env | cut -d= -f2- | tr -d "'\"")" \
  http://127.0.0.1:8443/ui/ready | python3 -m json.tool
```

`ready: false` means builds are blocked. Report the message and the fix of every check that is not `ok`.

### Step 3: Recent builds and errors

```bash
curl -s -H "Authorization: Bearer $(grep ^GATEWAY_TOKEN= agent-gateway/.env | cut -d= -f2- | tr -d "'\"")" \
  "http://127.0.0.1:8443/ui/runs?limit=5" | python3 -m json.tool
pm2 logs splunk-ninja-gateway --err --lines 20 --nostream
```

Report: service state, restarts, each readiness check, and the outcome of the last builds.

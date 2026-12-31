---
description: "Restart the AI gateway (PM2) to pick up code or settings changes"
---

# gateway:dev:restart: Restart the Gateway

A restart ends a running build; the app then offers to resume it. Check first:

```bash
pm2 describe splunk-ninja-gateway | grep -E "status|restarts|uptime"
tail -n 1 "$(ls -t agent-gateway/runs/*/events.jsonl 2>/dev/null | head -1)" | cut -c1-300
```

If the last event of the newest run is not `run_finished`, a build is going: ask before restarting.

```bash
pm2 restart splunk-ninja-gateway
```

Then run `/gateway:dev:status` and report its result.

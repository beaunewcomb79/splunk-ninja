---
description: "Stop the AI gateway (PM2 or Docker)"
---

# gateway:stop: Stop the AI Gateway

```bash
pm2 stop splunk-ninja-gateway 2>/dev/null
docker compose -f agent-gateway/docker-compose.yml down 2>/dev/null
curl -s --max-time 2 http://127.0.0.1:8443/ui/health >/dev/null && echo "WARNING: still reachable" || echo "Confirmed stopped"
```

Always name the PM2 app. Never use `pkill -f uvicorn`: other projects on this machine run uvicorn too.

`pm2 stop` lasts until the next `pm2 restart` or sign-in. To keep it off, run `pm2 save` after stopping.

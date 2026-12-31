---
description: "Restart the AI gateway (keeps its mode: PM2 or Docker)"
---

# gateway:restart: Restart the AI Gateway

```bash
pm2 describe splunk-ninja-gateway >/dev/null 2>&1 && echo pm2
docker compose -f agent-gateway/docker-compose.yml ps --status running -q 2>/dev/null
```

- PM2 knows the gateway: follow `/gateway:dev:restart`.
- Only a Docker container runs: `docker compose -f agent-gateway/docker-compose.yml restart`.
- Neither: follow `/gateway:dev:start`.

---
description: "Start the AI gateway as a PM2 service on this machine: $ARGUMENTS"
---

# gateway:dev:start: Start the Gateway

The gateway runs under PM2 as `splunk-ninja-gateway`. PM2 starts it at sign-in, restarts it
after a crash, and the gateway ends itself when it freezes so PM2 can restart it.

### Step 1: Check the settings file

```bash
test -f agent-gateway/.env && echo "settings found" || echo "MISSING"
```

If it is missing, tell the user to copy `agent-gateway/.env.example` to `agent-gateway/.env`, run
`chmod 600` on it and fill it in. Never print its contents.

### Step 2: Start

```bash
pm2 describe splunk-ninja-gateway >/dev/null 2>&1 \
  && pm2 restart splunk-ninja-gateway \
  || (cd agent-gateway && pm2 start ecosystem.config.cjs && pm2 save)
```

### Step 3: Verify and report

Run `/gateway:dev:status` and report its result.

## Notes

- `agent-gateway/run-gateway.sh` starts the process with a clean environment. Settings come only
  from `agent-gateway/.env`, never from the shell.
- Python packages: `uv pip install --python agent-gateway/.venv/bin/python -r agent-gateway/requirements.lock`
- The gateway uses the Claude Code that ships with the Agent SDK and the existing Claude sign-in.
  If `/ui/ready` says Claude is signed out, the user runs `claude setup-token` themselves.

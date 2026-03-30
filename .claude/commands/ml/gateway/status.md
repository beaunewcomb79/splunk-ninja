Check ML agent gateway health and show module status: $ARGUMENTS

## Parse Arguments

- **--port** (optional): Override the gateway port (default: 8443)
- **--tasks** (optional): Show details for active and recent tasks
- **--logs <n>** (optional): Show the last N lines of container logs (default: 0, omitted)

Examples:
- `/ml:gateway:status`
- `/ml:gateway:status --tasks`
- `/ml:gateway:status --logs 50`

## Steps

### Step 1: Check if Docker Container is Running

```bash
docker compose -f ml-gateway/docker-compose.yml ps --format json 2>/dev/null || \
  docker compose -f ml-gateway/docker-compose.yml ps 2>/dev/null || \
  echo "COMPOSE_UNAVAILABLE"
```

Parse the output to determine:
- Container name
- State: `running`, `exited`, `restarting`, or other
- When it was started (uptime)
- Published port

If `COMPOSE_UNAVAILABLE`, note that the compose file may not be at `ml-gateway/docker-compose.yml`.

### Step 2: Hit the /health Endpoint

```bash
curl -sk --max-time 5 https://localhost:<PORT>/health 2>&1 || echo "UNREACHABLE"
```

If `UNREACHABLE`:
```
Gateway is not responding at https://localhost:<PORT>
Container state: <STATE from Step 1>

Start the gateway with: /ml:gateway:start
```
Continue gathering Docker info even if the gateway is unreachable (steps 3 and 4 can still run).

Parse the JSON response if available. Extract:
- `status`: overall health (`ok`, `degraded`, `error`)
- `modules`: array of module objects with `name` and `status`
- `version`: gateway version if present
- `uptime_seconds`: uptime in seconds if present

### Step 3: Hit the /status Endpoint

```bash
curl -sk --max-time 5 https://localhost:<PORT>/status 2>&1 || echo "UNREACHABLE"
```

Parse the JSON response if available. Extract:
- `active_tasks`: list of currently running task IDs and their module/start time
- `completed_tasks`: recent completed tasks (last 10), with task_id, module, duration, status
- `queue_depth`: number of tasks waiting to be picked up
- `registered_modules`: full list of modules with their config/capabilities

### Step 4: Get Docker Resource Usage

```bash
docker stats --no-stream --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.NetIO}}\t{{.BlockIO}}" 2>/dev/null | grep -i "ml-gateway\|ninja" || echo "NO_STATS"
```

If `NO_STATS`, note that stats are unavailable (container may be stopped or Docker permissions may be insufficient).

### Step 5: Show Container Logs (if --logs was specified)

If `--logs <n>` was specified:
```bash
docker compose -f ml-gateway/docker-compose.yml logs --tail=<N> --no-color 2>&1
```

### Step 6: Display Full Status Report

Format the output as a structured status panel:

```
=== ML Agent Gateway Status ===

Container:
  State:    <running | stopped | restarting>
  Uptime:   <duration, e.g. "2h 34m" or "N/A">
  Port:     <PORT>
  Image:    <image name:tag>

Health:     <OK | DEGRADED | ERROR | OFFLINE>
Version:    <version or "unknown">

Modules:
  <module_name>     <ok | error | disabled>
  drift_detection   ok
  anomaly_detect    ok
  forecast          disabled

<If --tasks or active tasks exist:>
Active Tasks (<COUNT>):
  <task_id>   module=<module>   started=<time>   ...

Recent Completions (last 10):
  <task_id>   module=<module>   duration=<Xs>   status=<success|error>
  ...

Queue Depth: <N> tasks waiting

Resource Usage:
  CPU:    <cpu_percent>
  Memory: <mem_used> / <mem_limit> (<mem_percent>)
  Net I/O: <rx> / <tx>

<If --logs was specified:>
Recent Logs (last <N> lines):
<LOG OUTPUT>

Next steps:
<If OFFLINE:>
  Start gateway:  /ml:gateway:start
<If OK:>
  Configure monitor:  /ml:drift:watch <saved_search_name>
  Run drift report:   /ml:drift:report <search_or_id>
  View monitors:      /ml:drift:status
```

If `DEGRADED` or `ERROR`, add a diagnostics section:
```
Diagnostics:
  <List any modules in error state with their error messages from /status>

Check container logs for details: /ml:gateway:status --logs 100
```

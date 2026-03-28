Start the ML agent gateway Docker container: $ARGUMENTS

## Parse Arguments

- **--rebuild** (optional): Force a Docker image rebuild before starting
- **--port** (optional): Override the gateway port (default: 8443)
- **--env-file** (optional): Path to a custom .env file (default: `ml-gateway/.env`)

Examples:
- `/ml:gateway:start`
- `/ml:gateway:start --rebuild`
- `/ml:gateway:start --port 9443`

## Steps

### Step 1: Check Docker Availability

```bash
docker info 2>&1 | head -5
```

If the command fails or returns an error, stop:
```
Error: Docker is not available or not running.

Install Docker: https://docs.docker.com/get-docker/
Or start the Docker daemon: sudo systemctl start docker
```

### Step 2: Check if Gateway is Already Running

```bash
curl -sk --max-time 3 https://localhost:<PORT>/health 2>&1 && echo "REACHABLE" || echo "UNREACHABLE"
```

If `REACHABLE`, check the status and report:
```
Gateway is already running at https://localhost:<PORT>

Status: <status from /health>
Use /ml:gateway:status for details.
```
Ask the user if they want to restart it anyway. If no, stop.

Also check the Docker container state:
```bash
docker compose -f ml-gateway/docker-compose.yml ps 2>/dev/null || echo "NO_COMPOSE"
```

If the container shows `running` but the health endpoint is unreachable, proceed to restart.

### Step 3: Locate Docker Compose File

```bash
ls ml-gateway/docker-compose.yml ml-gateway/docker-compose.yaml 2>/dev/null
```

If neither file is found, check alternative locations:
```bash
ls docker-compose.yml docker-compose.yaml 2>/dev/null
```

If no compose file is found anywhere, stop:
```
Error: No docker-compose.yml found.

Expected location: ml-gateway/docker-compose.yml
Ensure the ML gateway source is present in the ml-gateway/ directory.
```

### Step 4: Validate Environment File

```bash
ls ml-gateway/.env 2>/dev/null || ls .env 2>/dev/null
```

If no `.env` file exists, check for a `.env.example` and guide the user:
```bash
ls ml-gateway/.env.example 2>/dev/null
```

If `.env.example` exists:
```
Warning: No .env file found. A template is available at ml-gateway/.env.example

Required environment variables:
  SPLUNK_HOST       Splunk hostname or IP (default: localhost)
  SPLUNK_PORT       Splunk management port (default: 8089)
  SPLUNK_USERNAME   Splunk admin username
  SPLUNK_PASSWORD   Splunk admin password
  GATEWAY_PORT      Gateway listen port (default: 8443)

Create it with: cp ml-gateway/.env.example ml-gateway/.env
Then edit ml-gateway/.env with your values and re-run /ml:gateway:start
```
Stop.

### Step 5: Build (if needed)

If `--rebuild` was specified, rebuild the Docker image:
```bash
docker compose -f ml-gateway/docker-compose.yml build --no-cache 2>&1
```

If the build fails, show the error output and stop.

If `--rebuild` was not specified, skip this step and let Docker Compose use any cached layers.

### Step 6: Start the Container

```bash
docker compose -f ml-gateway/docker-compose.yml up -d 2>&1
```

If the command fails, display the full error output and stop.

### Step 7: Wait for Health Check

Poll the health endpoint, up to 30 seconds:

```bash
for i in $(seq 1 10); do
  response=$(curl -sk --max-time 3 https://localhost:<PORT>/health 2>&1)
  if echo "$response" | grep -q '"status"'; then
    echo "HEALTHY: $response"
    break
  fi
  echo "Attempt $i/10: not ready yet..."
  sleep 3
done
```

If the gateway does not become healthy within 30 seconds, show the container logs for diagnosis:
```bash
docker compose -f ml-gateway/docker-compose.yml logs --tail=50 2>&1
```

Report:
```
Gateway did not become healthy within 30 seconds.

Container logs (last 50 lines):
<LOGS>

Check the logs above for errors. Common issues:
- Port conflict: another service is using port <PORT>
- Missing env vars: SPLUNK_HOST, SPLUNK_USERNAME, SPLUNK_PASSWORD not set
- TLS cert error: check ml-gateway/certs/ directory
```

### Step 8: Report Status

Once healthy, display:

```
Gateway started successfully.

URL:      https://localhost:<PORT>
Status:   <status from /health response>
Modules:  <list of modules from /health response>

Container:
<docker compose ps output>

Next steps:
- Check full status:      /ml:gateway:status
- Configure a monitor:    /ml:drift:watch <saved_search_name>
- Run a drift report:     /ml:drift:report <search_or_id>
```

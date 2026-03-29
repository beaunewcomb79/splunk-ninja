# TA-Splunk_Ninja

Splunk Technology Add-on that connects Splunk alert actions to the Ninja ML Agent Gateway for drift detection, anomaly analysis, and ML-powered insights.

---

## What's Included

### Custom Alert Action
- **Send to Ninja ML Gateway** (`ninja_ml_gateway`) — forwards search results as JSON to the Agent Gateway webhook endpoint. Supports five analysis modules: `drift`, `data_quality`, `ml_lifecycle`, `es`, and `feedback`.

### KV Store Collections
Four collections are created automatically on first install:

| Collection | Purpose |
|---|---|
| `ninja_ml_baselines` | Stored statistical baselines per report ID |
| `ninja_ml_watch_config` | Per-search ML watch configuration and thresholds |
| `ninja_ml_models` | Model registry (name, version, champion flag, accuracy, artifact path) |
| `ninja_ml_findings` | ML findings log (severity, type, summary, recommendation, status) |

### Pre-Built Saved Searches
Six scheduled searches ship disabled and ready to enable:

| Search | Module | Schedule | Description |
|---|---|---|---|
| Ninja ML - Auth Failure Drift | `drift` | Every 30 min | Authentication failure patterns by src/user/app |
| Ninja ML - Search Volume Monitor | `drift` | Every 15 min | Search activity volume via `_audit` |
| Ninja ML - Error Rate Drift | `drift` | Every hour | Internal error rates by Splunk component |
| Ninja ML - Data Quality Check - Internal | `data_quality` | Every 6 hours | Field schema health in `_internal` |
| Ninja ML - Entity Risk Score Update | `es` | Every hour | Risk scores via the Authentication datamodel |
| Ninja ML - Feedback Review | `feedback` | Every hour | Review high/critical findings in `ml_analytics` |

---

## Prerequisites

- **Splunk Enterprise 9.x+** (tested on 9.x; the alert action uses Python 3 from Splunk's bundled interpreter)
- **Ninja ML Agent Gateway** running and reachable from the Splunk search head — the gateway exposes a `/hooks/alert` POST endpoint
- **`ml_analytics` index** — the Feedback Review search reads from this index; the gateway writes findings back here via HEC
- **HEC token** with write access to `ml_analytics` — configured on the gateway side, not in this TA
- **Network access** from the Splunk search head to the gateway host on port 8443 (or whichever port the gateway listens on)

---

## Installation

### Option A: Manual Install (Recommended for Production)

```bash
# Copy the TA to the Splunk apps directory
sudo cp -r TA-Splunk_Ninja /opt/splunk/etc/apps/

# Set ownership so Splunk can read the files
sudo chown -R splunk:splunk /opt/splunk/etc/apps/TA-Splunk_Ninja

# Reload apps (no restart needed)
curl -sk -u "$SPLUNK_USERNAME:$SPLUNK_PASSWORD" \
  https://localhost:8089/services/apps/local/_reload -X POST
```

After the reload, the `Send to Ninja ML Gateway` alert action will appear in the Actions list for any saved search.

### Option B: Splunk Web

1. Package the TA as a `.tar.gz`:
   ```bash
   tar -czf TA-Splunk_Ninja.tar.gz TA-Splunk_Ninja/
   ```
2. In Splunk Web, go to **Settings > Manage Apps > Install app from file**.
3. Upload `TA-Splunk_Ninja.tar.gz` and click **Upload**.
4. Splunk will prompt to restart — click **Restart Later** if you want to use the reload approach instead (see Option A for the reload command).

---

## Configuration

### 1. Create the `ml_analytics` Index

The Feedback Review search queries `index=ml_analytics`. The gateway also writes findings there via HEC. Create the index before enabling the searches.

**Splunk Web:**

1. Go to **Settings > Indexes > New Index**.
2. Set **Index Name** to `ml_analytics`.
3. Leave all other settings at their defaults unless you have retention requirements.
4. Click **Save**.

**CLI (on the Splunk server):**

```bash
sudo -u splunk /opt/splunk/bin/splunk add index ml_analytics
```

> Note: Index creation requires a full Splunk restart to take effect (it modifies `indexes.conf`). Plan accordingly.

---

### 2. Create an HEC Token

The gateway uses HEC to write findings back to Splunk. Configure this on the Splunk side so the gateway has somewhere to send data.

**Splunk Web:**

1. Go to **Settings > Data Inputs > HTTP Event Collector > New Token**.
2. Set:
   - **Name**: `ninja-ml-gateway`
   - **Source type**: Leave blank (the gateway sets its own sourcetypes, e.g. `ninja:drift:finding`)
   - **Index**: `ml_analytics` (set as the allowed and default index)
3. Complete the wizard and copy the generated token value.
4. Give the token to the gateway operator — it goes into the gateway's configuration, not this TA.

**Verify HEC is enabled** (it's disabled by default on new installs):

```bash
curl -sk -u "$SPLUNK_USERNAME:$SPLUNK_PASSWORD" \
  https://localhost:8089/services/data/inputs/http/http \
  -d disabled=0 -X POST
```

---

### 3. Configure the Gateway URL

The default gateway URL is `https://agent-gateway:8443`. If your gateway runs at a different address, update the default in `default/alert_actions.conf`:

```ini
[ninja_ml_gateway]
param.gateway_url = https://YOUR-GATEWAY-HOST:8443
```

Edit the file at `/opt/splunk/etc/apps/TA-Splunk_Ninja/default/alert_actions.conf`, then reload alert actions:

```bash
curl -sk -u "$SPLUNK_USERNAME:$SPLUNK_PASSWORD" \
  https://localhost:8089/services/apps/local/_reload -X POST
```

Alternatively, override the URL per saved search — each search can specify its own `gateway_url` parameter (see [Alert Action Parameters](#alert-action-parameters) below).

**Bearer Token Authentication:**

If the gateway requires a bearer token, set it one of two ways:

1. **Per saved search** — add `action.ninja_ml_gateway.param.gateway_token = <token>` to the saved search stanza in `savedsearches.conf` or via Splunk Web when editing the alert action.

2. **Environment variable** — set `GATEWAY_TOKEN` in Splunk's environment (e.g. `/opt/splunk/etc/splunk-launch.conf` or a systemd override). The alert action script reads it from `os.environ` if the `gateway_token` parameter is not set.

> The token is sent as an `Authorization: Bearer <token>` header on every POST to the gateway.

---

### 4. KV Store Collections

The four KV Store collections are defined in `collections.conf` and `transforms.conf`. Splunk creates them automatically when the app loads — no manual steps required.

To verify the collections were created:

```bash
curl -sk -u "$SPLUNK_USERNAME:$SPLUNK_PASSWORD" \
  https://localhost:8089/servicesNS/nobody/TA-Splunk_Ninja/storage/collections/config \
  -d output_mode=json \
  | python3 -c "import json,sys; [print(e['name']) for e in json.load(sys.stdin)['entry']]"
```

You should see all four collections listed:
- `ninja_ml_baselines`
- `ninja_ml_watch_config`
- `ninja_ml_models`
- `ninja_ml_findings`

---

### 5. Enable Saved Searches

All six searches ship with `disabled = 1`. Enable only the searches that match data you actually have indexed — enabling them all on a system without the Authentication datamodel will produce empty results and unnecessary gateway calls.

**Splunk Web:**

1. Go to **Settings > Searches, Reports, and Alerts**.
2. Set the app filter to **Splunk Ninja ML**.
3. Find the search you want to enable and click **Edit > Enable**.

**CLI:**

```bash
# Enable a specific search
curl -sk -u "$SPLUNK_USERNAME:$SPLUNK_PASSWORD" \
  https://localhost:8089/servicesNS/nobody/TA-Splunk_Ninja/saved/searches/Ninja%20ML%20-%20Auth%20Failure%20Drift \
  -d disabled=0 -X POST

# List all searches in this app with their disabled status
curl -sk -u "$SPLUNK_USERNAME:$SPLUNK_PASSWORD" \
  "https://localhost:8089/servicesNS/nobody/TA-Splunk_Ninja/saved/searches?output_mode=json&count=20" \
  | python3 -c "
import json,sys
data = json.load(sys.stdin)
for e in data['entry']:
    print(e['name'], '- disabled:', e['content']['disabled'])
"
```

**Which searches to enable first:**

- Start with **Auth Failure Drift** and **Error Rate Drift** — these query `_audit` and `_internal`, which exist on every Splunk deployment.
- Enable **Search Volume Monitor** if you want to track search activity patterns.
- Enable **Data Quality Check** to monitor schema drift in `_internal`.
- Enable **Entity Risk Score Update** only if the **Authentication** datamodel is accelerated in your environment.
- Enable **Feedback Review** only after the gateway has been running for a while and `ml_analytics` has data.

---

## Using the Alert Action

### Adding to Your Own Saved Searches

Any saved search can use the `Send to Ninja ML Gateway` action — it doesn't have to be one of the pre-built searches.

**Splunk Web:**

1. Go to **Settings > Searches, Reports, and Alerts**.
2. Find your saved search and click **Edit > Edit Alert**.
3. Under **Trigger Actions**, click **Add Actions** and select **Send to Ninja ML Gateway**.
4. Set the parameters:
   - **Module** — which gateway module should process this data (`drift`, `data_quality`, `ml_lifecycle`, `es`, or `feedback`)
   - **Severity Threshold** — minimum severity the gateway should report back (`info`, `low`, `medium`, `high`, `critical`)
   - **Gateway URL** — override the default if this search should go to a different gateway instance
5. Save.

**`savedsearches.conf` (direct config):**

```ini
[My Custom Error Search]
search = index=my_app_index level=ERROR | stats count by error_type
cron_schedule = */10 * * * *
dispatch.earliest_time = -10m
dispatch.latest_time = now
is_scheduled = 1
disabled = 0
action.ninja_ml_gateway = 1
action.ninja_ml_gateway.param.module = drift
action.ninja_ml_gateway.param.severity_threshold = high
action.ninja_ml_gateway.param.gateway_url = https://agent-gateway:8443
```

---

### Alert Action Parameters

| Parameter | Default | Description |
|---|---|---|
| `gateway_url` | `https://agent-gateway:8443` | Full URL of the Ninja ML Agent Gateway. Include the port. Do not include a trailing slash or path — the script appends `/hooks/alert` automatically. |
| `module` | `drift` | Gateway module to invoke. Options: `drift` (statistical drift detection), `data_quality` (schema/field health), `ml_lifecycle` (model training and promotion), `es` (Enterprise Security risk scoring), `feedback` (review and respond to existing findings). |
| `severity_threshold` | `medium` | Minimum finding severity the gateway should surface. Results below this threshold are processed but not written back as findings. Options (ascending): `info`, `low`, `medium`, `high`, `critical`. |
| `gateway_token` | _(empty)_ | Bearer token for gateway authentication. Optional if the gateway is open or if `GATEWAY_TOKEN` env var is set on the Splunk server. |

---

### What Gets Sent to the Gateway

Each POST to `/hooks/alert` contains a JSON payload with:

```json
{
  "module": "drift",
  "report_id": "auth_failure_drift",
  "search_name": "Ninja ML - Auth Failure Drift",
  "app": "TA-Splunk_Ninja",
  "results": [ { "src": "10.0.0.1", "user": "admin", "count": "42" }, ... ],
  "metadata": {
    "sid": "scheduler__admin__...",
    "earliest_time": "1743000000",
    "latest_time": "1743001800",
    "result_count": 12,
    "server_host": "splunk.example.com"
  },
  "params": {
    "severity_threshold": "medium"
  }
}
```

The `report_id` is derived from the search name: lowercase, spaces and hyphens replaced with underscores, `ninja_ml_` prefix stripped.

---

### Testing the Alert Action

**Run a search manually and trigger the action:**

1. In Splunk Web, open the saved search.
2. Click **Run** to execute it immediately (outside the schedule).
3. After the search completes, go to **Activity > Triggered Alerts** to see if the action fired.

**Check whether the POST reached the gateway:**

```bash
# On the gateway host — tail the gateway log
journalctl -u ninja-agent-gateway -f

# Or check the gateway health endpoint
curl -sk https://agent-gateway:8443/health
```

**Check Splunk's alert action execution log:**

```
index=_internal sourcetype=splunkd component=sendmodalert action=ninja_ml_gateway
| table _time, search_name, status, message
```

**Simulate the alert action from the command line** (useful for debugging the script directly):

```bash
echo '{"configuration":{"gateway_url":"https://agent-gateway:8443","module":"drift","severity_threshold":"medium"},"search_name":"test","app":"TA-Splunk_Ninja","results_file":"","sid":"test123","server_host":"splunk"}' \
  | /opt/splunk/bin/python3 /opt/splunk/etc/apps/TA-Splunk_Ninja/bin/ninja_ml_alert.py
```

---

## KV Store Collections Reference

### `ninja_ml_baselines`

Stores statistical baselines computed by the gateway for drift comparison.

| Field | Description |
|---|---|
| `_key` | Unique key (typically `report_id`) |
| `report_id` | Matches the `report_id` in the gateway payload |
| `updated_at` | ISO timestamp of last baseline update |
| `window_days` | Number of days used to compute the baseline |
| `sample_count` | Number of data points in the baseline |
| `field_profiles` | JSON blob of per-field statistics |
| `schema_hash` | Hash of the field schema at baseline time |

### `ninja_ml_watch_config`

Per-search configuration that controls how the gateway processes each report.

| Field | Description |
|---|---|
| `_key` | Unique key |
| `search_name` | Splunk saved search name |
| `app` | Splunk app context |
| `module` | Gateway module assigned to this search |
| `created_at` | When this watch config was created |
| `created_by` | User who created it |
| `enabled` | Whether the gateway is actively processing this search |
| `thresholds` | JSON blob of module-specific threshold overrides |
| `focus_fields` | JSON array of fields the module should prioritize |
| `baseline_window` | Override for the baseline window in days |

### `ninja_ml_models`

Model registry for the `ml_lifecycle` module.

| Field | Description |
|---|---|
| `_key` | Unique key |
| `name` | Model name |
| `version` | Version string |
| `champion` | `true` if this is the currently deployed champion model |
| `model_type` | Algorithm or model family (e.g., `isolation_forest`, `zscore`) |
| `training_data` | Description or reference to the training dataset |
| `trained_at` | ISO timestamp of training completion |
| `accuracy` | Evaluation metric score |
| `features` | JSON array of input feature names |
| `artifact_path` | Path or URI to the serialized model artifact |
| `status` | Lifecycle state (`training`, `staging`, `champion`, `retired`) |

### `ninja_ml_findings`

Log of all findings produced by the gateway, written back via HEC and also stored here for dashboarding.

| Field | Description |
|---|---|
| `_key` | Unique key |
| `module` | Gateway module that produced this finding |
| `report_id` | Source report that triggered the finding |
| `timestamp` | ISO timestamp of the finding |
| `severity` | `info`, `low`, `medium`, `high`, or `critical` |
| `type` | Finding type (e.g., `drift_detected`, `schema_change`, `anomaly`) |
| `field` | Field or metric the finding relates to |
| `summary` | Human-readable one-line description |
| `evidence` | JSON blob of supporting data (values, deltas, thresholds) |
| `recommendation` | Suggested remediation action |
| `status` | `open`, `acknowledged`, or `resolved` |

---

## Troubleshooting

### Gateway Unreachable

**Symptom:** Alert action fires but nothing appears in the gateway log. Splunk logs show a connection error.

**Check:**

```bash
# From the Splunk search head, verify network connectivity
curl -sk https://agent-gateway:8443/health

# Check Splunk's alert action log for the specific error
index=_internal sourcetype=splunkd component=sendmodalert action=ninja_ml_gateway status=failure
| table _time, message
| head 20
```

**Fix:** Verify the gateway URL in `alert_actions.conf` is correct and that the Splunk server can reach the gateway host on the configured port. Check firewall rules if connectivity fails.

---

### HEC Token Errors

**Symptom:** The gateway receives data and processes it, but findings don't appear in `index=ml_analytics`.

**Check:**

```bash
# Look for HEC errors on the Splunk side
index=_internal sourcetype=splunkd component=HttpInputDataHandler
| table _time, message
| head 20

# Verify HEC is enabled
curl -sk -u "$SPLUNK_USERNAME:$SPLUNK_PASSWORD" \
  https://localhost:8089/services/data/inputs/http/http \
  -d output_mode=json | python3 -c "import json,sys; print(json.load(sys.stdin)['entry'][0]['content']['disabled'])"
```

**Fix:** Confirm the HEC token given to the gateway is valid, is not disabled, and has `ml_analytics` in its allowed indexes list.

---

### KV Store Collections Not Created

**Symptom:** Errors like `unknown lookup table` or dashboards that query KV Store return no results.

**Check:**

```bash
curl -sk -u "$SPLUNK_USERNAME:$SPLUNK_PASSWORD" \
  "https://localhost:8089/servicesNS/nobody/TA-Splunk_Ninja/storage/collections/config?output_mode=json&count=10" \
  | python3 -c "import json,sys; [print(e['name']) for e in json.load(sys.stdin)['entry']]"
```

**Fix:** If the collections are missing, the app may not have loaded correctly. Try restarting Splunk once:

```bash
sudo /opt/splunk/bin/splunk restart
```

KV Store collections are created at app load time. If you see them listed but they appear empty, that is expected — they populate as the gateway processes data.

---

### Alert Action Not Appearing

**Symptom:** When editing a saved search, `Send to Ninja ML Gateway` does not appear in the Add Actions dropdown.

**Check:**

```bash
# Verify the TA is installed and enabled
curl -sk -u "$SPLUNK_USERNAME:$SPLUNK_PASSWORD" \
  https://localhost:8089/services/apps/local/TA-Splunk_Ninja \
  -d output_mode=json \
  | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['entry'][0]['content']['disabled'])"
```

**Fix:** If the app is disabled, enable it:

```bash
curl -sk -u "$SPLUNK_USERNAME:$SPLUNK_PASSWORD" \
  https://localhost:8089/services/apps/local/TA-Splunk_Ninja \
  -d disabled=0 -X POST
```

Also verify the `metadata/default.meta` permissions — the alert action is exported as `system` scope, so it should be visible across all apps. If it still doesn't appear, a Splunk restart may be required.

---

### Saved Searches Not Firing

**Symptom:** A search is enabled and scheduled, but the action never triggers.

**Check:**

```bash
# Confirm the search is enabled and has the action enabled
curl -sk -u "$SPLUNK_USERNAME:$SPLUNK_PASSWORD" \
  "https://localhost:8089/servicesNS/nobody/TA-Splunk_Ninja/saved/searches/Ninja%20ML%20-%20Auth%20Failure%20Drift?output_mode=json" \
  | python3 -c "
import json,sys
e = json.load(sys.stdin)['entry'][0]['content']
print('disabled:', e['disabled'])
print('is_scheduled:', e.get('is_scheduled'))
print('action.ninja_ml_gateway:', e.get('action.ninja_ml_gateway'))
"

# Check scheduler activity
index=_internal sourcetype=scheduler savedsearch_name="Ninja ML*"
| table _time, savedsearch_name, status, elapsed
| head 20
```

**Fix:** If `action.ninja_ml_gateway` is `0` or missing, re-add the alert action via Splunk Web. If `disabled` is `true`, re-enable the search. If the scheduler shows `skipped` status, the search may be running longer than its window — widen the cron schedule or reduce the search time range.

---

### Checking Alert Action Logs

All alert action execution details are in `_internal`:

```spl
index=_internal sourcetype=splunkd component=sendmodalert
| search action=ninja_ml_gateway
| table _time, search_name, status, message, sid
| sort -_time
```

Python-level exceptions from `ninja_ml_alert.py` also land here under `component=sendmodalert`.

### Gateway Health Endpoint

```bash
curl -sk https://agent-gateway:8443/health | python3 -m json.tool
```

A healthy response looks like `{"status": "ok", "modules": ["drift", "data_quality", ...]}`.

---

## Uninstalling

1. Disable all pre-built saved searches first (to stop gateway traffic):

   ```bash
   for search in "Auth Failure Drift" "Search Volume Monitor" "Error Rate Drift" \
       "Data Quality Check - Internal" "Entity Risk Score Update" "Feedback Review"; do
     curl -sk -u "$SPLUNK_USERNAME:$SPLUNK_PASSWORD" \
       "https://localhost:8089/servicesNS/nobody/TA-Splunk_Ninja/saved/searches/Ninja%20ML%20-%20${search// /%20}" \
       -d disabled=1 -X POST
   done
   ```

2. Remove the app from the filesystem:

   ```bash
   sudo rm -rf /opt/splunk/etc/apps/TA-Splunk_Ninja
   ```

3. Restart Splunk to clean up KV Store collections and deregister the alert action:

   ```bash
   sudo /opt/splunk/bin/splunk restart
   ```

4. Optionally delete the `ml_analytics` index if it's no longer needed:

   **Splunk Web:** Settings > Indexes > ml_analytics > Delete.

   > Index deletion is permanent and immediate. Back up any findings data before proceeding.

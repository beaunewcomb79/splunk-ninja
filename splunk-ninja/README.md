# Splunk Ninja

ML Analytics, Dashboards, and Data Operations for Splunk.

This is the **Search Head app** — the main user-facing component. It provides dashboards, saved searches, alert actions, and KV Store collections for the Ninja ML Agent Gateway pipeline.

Two companion apps handle indexer-tier and HEC-tier concerns:

| App | Package ID | Deploy To | Purpose |
|-----|-----------|-----------|---------|
| `splunk-ninja` | `splunk_ninja` | Search Heads | Dashboards, saved searches, alert actions, KV Store, search-time props |
| `ta_splunk_ninja_idx` | `ta_splunk_ninja_idx` | Indexers | Index definition (`ml_analytics`), index-time props |
| `ta_splunk_ninja_hwf` | `ta_splunk_ninja_hwf` | HWF / HEC receiver | HEC input, parsing props |

## Deployment

### 1. Indexer tier — `ta_splunk_ninja_idx`

Deploy first. Creates the `ml_analytics` index (10 GB, 90-day retention).

```bash
# Copy to indexer(s)
tar czf ta_splunk_ninja_idx.tgz ta_splunk_ninja_idx/
# Transfer to each indexer, then:
tar xzf ta_splunk_ninja_idx.tgz -C /opt/splunk/etc/apps/

# Restart required (indexes.conf change)
/opt/splunk/bin/splunk restart
```

On a clustered deployment, push via the Cluster Manager:

```bash
tar xzf ta_splunk_ninja_idx.tgz -C /opt/splunk/etc/manager-apps/
/opt/splunk/bin/splunk apply cluster-bundle
```

### 2. HEC tier — `ta_splunk_ninja_hwf`

Deploy to the Heavy Forwarder or standalone instance that receives HEC events from the Agent Gateway.

```bash
tar czf ta_splunk_ninja_hwf.tgz ta_splunk_ninja_hwf/
# Transfer, then:
tar xzf ta_splunk_ninja_hwf.tgz -C /opt/splunk/etc/apps/
```

Configure the real HEC token in `local/inputs.conf`:

```ini
[http://ninja_ml_gateway]
disabled = false
token = <your-actual-HEC-token>
```

```bash
# Restart required (inputs.conf change)
/opt/splunk/bin/splunk restart
```

### 3. Search Head — `splunk-ninja`

Deploy last, after the index exists and HEC is configured.

```bash
tar czf splunk-ninja.tgz splunk-ninja/
# Transfer, then:
tar xzf splunk-ninja.tgz -C /opt/splunk/etc/apps/

# Reload (no restart needed — search-time configs only)
curl -sk -u admin:changeme \
  https://localhost:8089/services/apps/local/_reload -X POST
curl -sk -u admin:changeme \
  https://localhost:8089/servicesNS/nobody/splunk_ninja/data/ui/views/_reload -X POST
curl -sk -u admin:changeme \
  https://localhost:8089/servicesNS/nobody/splunk_ninja/data/ui/nav/_reload -X POST
```

On a Search Head Cluster, use the deployer:

```bash
tar xzf splunk-ninja.tgz -C /opt/splunk/etc/shcluster/apps/
/opt/splunk/bin/splunk apply shcluster-bundle -target https://<shc-member>:8089
```

## Post-deployment setup

### Configure a gateway connection

```bash
# Add connection to KV Store
curl -k -u admin:changeme \
  https://localhost:8089/servicesNS/nobody/splunk_ninja/storage/collections/data/ninja_gateway_connections \
  -H "Content-Type: application/json" \
  -d '{
    "name": "default",
    "gateway_url": "https://gateway-host:8443",
    "verify_ssl": "false",
    "timeout": "30",
    "hec_url": "https://localhost:8088",
    "hec_index": "ml_analytics",
    "hec_verify_ssl": "false",
    "is_default": "true"
  }'

# Store gateway auth token
curl -k -u admin:changeme \
  https://localhost:8089/servicesNS/nobody/splunk_ninja/storage/passwords \
  -d name=default -d realm=splunk_ninja -d password=YOUR_GATEWAY_TOKEN

# Store HEC token (for the return path)
curl -k -u admin:changeme \
  https://localhost:8089/servicesNS/nobody/splunk_ninja/storage/passwords \
  -d name=default_hec -d realm=splunk_ninja -d password=YOUR_HEC_TOKEN
```

### Enable saved searches

All saved searches ship disabled. Enable them from the UI (Settings > Searches, Reports, and Alerts) or via REST:

```bash
curl -k -u admin:changeme \
  https://localhost:8089/servicesNS/nobody/splunk_ninja/saved/searches/Ninja%20ML%20-%20Auth%20Failure%20Drift \
  -d disabled=0
```

## What's included

### Views
- **ML Data Monitoring** — Main monitoring dashboard (default view)
- **Dashboard Builder** — Info page for the Claude Code dashboard pipeline
- **Configuration** — Manage gateway connections and credentials
- **Status** — Gateway health, findings, and alert action activity

### Saved searches
- Auth Failure Drift (30m)
- Search Volume Monitor (15m)
- Error Rate Drift (1h)
- Data Quality Check (6h)
- Entity Risk Score Update (1h)
- Feedback Review (1h)

### Alert action
- **Send to Ninja ML Gateway** — Forwards search results to the Agent Gateway via webhook

### KV Store collections
- `ninja_ml_baselines` — Drift detection baselines
- `ninja_ml_watch_config` — Monitor configuration
- `ninja_ml_models` — ML model registry
- `ninja_ml_findings` — Finding records
- `ninja_gateway_connections` — Gateway connection settings

### Sourcetypes (search-time)
All `ninja:*` sourcetypes with JSON KV extraction, categorized under "Splunk Ninja".

## Migration from TA-Splunk_Ninja

This app replaces the original `TA-Splunk_Ninja`. Key changes:

- Package ID: `TA-Splunk_Ninja` -> `splunk_ninja`
- KV Store app context: `TA-Splunk_Ninja` -> `splunk_ninja`
- Credential realm: `TA-Splunk_Ninja` -> `splunk_ninja`
- Index definition moved to `ta_splunk_ninja_idx` (indexer tier)
- HEC input moved to `ta_splunk_ninja_hwf` (HWF tier)
- Search-time and index-time props are now separated across tiers

After deploying the new apps, re-create any KV Store records and stored credentials under the new `splunk_ninja` app context. The old `TA-Splunk_Ninja` app can be removed once migration is verified.

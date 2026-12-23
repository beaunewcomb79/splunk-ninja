# Splunk Ninja

ML Analytics, Dashboards, and Data Operations for Splunk.

This is the **Search Head app** — the main user-facing component. It provides dashboards, saved searches, alert actions, and KV Store collections for the Ninja ML Agent Gateway pipeline.

Two companion apps handle indexer-tier and HEC-tier concerns:

| App | Package ID | Deploy To | Purpose |
|-----|-----------|-----------|---------|
| `Splunk_Ninja` | `Splunk_Ninja` | Search Heads | Dashboards, saved searches, alert actions, KV Store, search-time props |
| `TA-Splunk_Ninja_idx` | `TA-Splunk_Ninja_idx` | Indexers | Index definition (`ml_analytics`), index-time props |
| `TA-Splunk_Ninja_hwf` | `TA-Splunk_Ninja_hwf` | HWF / HEC receiver | HEC input, parsing props |

## Deployment

### 1. Indexer tier — `TA-Splunk_Ninja_idx`

Deploy first. Creates the `ml_analytics` index (10 GB, 90-day retention).

```bash
# Copy to indexer(s)
tar czf TA-Splunk_Ninja_idx.tgz TA-Splunk_Ninja_idx/
# Transfer to each indexer, then:
tar xzf TA-Splunk_Ninja_idx.tgz -C /opt/splunk/etc/apps/

# Restart required (indexes.conf change)
/opt/splunk/bin/splunk restart
```

On a clustered deployment, push via the Cluster Manager:

```bash
tar xzf TA-Splunk_Ninja_idx.tgz -C /opt/splunk/etc/manager-apps/
/opt/splunk/bin/splunk apply cluster-bundle
```

### 2. HEC tier — `TA-Splunk_Ninja_hwf`

Deploy to the Heavy Forwarder or standalone instance that receives HEC events from the Agent Gateway.

```bash
tar czf TA-Splunk_Ninja_hwf.tgz TA-Splunk_Ninja_hwf/
# Transfer, then:
tar xzf TA-Splunk_Ninja_hwf.tgz -C /opt/splunk/etc/apps/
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

### 3. Search Head — `Splunk_Ninja`

Deploy last, after the index exists and HEC is configured.

```bash
tar czf Splunk_Ninja.tgz Splunk_Ninja/
# Transfer, then:
tar xzf Splunk_Ninja.tgz -C /opt/splunk/etc/apps/

# Reload (no restart needed — search-time configs only)
curl -sk -u admin:changeme \
  https://localhost:8089/services/apps/local/_reload -X POST
curl -sk -u admin:changeme \
  https://localhost:8089/servicesNS/nobody/Splunk_Ninja/data/ui/views/_reload -X POST
curl -sk -u admin:changeme \
  https://localhost:8089/servicesNS/nobody/Splunk_Ninja/data/ui/nav/_reload -X POST
```

On a Search Head Cluster, use the deployer:

```bash
tar xzf Splunk_Ninja.tgz -C /opt/splunk/etc/shcluster/apps/
/opt/splunk/bin/splunk apply shcluster-bundle -target https://<shc-member>:8089
```

## Post-deployment setup

### Configure a gateway connection

```bash
# Add connection to KV Store
curl -k -u admin:changeme \
  https://localhost:8089/servicesNS/nobody/Splunk_Ninja/storage/collections/data/ninja_gateway_connections \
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
  https://localhost:8089/servicesNS/nobody/Splunk_Ninja/storage/passwords \
  -d name=default -d realm=Splunk_Ninja -d password=YOUR_GATEWAY_TOKEN

# Store HEC token (for the return path)
curl -k -u admin:changeme \
  https://localhost:8089/servicesNS/nobody/Splunk_Ninja/storage/passwords \
  -d name=default_hec -d realm=Splunk_Ninja -d password=YOUR_HEC_TOKEN
```

Findings from this connection's alerts go to its `hec_url`, using its HEC token and `hec_index`:

- `hec_url` must be a base URL the gateway can reach. `localhost` means the gateway's own host or container,
  so use Splunk's hostname when they run apart.
- Without a `hec_url` or a stored HEC token, findings go to the HEC set by the gateway's `SPLUNK_*` variables.
- The gateway accepts its own Splunk HEC address, plus any host if it has a `GATEWAY_TOKEN`. Set
  `GATEWAY_HEC_ALLOWED_HOSTS` on the gateway to limit or extend that. Refused alerts get a 403, which the
  alert action logs in `index=_internal`.
- The token must be allowed to write to `hec_index`, and to `risk` if you use the Enterprise Security module.

### Enable saved searches

All saved searches ship disabled. Enable them from the UI (Settings > Searches, Reports, and Alerts) or via REST:

```bash
curl -k -u admin:changeme \
  https://localhost:8089/servicesNS/nobody/Splunk_Ninja/saved/searches/Ninja%20ML%20-%20Auth%20Failure%20Drift \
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

## Sourcetypes (search-time)
All `ninja:*` sourcetypes with JSON KV extraction, categorized under "Splunk Ninja".

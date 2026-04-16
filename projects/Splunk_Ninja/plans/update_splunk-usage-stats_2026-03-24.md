# Update: Splunk Usage Stats v3

**Source:** `apps/Operations/dashboards/splunk-usage-stats-v3.json`
**Date:** 2026-03-24
**Theme:** Splunk Classic (`themes/splunk-classic.json`)

## Changes

### Overview

- **Remove** Total Events panel (viz_kpiTotalEvents, ds_kpiTotalEvents)
- **Move** Failed Logins to end of KPI row (rightmost position)
- **Failed Logins**: Set static black background (#000000), dynamically change only the single value text color (majorColor via rangeValue — green when 0, red when > 0)
- **User Activity Summary**: Show top 10 users by total_activity. Display only `user` and `total_activity` columns
- **NEW PANEL**: "Top 10 Dashboards" — table showing top 10 dashboards accessed, placed to the right of User Activity Summary
- **NEW PANEL**: "Top 10 Saved Searches" — table showing top 10 saved searches accessed via the REST API (consumers pulling data), placed to the right of Top 10 Dashboards

### Authentication

- **All single value panels** (Successful Logins, Failed Logins, Failure Rate): Set static black background (#000000). Only dynamically change the main value text color (majorColor).

### API Access

- **Top API Resources**: Make more specific — instead of showing base endpoints (services, servicesNS), show what specific saved searches or ad-hoc searches were accessed by API consumers. Extract the actual resource being accessed from the full URI path.
- **API Access Log**: Set column widths based on the length of typical values (narrow for method/status, wider for uri_path)

### Searches

- **Recent Searches**: The `savedsearch_name` field appears to reference a data source, not a saved search. Fix the query to show actual search content — show user, app, search_type, and the actual search string or saved search name being executed.

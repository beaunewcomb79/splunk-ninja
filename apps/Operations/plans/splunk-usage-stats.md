# Splunk Usage Stats

Security-focused Splunk usage analytics dashboard. Shows who is doing what across the platform — authentication, API access, dashboard views, and search activity — with user and app breakdowns.

**App:** Operations
**Layout:** Absolute (1920x1080)
**Theme:** Splunk Slate

## Global Inputs

- **Time Range** — default last 7 days
- **User** — dynamic dropdown from audit trail users, with "All" option
- **App** — dynamic dropdown from installed apps, with "All" option

All panels filter by the selected user and app.

## Tabs

### Overview

- KPI: Total Events
- KPI: Unique Users
- KPI: Login Attempts
- KPI: Failed Logins — alarming background when > 0
- KPI: API Calls
- Area chart: Activity over time by category (auth, search, config change, etc.) — stacked
- Pie chart: Activity breakdown by user (top 10)
- Table: Top users ranked by total activity count and distinct action types

### Authentication

- KPI: Successful Logins — positive/green
- KPI: Failed Logins — alarming background when > 0
- KPI: Failure Rate % — 3-tier thresholds (< 10% healthy, 10-25% warning, > 25% critical)
- Column chart: Login attempts over time — series colored by succeeded vs failed
- Pie chart: Login attempts by user (top 10)
- Table: Login event detail with timestamp, user, and success/failure status

### API

- Filter: HTTP Method (All / GET / POST / DELETE)
- Filter: HTTP Status (All / 200 / 201 / 204 / 404)
- KPI: Total API Calls
- KPI: Unique Endpoints
- KPI: Avg Response Time (ms) — 3-tier thresholds (< 100ms healthy, 100-500ms warning, > 500ms critical)
- Column chart: Top API resources extracted from URI paths (top 15)
- Area chart: API calls over time by HTTP method — stacked
- Table: API request detail with user, method, path, status, bytes, response time

### Dashboards

- KPI: Total Dashboard Views
- KPI: Unique Dashboards Accessed
- Column chart: Top viewed dashboards (top 15)
- Pie chart: Dashboard views by user (top 10)
- Table: User access detail showing view count, dashboards visited, and unique dashboard count per user

### Searches

- Filter: Search Type (All / ad-hoc / scheduled)
- KPI: Total Searches
- KPI: Avg Scheduled Search Duration (sec) — 3-tier thresholds (< 30s healthy, 30-120s warning, > 120s critical)
- Pie chart: Searches by type (ad-hoc vs scheduled) — donut
- Area chart: Search activity over time by type — stacked
- Column chart: Top saved search names from scheduler (top 15)
- Table: Recent searches with user, app, search text, and search type

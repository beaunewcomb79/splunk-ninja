# Log Level & Component Monitor v5

Monitor Splunk internal log activity by log level and component with interactive filtering.
v5: Full pipeline — Builder → Optimizer → Viz Tuner → Theme Builder.

**App:** Operations
**Layout:** grid
**Theme:** Splunk Slate

## Global Inputs

- **Time Range** — default last 24 hours
- **Log Level** — dropdown: All, INFO, WARN, ERROR, DEBUG, FATAL
- **Component** — dropdown: populated from splunkd data (top components by count)

## Panels

### Top Row (KPIs)

- **single value**: Event Count — total count of splunkd events matching current filters; no threshold
- **single value**: Error Count — count of ERROR + FATAL log_level events; threshold: green <10, amber 10–50, red >50

### Main Row (Charts)

- **area chart**: Events by Log Level — timechart count by log_level, stacked100, filtered by component dropdown
- **area chart**: Events by Component — timechart count by component, stacked100, filtered by log_level dropdown

## Data

- **Index:** _internal
- **Sourcetype:** splunkd
- **Key fields:** log_level, component

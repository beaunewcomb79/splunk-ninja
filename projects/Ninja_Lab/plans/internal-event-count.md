# Internal Event Count

Simple dashboard showing the count of events in _internal using tstats for the past 24 hours.

**App:** Ninja_Lab
**Layout:** absolute
**Theme:** Splunk Classic

## Global Inputs

- **Time Range** — default last 24 hours

## Panels

- single value: Total Event Count — total count of events via tstats
- area chart: Events Over Time — event count over time by sourcetype using tstats with timechart
- table: Top Sourcetypes — top sourcetypes by event count

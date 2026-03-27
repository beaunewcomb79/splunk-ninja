Pull field summary for a specific Splunk index and sourcetype: $ARGUMENTS

## Parse Arguments

- **index** (required): The Splunk index name (e.g., `_internal`, `main`)
- **sourcetype** (required): The sourcetype (e.g., `splunkd`, `access_combined`)

Example: `/sys:meta:fields _internal splunkd`

If either argument is missing, list available indexes from `instance/indexes.md` (if it exists)
and ask the user which index+sourcetype to pull.

## What this does

Runs a fieldsummary query and writes a cached field reference to
`instance/fields/<index>_<sourcetype>.md`. Agents read this when building dashboards
that target this index+sourcetype.

Refresh threshold: 12 hours.

## Steps

### Step 1: Check freshness

```bash
python3 -c "
import os, datetime
f = 'instance/fields/<INDEX>_<SOURCETYPE>.md'
if os.path.exists(f):
    age = datetime.datetime.now() - datetime.datetime.fromtimestamp(os.path.getmtime(f))
    print('fresh' if age.total_seconds() < 43200 else 'stale')
else:
    print('missing')
"
```

Skip if fresh unless `--force` passed.

### Step 2: Run fieldsummary

```spl
index=<INDEX> sourcetype=<SOURCETYPE> | head 10000 | fieldsummary | where count > 10 | sort -count | table field count distinct_count is_exact values
```

Use `earliest_time: "-24h"` for recency. Use `row_limit: 100`.

### Step 3: Run sample event

Pull one sample event to show field values in context:

```spl
index=<INDEX> sourcetype=<SOURCETYPE> | head 1 | fields - _raw | transpose
```

### Step 4: Write instance/fields/<index>_<sourcetype>.md

```markdown
# Fields: <INDEX> / <sourcetype>
<!-- generated: <ISO timestamp> -->
Sample window: last 24h | updated: <human date>

Refresh with: `/sys:meta:fields <index> <sourcetype> --force`

## Key Fields (count > 10)

| Field | Count | Distinct Values | Sample Values |
|-------|-------|-----------------|---------------|
| log_level | 50,000 | 5 | INFO, WARN, ERROR, DEBUG, FATAL |
| component | 50,000 | 45 | Metrics, TailReader, PeriodicHealthReporter... |
| message | 50,000 | high | (free text) |
| host | 50,000 | 1 | splunk-server |

## Indexed Fields (usable with tstats)
host, source, sourcetype, index, _time, splunk_server

## Extracted Fields (search-time only, cannot use tstats)
log_level, component, message, ...

## Common Filter Patterns

```spl
index=<INDEX> sourcetype=<SOURCETYPE> log_level="ERROR"
index=<INDEX> sourcetype=<SOURCETYPE> component="<COMPONENT>"
```

## Common Aggregations

```spl
| stats count by log_level
| timechart count by log_level
| stats count by component | sort -count | head 10
```
```

Save to `instance/fields/<INDEX>_<SOURCETYPE>.md` (replace `/` with `_` in names).

### Step 5: Report

Confirm the file was saved and which agents will benefit from it.

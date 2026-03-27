Pull index and sourcetype inventory from the live Splunk instance: $ARGUMENTS

## What this does

Queries the Splunk instance via MCP and writes a cached inventory of indexes and their
top sourcetypes to `instance/indexes.md`. Agents read this file instead of running
discovery MCP calls every session.

Refresh threshold: 12 hours. If the file is fresh, report and stop.

## Steps

### Step 1: Check freshness

```bash
python3 -c "
import os, datetime
f = 'instance/indexes.md'
if os.path.exists(f):
    age = datetime.datetime.now() - datetime.datetime.fromtimestamp(os.path.getmtime(f))
    print('fresh' if age.total_seconds() < 43200 else 'stale')
else:
    print('missing')
"
```

If result is `fresh`, report "instance/indexes.md is up to date (< 12h old). Run with --force to refresh." and stop.

Unless `--force` was passed in arguments.

### Step 2: Get Splunk version and instance info

Use `mcp__splunk__splunk_get_info` to get the Splunk version and build.

### Step 3: Get index list

Use `mcp__splunk__splunk_get_indexes` to list all indexes.

Filter out internal/system indexes that aren't useful for dashboard building:
`_thefishbucket`, `_telemetry`, `history`, `splunklogger`.

### Step 4: For each index, get top sourcetypes by event count

Run this query for each index (use -7d window for speed):

```spl
index=<INDEX> | stats count by sourcetype | sort -count | head 10
```

Use `mcp__splunk__splunk_run_query` with `earliest_time: "-7d"`.

### Step 5: Get event count and time range per index

Use `mcp__splunk__splunk_get_index_info` or run:

```spl
| tstats count where index=<INDEX> by index
```

### Step 6: Write instance/indexes.md

Format as:

```markdown
# Splunk Instance: Index Inventory
<!-- generated: <ISO timestamp> -->
Splunk <version> | host: localhost | updated: <human date>

Refresh with: `/sys:meta:indexes --force`

## Indexes

| Index | Top Sourcetypes | Est. Events (7d) | Notes |
|-------|-----------------|------------------|-------|
| _internal | splunkd, metrics, scheduler, ... | 1.2M | Splunk internals |
| main | access_combined, syslog | 450k | |

## Sourcetypes by Index

### _internal
| Sourcetype | Count (7d) | % of index |
|------------|------------|------------|
| splunkd | 850,000 | 72% |
| metrics | 250,000 | 21% |
| scheduler | 80,000 | 7% |
...
```

Save to `instance/indexes.md`.

### Step 7: Report

Tell the user what was saved and suggest next steps:
- "Run `/sys:meta:fields _internal splunkd` to cache field details for a specific sourcetype"
- "Run `/sys:meta:all` to cache fields for all top sourcetypes automatically"

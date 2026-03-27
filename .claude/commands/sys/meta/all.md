Cache all Splunk instance metadata (apps, indexes, and top sourcetype fields): $ARGUMENTS

## What this does

Orchestrates all `sys:meta` commands in sequence to fully populate the `instance/`
directory. Run this at the start of a new project or after a major Splunk configuration
change to give agents a complete picture of the live environment.

Pass `--force` to refresh everything regardless of age.

## Steps

### Step 1: Run `/sys:meta:apps`

```
/sys:meta:apps <--force if passed>
```

Caches installed app list to `instance/apps.md`.

### Step 2: Run `/sys:meta:indexes`

```
/sys:meta:indexes <--force if passed>
```

Caches index + sourcetype inventory to `instance/indexes.md`.

### Step 3: Run `/sys:meta:fields` for top sourcetypes

Read `instance/indexes.md` and extract the top 3 sourcetypes from each non-internal index.

For each one, run:
```
/sys:meta:fields <index> <sourcetype> <--force if passed>
```

This writes `instance/fields/<index>_<sourcetype>.md` for each.

Skip internal indexes (`_internal`, `_audit`, `_introspection`) unless the user explicitly
listed them — these are high-volume and usually covered by dedicated monitoring dashboards.

**Rate limiting**: run field pulls sequentially (not in parallel) to avoid overwhelming
the Splunk instance with simultaneous fieldsummary jobs.

### Step 4: Report

Show a summary table of everything cached:

```
instance/ cache populated:
  instance/apps.md           — <N> apps
  instance/indexes.md        — <N> indexes, <N> sourcetypes
  instance/fields/
    main_access_combined.md  — <N> fields
    main_syslog.md           — <N> fields
    ...

Agents will read these files instead of running discovery queries.
Refresh in 12h or run /sys:meta:all --force to update.
```

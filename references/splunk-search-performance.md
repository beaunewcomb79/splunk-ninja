# Splunk Search Performance Reference

Target: Dashboard Optimizer agent. Use this to evaluate and improve slow SPL queries.

---

## 1. Command Performance Hierarchy (fastest → slowest)

| Rank | Command | Why |
|------|---------|-----|
| 1 | `\| tstats` | Reads tsidx (bloom filter + summary) — no raw event decompression |
| 2 | `\| metadata` | Catalog scan only — returns index-level stats, zero event reads |
| 2 | `\| inputlookup` | File read from disk — no index involved |
| 3 | `\| mstats` | Metrics index is columnar/structured — fast aggregation |
| 4 | `\| stats` / `\| timechart` with `index=X sourcetype=Y` + narrow time | Bounded raw scan — Splunk can skip buckets outside the time range |
| 5 | Raw scan without sourcetype | Full index traversal — every matching bucket is read |

---

## 2. When to Suggest tstats

### tstats works on (indexed fields)
- `_time`, `host`, `source`, `sourcetype`, `index`
- Any field listed in `fields.conf` with `INDEXED = true`
- Default indexed fields vary by add-on — check `fields.conf` when uncertain

### tstats does NOT work on (search-time extractions)
- `log_level`, `component`, `status`, `user`, `action` — extracted at search time from raw text
- Anything produced by `EXTRACT-`, `REPORT-`, `EVAL-` in `props.conf`
- Calculated fields, field aliases

### Decision rule
- All filter/groupby fields are indexed → rewrite with `tstats`
- Any filter/groupby field is extracted → keep raw scan, add `sourcetype=Y` to narrow it
- Mixed: use `tstats` for the count, then `join` or `append` only if the extracted field is needed (rare — usually just add sourcetype filter)

### tstats syntax reference
```spl
| tstats count WHERE index=X sourcetype=Y BY host _time span=1h
| tstats dc(host) AS unique_hosts WHERE index=X BY sourcetype
| tstats count WHERE index=X BY host source _time span=5m
```

---

## 3. Accelerated Summary Indexes

If a search is repeatedly slow and cannot use `tstats`:
- **Recommend** a scheduled saved search that writes to a summary index via `collect`
- Consuming search then uses `index=summary_*` with narrow time windows
- Do not create summary indexes automatically — flag for the user with a comment in the data source `name` field

---

## 4. Common Patterns and Optimized Equivalents

| Slow pattern | Faster pattern | Why |
|---|---|---|
| `index=X \| stats count by host` | `\| tstats count by host where index=X` | No raw event scan |
| `index=X sourcetype=Y \| stats count` | `\| tstats count where index=X sourcetype=Y` | Same |
| `index=X \| stats count by component` | Cannot tstats (extracted field) — add `sourcetype=Y` to narrow scan | Reduces bucket reads |
| `index=X \| head 10000 \| stats ...` | Remove `head`, add time filter `earliest=-1h` | `head` does not limit scan; only time windows skip buckets |
| `index=X \| search field=value \| stats ...` | `index=X field=value \| stats ...` (move filter to search terms) | Splunk applies search terms before pipe, reducing events passed to commands |
| `index=X \| eval f=if(...) \| stats count by f` | Rewrite as `\| stats count by field` if `f` maps to an existing field | Avoid eval before stats when possible |
| `...  \| sort 0 field \| dedup field` | `... \| stats first(field) as field by field` or just `\| stats count by field` | `sort` on large result sets is expensive |

---

## 5. Time Window Guidance

- Default to `earliest=-24h` for most dashboard panels unless the user specifies otherwise
- If a query takes >3s in benchmarking (`scripts/benchmark-dashboard.py`):
  1. First: try `tstats` rewrite (if fields allow)
  2. Second: add/tighten `sourcetype=` filter
  3. Third: recommend summary index — do not just shrink the time window as a substitute for fixing the query
- Token-driven time windows (`$global_time.earliest$`) are correct — do not replace with hardcoded times

---

## 6. Quick Checklist for the Optimizer

- [ ] Does the search use `index=X` without `sourcetype=Y`? Add sourcetype if determinable.
- [ ] Does it scan raw events for only indexed fields? Rewrite with `tstats`.
- [ ] Does it use `head N` before aggregation? Remove it — add time filter instead.
- [ ] Does it sort before dedup or stats? Restructure to avoid pre-sort.
- [ ] Is the search duplicated across multiple data sources? Consolidate with base+chain.
- [ ] Is a dropdown populated by `index=X | stats count by field`? Convert to `inputlookup` (see CLAUDE.md).

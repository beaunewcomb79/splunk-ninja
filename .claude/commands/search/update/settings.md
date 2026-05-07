Update settings on an existing Splunk saved search on retailtech: $ARGUMENTS

## Parse Arguments

- **App** (required): Splunk app context the saved search lives in (e.g., `search`, `zenith`, `baymax`)
- **Search name** (required): Exact name of the saved search (quote if it contains spaces)
- **What to change** (required): Natural language description of the change (e.g., "set dispatch.max_count to 1", "disable it", "set TTL to 60 seconds")

If any argument is missing, stop and ask for it.

## Translate the Prompt to Settings

Map the user's description to `key=value` pairs. Common mappings:

| User says | Setting |
|-----------|---------|
| disable / turn off | `disabled=1` |
| enable / turn on | `disabled=0` |
| set max_count / dispatch count to N | `dispatch.max_count=N` |
| set TTL to N (seconds) | `dispatch.ttl=N` |
| set TTL to 2p | `dispatch.ttl=2p` |
| change cron to ... | `cron_schedule=...` |
| set auto_cancel to N | `dispatch.auto_cancel=N` |

For any setting not in this table, use the exact `savedsearches.conf` attribute name.

## Execute

Run the update script — it resolves the correct owner/app namespace automatically and will never create a duplicate:

```bash
python3 scripts/update-saved-search.py <APP> "<SEARCH_NAME>" key1=value1 [key2=value2 ...]
```

## Verify

The script prints before/after values and verifies each change. Report the results to the user.

## Bulk Mode

If the user provides multiple saved searches (or asks to update "all searches matching X"), loop through them one at a time using the same script. Show a summary table when done.

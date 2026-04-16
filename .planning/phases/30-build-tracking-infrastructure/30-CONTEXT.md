# Phase 30: Build Tracking Infrastructure - Context

**Gathered:** 2026-04-16
**Status:** Ready for planning
**Mode:** Auto-generated (infrastructure phase)

<domain>
## Phase Boundary

Add KV Store collection for dashboard build metadata, update collections.conf + transforms.conf, ensure gateway SSE complete event includes output_files, and implement hash-based dashboard filenames for uniqueness.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
- KV Store collection: ninja_dashboard_builds
- Fields: _key (hash_id), dashboard_name, version, theme, timestamp, project, prompt_summary, file_path, splunk_app_target
- Hash: 8-char SHA256 prefix of (dashboard_name + theme + timestamp) — goes in filename but not in UI
- Filename format: <name>--<theme>--v<N>--<hash>.json
- Gateway already passes output_files in SSE complete event — verify it works
- collections.conf + transforms.conf in Splunk_Ninja app default/ directory
- Files saved to apps_source/Splunk_Ninja/ (symlinked to /opt/splunk/etc/apps/Splunk_Ninja/)

</decisions>

<code_context>
## Existing Code Insights

- collections.conf already has ninja_gateway_connections, ninja_workflow_runs
- transforms.conf already has matching lookup definitions
- session.py complete event already includes output_files from _FILE_PATH_RE extraction
- splunk.ts has KV Store CRUD patterns (getGatewayConfig, saveGatewayConfig)

</code_context>

<specifics>
## Specific Ideas

- Add a /ui/builds GET endpoint to the gateway that reads from KV Store
- Add a /ui/builds POST endpoint for saving build metadata

</specifics>

<deferred>
## Deferred Ideas

None.

</deferred>

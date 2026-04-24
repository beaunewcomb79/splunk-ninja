# Phase 53: Invert Gateway-Splunk Connection Direction — Context

**Gathered:** 2026-04-24
**Status:** Ready for planning

<domain>
## Phase Boundary

Remove all Splunk REST proxy endpoints and filesystem operations from the gateway. The React app (running inside Splunk Web) becomes the sole authority for all Splunk interactions — deploying dashboards, reading/writing KV Store, listing apps/views, managing projects. The gateway retains only agent orchestration (run, stream, answer, cancel, interview) and introspection (config, commands, agents, health). Agent build outputs flow back to the React app via SSE for the app to deploy.

</domain>

<decisions>
## Implementation Decisions

### Architecture Direction
- **D-01:** The gateway and Splunk do NOT run on the same machine. The gateway may run on a developer laptop, in Docker, or on a separate EC2 instance. All filesystem assumptions (`/opt/splunk/etc/apps/...`, `sudo cp`, `projects/*/dashboards/`) are invalid in the general case.
- **D-02:** The React app runs inside Splunk Web and has automatic session auth via `credentials: 'include'`. This is the correct auth path for all Splunk REST operations — no SPLUNK_PASSWORD needed.
- **D-03:** The gateway must NEVER call Splunk REST API directly. No `SPLUNK_PASSWORD`, no service account, no stored credentials. All Splunk interaction happens through the React app using the logged-in user's session.

### Build Output Delivery
- **D-04:** Agent-generated dashboard JSON/XML is delivered from the gateway to the React app via SSE events. The React app receives the payload and deploys it to Splunk via REST API (`/servicesNS/nobody/{app}/data/ui/views`).
- **D-05:** This replaces `_auto_deploy_to_splunk` in `session.py` which currently does `sudo cp` to the filesystem + `views/_reload`. That function is deleted.
- **D-06:** Lookup CSV deployment at startup (`_startup_deploy_lookups`) is also removed — the gateway has no business writing to the Splunk filesystem.

### Endpoint Migration
- **D-07:** All 9 REST proxy endpoints are removed from the gateway: `/ui/deploy`, `/ui/sync`, `/ui/builds` (GET/POST/DELETE), `/ui/history`, `/ui/apps`, `/ui/apps/{app}/views`, `/ui/import-dashboard`, `/ui/projects`.
- **D-08:** The React app calls Splunk REST directly for these operations using the existing `credentials: 'include'` pattern already used in `lib/splunk.ts` for KV Store config and current-user.
- **D-09:** The `SPLUNK_PASSWORD` and `SPLUNK_HEC_TOKEN` fields in `SplunkConfig` become dead config — can be removed or left as empty-default optional fields for ML module backward compatibility.

### KV Store Write Guard
- **D-10:** The `save_build` read-modify-write guard (preserving `created_at`) moves to the React app. The frontend must implement the same pattern: read existing record, preserve `created_at` if present, write back with `updated_at` bumped.
- **D-11:** The hash-based collision check (409 on identity mismatch from Phase 48) also moves to the React app.

### What Stays in the Gateway
- **D-12:** Agent orchestration: `/ui/run`, `/ui/stream/{session_id}`, `/ui/answer/{session_id}`, `/ui/cancel/{session_id}`
- **D-13:** Interview: `/ui/interview`
- **D-14:** Introspection: `/ui/config`, `/ui/commands`, `/ui/agents`, `/ui/health`, `/ui/themes`, `/ui/context`

### Claude's Discretion
- Migration can be done incrementally or all at once — planner decides based on risk assessment
- SSE event format for delivering build output (field names, chunking for large payloads) — planner/researcher decides
- Whether `SplunkConfig` is fully removed or kept as optional for ML modules — planner decides

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Gateway REST Proxy Code (to be removed/refactored)
- `agent-gateway/src/ui/router.py` — All `/ui/*` REST proxy endpoints (deploy, sync, builds, history, apps, views, import, projects)
- `agent-gateway/src/ui/session.py` — `_auto_deploy_to_splunk` function (to be replaced with SSE output delivery)
- `agent-gateway/src/main.py` — `_startup_deploy_lookups` (to be removed)
- `agent-gateway/src/config.py` — `SplunkConfig` (password/hec_token now optional)
- `agent-gateway/src/splunk/client.py` — REST client using SPLUNK_PASSWORD auth

### React App Splunk Auth Pattern (to extend)
- `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts` — Existing `credentials: 'include'` pattern for KV Store and current-user
- `apps_source/Splunk_Ninja/ui-src/src/components/dashboard/BuildsSection.tsx` — Current builds list fetch (calls gateway, to be refactored)
- `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` — SSE event handling (will receive build output payloads)

### Phase Dependencies (DO NOT REGRESS)
- `.planning/milestones/v3.4-phases/47-lifecycle-data-shape-foundation/47-VERIFICATION.md` — `created_at` preservation guard must survive the move
- `.planning/milestones/v3.4-phases/48-hash-prefixed-deterministic-naming/48-VERIFICATION.md` — Hash collision 409 must survive the move
- `.planning/milestones/v3.4-phases/49-build-list-source-of-truth-inversion/49-VERIFICATION.md` — 3-source merge logic moves to React app
- `.planning/milestones/v3.4-phases/50-push-only-deploy/50-VERIFICATION.md` — `_auto_deploy_to_splunk` sole-writer contract changes to SSE delivery

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `lib/splunk.ts` — Already has `credentials: 'include'` pattern for direct Splunk REST calls (KV Store, current-user). Extend this for views, apps, deploy.
- `useWorkflowSSE.ts` — Already handles SSE events from gateway. Extend to handle build output payloads.
- `BuildDetailPopup.tsx` — Has `formatCost` helper and build record rendering that will need the new direct-fetch pattern.

### Established Patterns
- Splunk REST base URL: `/en-US/splunkd/__raw/servicesNS/nobody/Splunk_Ninja/...` with `credentials: 'include'`
- Gateway base URL: gateway config `url` field + `/ui/...` with `Authorization: Bearer ${token}`
- SSE stream: `EventSource` connection to `/ui/stream/{session_id}`

### Integration Points
- `lib/splunk.ts` — Add new functions for views CRUD, apps listing, deploy
- `useWorkflowSSE.ts` — Add handler for build output SSE events, trigger deploy from React
- `session.py` — Replace `_auto_deploy_to_splunk` with SSE event emission containing XML/JSON payload
- `router.py` — Delete proxy endpoints, keep agent orchestration endpoints

</code_context>

<specifics>
## Specific Ideas

- "The gateway shouldn't ever scan the local filesystem because Splunk may not be installed there" — the gateway and Splunk are on different machines (preprod: gateway on laptop, Splunk in AWS)
- "Anything that requires reading or affecting Splunk needs to happen in React" — except searching, which can use MCP
- The existing `credentials: 'include'` pattern in `lib/splunk.ts` proves the auth mechanism already works

</specifics>

<deferred>
## Deferred Ideas

- **ML module Splunk client** — `splunk/client.py` still uses `SplunkConfig.password` for ML agent REST queries (drift detection, data quality). This is a separate concern from the UI proxy inversion — ML modules may need their own auth story. Defer to a future phase.
- **HEC write path** — `splunk/hec.py` uses `SplunkConfig.hec_token` for writing telemetry. This is also separate from the UI proxy inversion. Defer.

</deferred>

---

*Phase: 53-invert-gateway-splunk-connection-direction-gateway-initiated*
*Context gathered: 2026-04-24*

# Phase 1: Foundation - Context

**Gathered:** 2026-04-12
**Status:** Ready for planning

<domain>
## Phase Boundary

Gateway API skeleton extending the existing FastAPI service with a `/ui/` router prefix, plus a React 18 app scaffolded inside the Splunk_Ninja search head app. The React app mounts via an XML view, is CSP-safe (no inline scripts/styles), and shows a health indicator and settings page. Client-side routing connects four views: pipeline, themes, logs, settings.

</domain>

<decisions>
## Implementation Decisions

### Gateway hosting model
- **D-01:** UI gateway lives in the same FastAPI process as the ML gateway — add a `/ui/` APIRouter to `agent-gateway/src/main.py`. One container, one port (8443). Reuses existing Splunk connection, HEC writer, and auth patterns.

### UI shell layout
- **D-02:** Left sidebar navigation with collapsible icon rail. Four nav items: Pipeline, Themes, Logs, Settings. Sidebar defaults to collapsed (icons only), expands on hover or click toggle. Maximizes content area for pipeline DAG and workflow panels.
- **D-03:** Dark, modern dev-tool aesthetic (Linear/Vercel/Railway style). Dark backgrounds, subtle borders, accent colors for status. Provides a premium canvas for Phase 3 pipeline animations and theme previews.

### Settings persistence
- **D-04:** Gateway endpoint URL and auth token persist in the existing `ninja_gateway_connections` KV Store collection via Splunk REST API. React app reads/writes settings through the Splunk Web proxy endpoint using the browser's existing Splunk session cookie — zero additional auth configuration for users.

### Health indicator
- **D-05:** Persistent colored dot (green/yellow/red) in the sidebar footer. Always visible. Click expands a tooltip with details (latency, last check time, error message if any).
- **D-06:** When gateway is disconnected: inline warning banner at the top of the content area explaining the gateway is unreachable. Run/deploy buttons are disabled. Settings page remains fully functional so the user can fix the gateway URL.

### Claude's Discretion
- Health check polling interval and retry backoff strategy
- Exact sidebar icon choices and hover animation
- React Router mode (hash vs browser history — whichever works inside the Splunk Web iframe)
- Vite build configuration details (chunk splitting, output naming)
- CSS-in-JS vs Tailwind vs CSS modules — whatever plays well with CSP and the dark theme

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Requirements
- `.planning/REQUIREMENTS.md` — GW-01, GW-02, GW-03, GW-10, GW-11 (gateway), UI-01 through UI-06 (React scaffolding)

### Project context
- `.planning/PROJECT.md` — Constraints section: platform (Splunk 9.4+), separation (gateway/app on different servers), CSP requirements
- `.planning/ROADMAP.md` §Phase 1 — Success criteria (4 items), dependency chain

### Existing gateway
- `agent-gateway/src/main.py` — Existing FastAPI app structure, lifespan pattern, route patterns to follow
- `agent-gateway/src/config.py` — Pydantic Settings pattern for environment config
- `agent-gateway/src/router.py` — HookRouter pattern (reference for session management in Phase 2)

### Existing Splunk app
- `apps_source/Splunk_Ninja/default/app.conf` — App configuration (label, version, package ID)
- `apps_source/Splunk_Ninja/default/data/ui/views/` — Existing XML views (setup.xml shows KV Store integration pattern)
- `apps_source/Splunk_Ninja/default/collections.conf` — KV Store collections including ninja_gateway_connections

### Build and deploy
- `templates/app-scaffold/` — App boilerplate patterns (app.conf, default.meta)
- `CLAUDE.md` §Conventions — ID naming, output naming, deployment, CSP, validation

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `agent-gateway/src/main.py`: FastAPI app with lifespan, bearer token auth, CORS middleware — extend with `/ui/` router
- `agent-gateway/src/config.py`: Pydantic Settings with env vars — add UI-specific settings (e.g., allowed origins)
- `ninja_gateway_connections` KV Store collection: Already stores gateway URL, auth token, HEC config — reuse for settings page
- `apps_source/Splunk_Ninja/default/data/ui/views/setup.xml`: Shows pattern for KV Store-backed setup views

### Established Patterns
- FastAPI + APIRouter for modular route organization (existing: webhook routes, status routes)
- Pydantic Settings for configuration management (env vars + defaults)
- Bearer token auth via `Depends()` in FastAPI routes
- Splunk XML views for mounting content in the app
- KV Store for persistent app state (collections.conf + REST API)

### Integration Points
- New `/ui/` APIRouter registered in `agent-gateway/src/main.py` lifespan
- New XML view (`control_plane.xml`) in `apps_source/Splunk_Ninja/default/data/ui/views/`
- React build output in `apps_source/Splunk_Ninja/appserver/static/ui/`
- Nav entry in `apps_source/Splunk_Ninja/default/data/ui/nav/default.xml` for the control plane view
- CORS origin list updated for Splunk Web origin

</code_context>

<specifics>
## Specific Ideas

- Control plane should feel like Linear/Vercel/Railway — premium dark dev-tool aesthetic, not a Splunk dashboard
- Sidebar icons-only by default gives maximum space for the pipeline DAG (Phase 3) and workflow runner (Phase 2)
- Settings page should work even when gateway is disconnected — it's the recovery path

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 01-foundation*
*Context gathered: 2026-04-12*

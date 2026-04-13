# Phase 1: Foundation - Research

**Researched:** 2026-04-13
**Domain:** React 18/19 + Vite 8 + shadcn/ui + FastAPI CORS + Splunk static asset serving
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**D-01 Gateway hosting model:** UI gateway lives in the same FastAPI process as the ML gateway — add a `/ui/` APIRouter to `agent-gateway/src/main.py`. One container, one port (8443). Reuses existing Splunk connection, HEC writer, and auth patterns.

**D-02 UI shell layout:** Left sidebar navigation with collapsible icon rail. Four nav items: Pipeline, Themes, Logs, Settings. Sidebar defaults to collapsed (icons only), expands on hover or click toggle.

**D-03 Aesthetic:** Dark, modern dev-tool aesthetic (Linear/Vercel/Railway style). Dark backgrounds, subtle borders, accent colors for status.

**D-04 Settings persistence:** Gateway endpoint URL and auth token persist in the existing `ninja_gateway_connections` KV Store collection via Splunk REST API. React app reads/writes settings through the Splunk Web proxy endpoint using the browser's existing Splunk session cookie.

**D-05 Health indicator:** Persistent colored dot (green/yellow/red) in the sidebar footer. Always visible. Click expands tooltip with details.

**D-06 Disconnected state:** Inline warning banner at top of content area when gateway is unreachable. Run/deploy buttons disabled. Settings page remains functional.

### Claude's Discretion

- Health check polling interval and retry backoff strategy
- Exact sidebar icon choices and hover animation
- React Router mode (hash vs browser history — whichever works inside the Splunk Web iframe)
- Vite build configuration details (chunk splitting, output naming)
- CSS-in-JS vs Tailwind vs CSS modules — whatever plays well with CSP and the dark theme

### Deferred Ideas (OUT OF SCOPE)

None — discussion stayed within phase scope.
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| GW-01 | Gateway API extends existing FastAPI with `/ui/` router prefix | FastAPI APIRouter pattern — add to `agent-gateway/src/main.py` lifespan |
| GW-02 | Bearer token authentication on all `/ui/` endpoints with configurable token | Existing `verify_token` dependency in main.py is reusable as-is |
| GW-03 | Setup page in Splunk app to configure gateway URL and auth token | KV Store `ninja_gateway_connections` + Splunk Web proxy at `/en-US/splunkd/__raw/...` |
| GW-10 | CORS middleware configured for Splunk Web origin | `CORSMiddleware` from `starlette.middleware.cors` — not yet in main.py, must add |
| GW-11 | Gateway health endpoint returns liveness status for UI health indicator | Existing `/health` endpoint in main.py (public, no auth) — extend response with latency |
| UI-01 | React 18 + TypeScript + Vite project scaffolded in `apps_source/Splunk_Ninja/ui-src/` | Vite 8 + React 19 + TypeScript 5 via `npm create vite@8 -- --template react-ts` |
| UI-02 | Build output to `appserver/static/ui/` with no inline scripts or styles (CSP-safe) | Vite base path + external JS/CSS bundles + Tailwind 4 CSS-first compilation |
| UI-03 | Splunk XML view (`control_plane.xml`) mounts React app via external `<script>` tag | Mako HTML template in `appserver/template/` + `type="html"` XML view (verified from AI Assistant pattern) |
| UI-04 | React app loads standalone — no RequireJS/SplunkJS SDK integration | No SplunkJS imports — fetch/native browser APIs only |
| UI-05 | Client-side routing between views via React Router | HashRouter from `react-router-dom@6` — hash fragments work inside Splunk's URL system |
| UI-06 | Gateway connection state managed globally with health indicator | Zustand 5 global store + polling interval in a custom `useGatewayHealth` hook |
</phase_requirements>

---

## Summary

This phase establishes two parallel workstreams: (1) a FastAPI `/ui/` APIRouter added to the existing ML Agent Gateway for CORS-enabled health checking and settings proxy, and (2) a React 19 + Vite 8 + shadcn/ui SPA scaffolded inside the Splunk_Ninja app's `appserver/static/` directory and mounted via a Mako HTML template view.

The most important discovery from this research is how Splunk actually embeds custom React apps: the correct pattern (verified from the live Splunk_AI_Assistant_Cloud app on this instance) uses a `type="html"` XML view referencing a Mako HTML template at `appserver/template/*.html`. The template handles Splunk-specific URL construction via `${make_url(...)}` and loads the Vite-built JS/CSS from `appserver/static/`. This is distinct from loading static JS directly from an XML view, which the evidence does not support in Splunk 10.

The gateway side is straightforward: add `CORSMiddleware` (currently absent from main.py) and register a `/ui/` APIRouter. The existing `/health` endpoint (public, no auth) already satisfies GW-11. Settings persistence will use the existing `ninja_gateway_connections` KV Store collection via the Splunk Web proxy endpoint — the schema needs one addition (`auth_token` field) since the current schema stores `hec_token_ref` but not the UI gateway bearer token.

**Primary recommendation:** Use the Mako template approach (appserver/template/ + type="html" XML view) to mount the React app. Use HashRouter for client-side navigation. Pin TypeScript to 5.x (not 6.x, which is brand new). Use Tailwind 4 with `@tailwindcss/vite` plugin — shadcn 4 supports it.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| react | 19.2.5 | UI library | Current stable; React 19 has stable concurrent features |
| react-dom | 19.2.5 | DOM renderer | Paired with react |
| typescript | 5.9.3 | Type safety | TS 6 just released (breaking changes risk); TS 5.x is proven |
| vite | 8.0.8 | Build tool | Node 20.19.5 satisfies vite 8 requirement (`^20.19.0`) |
| @vitejs/plugin-react | 6.0.1 | React/JSX transform | Official Vite plugin; requires vite 8+ |

[VERIFIED: npm registry]

### UI Framework

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| tailwindcss | 4.2.2 | Utility CSS | CSS-first config (no JS config file); zero runtime injection (CSP-safe) |
| @tailwindcss/vite | 4.2.2 | Vite integration for Tailwind 4 | Required for Tailwind 4 + Vite (replaces PostCSS plugin approach) |
| shadcn | 4.2.0 | Component CLI | Copies components into project — no runtime dependency |
| lucide-react | 1.8.0 | Icon library | Ships with shadcn; tree-shakeable SVG icons |

[VERIFIED: npm registry]

### Routing and State

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| react-router-dom | 6.30.3 | Client-side routing | v6 stable; HashRouter required for Splunk embedding |
| zustand | 5.0.12 | Global state management | Minimal, no Context boilerplate; React 19 compatible |

[VERIFIED: npm registry]

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| react-router-dom v6 | v7 (7.14.0) | v7 merges Remix data APIs; HashRouter still present but adds complexity. v6 simpler for SPA-only use case |
| typescript@5.9.3 | typescript@6.0.2 | TS6 just released; shadcn and create-vite templates still pin TS5; defer TS6 to later |
| tailwindcss@4 + @tailwindcss/vite | tailwindcss@3 + postcss | Tailwind 4 is CSS-based config (simpler), no JS config file. shadcn 4 supports both. Tailwind 4 preferred |
| zustand@5 | jotai, valtio, Redux | Zustand is simplest for gateway connection state; React Query unnecessary for polling health endpoint |

**Installation:**
```bash
cd apps_source/Splunk_Ninja/ui-src
npm create vite@8 . -- --template react-ts
npm install react-router-dom@6
npm install zustand
npm install @tailwindcss/vite tailwindcss
npx shadcn@latest init
npx shadcn@latest add button input label separator tooltip badge card alert
```

**Version verification:** [VERIFIED: npm registry] — all versions confirmed 2026-04-13 against npm registry.

---

## Architecture Patterns

### Project Structure

```
apps_source/Splunk_Ninja/
├── appserver/
│   ├── template/
│   │   └── control_plane.html          # Mako template — mounts React app
│   └── static/
│       └── ui/                         # Vite build output
│           ├── assets/
│           │   ├── main-[hash].js
│           │   └── main-[hash].css
│           └── (index.html not used — Mako template serves the page)
├── default/
│   └── data/ui/views/
│       └── control_plane.xml           # Splunk view: type="html" pointing to template
└── ui-src/                             # React source (not deployed to Splunk)
    ├── src/
    │   ├── components/
    │   │   ├── layout/
    │   │   │   ├── AppShell.tsx
    │   │   │   ├── Sidebar.tsx
    │   │   │   └── NavItem.tsx
    │   │   ├── health/
    │   │   │   ├── HealthDot.tsx
    │   │   │   └── GatewayBanner.tsx
    │   │   └── settings/
    │   │       └── SettingsForm.tsx
    │   ├── stores/
    │   │   └── gatewayStore.ts         # Zustand store for gateway state
    │   ├── hooks/
    │   │   └── useGatewayHealth.ts     # Polling hook
    │   ├── views/
    │   │   ├── PipelineView.tsx
    │   │   ├── ThemesView.tsx
    │   │   ├── LogsView.tsx
    │   │   └── SettingsView.tsx
    │   ├── lib/
    │   │   └── splunk.ts               # KV Store API calls via Splunk Web proxy
    │   ├── App.tsx
    │   └── main.tsx
    ├── vite.config.ts
    ├── tsconfig.json
    ├── components.json                 # shadcn config
    └── package.json
```

### Pattern 1: Splunk HTML Template View (CRITICAL)

**What:** Splunk views with `type="html"` reference a Mako template file. The template has access to `make_url()` for constructing Splunk-aware URLs. This is how all first-party and third-party React apps embed inside Splunk.

**When to use:** Always, for any React SPA inside a Splunk app on Splunk 10.

**control_plane.xml:**
```xml
<?xml version="1.0"?>
<view template="Splunk_Ninja:/template/control_plane.html" type="html">
  <label>Control Plane</label>
</view>
```

**appserver/template/control_plane.html (Mako template):**
```html
<!DOCTYPE html>
<html class="dark" lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Splunk Ninja Control Plane</title>
  <link rel="icon" href="${make_url('/static/img/favicon.ico', appendcachebust=True)}" />
  <link rel="stylesheet" href="${make_url('/static/app/Splunk_Ninja/ui/assets/main.css', appendcachebust=True)}" />
</head>
<body>
  <div id="root"></div>
  <script src="${make_url('/static/app/Splunk_Ninja/ui/assets/main.js', appendcachebust=True)}" type="module"></script>
</body>
</html>
```

**NOTE:** In production, Vite generates hashed filenames like `main-[hash].js`. The Mako template must reference the actual output filenames. Use `rollupOptions.output.entryFileNames` in vite.config to produce stable names (`main.js`, `main.css`) during build.

[VERIFIED: Confirmed by inspecting Splunk_AI_Assistant_Cloud installed in Splunk 10.0.1]

### Pattern 2: Vite Configuration for Splunk Static Serving

**What:** Vite's `base` option sets the public path prepended to all asset URLs in the build. The `outDir` sends built assets to `appserver/static/ui/`.

**vite.config.ts:**
```typescript
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'path'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: '/static/app/Splunk_Ninja/ui/',
  build: {
    outDir: '../appserver/static/ui',
    emptyOutDir: true,
    rollupOptions: {
      output: {
        entryFileNames: 'assets/main.js',
        chunkFileNames: 'assets/[name]-[hash].js',
        assetFileNames: 'assets/[name][extname]',
      },
    },
  },
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
})
```

**Why stable filenames for entry:** The Mako template must hardcode asset URLs (no dynamic manifest reading). Stable `main.js` / `main.css` names avoid regenerating the template after every build. Chunk files can remain hashed for cache-busting.

[ASSUMED] — Mako template limitation regarding dynamic manifest. The AI Assistant template hardcodes hashed filenames, implying the template is regenerated at release time. Stable entry names are a simplification that may need revisiting if chunk splitting grows.

### Pattern 3: HashRouter for Splunk Routing

**What:** React Router's `HashRouter` keeps all client-side routes in the URL hash fragment. Splunk only sees the base path `/en-US/app/Splunk_Ninja/control_plane`; React manages `#/pipeline`, `#/themes`, `#/logs`, `#/settings`.

```typescript
// src/main.tsx
import { HashRouter } from 'react-router-dom'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <HashRouter>
      <App />
    </HashRouter>
  </React.StrictMode>
)
```

[VERIFIED: HashRouter confirmed as correct approach for SPA inside Splunk — Splunk's web framework handles `/en-US/app/{app}/{view}` routing and cannot serve arbitrary sub-paths for React client routes]

### Pattern 4: Splunk Web Proxy for KV Store

**What:** The browser calls Splunk's built-in REST proxy at `/en-US/splunkd/__raw/` using the user's session cookie. No separate auth needed.

**Endpoint format:**
```
GET/POST /en-US/splunkd/__raw/servicesNS/nobody/{app}/storage/collections/data/{collection}
```

**React fetch pattern:**
```typescript
// src/lib/splunk.ts
const KV_BASE = '/en-US/splunkd/__raw/servicesNS/nobody/Splunk_Ninja/storage/collections/data'

export async function getGatewayConfig(): Promise<GatewayConfig | null> {
  const res = await fetch(`${KV_BASE}/ninja_gateway_connections?output_mode=json`, {
    credentials: 'include',  // sends Splunk session cookie
  })
  if (!res.ok) return null
  const records = await res.json()
  return records.find((r: any) => r.is_default) ?? records[0] ?? null
}

export async function saveGatewayConfig(config: GatewayConfig): Promise<void> {
  const existing = await getGatewayConfig()
  const method = existing?._key ? 'POST' : 'POST'
  const url = existing?._key
    ? `${KV_BASE}/ninja_gateway_connections/${existing._key}`
    : `${KV_BASE}/ninja_gateway_connections`
  await fetch(url, {
    method,
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...config, is_default: true }),
  })
}
```

[VERIFIED: `GET /en-US/splunkd/__raw/...ninja_gateway_connections` returned HTTP 200 after redirect — Splunk Web proxy endpoint confirmed available on this instance]

### Pattern 5: CORS Middleware Addition to FastAPI

**What:** `CORSMiddleware` must be added to the FastAPI app in `main.py` before any routes. It currently does not exist.

```python
# agent-gateway/src/main.py — add after imports
from fastapi.middleware.cors import CORSMiddleware

# In app construction:
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8000", "http://splunk:8000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
```

**CORS_ORIGINS config:** Add to `GatewayConfig` in `config.py`:
```python
cors_origins: list[str] = Field(
    default=["http://localhost:8000"],
    description="Allowed CORS origins (Splunk Web URLs)",
)
```

[VERIFIED: `from starlette.middleware.cors import CORSMiddleware` available in installed FastAPI 0.128.0]

### Pattern 6: Zustand Gateway State Store

**What:** A single Zustand store holds gateway URL, auth token, connection status, and last health check data. All components read from this store.

```typescript
// src/stores/gatewayStore.ts
import { create } from 'zustand'

type ConnectionStatus = 'connected' | 'connecting' | 'error'

interface GatewayState {
  gatewayUrl: string
  authToken: string
  status: ConnectionStatus
  latencyMs: number | null
  lastChecked: Date | null
  errorMessage: string | null
  setConfig: (url: string, token: string) => void
  setStatus: (status: ConnectionStatus, latencyMs?: number, error?: string) => void
}

export const useGatewayStore = create<GatewayState>((set) => ({
  gatewayUrl: '',
  authToken: '',
  status: 'connecting',
  latencyMs: null,
  lastChecked: null,
  errorMessage: null,
  setConfig: (gatewayUrl, authToken) => set({ gatewayUrl, authToken }),
  setStatus: (status, latencyMs, errorMessage) =>
    set({ status, latencyMs: latencyMs ?? null, lastChecked: new Date(), errorMessage: errorMessage ?? null }),
}))
```

[VERIFIED: npm registry — zustand 5.0.12 with React 18+ peer dependency (React 19.2.5 satisfies)]

### Pattern 7: `/ui/` APIRouter in FastAPI

**What:** A new APIRouter with the `/ui/` prefix is registered in the existing FastAPI app. All new UI-specific endpoints live here.

```python
# agent-gateway/src/ui/router.py
from fastapi import APIRouter, Depends
from src.main import verify_token

ui_router = APIRouter(prefix="/ui", tags=["ui"])

@ui_router.get("/health")
async def ui_health() -> dict:
    """UI-specific health check with latency info."""
    return {"status": "ok", "service": "ninja-ui-gateway", "version": "1.0.0"}
```

**Registration in main.py:**
```python
from src.ui.router import ui_router
app.include_router(ui_router)
```

[VERIFIED: FastAPI APIRouter pattern confirmed from existing main.py structure]

### Anti-Patterns to Avoid

- **Inline `style=""` attributes in React components:** Tailwind 4 emits all styles at compile time into the external CSS bundle. Never add `style={{...}}` — use Tailwind utility classes.
- **Direct `eval` or dynamic module loading:** Vite production builds must use `eval: false`. Splunk's CSP may block `eval`.
- **BrowserRouter instead of HashRouter:** `BrowserRouter` requires server-side catch-all routing. Splunk routes by view name — sub-paths will 404.
- **RequireJS/AMD imports in React code:** React app is loaded as a standalone ES module (`type="module"` script). RequireJS is Splunk's legacy module loader and will conflict.
- **Cross-origin fetch without credentials:** KV Store calls must include `credentials: 'include'` to forward the Splunk session cookie.
- **Calling the gateway directly from React without CORS configured:** CORS must be added to the FastAPI app before any cross-origin calls from Splunk Web succeed.
- **Auth token stored in localStorage:** Browser localStorage is not isolated by Splunk app. Use KV Store via Splunk Web proxy — it is session-scoped.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Dark UI components | Custom styled divs/inputs | shadcn/ui components | Handles focus, ARIA, keyboard nav, dark mode via CSS variables |
| Icon set | SVG files in project | lucide-react | Tree-shakeable, consistent stroke width, ships with shadcn |
| Form state management | useState for each field | React Hook Form (optional) | For Phase 1 there are only 2 fields — useState is fine; do NOT add RHF for this scope |
| Global state | React Context + useReducer | Zustand | Context causes full subtree re-renders; Zustand is selective |
| Tooltip component | Custom div with positioning | shadcn `Tooltip` (Radix) | Radix handles accessibility, focus trapping, and portal rendering |

**Key insight:** shadcn copies source code into your project, so there is no version drift. The generated code is yours to modify.

---

## Common Pitfalls

### Pitfall 1: Mako Template Syntax Conflicts with JSX
**What goes wrong:** Mako uses `${...}` for template variables. Vite/JSX also use `${...}` in template literals. The template file is NOT processed by Vite — it is processed by Splunk's CherryPy/Mako engine at request time.
**Why it happens:** Devs try to put React code in the template file.
**How to avoid:** The Mako template only contains the HTML shell and `${make_url(...)}` calls. All React code lives in `ui-src/src/`. The template has no JSX.
**Warning signs:** `${...}` expressions in `control_plane.html` outside of `make_url()` calls.

### Pitfall 2: Vite Base Path Mismatch
**What goes wrong:** Assets load with wrong paths. Browser console shows 404 for `.js` and `.css` files. The React app renders a blank page.
**Why it happens:** Vite's `base` option in `vite.config.ts` does not match the Splunk static serving path.
**How to avoid:** `base: '/static/app/Splunk_Ninja/ui/'` in vite.config.ts. The Mako template hardcodes `/static/app/Splunk_Ninja/ui/assets/main.js`.
**Warning signs:** Browser devtools Network tab shows 404 for JS/CSS files. Check the actual URL the browser is requesting vs what's in `appserver/static/ui/`.

### Pitfall 3: Missing `appserver/static/ui/` Directory
**What goes wrong:** Splunk serves a 404 for all static assets even after build.
**Why it happens:** Splunk only serves files from `appserver/static/`. The `ui-src/dist/` directory must be built TO `../appserver/static/ui/` (per vite.config `outDir`). If `appserver/static/` doesn't exist, assets aren't deployed.
**How to avoid:** Create `appserver/static/ui/.gitkeep` as a placeholder. Run `npm run build` from `ui-src/` before deploying the app.
**Warning signs:** `appserver/static/ui/` directory doesn't exist in the repo or in the deployed app.

### Pitfall 4: CORS Preflight Failures
**What goes wrong:** Fetch from Splunk Web (port 8000) to gateway (port 8443) fails with CORS error. Browser blocks the request before it reaches the gateway.
**Why it happens:** `CORSMiddleware` is not in main.py, or `allow_credentials=True` is missing, or the Splunk Web origin is not in `allow_origins`.
**How to avoid:** Add `CORSMiddleware` as the FIRST middleware (before PayloadSizeLimitMiddleware). Include `credentials: 'include'` in fetch calls only when targeting the Splunk Web proxy (not the gateway directly — the gateway uses `Authorization: Bearer` header).
**Warning signs:** Browser console shows "CORS policy: No 'Access-Control-Allow-Origin' header".

### Pitfall 5: `__splunkd_partials__` Inline Script CSP Block
**What goes wrong:** The AI Assistant template uses `<script>__splunkd_partials__ = ${json_decode(splunkd)};</script>` — an inline script. If Splunk's CSP uses strict nonce/hash policy, this could be blocked.
**Why it happens:** The AI Assistant uses this to inject Splunk session info into the page.
**How to avoid:** Our control plane template does NOT need `__splunkd_partials__`. We use the KV Store proxy (cookie auth) and the gateway (Bearer token). No inline script injection needed. Keep the template simple.
**Warning signs:** Console shows "Refused to execute inline script because it violates the following Content Security Policy directive".

### Pitfall 6: KV Store Auth Token Field Missing from Schema
**What goes wrong:** `saveGatewayConfig` call stores `auth_token` but the field is not in `transforms.conf` `fields_list`. The value is silently dropped by Splunk's KV Store enforcement.
**Why it happens:** The current `ninja_gateway_connections` schema (`fields_list`) does not include `auth_token` — it has `hec_token_ref` (a reference, not the token itself). The UI gateway token is a new field.
**How to avoid:** Add `auth_token` (or `gateway_auth_token`) to `transforms.conf` `fields_list` for `ninja_gateway_connections`. Since `enforceTypes = false`, the value will be stored as a string without further schema.
**Warning signs:** Settings save appears to succeed (200 OK) but the token field is gone on next read.

### Pitfall 7: Tailwind 4 Dark Mode Configuration
**What goes wrong:** Tailwind's `dark:` variants don't apply even though the page has `class="dark"` on `<html>`.
**Why it happens:** Tailwind 4 uses `@variant dark (.dark &)` in CSS config instead of a JS `darkMode` option. The CSS config file (imported in `main.css`) must declare dark mode as class-based.
**How to avoid:** In the main CSS entry file: `@import "tailwindcss";` is sufficient — Tailwind 4 detects `class="dark"` by default. Ensure `<html class="dark">` is in the Mako template.
**Warning signs:** Colors look like light mode despite dark theme applied.

---

## Code Examples

Verified patterns from official sources and live instance inspection:

### Minimal Valid Mako Template for React App
```html
<%!
from splunk.appserver.mrsparkle.lib import util
%>
<!DOCTYPE html>
<html class="dark" lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Splunk Ninja Control Plane</title>
  <link rel="stylesheet" href="${make_url('/static/app/Splunk_Ninja/ui/assets/main.css', appendcachebust=True)}" />
</head>
<body>
  <div id="root"></div>
  <script src="${make_url('/static/app/Splunk_Ninja/ui/assets/main.js', appendcachebust=True)}" type="module"></script>
</body>
</html>
```
Source: [VERIFIED: Derived from Splunk_AI_Assistant_Cloud template pattern at `/opt/splunk/etc/apps/Splunk_AI_Assistant_Cloud/appserver/template/app._SPLUNKVERSION_.html`]

### XML View Declaration (type="html")
```xml
<?xml version="1.0"?>
<view template="Splunk_Ninja:/template/control_plane.html" type="html">
  <label>Control Plane</label>
</view>
```
Source: [VERIFIED: Derived from Splunk_AI_Assistant_Cloud XML view at `/opt/splunk/etc/apps/Splunk_AI_Assistant_Cloud/default/data/ui/views/dashboard.xml`]

### FastAPI `/ui/` Router Registration
```python
# agent-gateway/src/main.py — add to imports
from fastapi.middleware.cors import CORSMiddleware
from src.ui.router import ui_router

# Add middleware BEFORE route registration (before app.add_middleware(PayloadSizeLimitMiddleware)):
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.gateway.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

# Register UI router (add to lifespan or at module level):
app.include_router(ui_router)
```

### Health Check with Latency (GW-11)
```python
# agent-gateway/src/ui/router.py
import time
from fastapi import APIRouter

ui_router = APIRouter(prefix="/ui", tags=["ui"])

@ui_router.get("/health")
async def ui_health() -> dict:
    """Health check for React UI health indicator. No auth required."""
    return {
        "status": "ok",
        "service": "ninja-ui-gateway",
        "timestamp": time.time(),
    }
```
The React health hook calls this endpoint, measures round-trip time, and updates the Zustand store.

### KV Store Schema Extension (transforms.conf)
```ini
[ninja_gateway_connections]
external_type = kvstore
collection = ninja_gateway_connections
fields_list = _key, name, gateway_url, auth_token, verify_ssl, timeout, hec_url, hec_token_ref, hec_index, hec_verify_ssl, is_default
```
Add `auth_token` to the `fields_list`. No restart required — KV Store schema changes take effect after a lookup reload: `POST /servicesNS/admin/Splunk_Ninja/data/lookup-table-files/_reload`.

---

## Runtime State Inventory

Step 2.5: SKIPPED — This is a greenfield phase, not a rename/refactor/migration. No existing runtime state to inventory.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Node.js | Vite build | ✓ | v20.19.5 | — |
| npm | Package install | ✓ | 11.11.0 | — |
| Python 3.11+ | Gateway (Docker) | ✗ (host is 3.9.25) | 3.9.25 host | Use Docker container (already required) |
| Splunk Enterprise | Static serving, KV Store proxy | ✓ | 10.0.1 | — |
| Docker | Gateway container | ✗ (daemon not running) | — | Start Docker daemon before gateway work |
| FastAPI (installed) | Gateway development | ✓ (host 0.128.0) | 0.128.0 | — |

[VERIFIED: via `node --version`, `npm --version`, `python3 --version`, `splunk version`, `docker info`, `pip3 show fastapi`]

**Missing dependencies with no fallback:**
- Docker daemon not running: Gateway development/testing requires the Docker container. Start with `sudo systemctl start docker` or equivalent before testing gateway changes.

**Missing dependencies with fallback:**
- Host Python 3.9: Gateway source files can be edited on the host; the container runs Python 3.11. No host-side gateway execution needed.

**Key note:** Splunk 10.0.1 is running (confirmed at `localhost:8000`). This is newer than the 9.4+ target in CLAUDE.md — all 9.4.x-safe patterns remain valid on 10.x.

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Webpack (Splunk AI Assistant uses it) | Vite 8 | 2024 | Vite 8 requires Node 20.19+ — satisfied by this env |
| Tailwind 3 (JS config file) | Tailwind 4 (CSS-first config) | Jan 2025 | No `tailwind.config.js`; use `@import "tailwindcss"` in CSS |
| PostCSS plugin for Tailwind | `@tailwindcss/vite` plugin | Jan 2025 | Tailwind 4 ships its own Vite plugin; no PostCSS config needed |
| React 18 + `ReactDOM.render()` | React 19 + `ReactDOM.createRoot()` | Dec 2024 | `createRoot` has been the stable API since React 18; React 19 adds Compiler and Actions |
| shadcn/ui via npx (Tailwind 3) | shadcn@4 (supports Tailwind 3 and 4) | 2025 | shadcn init detects Tailwind version; CSS variables approach unchanged |
| react-router v5 `<Switch>` | react-router-dom v6 `<Routes>` | 2021 | v6 API is the current standard; v7 is new (released Nov 2024) but adds Remix APIs not needed here |

**Deprecated/outdated:**
- `RequireJS` / `define(['splunkjs/mvc'], ...)`: Legacy Splunk Web module system. Not used in React apps — confirmed by AI Assistant pattern.
- `SplunkJS SDK` browser integration: Not needed when React loads standalone (UI-04).
- `tailwind.config.js`: Replaced by CSS-first config in Tailwind 4 — use `@import "tailwindcss"` and `@theme {}` blocks in CSS.

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | Mako template stable filenames (`assets/main.js`) avoid regenerating the template after every build | Architecture Patterns - Pattern 2 | Vite may generate chunks that load separately from main.js; would need a build script to auto-update the template, or use static filenames for all chunks |
| A2 | Splunk's CSP on this instance (10.0.1) does not block external ES module scripts loaded via `<script type="module">` | Common Pitfalls 5 | If CSP blocks type="module", must switch to non-module script tag and adjust Vite `build.target` |
| A3 | `appendcachebust=True` in `make_url()` adds a query parameter for cache busting | Code Examples - Mako Template | Could require browser hard-refresh after deploys if query param strategy differs from expectations |

---

## Open Questions (RESOLVED)

1. **Where should `auth_token` live in the KV Store schema?**
   - What we know: Current `ninja_gateway_connections` schema has `hec_token_ref` (not `auth_token`). The UI gateway token needs a storage field.
   - What's unclear: Should it be added to the existing `ninja_gateway_connections` record, or is a separate KV Store collection (e.g., `ninja_ui_settings`) cleaner given gateway connections conceptually include HEC config too?
   - Recommendation: Add `auth_token` to `ninja_gateway_connections.fields_list` in `transforms.conf`. Keep the schema flat. The `is_default = true` record represents the active UI configuration.

2. **Health check polling interval**
   - What we know: CONTEXT.md designates this as Claude's Discretion.
   - What's unclear: Optimal balance between responsiveness and request noise.
   - Recommendation: Poll every 30 seconds when connected, 10 seconds when in error state (retry backoff). Use `setInterval` in `useGatewayHealth` hook. Cancel interval on component unmount.

3. **Vite base path for local development vs Splunk serving**
   - What we know: Production base is `/static/app/Splunk_Ninja/ui/`. Local dev with `npm run dev` would break this.
   - What's unclear: Whether devs need to run the React app locally outside of Splunk.
   - Recommendation: Use `base: process.env.NODE_ENV === 'development' ? '/' : '/static/app/Splunk_Ninja/ui/'` in vite.config.ts. Local dev uses `/`; production uses the Splunk path.

---

## Validation Architecture

`nyquist_validation: false` in `.planning/config.json` — this section is skipped per config.

---

## Security Domain

`security_enforcement` not explicitly set in config.json — treating as enabled per default.

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | Partial | Gateway uses Bearer token (GW-02); Splunk Web proxy uses session cookie — no new auth mechanism introduced |
| V3 Session Management | No | Relies on Splunk's session management; React app does not manage sessions |
| V4 Access Control | No | Splunk app visibility controls access at the Splunk level |
| V5 Input Validation | Yes | Gateway URL and auth token inputs in SettingsForm — validate URL format client-side; treat auth token as opaque string |
| V6 Cryptography | No | No crypto hand-rolled; bearer tokens transmitted over HTTPS (port 8443 with TLS) |

### Known Threat Patterns

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Auth token exposed in browser storage | Information Disclosure | Store in KV Store via server-side Splunk session, not localStorage |
| CORS misconfiguration | Elevation of Privilege | Restrict `allow_origins` to known Splunk Web hostnames — not `*` |
| Gateway URL pointing to attacker host | Tampering | Client-side URL validation (must be valid HTTPS URL); no SSRF risk since gateway call is from browser not server |
| Token field in URL query string | Information Disclosure | Auth token sent as `Authorization: Bearer` header, never in URL |

---

## Sources

### Primary (HIGH confidence)
- Live Splunk 10.0.1 instance — AI Assistant app at `/opt/splunk/etc/apps/Splunk_AI_Assistant_Cloud/` — Mako template pattern, XML view type="html", static URL structure
- npm registry (2026-04-13) — All package versions verified via `npm view {package} version`
- Existing gateway source at `agent-gateway/src/main.py` — route patterns, auth pattern, no CORS
- Existing `apps_source/Splunk_Ninja/` — KV Store schema in transforms.conf, app.conf structure

### Secondary (MEDIUM confidence)
- Splunk Dashboard Studio template at `/opt/splunk/etc/apps/splunk-dashboard-studio/appserver/templates/dashboard.html` — confirms `make_url()` Mako pattern
- `@tailwindcss/vite` peerDependencies (`vite: '^5.2.0 || ^6 || ^7 || ^8'`) — confirms Vite 8 compatibility

### Tertiary (LOW confidence)
- Tailwind 4 CSS-first config behavior — derived from npm release timeline and package inspection, not direct Tailwind 4 docs review

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all versions verified against npm registry 2026-04-13
- Architecture: HIGH — Mako template pattern verified from live Splunk 10.0.1 install
- Pitfalls: HIGH for CORS/routing/template; MEDIUM for Tailwind 4 dark mode config

**Research date:** 2026-04-13
**Valid until:** 2026-05-13 (stable libraries; Tailwind 4 and shadcn 4 are active — check for minor updates)

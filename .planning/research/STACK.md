# Technology Stack

**Domain:** React UI embedded in Splunk Enterprise app + real-time agent gateway
**Researched:** 2026-04-12
**Overall confidence:** HIGH

---

## Recommended Stack

### Frontend (React SPA inside Splunk App)

| Technology | Version | Why | Confidence |
|-----------|---------|-----|------------|
| **React** | 18.x | Splunk's Dashboard Framework is React-based; consistent ecosystem | HIGH |
| **TypeScript** | 5.x | Type safety critical for complex state management (sessions, SSE events, agent schemas) | HIGH |
| **Vite** | 6.x | Fast builds, ESM-native, simpler config than Webpack for Splunk integration | HIGH |
| **React Router** | 7.x | Client-side routing between views (pipeline, themes, logs, settings) | HIGH |
| **Zustand** | 5.x | Lightweight state management; simpler than Redux for SSE event streams | HIGH |
| **Framer Motion** | 12.x | Pipeline node animations, agent state transitions, info bubble reveals | HIGH |
| **React Flow** | 12.x | Pipeline DAG visualization with custom nodes per agent | HIGH |
| **Three.js + React Three Fiber** | r175 / 9.x | 3D theme carousel with interactive rotation | MEDIUM |
| **EventSource (native)** | Browser API | SSE client for real-time agent status streaming; no library needed | HIGH |
| **TanStack Query** | 5.x | Data fetching, caching, mutations for REST endpoints (agent list, run history) | HIGH |
| **Tailwind CSS** | 4.x | Utility-first styling; avoids CSS-in-JS inline style injection (CSP safe) | HIGH |

### Gateway API (Extended FastAPI)

| Technology | Version | Why | Confidence |
|-----------|---------|-----|------------|
| **FastAPI** | 0.115+ | Already in use for ML gateway; extend with `/ui/` router prefix | HIGH |
| **sse-starlette** | 2.x | Server-Sent Events for FastAPI; handles async generators cleanly | HIGH |
| **Claude Agent SDK** | Latest | Programmatic agent execution with tool call interception (AskUserQuestion routing) | HIGH |
| **asyncio.Queue** | stdlib | Per-session event queues for SSE streaming | HIGH |
| **Pydantic** | 2.x | Already in use; validates all API request/response schemas | HIGH |
| **uvicorn** | 0.34+ | Already in use; ASGI server | HIGH |
| **python-frontmatter** | 1.x | Parse YAML frontmatter from agent/command .md files for introspection | HIGH |

### Build & Development

| Technology | Version | Why | Confidence |
|-----------|---------|-----|------------|
| **Node.js** | 22 LTS | Build toolchain for React/Vite | HIGH |
| **pnpm** | 9.x | Fast, disk-efficient package manager | MEDIUM |
| **ESLint + Prettier** | 9.x / 3.x | Code quality; TypeScript-aware linting | HIGH |
| **Vitest** | 3.x | Unit testing aligned with Vite; faster than Jest | HIGH |
| **Playwright** | Latest | E2E testing of React UI inside Splunk (already used by Design Consultant) | HIGH |

### Logging Pipeline

| Technology | Version | Why | Confidence |
|-----------|---------|-----|------------|
| **HEC (existing)** | — | All agent events written to Splunk via existing HECWriter | HIGH |
| **Structured JSON events** | — | Each event: `{session_id, agent, step, status, timestamp, duration}` | HIGH |
| **Dashboard Studio** | — | Activity dashboard built with existing dashboard pipeline | HIGH |

---

## What NOT to Use

| Technology | Why Avoid |
|-----------|-----------|
| **@splunk/create (Splunk UI Toolkit)** | Version-locked to specific Enterprise builds; adds RequireJS complexity; overkill for a standalone React page |
| **SplunkJS SDK (client-side)** | RequireJS/AMD conflicts with modern bundlers; use REST API directly instead |
| **Redux / MobX** | Overkill for this app's state complexity; Zustand is simpler and sufficient |
| **styled-components / Emotion** | CSS-in-JS injects inline styles blocked by Splunk's CSP; use Tailwind + CSS Modules |
| **Socket.IO** | Heavyweight for unidirectional streaming; SSE is sufficient for status events; WebSocket only needed for Q&A answers (plain fetch POST) |
| **Next.js / Remix** | Server-side rendering unnecessary inside Splunk; adds deployment complexity |
| **Material UI** | Large bundle; would fight with Splunk's own styles; Tailwind gives more control |

---

## Splunk-Specific Constraints

1. **CSP**: Splunk sets Content-Security-Policy headers. No inline scripts, no inline styles. Build must produce external `.js` and `.css` files only.
2. **Module System**: Splunk Web uses RequireJS. React bundle must be loaded standalone via `appserver/static/` — do NOT integrate with RequireJS.
3. **Static Assets**: React build output goes to `apps_source/Splunk_Ninja/appserver/static/ui/`. Splunk serves these at `/static/app/Splunk_Ninja/ui/`.
4. **Entry Point**: A Splunk XML view (`control_plane.xml`) provides the HTML shell that mounts the React app via a `<script>` tag.
5. **Authentication**: Splunk Web provides session cookies. The React page can call Splunk REST via relative URLs. Gateway calls use a separate bearer token configured in the Setup page.
6. **CORS**: Gateway must allow the Splunk Web origin. Configure FastAPI CORS middleware for the Splunk host.

---

## Build Pipeline

```
apps_source/Splunk_Ninja/ui-src/          ← React source (TypeScript)
  src/
    components/
    pages/
    hooks/
    stores/
    types/
  vite.config.ts
  package.json

↓ pnpm build (Vite)

apps_source/Splunk_Ninja/appserver/static/ui/   ← Build output
  index.js        (single bundle, no inline scripts)
  index.css       (extracted styles)
  assets/         (images, fonts)

↓ /sys:apps:setup or manual deploy

/opt/splunk/etc/apps/Splunk_Ninja/appserver/static/ui/
```

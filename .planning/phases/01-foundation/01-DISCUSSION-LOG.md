# Phase 1: Foundation - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-12
**Phase:** 01-foundation
**Areas discussed:** Gateway hosting model, UI shell layout, Settings persistence, Health indicator design

---

## Gateway Hosting Model

| Option | Description | Selected |
|--------|-------------|----------|
| Same process, new router | Add `/ui/` router to existing FastAPI app. One container, one port (8443). | ✓ |
| Separate FastAPI service | New service on own port (e.g., 8444). Independent scaling. | |
| Same codebase, separate entrypoint | Share code repo, run as second uvicorn process. | |

**User's choice:** Same process, new router (Recommended)
**Notes:** Simplest ops model. Reuses existing Splunk connection, HEC writer, and auth patterns from ML gateway.

---

## UI Shell Layout

### Navigation pattern

| Option | Description | Selected |
|--------|-------------|----------|
| Left sidebar | Collapsible icon sidebar. Linear/Vercel/Railway style. | ✓ |
| Top tab bar | Horizontal tabs across top. Splunk-like pattern. | |
| Minimal header + content | Slim header, navigation via home cards. | |

**User's choice:** Left sidebar (Recommended)
**Notes:** Maximizes vertical space for pipeline DAG.

### Visual tone

| Option | Description | Selected |
|--------|-------------|----------|
| Dark, modern dev-tool feel | Dark background, subtle borders, accent colors. Linear/Vercel/Railway. | ✓ |
| Light, clean dashboard feel | White/light gray, cards with shadows. Notion/Stripe style. | |
| Match Splunk's chrome | Inherit Splunk UI colors. Blends in but less distinctive. | |

**User's choice:** Dark, modern dev-tool feel (Recommended)
**Notes:** Premium canvas for Phase 3 pipeline animations and theme previews.

### Sidebar default state

| Option | Description | Selected |
|--------|-------------|----------|
| Collapsed (icons only) | Slim icon rail, expands on hover or toggle. | ✓ |
| Expanded (icons + labels) | Full-width sidebar always showing labels. | |
| Auto (responsive) | Expanded above ~1600px, collapsed below. | |

**User's choice:** Collapsed (icons only) (Recommended)
**Notes:** Maximizes content area for pipeline DAG and workflow panels.

---

## Settings Persistence

### Storage mechanism

| Option | Description | Selected |
|--------|-------------|----------|
| KV Store via Splunk REST | Reuse existing ninja_gateway_connections collection. | ✓ |
| Gateway-side config endpoint | New /ui/config POST, stores in JSON/SQLite on gateway. | |
| localStorage (client-only) | Browser-only storage. | |

**User's choice:** KV Store via Splunk REST (Recommended)
**Notes:** Reuses existing infrastructure. Persists server-side, visible in existing setup.xml.

### Splunk auth for React app

| Option | Description | Selected |
|--------|-------------|----------|
| Splunk session cookie | Browser has splunkd session cookie. REST calls via proxy work without extra auth. | ✓ |
| Proxy through gateway | React talks to gateway, gateway writes to KV Store. | |
| User enters Splunk token | Settings page asks for a Splunk auth token. | |

**User's choice:** Splunk session cookie (Recommended)
**Notes:** Zero config for the user. React app served inside Splunk Web already has the session.

---

## Health Indicator Design

### Display style

| Option | Description | Selected |
|--------|-------------|----------|
| Persistent dot in sidebar footer | Small colored dot (green/yellow/red) always visible. Click expands tooltip. | ✓ |
| Header badge with text | "Connected" / "Disconnected" badge in header. | |
| Toast on state change only | No persistent indicator. Toast on status change. | |

**User's choice:** Persistent dot in sidebar footer (Recommended)
**Notes:** Unobtrusive when healthy, immediately noticeable on failure.

### Disconnect behavior

| Option | Description | Selected |
|--------|-------------|----------|
| Inline warning + disabled controls | Contextual banner, disabled run/deploy buttons, settings page works. | ✓ |
| Block navigation entirely | Full-screen overlay until gateway reachable. | |
| Let them try, show error on failure | No blocking, error shown on action failure. | |

**User's choice:** Inline warning + disabled controls (Recommended)
**Notes:** Settings page remains functional as the recovery path.

---

## Claude's Discretion

- Health check polling interval and retry strategy
- Exact sidebar icon choices and hover animation
- React Router mode (hash vs browser history)
- Vite build config details
- CSS approach (Tailwind, CSS modules, etc.)

## Deferred Ideas

None — discussion stayed within phase scope

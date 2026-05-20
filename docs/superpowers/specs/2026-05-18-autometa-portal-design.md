# autoMETA Portal: Apps Catalog + Splunk Ninja as App #1 — Design

**Date:** 2026-05-18
**Author:** Beau Newcomb (with Claude Opus)
**Status:** Draft — awaiting user review
**Repos touched:** `/opt/projects/www.autometa.tech` (marketing), `/opt/projects/operator.autometa.tech` (portal + API), `/opt/projects/splunk-ninja` (the app being integrated)

---

## 1. Overview

Turn `autoMETA` into a multi-product SaaS portal. The public site (`www.autometa.tech`) gains an `Apps` section showcasing each product. The first product is **Splunk Ninja**: a Splunk-focused bundle of the existing AI dashboard builder, ML monitoring suite, ES enrichment, and telemetry optimization agents — already built and running locally in `/opt/projects/splunk-ninja`.

Logged-in users access the hosted experience at `operator.autometa.tech`, which is the multi-tenant application layer (autoMETA Operator) that runs the agents on behalf of customers against *their* connected Splunk. Enterprise customers can self-host the Splunk Ninja stack inside their own network instead.

This design covers the marketing surface, the portal UI, the backend wiring, the self-host story, and the milestone decomposition. It does not cover billing implementation (deferred to its own spec) or additional apps beyond Splunk Ninja (each future app is its own scoped project).

### Why now

- `operator.autometa.tech` already has ~70% of the multi-tenant backend built (Cognito OIDC, Prisma schema with Org/Membership/Gateway/Workflow/Audit/Usage, Fastify API with tenant context, CDK infra skeleton). It needs a UI, an app concept, and integration with the splunk-ninja runtime.
- `www.autometa.tech` is a polished Next.js 16 marketing site missing only the product surface to convert visitors.
- `splunk-ninja` has battle-tested agents (dashboard builder, optimizer, theme, ML drift, ML quality, ML lifecycle, ES enrichment, feedback) plus a working React UI and Python agent-gateway — but it's currently a single-user CLI/local tool.

The three pieces snap together into a SaaS without rewriting any of them.

---

## 2. Goals & Non-Goals

### Goals

1. Add a public `Apps` catalog page to `www.autometa.tech` with Splunk Ninja as the featured app and 3 "coming soon" placeholders.
2. Add a `Log in` button to the marketing nav that routes to operator's authentication flow.
3. Build out `operator.autometa.tech`'s logged-in UI on top of the existing API: app launcher, app shell, connector management, settings.
4. Wrap the existing splunk-ninja React UI + Python agent-gateway as the in-portal "Splunk Ninja" experience, scoped per tenant with per-org Splunk credentials.
5. Establish the Enterprise self-host artifact: Dockerized splunk-ninja stack that a customer can run inside their VPC, identical UX to the hosted product.
6. Three-tier pricing positioning on the marketing site (Starter / Pro / Enterprise) — copy + tier matrix only, no Stripe wiring in this scope.

### Non-Goals (this spec)

- Stripe / billing integration (separate spec, depends on this one)
- Additional apps beyond Splunk Ninja (Elastic Ninja, Datadog Ninja etc. are real but deferred — each is its own integration project)
- Per-tenant Fargate isolation (Approach 2 from brainstorming — deferred until a customer demands it)
- Customer-side runner (Approach 3 from brainstorming — Enterprise self-host covers the use case)
- Marketing site redesign beyond the additive Apps surface

---

## 3. Architecture

### High-level topology

```
                    ┌────────────────────────────────────┐
                    │       www.autometa.tech            │
                    │   (Next.js 16, glass-morphism)     │
                    │                                    │
                    │  Public:  / About / Projects / Blog│
                    │  NEW:     /apps  /apps/splunk-ninja│
                    │  NEW nav: [Log in →] CTA           │
                    └──────────────┬─────────────────────┘
                                   │  redirect on Log in
                                   ▼
                    ┌────────────────────────────────────┐
                    │   operator.autometa.tech           │
                    │                                    │
                    │   apps/web   (Vite + React,        │
                    │               operator-theme dark) │
                    │      └─ /login → Cognito hosted UI │
                    │      └─ /workspace                 │
                    │           ├─ /apps    (launcher)   │
                    │           ├─ /apps/splunk-ninja    │
                    │           │     └─ (embedded SN UI)│
                    │           ├─ /connectors           │
                    │           ├─ /members              │
                    │           ├─ /usage                │
                    │           ├─ /audit                │
                    │           └─ /settings             │
                    │                                    │
                    │   apps/api   (Fastify, Cognito,    │
                    │               Prisma → Postgres)   │
                    │      └─ /v1/me, /v1/overview, ...  │
                    │      NEW: /v1/apps  /v1/apps/:slug │
                    │      NEW: /v1/apps/splunk-ninja/   │
                    │                workflows (proxy)   │
                    └──────────────┬─────────────────────┘
                                   │  per-org Splunk creds
                                   │  + agent-gateway proxy
                                   ▼
                    ┌────────────────────────────────────┐
                    │   splunk-ninja-svc                 │
                    │   (FastAPI, ECS Fargate task)      │
                    │                                    │
                    │   Wraps the existing               │
                    │   /opt/projects/splunk-ninja/      │
                    │   agent-gateway:                   │
                    │     dashboard-builder, optimizer,  │
                    │     theme, ML drift/quality/       │
                    │     lifecycle, ES enrichment,      │
                    │     feedback                       │
                    │                                    │
                    │   Reaches customer Splunk          │
                    │   over HTTPS (per-org token        │
                    │   from KMS-wrapped GatewaySetting) │
                    └──────────────┬─────────────────────┘
                                   │
                                   ▼
                            Customer's Splunk
                            (cloud or internet-
                             reachable on-prem)

  Enterprise self-host: customer runs the splunk-ninja-svc + UI
  inside their own VPC, identical code, bypasses operator entirely.
```

### Component responsibilities

| Component | Repo | Role | New work? |
|---|---|---|---|
| Marketing site | `www.autometa.tech` | Public catalog, SEO, conversion | Add `/apps` route, `/apps/splunk-ninja` detail, nav `Log in` button, pricing copy |
| Operator web | `operator.autometa.tech/apps/web` | Authed UI shell, app launcher, connector mgmt | Build out almost everything — current state is empty Vite scaffold |
| Operator API | `operator.autometa.tech/apps/api` | Tenant context, identity, audit, usage, app installations, agent proxy | Add `App` + `AppInstallation` schema, `/v1/apps*` routes, proxy to `splunk-ninja-svc` |
| Operator DB | `operator.autometa.tech/packages/db` | Prisma schema | New migration: `App`, `AppInstallation`, augment existing schema |
| `splunk-ninja-svc` | `splunk-ninja/agent-gateway` (extended) | The agents themselves, multi-tenant-aware | Add tenant context to existing FastAPI, accept Splunk creds per request, package as a hosted service |
| Embedded SN React UI | `splunk-ninja/apps_source/Splunk_Ninja/ui-src` (ported) | Per-app experience inside operator | Port to `operator/apps/splunk-ninja-web` workspace, theme to operator dark |
| Self-host artifact | New: `splunk-ninja/deploy/enterprise/` | Single-tenant Dockerized stack | Compose file + docs, packaging pipeline |

---

## 4. Marketing Site Changes (www.autometa.tech)

**Repo location confirmed:** `/opt/projects/www.autometa.tech` (Next.js 16, React 19, Tailwind v4, MDX, glass-morphism design system already in place).

### Constraint — what stays untouched

The existing site's color palette, typography, layout, hero animation, glass-morphism component library, and all current routes (`/`, `/about`, `/projects`, `/blog`, `/contact`, `/privacy`) are **not modified**. The only file edited in the existing UI surface is `src/components/nav/NavBar.tsx` (and its `HamburgerMenu.tsx` companion) to add two items. Everything else is purely additive: new routes under `/apps`, new MDX content under `src/content/apps/`, no changes to design tokens, no changes to Tailwind config, no changes to existing components or pages.

### Nav additions

In `src/components/nav/NavBar.tsx`:

1. Add `{ label: 'Apps', href: '/apps' }` to `NAV_ITEMS` (between `Projects` and `Blog`).
2. Add a `Log in →` `GlassButton` (size `sm`, variant `secondary`) to the right-side action row, before `Book a Discovery Call`. Hidden on mobile; shown in the hamburger menu items.
3. Both desktop nav and hamburger menu items get updated.

### `/apps` route — catalog page

New `src/app/apps/page.tsx`. Layout:

- Hero: short tagline (e.g., "AI agents for the platforms you already run"), one-line elevator pitch, two CTAs (`Try Splunk Ninja` → operator login; `Book a Discovery Call` → existing contact flow).
- **Featured app card**: Splunk Ninja, full-width with screenshot, value props, "Available now" pill, "Launch app" CTA. Built with existing `GlassCard`.
- **Coming-soon grid**: 3 cards for Elastic Ninja, Datadog Ninja, Snowflake Ninja. "Coming soon" pill. Clicking opens a small modal capturing email interest (Resend form, same as contact).
- Pricing tier strip at the bottom (Starter / Pro / Enterprise) — copy only, no checkout. CTA per tier links to: Starter → operator signup; Pro → operator signup with intent param; Enterprise → contact form pre-filled with "Enterprise inquiry".
- SEO `metadata` export per Next.js conventions; structured data (`Product` schema per app).

### `/apps/splunk-ninja` route — detail page

New `src/app/apps/splunk-ninja/page.tsx`. Sections:

1. Hero with logo + tagline + `Launch app` + `Book a demo` CTAs.
2. **What it does** — three feature areas: AI dashboard builder, ML monitoring (drift/quality/lifecycle), Telemetry optimization (with screenshots from existing splunk-ninja UI).
3. **How it works** — diagram of operator → splunk-ninja-svc → customer Splunk. Mention "your data stays in your Splunk; we orchestrate."
4. **Pricing for this app** — same tier matrix as `/apps`, scoped to Splunk Ninja.
5. **Self-host option** — Enterprise tier callout: "Run it entirely inside your VPC. Same code, your infrastructure, your network. Contact for licensing."
6. FAQ + CTA.

### Visual language

Stays glass-morphism (existing `GlassPanel`, `GlassCard`, `GlassButton`, `GlassContainer`). No design system changes. Operator-themed dark elements (the "preview" screenshots) appear as content *within* glass cards — preserves the warm-inviting marketing tone while letting visitors see the dense console aesthetic of the actual product.

### Content sourcing

Per-app copy lives in MDX under `src/content/apps/` (matches existing blog pattern). One MDX per app — `splunk-ninja.mdx` for now. Frontmatter: `title`, `tagline`, `status` (`available` / `coming-soon`), `tier`, `platformType`. The `/apps` catalog reads the directory and renders cards.

---

## 5. Operator Portal — UI Shell (operator.autometa.tech/apps/web)

The current `apps/web` is a near-empty Vite scaffold. We build out:

### Auth flow

1. User clicks `Log in →` on marketing site → redirects to `operator.autometa.tech/login`.
2. Operator initiates Cognito Hosted UI flow with PKCE; Google federation is the primary IdP (per AGENTS.md), Microsoft Entra ID and Okta also configured.
3. On callback, operator's React app exchanges code → tokens, persists the access token in an HttpOnly cookie (set by API), and bootstraps via `GET /v1/me`.
4. `/v1/me` returns user + memberships. First-time users with no membership land on `/onboarding` (organization creation form). Existing users land on `/workspace/<active-org-slug>/apps`.

### App routes

| Route | Purpose |
|---|---|
| `/login` | Cognito redirect kickoff |
| `/callback` | Token exchange + session bootstrap |
| `/onboarding` | New-user flow: name your organization, choose tier (defaults to Starter) |
| `/workspace/:orgSlug/apps` | Apps launcher — installed apps + available apps |
| `/workspace/:orgSlug/apps/splunk-ninja` | The Splunk Ninja experience (ported UI) |
| `/workspace/:orgSlug/connectors` | Gateway/connector inventory (existing schema's `GatewaySetting` + `Connector`) |
| `/workspace/:orgSlug/connectors/new` | Add a Splunk connection (URL + token, encrypted via Secrets Manager) |
| `/workspace/:orgSlug/members` | Membership management (invite, role, suspend) |
| `/workspace/:orgSlug/usage` | Token + cost telemetry (existing `UsageRecord`) |
| `/workspace/:orgSlug/audit` | Existing `/v1/audit-events` rendered |
| `/workspace/:orgSlug/settings` | Org name, slug, billing tier badge, danger-zone delete |

### App launcher — the `/apps` page inside operator

Three-section layout in the operator-theme dark console aesthetic (left sidebar workspace nav, main content area):

1. **Installed apps** — cards for apps this org has activated. Card shows: app name, connector status (healthy/warning/critical pill from `lastHealthStatus`), last activity timestamp, big `Open →` button.
2. **Available apps** — cards for apps the org could install but hasn't. Locked-tier apps show an `Upgrade` badge linking to billing.
3. **Coming soon** — same as marketing but rendered inside operator's theme.

### Splunk Ninja app experience

`/workspace/:orgSlug/apps/splunk-ninja`. The existing React UI (`/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src`) is *ported* (copied + re-themed) into a new operator monorepo workspace: `operator.autometa.tech/apps/splunk-ninja-web`.

- All API calls in the ported UI are redirected to operator's API: `/v1/apps/splunk-ninja/...` endpoints proxy to `splunk-ninja-svc`.
- Theme tokens swap to operator-theme.json values (CSS variable mapping).
- Tenant context is automatic — the operator API resolves `organizationId` from the same-origin session cookie and forwards to `splunk-ninja-svc` with that context.
- Integration approach: the ported UI is **built as a separate Vite bundle** and emits static assets into `apps/web/public/embedded/splunk-ninja/`. Operator's `apps/web` declares a React Router route at `/workspace/:orgSlug/apps/splunk-ninja` that mounts the bundle via a thin loader (one `<script type="module" src="/embedded/splunk-ninja/index.js">` + a known DOM mount point). No iframe, no module federation — just a sibling SPA loaded into a sub-route of the host SPA. This keeps build complexity low and lets the embedded UI evolve independently of the operator shell.
- The dashboard catalog, workflow status, theme picker, design consultant, etc. all work as they do today.

### Design system

Use the existing `design/operator-theme.json` as the source of truth. CSS variables defined there map to a Tailwind v4 `@theme` block. Existing splunk-ninja UI already uses Tailwind + shadcn-style primitives, so the port is mostly a CSS-variable swap + a few component-style overrides.

---

## 6. Backend Extensions (operator.autometa.tech/apps/api)

### New Prisma models

```prisma
model App {
  id            String        @id @default(cuid())
  slug          String        @unique           // "splunk-ninja"
  name          String                            // "Splunk Ninja"
  tagline       String
  platformType  PlatformType                      // splunk
  status        AppStatus     @default(available) // available | coming_soon | retired
  minTier       PricingTier   @default(starter)   // starter | pro | enterprise
  serviceUrl    String?                           // internal URL of splunk-ninja-svc
  iconUrl       String?
  createdAt     DateTime      @default(now())
  installations AppInstallation[]
}

model AppInstallation {
  id               String       @id @default(cuid())
  organizationId   String
  appId            String
  installedById    String
  gatewaySettingId String?      // primary connector for this app
  config           Json         @default("{}")
  enabledAt        DateTime     @default(now())
  organization     Organization @relation(fields: [organizationId], references: [id], onDelete: Cascade)
  app              App          @relation(fields: [appId], references: [id])
  installedBy      User         @relation(fields: [installedById], references: [id])
  gatewaySetting   GatewaySetting? @relation(fields: [gatewaySettingId], references: [id], onDelete: SetNull)

  @@unique([organizationId, appId])
  @@index([organizationId])
}

enum AppStatus { available coming_soon retired }
enum PricingTier { starter pro enterprise }
```

Augment existing models with the back-relations and a tier column:

- `Organization`: add `tier PricingTier @default(starter)` column + `appInstallations AppInstallation[]`
- `User`: add `appInstallations AppInstallation[]` (for the `installedBy` relation)
- `GatewaySetting`: add `appInstallations AppInstallation[]`

The existing `Connector` model overlaps conceptually with `AppInstallation`. We keep both: `Connector` is a *raw platform connection* (one Splunk, one Datadog); `AppInstallation` is a *productized bundle of agents using a connector*. An Acme org with one Splunk connector and the Splunk Ninja app installed has 1 `Connector` + 1 `AppInstallation` linking it.

### New API routes

| Route | Purpose |
|---|---|
| `GET  /v1/apps` | List all apps + this org's installation status for each |
| `GET  /v1/apps/:slug` | App detail |
| `POST /v1/apps/:slug/install` | Install an app into the current org (requires sufficient tier, gateway) |
| `DELETE /v1/apps/:slug` | Uninstall |
| `POST /v1/apps/splunk-ninja/workflows` | Start a Splunk Ninja workflow (proxy to splunk-ninja-svc) |
| `GET  /v1/apps/splunk-ninja/workflows/:id` | Workflow status (poll or upgrade to SSE) |
| `GET  /v1/apps/splunk-ninja/workflows/:id/stream` | SSE stream for workflow events |
| `GET  /v1/apps/splunk-ninja/artifacts` | List artifacts produced by this org's workflows |

Each Splunk Ninja proxy route:
1. Resolves tenant + active org from JWT (existing `requireTenant`).
2. Fetches the org's `AppInstallation` for `splunk-ninja`.
3. Pulls the linked `GatewaySetting` + decrypts credential from Secrets Manager.
4. Forwards to `splunk-ninja-svc` with `X-Organization-Id`, `X-User-Id`, and a short-lived signed token containing Splunk URL + credential ref (or the bare credential if Secrets Manager rotation isn't ready).
5. Records a `WorkflowRun` row + audit event + usage record (token counts from Anthropic responses).

### Auth — the cross-domain handoff

Cognito Hosted UI runs at a Cognito-managed domain. After token exchange, operator sets an HttpOnly cookie scoped to `operator.autometa.tech` only (not the parent domain — narrower scope, fewer XSS-adjacent risks). The marketing site does **not** read auth state. The `Log in →` button on `www` always redirects to `operator.autometa.tech/login?next=/workspace`; operator decides whether to prompt or skip Cognito based on whether the cookie is present and valid. Marketing site does not call operator APIs directly — no CORS dance needed.

For the embedded Splunk Ninja UI inside operator: same-origin cookie is automatically sent on `fetch` calls to `/v1/apps/splunk-ninja/*`. No token-passing via window.postMessage needed.

---

## 7. Splunk Ninja Integration

### Where `splunk-ninja-svc` runs

- **Dev:** local Docker container next to operator's `npm run dev:local` compose. Bind-mounts the source from `/opt/projects/splunk-ninja/agent-gateway` for live reload.
- **Production:** ECS Fargate task in the operator CDK stack, behind operator's internal ALB. One service, shared across tenants (per Approach 1 from brainstorming). Autoscaling by request rate.

### `splunk-ninja-svc` — hosted edition of the agent-gateway

The existing FastAPI app at `/opt/projects/splunk-ninja/agent-gateway/src/main.py` becomes the basis for `splunk-ninja-svc`. Changes:

1. **Tenant context middleware**: every request must carry `X-Organization-Id` + `X-User-Id` + Splunk credentials (URL + token, passed in a signed header from operator). The existing `get_settings()` env-var model is replaced by per-request tenant config.
2. **Splunk client per request**: the current `SplunkClient` is instantiated globally; refactor to a factory that builds a tenant-scoped client from the per-request Splunk credentials. The MCP servers configured in `agent-gateway` are replaced with direct-HTTPS calls using `httpx.AsyncClient` against the customer's Splunk REST API.
3. **No HEC writer to operator's Splunk**: in hosted mode, agent logs go to CloudWatch, not to a customer's HEC. Per-tenant Splunk writes only happen when the agent is producing output the customer asked for (e.g., a saved search).
4. **Workflow events to operator**: every meaningful step (agent started, tool called, artifact created) is POSTed back to operator's `/internal/v1/workflows/:id/events`. Operator persists `WorkflowRun` updates + emits SSE to the connected UI.
5. **Artifact storage**: dashboards/exports are uploaded to operator's S3 bucket (Secrets Manager-issued presigned URL), then registered as `Artifact` rows. The current local filesystem `projects/<app>/` layout becomes S3-keyed: `s3://autometa-operator-artifacts/<org>/<app>/dashboards/...`.

### React UI port

Source: `/opt/projects/splunk-ninja/apps_source/Splunk_Ninja/ui-src`
Destination: `/opt/projects/operator.autometa.tech/apps/splunk-ninja-web`

Steps:

1. Copy `src/`, `package.json`, `vite.config.ts`, `tsconfig.json` into the new workspace location.
2. Update `package.json` `name` to `@autometa/splunk-ninja-web` and add to root `workspaces`.
3. Refactor API base URL to use `import.meta.env.VITE_OPERATOR_API_URL` + `/v1/apps/splunk-ninja` prefix.
4. Replace any auth assumptions (the current UI assumes it's embedded in Splunk Web with session cookies) — use the same-origin HttpOnly cookie set by operator on `operator.autometa.tech` (see §5 Auth + §6 Auth cross-domain handoff). No Bearer-token shuttling needed; `fetch` includes the cookie automatically.
5. Apply operator-theme.json CSS variables — replace existing palette imports with operator's. shadcn primitives stay the same; tokens shift.
6. Build output writes into `operator.autometa.tech/apps/web/public/embedded/splunk-ninja/`. Operator's `apps/web` mounts the bundle at `/workspace/:orgSlug/apps/splunk-ninja` (see §5 "Integration approach" for the loader pattern).

### Per-tenant Splunk credential flow

1. User adds a connector via `/workspace/:orgSlug/connectors/new`: URL + token + optional verify-TLS toggle.
2. Operator API stores URL in Postgres (`GatewaySetting.baseUrl`), token in AWS Secrets Manager under `autometa/operator/<orgSlug>/splunk/<gatewaySettingId>`, stores ARN as `credentialRef`, stores last 4 chars as `credentialLastFour`.
3. Operator triggers a healthcheck: `splunk-ninja-svc /healthcheck` with the credential → updates `lastHealthStatus`.
4. When a user runs a workflow, operator decrypts the token, signs it into a 5-minute JWT (claims: `org`, `user`, `splunkBaseUrl`, `splunkToken`, `exp`), passes to `splunk-ninja-svc`. Plaintext token never crosses the operator → svc network boundary unencrypted (TLS) and never lives in operator's logs or DB.

---

## 8. Pricing Tiers

| Tier | Price (placeholder copy) | What's included | Self-host? |
|---|---|---|---|
| **Starter** | $0 / Free during beta | 1 connector, 1 user, 100 workflow runs/month, community support | No |
| **Pro** | $299 / mo (placeholder) | 5 connectors, 10 users, 5000 workflow runs/month, email support, multiple apps when available | No |
| **Enterprise** | Contact sales | Unlimited, SSO, audit log export, priority support | **Yes** — self-hosted Splunk Ninja stack + 1 year of updates |

Marketing copy emphasizes that Enterprise is the only path to keep data fully inside your network. This is the upsell for security-conscious / regulated customers. Pricing implementation (Stripe, metering, enforcement) is a separate spec — for this project, marketing copy and a `tier` column on Organization are all that ship.

---

## 9. Enterprise Self-Host Artifact

### Scope

Ship exactly what's at `/opt/projects/splunk-ninja` today, hardened for production use by a third party. Specifically: the React UI (built and served by the agent-gateway via FastAPI static), the Python agent-gateway (the `splunk-ninja-svc` code with the multi-tenant context stripped — back to single-tenant for self-host), the MCP servers, and the Splunk app templates (`apps_source/`).

### Packaging

New directory: `/opt/projects/splunk-ninja/deploy/enterprise/`:

- `Dockerfile` — multi-stage build: builds the React UI, installs Python deps, exposes 8443
- `docker-compose.yml` — single-node compose: app + Postgres (for run history) + optional MinIO (artifact storage)
- `README.md` — install guide, env var reference, license activation
- `LICENSE.md` — enterprise license terms (placeholder, legal review out-of-scope)

### Licensing

Simple HMAC-signed license key, checked at startup against an Autometa-hosted license server. Online check once per 24h; cached for 7 days; degraded read-only mode if expired. Implementation deferred but the data model includes a `licenseKey` env var. (This is a placeholder — real licensing is its own project.)

### Update channel

Tag releases as `splunk-ninja-enterprise/vX.Y.Z` on the splunk-ninja repo. Enterprise customers get a private GitHub Container Registry pull token. No auto-updates; they pull when they choose.

---

## 10. Visual Design Reference

- **Marketing (`www.autometa.tech`)**: keep existing glass-morphism. Apps surface uses existing `GlassCard` / `GlassPanel` / `GlassButton`. Color accents from existing brand-amber (`#FFB347` / `#FF9000`).
- **Portal (`operator.autometa.tech`)**: `design/operator-theme.json` as source of truth. Dark slate canvas (`#0D1117`), three-tier panel depth, teal primary (`#00E5AA`), blue links (`#44B5FF`), warm status colors. Density over decoration.
- **Embedded Splunk Ninja UI**: inherits operator-theme. The existing splunk-ninja React UI palette is close enough to operator-theme that the port is mostly a CSS variable remapping, not a redesign.

Visual companion mockup pushed: see `.superpowers/brainstorm/<session>/content/design-preview.html` for a side-by-side of marketing `/apps` and operator app launcher.

---

## 11. Decomposition into Milestones

The above is too big for one execution cycle. Decompose into six milestones, each its own plan-phase + execute-phase. Order is enforceable:

| # | Milestone | Repo(s) | Deliverable | Blocks |
|---|---|---|---|---|
| **M1** | Marketing `/apps` catalog + nav `Log in` | `www.autometa.tech` | `/apps`, `/apps/splunk-ninja` routes live; `Log in` button (initially links to `operator.autometa.tech/login` placeholder); pricing tier copy | — |
| **M2** | Operator login + empty app launcher | `operator.autometa.tech` | Cognito Hosted UI working end-to-end; `/workspace/:org/apps` renders installed/available/coming-soon (no real apps yet, just hardcoded list); workspace nav scaffolded | M1 |
| **M3** | App + AppInstallation schema + connector mgmt UI | `operator.autometa.tech` | Prisma migration; `/v1/apps*` routes; `/workspace/:org/connectors` UI with add/edit/delete + healthcheck; Splunk connector working | M2 |
| **M4** | Splunk Ninja embedded experience | `operator.autometa.tech` + `splunk-ninja` | `splunk-ninja-svc` deployed (per-tenant config); UI ported to `apps/splunk-ninja-web`; one workflow (e.g., dashboard build from prompt) runs end-to-end inside operator against a real connected Splunk | M3 |
| **M5** | Workspace polish: members, usage, audit, settings | `operator.autometa.tech` | Remaining workspace nav items fully implemented | M4 |
| **M6** | Enterprise self-host artifact | `splunk-ninja` | Dockerfile + compose + docs; one external customer can spin it up locally with their own Splunk | M3 (independent of M4) |

M1 + M2 can run in parallel (different repos, no shared work). M6 can start any time after M3 — it forks the existing splunk-ninja code with the multi-tenant logic stripped out.

---

## 12. Testing Checklist (per-milestone)

User prefers test checklists over interactive UAT checkpoints. Each milestone exits when its checklist passes.

### M1 — Marketing apps catalog

- [ ] `/apps` route renders with featured Splunk Ninja card + 3 coming-soon cards
- [ ] `/apps/splunk-ninja` renders with all sections (hero, features, pricing, self-host, FAQ)
- [ ] Nav `Apps` link active state highlights correctly
- [ ] Nav `Log in →` button visible on desktop, present in hamburger on mobile
- [ ] `Log in →` redirects to `operator.autometa.tech/login` (placeholder OK for M1)
- [ ] Coming-soon modal captures email via Resend
- [ ] Pricing tier copy renders correctly on both `/apps` and `/apps/splunk-ninja`
- [ ] Lighthouse perf score >= existing pages' baseline
- [ ] Metadata + structured data validate

### M2 — Operator login + empty launcher

- [ ] Cognito Hosted UI redirects from `/login`
- [ ] Google federation login completes
- [ ] First-login user lands on `/onboarding`, can create org, lands at `/workspace/:slug/apps`
- [ ] Returning user lands at active workspace
- [ ] HttpOnly cookie persists session across reload
- [ ] Logout clears session + redirects to `www.autometa.tech`
- [ ] App launcher renders the hardcoded Splunk Ninja card with "Not yet installed" state
- [ ] All workspace nav items render skeleton pages (clickable, no 404)

### M3 — Schema + connector mgmt

- [ ] `npx prisma migrate dev` applies cleanly
- [ ] `App` rows seeded for splunk-ninja + 3 coming-soon
- [ ] `POST /v1/apps/splunk-ninja/install` creates an `AppInstallation` (with no gateway yet)
- [ ] `/workspace/:org/connectors/new` UI accepts URL + token, encrypts via Secrets Manager
- [ ] Healthcheck button triggers actual Splunk REST call, updates `lastHealthStatus`
- [ ] Edit connector swaps token without leaking old token
- [ ] Delete connector cascades correctly (Splunk Ninja installation goes to "no gateway" state, not deleted)
- [ ] All endpoints scoped by `organizationId` — cross-org attempts return 403

### M4 — Splunk Ninja embedded

- [ ] `splunk-ninja-svc` deployed (Fargate task or local Docker for dev)
- [ ] React UI loads at `/workspace/:org/apps/splunk-ninja` with operator theme applied
- [ ] One workflow (recommended: "Build a dashboard from natural language") runs end-to-end
- [ ] Workflow steps stream via SSE to the UI
- [ ] Resulting dashboard JSON saves as `Artifact` row + S3 object
- [ ] `WorkflowRun` row created with token + cost telemetry
- [ ] Audit event recorded
- [ ] Cross-tenant Splunk credentials cannot leak (test: org A's workflow attempts to read org B's connector → 403)

### M5 — Workspace polish

- [ ] `/workspace/:org/members` lists memberships, invite-by-email flow works
- [ ] Role changes audit-logged
- [ ] `/workspace/:org/usage` shows token + cost by user + by workflow
- [ ] `/workspace/:org/audit` shows audit events with filters
- [ ] `/workspace/:org/settings` lets owner rename org, see tier, delete (with confirmation)

### M6 — Enterprise self-host

- [ ] `docker compose up` brings up the stack on a clean Ubuntu VM
- [ ] License key validated on startup
- [ ] One external test user runs a dashboard-build workflow against their own Splunk
- [ ] No outbound calls to operator.autometa.tech except license check
- [ ] Update procedure documented + verified (pull new image, restart)

---

## 13. Risks & Open Questions

| Risk | Mitigation | Status |
|---|---|---|
| Splunk on-prem customers' firewall won't allow autometa cloud → their Splunk | Self-host upsell (Enterprise tier) is the answer | Accepted |
| Single shared `splunk-ninja-svc` means tenant isolation is logical, not physical | Every code path scoped by `organizationId`; cross-tenant tests in M4 exit criteria; Approach 2 (Fargate per tenant) deferred but not foreclosed | Accepted for v1 |
| Cognito + custom roles + Prisma `Membership` may diverge | API always treats Prisma as source of truth for roles; Cognito only provides identity | Accepted |
| Operator design system (operator-theme.json) hasn't been built into Tailwind tokens yet | Part of M2 — must produce a `@theme` block in operator's web Tailwind config | Tracked |
| The existing splunk-ninja React UI was written for in-Splunk-Web embedding, not standalone operator | Port + adaptation are part of M4; some auth/session assumptions need rewiring | Tracked |
| "Apps" in operator overlaps with "Connectors" — could confuse users | UX-test the language in M2; consider renaming "Connectors" to "Data sources" if it sticks | Open |
| Billing tier enforcement not in scope but `tier` column shipped | Document explicitly: tier enforcement is a future spec; current behavior is permissive | Accepted |
| splunk-ninja's existing `agent-gateway` assumes one set of Splunk creds via env vars | Refactor for per-request creds is meaningful; estimate 1-2 weeks of M4 | Tracked |

### Open questions for user

- **Billing provider**: Stripe presumed but not confirmed. Spec defers but if there's a preference (Paddle, Lemon Squeezy) flag it now to avoid rework in the billing spec.
- **Cognito user pool**: does one already exist in AWS, or do we create fresh in M2?
- **Domain / DNS**: is `operator.autometa.tech` already pointed somewhere, or do we configure as part of M2 deploy?
- **Marketing copy for Enterprise pricing**: actual price ("Contact us" placeholder) — when will real numbers be ready?
- **Coming-soon apps**: Elastic / Datadog / Snowflake — confirm these are the right 3 to tease, or swap (e.g., AWS CloudWatch is in the operator enum but not in my mockup).

---

## 14. Out of Scope

- Stripe wiring and metering enforcement
- Apps beyond Splunk Ninja (each future app is its own design)
- Per-tenant Fargate orchestration (Approach 2 from brainstorming)
- Customer-side runner protocol (Approach 3)
- Marketing site redesign
- New AI agent capabilities (Splunk Ninja's agent set is taken as-is)

---

**End of design. Awaiting user review before invoking writing-plans skill for the M1+M2 implementation plans.**

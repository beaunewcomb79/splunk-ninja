# M2 — Operator Login + Empty App Launcher (operator.autometa.tech) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the current static mock at `apps/web/src/main.tsx` with a real routed React app that handles Cognito Hosted UI login (PKCE), persists session via a same-origin HttpOnly cookie, supports first-time-user onboarding (create org), and renders an empty workspace shell with an app launcher showing a hardcoded Splunk Ninja card. On the backend (`apps/api`), add cookie auth alongside Bearer, the OAuth callback endpoint that exchanges the Cognito code, an organization-creation endpoint for onboarding, and remove the existing auto-create-`dev-operators`-org behavior for real users.

**Architecture:** Two workspaces touched. `apps/api` (Fastify) gains three new routes (`/v1/auth/login`, `/v1/auth/callback`, `/v1/auth/logout`), one cookie plugin, and a `POST /v1/organizations` endpoint. `apps/web` (Vite + React) gains React Router, an auth bootstrap that reads `/v1/me`, a theme layer derived from `design/operator-theme.json`, and a workspace shell with sidebar + skeleton pages. No new database tables (M3 adds `App`/`AppInstallation`); the app launcher renders from a hardcoded TS array for now.

**Tech Stack:** Existing — Fastify 5, Prisma 6, jose, Vite 6, React 19. New deps — `@fastify/cookie`, `react-router-dom`, `vitest`, `@testing-library/react`, `happy-dom`, `supertest`. Cognito Hosted UI flow uses PKCE (code_verifier + code_challenge stored in a short-lived HttpOnly cookie during the round-trip).

**Spec reference:** `docs/superpowers/specs/2026-05-18-autometa-portal-design.md` §3, §5, §6, §12 (M2 checklist).

**Working directory for every task:** `/opt/projects/operator.autometa.tech`

**Required env vars (document in `.env.example` before starting Cognito work):**

```
# Existing
COGNITO_ISSUER=https://cognito-idp.us-east-1.amazonaws.com/us-east-1_xxxxx
COGNITO_CLIENT_ID=<app-client-id>
COGNITO_USER_POOL_ID=us-east-1_xxxxx
DATABASE_URL=postgres://...
WEB_ORIGIN=https://operator.autometa.tech

# New for M2
API_ORIGIN=https://operator.autometa.tech
COGNITO_REDIRECT_URI=https://operator.autometa.tech/v1/auth/callback
COGNITO_LOGOUT_URI=https://www.autometa.tech
COGNITO_CLIENT_SECRET=<app-client-secret-if-confidential>
COGNITO_HOSTED_UI_DOMAIN=https://auth.autometa.tech  # custom domain or cognito-idp default
SESSION_COOKIE_NAME=__sn_session
SESSION_COOKIE_SECURE=true   # set false in local dev over http
SESSION_COOKIE_DOMAIN=operator.autometa.tech  # omit in local dev
PKCE_COOKIE_NAME=__sn_pkce
STATE_SIGNING_SECRET=<random-64-char>
```

In dev (`NODE_ENV=development`), the existing `dev-token` bypass remains usable as a Bearer token for API testing without Cognito.

---

## File Structure

### apps/api — Created

| Path | Responsibility |
|---|---|
| `apps/api/src/auth/cookie.ts` | Cookie name/options helpers; serialize/clear session and PKCE cookies |
| `apps/api/src/auth/pkce.ts` | Generate `code_verifier`, `code_challenge`, signed `state` value |
| `apps/api/src/auth/login.ts` | `GET /v1/auth/login` → set PKCE cookie, redirect to Cognito Hosted UI |
| `apps/api/src/auth/callback.ts` | `GET /v1/auth/callback` → exchange code, set session cookie, redirect |
| `apps/api/src/auth/logout.ts` | `POST /v1/auth/logout` → clear session cookie, redirect to Cognito logout |
| `apps/api/src/auth/routes.ts` | Wire login/callback/logout into Fastify |
| `apps/api/src/organizations/routes.ts` | `POST /v1/organizations` — create org + owner membership for current user |
| `apps/api/src/auth/cookie.test.ts` | Vitest unit tests for cookie helpers |
| `apps/api/src/auth/pkce.test.ts` | Vitest unit tests for PKCE + state helpers |
| `apps/api/src/auth/callback.test.ts` | Vitest unit test for callback logic (with fetch mocked) |
| `apps/api/src/organizations/routes.test.ts` | Supertest integration test for org creation |
| `apps/api/vitest.config.ts` | Vitest config (node env, path alias to src) |
| `apps/api/tests/setup.ts` | Test setup (sets NODE_ENV, env defaults) |

### apps/api — Modified

| Path | Change |
|---|---|
| `apps/api/src/config/env.ts` | Add new env vars (Cognito redirect, cookie names, signing secret) with Zod validation |
| `apps/api/src/auth/context.ts` | Read session cookie OR Bearer; stop auto-creating "dev-operators" org for non-dev-token principals; allow no-membership users (set `tenant.organizationId = null`) |
| `apps/api/src/auth/types.ts` | `TenantContext.organizationId` becomes `string \| null`; add `role: OrganizationRole \| null` |
| `apps/api/src/server.ts` | Register `@fastify/cookie`; wire new auth routes + org routes; loosen `/v1/me` so it returns 200 with empty memberships |
| `apps/api/package.json` | Add deps: `@fastify/cookie`; devDeps: `vitest`, `supertest`, `@types/supertest`, `happy-dom` |

### apps/web — Created

| Path | Responsibility |
|---|---|
| `apps/web/src/App.tsx` | Top-level component with `<BrowserRouter>` + routes |
| `apps/web/src/theme.ts` | Imports `operator-theme.json` and exports CSS-variable bindings |
| `apps/web/src/api/client.ts` | `fetch` wrapper with `credentials: 'include'` and JSON helpers |
| `apps/web/src/api/queries.ts` | `useMe()` hook that loads `/v1/me`, plus `createOrganization()` |
| `apps/web/src/auth/AuthProvider.tsx` | React context — holds current user + active org; redirects on 401 |
| `apps/web/src/auth/RequireAuth.tsx` | Route guard that redirects unauthenticated users to `/login` |
| `apps/web/src/pages/LoginPage.tsx` | Renders "Sign in with Google" button → redirects browser to `/v1/auth/login?next=…` |
| `apps/web/src/pages/CallbackPage.tsx` | Page rendered briefly during return-from-Cognito; reads next URL from query and navigates |
| `apps/web/src/pages/OnboardingPage.tsx` | Form to create the first organization |
| `apps/web/src/pages/workspace/WorkspaceLayout.tsx` | Sidebar + main content layout for `/workspace/:orgSlug/*` |
| `apps/web/src/pages/workspace/AppsLauncherPage.tsx` | Apps catalog inside workspace; hardcoded apps array |
| `apps/web/src/pages/workspace/SkeletonPage.tsx` | Generic placeholder used by connectors/members/usage/audit/settings |
| `apps/web/src/pages/workspace/{ConnectorsPage,MembersPage,UsagePage,AuditPage,SettingsPage}.tsx` | One-line wrappers around `SkeletonPage` |
| `apps/web/src/components/workspace/Sidebar.tsx` | Workspace nav sidebar with org switcher |
| `apps/web/src/components/workspace/AppCard.tsx` | Per-app card in the launcher (installed / available / locked) |
| `apps/web/src/components/Spinner.tsx` | Small loading indicator |
| `apps/web/src/lib/apps.ts` | Hardcoded apps list (Splunk Ninja + 3 coming-soon) returned by a function for M2 |
| `apps/web/src/lib/apps.test.ts` | Vitest test for the hardcoded list shape |
| `apps/web/src/auth/AuthProvider.test.tsx` | Vitest test for redirect-on-401 behaviour |
| `apps/web/vitest.config.ts` | Vitest config (happy-dom, path alias) |
| `apps/web/tests/setup.ts` | testing-library matcher setup |

### apps/web — Modified

| Path | Change |
|---|---|
| `apps/web/src/main.tsx` | Strip the static mock; mount `<App />` instead |
| `apps/web/src/styles.css` | Replace mock-specific styles with theme-variable definitions + reset |
| `apps/web/index.html` | Title updates only |
| `apps/web/package.json` | Add deps: `react-router-dom`, `@tanstack/react-query`; devDeps: `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, `happy-dom` |
| `apps/web/tsconfig.json` | Add `@/*` path alias if not already configured |
| `apps/web/vite.config.ts` | Mirror the path alias |

---

## Tasks

### Task 1: Install API test runner

**Files:**
- Modify: `apps/api/package.json`
- Create: `apps/api/vitest.config.ts`
- Create: `apps/api/tests/setup.ts`

- [ ] **Step 1: Install dev deps**

Note: integration tests use Fastify's built-in `app.inject()` rather than supertest, so we only need vitest here.

```bash
cd /opt/projects/operator.autometa.tech
npm --workspace apps/api install -D vitest@^3.0.0
```

- [ ] **Step 2: Add test scripts to apps/api/package.json**

Inside the `"scripts"` block of `apps/api/package.json`, add:

```json
    "test": "vitest run",
    "test:watch": "vitest"
```

(Place these alongside the existing `dev`, `build`, `lint`, `typecheck` scripts — don't replace them.)

- [ ] **Step 3: Create apps/api/vitest.config.ts**

```ts
import { defineConfig } from 'vitest/config';
import path from 'node:path';

export default defineConfig({
  test: {
    environment: 'node',
    globals: true,
    setupFiles: ['./tests/setup.ts'],
    include: ['src/**/*.test.ts'],
  },
  resolve: {
    alias: { '@': path.resolve(__dirname, './src') },
  },
});
```

- [ ] **Step 4: Create apps/api/tests/setup.ts**

```ts
process.env.NODE_ENV ??= 'test';
process.env.WEB_ORIGIN ??= 'http://localhost:5173';
process.env.API_ORIGIN ??= 'http://localhost:4000';
process.env.COGNITO_ISSUER ??= 'https://example.test/issuer';
process.env.COGNITO_CLIENT_ID ??= 'test-client';
process.env.COGNITO_REDIRECT_URI ??= 'http://localhost:4000/v1/auth/callback';
process.env.COGNITO_HOSTED_UI_DOMAIN ??= 'https://auth.example.test';
process.env.SESSION_COOKIE_NAME ??= '__sn_session';
process.env.SESSION_COOKIE_SECURE ??= 'false';
process.env.PKCE_COOKIE_NAME ??= '__sn_pkce';
process.env.STATE_SIGNING_SECRET ??= 'test-secret-test-secret-test-secret-32!';
```

- [ ] **Step 5: Sanity-check**

```bash
npm --workspace apps/api run test 2>&1 | tail -10
```

Expected: "No test files found" — OK for now.

- [ ] **Step 6: Commit**

```bash
git add apps/api/package.json apps/api/vitest.config.ts apps/api/tests/setup.ts package-lock.json
git commit -m "chore(api): add vitest + supertest for backend testing"
```

---

### Task 2: Extend config/env.ts with M2 vars

**Files:**
- Modify: `apps/api/src/config/env.ts`

- [ ] **Step 1: Inspect the existing config to follow the pattern**

```bash
cat /opt/projects/operator.autometa.tech/apps/api/src/config/env.ts
```

- [ ] **Step 2: Replace the file**

Open `apps/api/src/config/env.ts` and replace its contents with:

```ts
import { z } from 'zod';
import { config as loadDotenv } from 'dotenv';

loadDotenv();

const Env = z.object({
  NODE_ENV: z.enum(['development', 'test', 'production']).default('development'),
  API_PORT: z.coerce.number().int().positive().default(4000),

  DATABASE_URL: z.string().url().optional(),
  WEB_ORIGIN: z.string().url(),
  API_ORIGIN: z.string().url(),

  COGNITO_ISSUER: z.string().url().optional(),
  COGNITO_CLIENT_ID: z.string().optional(),
  COGNITO_CLIENT_SECRET: z.string().optional(),
  COGNITO_USER_POOL_ID: z.string().optional(),
  COGNITO_REDIRECT_URI: z.string().url(),
  COGNITO_LOGOUT_URI: z.string().url().default('https://www.autometa.tech'),
  COGNITO_HOSTED_UI_DOMAIN: z.string().url(),

  SESSION_COOKIE_NAME: z.string().default('__sn_session'),
  SESSION_COOKIE_SECURE: z.coerce.boolean().default(true),
  SESSION_COOKIE_DOMAIN: z.string().optional(),
  PKCE_COOKIE_NAME: z.string().default('__sn_pkce'),
  STATE_SIGNING_SECRET: z.string().min(32),
});

export type AppConfig = z.infer<typeof Env>;

export function loadConfig(): AppConfig {
  const parsed = Env.safeParse(process.env);
  if (!parsed.success) {
    console.error('Invalid environment configuration:', parsed.error.flatten().fieldErrors);
    process.exit(1);
  }
  return parsed.data;
}
```

- [ ] **Step 3: Update .env.example**

If `apps/api/.env.example` exists, append the new vars (block at the top of this plan). If not, create it with the block content. Use:

```bash
cat /opt/projects/operator.autometa.tech/apps/api/.env.example 2>/dev/null || echo "(create new)"
```

then write the file with all vars from the env block at the top of this plan.

- [ ] **Step 4: Typecheck**

```bash
npm --workspace apps/api run typecheck 2>&1 | tail -10
```

Expected: no errors.

- [ ] **Step 5: Commit**

```bash
git add apps/api/src/config/env.ts apps/api/.env.example
git commit -m "feat(api): extend env schema with Cognito callback + session cookie vars"
```

---

### Task 3: PKCE + state utilities (TDD)

**Files:**
- Create: `apps/api/src/auth/pkce.ts`
- Create: `apps/api/src/auth/pkce.test.ts`

- [ ] **Step 1: Write failing tests**

```ts
// apps/api/src/auth/pkce.test.ts
import { describe, it, expect } from 'vitest';
import {
  generateCodeVerifier,
  codeChallengeFromVerifier,
  signState,
  verifyState,
} from './pkce';

describe('generateCodeVerifier', () => {
  it('returns a 43-128 char URL-safe string', () => {
    const v = generateCodeVerifier();
    expect(v.length).toBeGreaterThanOrEqual(43);
    expect(v.length).toBeLessThanOrEqual(128);
    expect(v).toMatch(/^[A-Za-z0-9_-]+$/);
  });
  it('returns a different value each call', () => {
    expect(generateCodeVerifier()).not.toBe(generateCodeVerifier());
  });
});

describe('codeChallengeFromVerifier', () => {
  it('produces a stable SHA-256-base64url string', async () => {
    const c = await codeChallengeFromVerifier('test-verifier');
    expect(c).toMatch(/^[A-Za-z0-9_-]+$/);
    expect(await codeChallengeFromVerifier('test-verifier')).toBe(c);
  });
});

describe('signState / verifyState', () => {
  const secret = 'test-secret-test-secret-test-secret-32!';
  it('round-trips a payload', () => {
    const signed = signState({ next: '/workspace' }, secret);
    const out = verifyState(signed, secret);
    expect(out).toEqual({ next: '/workspace' });
  });
  it('returns null for tampered state', () => {
    const signed = signState({ next: '/workspace' }, secret);
    const tampered = signed.slice(0, -1) + (signed.at(-1) === 'a' ? 'b' : 'a');
    expect(verifyState(tampered, secret)).toBeNull();
  });
  it('returns null for wrong secret', () => {
    const signed = signState({ next: '/x' }, secret);
    expect(verifyState(signed, 'different-secret-different-secret-32!')).toBeNull();
  });
});
```

- [ ] **Step 2: Run — should fail**

```bash
npm --workspace apps/api run test -- src/auth/pkce.test.ts 2>&1 | tail -15
```

Expected: FAIL (module not found).

- [ ] **Step 3: Implement**

```ts
// apps/api/src/auth/pkce.ts
import { createHash, createHmac, randomBytes, timingSafeEqual } from 'node:crypto';

function base64url(buf: Buffer): string {
  return buf.toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

export function generateCodeVerifier(): string {
  return base64url(randomBytes(48));
}

export async function codeChallengeFromVerifier(verifier: string): Promise<string> {
  return base64url(createHash('sha256').update(verifier).digest());
}

export function signState(payload: Record<string, unknown>, secret: string): string {
  const body = base64url(Buffer.from(JSON.stringify(payload), 'utf8'));
  const mac = base64url(createHmac('sha256', secret).update(body).digest());
  return `${body}.${mac}`;
}

export function verifyState(
  signed: string,
  secret: string,
): Record<string, unknown> | null {
  const idx = signed.lastIndexOf('.');
  if (idx < 0) return null;
  const body = signed.slice(0, idx);
  const mac = signed.slice(idx + 1);
  const expected = createHmac('sha256', secret).update(body).digest();
  let actual: Buffer;
  try {
    actual = Buffer.from(mac.replace(/-/g, '+').replace(/_/g, '/'), 'base64');
  } catch {
    return null;
  }
  if (actual.length !== expected.length) return null;
  if (!timingSafeEqual(actual, expected)) return null;
  try {
    const json = Buffer.from(body.replace(/-/g, '+').replace(/_/g, '/'), 'base64').toString('utf8');
    return JSON.parse(json) as Record<string, unknown>;
  } catch {
    return null;
  }
}
```

- [ ] **Step 4: Run — should pass**

```bash
npm --workspace apps/api run test -- src/auth/pkce.test.ts 2>&1 | tail -15
```

Expected: PASS (all 6 cases).

- [ ] **Step 5: Commit**

```bash
git add apps/api/src/auth/pkce.ts apps/api/src/auth/pkce.test.ts
git commit -m "feat(api): PKCE code verifier/challenge + signed state helpers"
```

---

### Task 4: Cookie helpers + @fastify/cookie (TDD)

**Files:**
- Modify: `apps/api/package.json` (add `@fastify/cookie`)
- Create: `apps/api/src/auth/cookie.ts`
- Create: `apps/api/src/auth/cookie.test.ts`

- [ ] **Step 1: Install dep**

```bash
npm --workspace apps/api install @fastify/cookie@^11.0.0
```

- [ ] **Step 2: Write failing tests**

```ts
// apps/api/src/auth/cookie.test.ts
import { describe, it, expect } from 'vitest';
import {
  sessionCookieOptions,
  pkceCookieOptions,
  clearCookieOptions,
} from './cookie';
import { loadConfig } from '../config/env';

const config = loadConfig();

describe('sessionCookieOptions', () => {
  it('is HttpOnly + SameSite=Lax + Path=/', () => {
    const opts = sessionCookieOptions(config);
    expect(opts.httpOnly).toBe(true);
    expect(opts.sameSite).toBe('lax');
    expect(opts.path).toBe('/');
  });
  it('Secure honors SESSION_COOKIE_SECURE', () => {
    const opts = sessionCookieOptions(config);
    expect(opts.secure).toBe(config.SESSION_COOKIE_SECURE);
  });
});

describe('pkceCookieOptions', () => {
  it('is short-lived (<= 600s) and HttpOnly', () => {
    const opts = pkceCookieOptions(config);
    expect(opts.httpOnly).toBe(true);
    expect(opts.maxAge ?? 0).toBeLessThanOrEqual(600);
    expect(opts.maxAge ?? 0).toBeGreaterThan(0);
  });
});

describe('clearCookieOptions', () => {
  it('returns past-expiry options', () => {
    const opts = clearCookieOptions(config);
    expect(opts.maxAge).toBe(0);
    expect(opts.path).toBe('/');
  });
});
```

- [ ] **Step 3: Run — should fail**

```bash
npm --workspace apps/api run test -- src/auth/cookie.test.ts 2>&1 | tail -10
```

Expected: FAIL.

- [ ] **Step 4: Implement**

```ts
// apps/api/src/auth/cookie.ts
import type { CookieSerializeOptions } from '@fastify/cookie';
import type { AppConfig } from '../config/env';

const SESSION_TTL = 60 * 60 * 24 * 7; // 7 days
const PKCE_TTL = 60 * 10; // 10 minutes

export function sessionCookieOptions(config: AppConfig): CookieSerializeOptions {
  const base: CookieSerializeOptions = {
    httpOnly: true,
    sameSite: 'lax',
    secure: config.SESSION_COOKIE_SECURE,
    path: '/',
    maxAge: SESSION_TTL,
  };
  if (config.SESSION_COOKIE_DOMAIN) base.domain = config.SESSION_COOKIE_DOMAIN;
  return base;
}

export function pkceCookieOptions(config: AppConfig): CookieSerializeOptions {
  return {
    httpOnly: true,
    sameSite: 'lax',
    secure: config.SESSION_COOKIE_SECURE,
    path: '/',
    maxAge: PKCE_TTL,
  };
}

export function clearCookieOptions(config: AppConfig): CookieSerializeOptions {
  return {
    httpOnly: true,
    sameSite: 'lax',
    secure: config.SESSION_COOKIE_SECURE,
    path: '/',
    maxAge: 0,
    ...(config.SESSION_COOKIE_DOMAIN ? { domain: config.SESSION_COOKIE_DOMAIN } : {}),
  };
}
```

- [ ] **Step 5: Run — should pass**

```bash
npm --workspace apps/api run test -- src/auth/cookie.test.ts 2>&1 | tail -10
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add apps/api/src/auth/cookie.ts apps/api/src/auth/cookie.test.ts apps/api/package.json package-lock.json
git commit -m "feat(api): cookie option helpers + @fastify/cookie dependency"
```

---

### Task 5: Update auth/types.ts to allow null org/role

**Files:**
- Modify: `apps/api/src/auth/types.ts`

- [ ] **Step 1: Inspect current types**

```bash
cat /opt/projects/operator.autometa.tech/apps/api/src/auth/types.ts
```

- [ ] **Step 2: Replace contents**

```ts
// apps/api/src/auth/types.ts
import type { OrganizationRole } from '@prisma/client';

export interface AuthenticatedPrincipal {
  subject: string;
  email: string;
  displayName?: string;
  identityProvider: string;
}

export interface TenantContext {
  userId: string;
  organizationId: string | null;
  role: OrganizationRole | null;
}
```

- [ ] **Step 3: Typecheck (will flag existing callers — fixed in Task 6)**

```bash
npm --workspace apps/api run typecheck 2>&1 | tail -20
```

Expected: type errors in `auth/context.ts` and possibly `server.ts` — that's expected.

- [ ] **Step 4: Commit**

```bash
git add apps/api/src/auth/types.ts
git commit -m "refactor(api): TenantContext.organizationId and role become nullable"
```

---

### Task 6: Refactor auth/context.ts — cookie support, stop auto-creating org

**Files:**
- Modify: `apps/api/src/auth/context.ts`

- [ ] **Step 1: Replace the file**

```ts
// apps/api/src/auth/context.ts
import type { FastifyInstance, FastifyReply, FastifyRequest } from 'fastify';
import type { AppConfig } from '../config/env.js';
import { prisma } from '../plugins/prisma.js';
import type { TenantContext } from './types.js';
import { verifyBearerToken } from './oidc.js';

declare module 'fastify' {
  interface FastifyRequest {
    tenant?: TenantContext;
    requestId: string;
  }
}

const UNAUTHENTICATED_PATHS = new Set<string>([
  '/healthz',
  '/readyz',
  '/v1/auth/login',
  '/v1/auth/callback',
  '/v1/auth/logout',
]);

export async function registerAuth(app: FastifyInstance, config: AppConfig) {
  app.addHook('preHandler', async (request: FastifyRequest, reply: FastifyReply) => {
    if (UNAUTHENTICATED_PATHS.has(request.url.split('?')[0])) return;

    // Try cookie first, then Bearer header.
    const sessionToken = request.cookies?.[config.SESSION_COOKIE_NAME];
    const authorization = request.headers.authorization;
    const bearer = authorization?.startsWith('Bearer ')
      ? authorization.slice('Bearer '.length)
      : undefined;
    const token = sessionToken ?? bearer;
    if (!token) {
      return reply.unauthorized('Missing session cookie or bearer token');
    }

    const principal = await verifyBearerToken(token, config);
    const isDevTokenPrincipal =
      config.NODE_ENV === 'development' && principal.subject === 'dev-user';

    const user = await prisma.user.upsert({
      where: { externalSubject: principal.subject },
      create: {
        externalSubject: principal.subject,
        email: principal.email,
        displayName: principal.displayName,
        identityProvider: principal.identityProvider,
        // Auto-create the "Dev Operators" org ONLY for the dev-token bypass;
        // real Cognito principals onboard via POST /v1/organizations.
        ...(isDevTokenPrincipal
          ? {
              memberships: {
                create: {
                  role: 'owner',
                  organization: {
                    create: { slug: 'dev-operators', name: 'Dev Operators' },
                  },
                },
              },
            }
          : {}),
      },
      update: {
        email: principal.email,
        displayName: principal.displayName,
        identityProvider: principal.identityProvider,
      },
      include: {
        memberships: {
          where: { status: 'active' },
          orderBy: { createdAt: 'asc' },
          take: 1,
        },
      },
    });

    const membership = user.memberships[0];
    request.tenant = {
      userId: user.id,
      organizationId: membership?.organizationId ?? null,
      role: membership?.role ?? null,
    };
  });
}

export function requireTenant(request: FastifyRequest): TenantContext {
  if (!request.tenant) throw new Error('Missing tenant context');
  return request.tenant;
}

/** Routes that need an active org call this instead of requireTenant. */
export function requireOrg(
  request: FastifyRequest,
): TenantContext & { organizationId: string; role: NonNullable<TenantContext['role']> } {
  const tenant = requireTenant(request);
  if (!tenant.organizationId || !tenant.role) {
    throw Object.assign(new Error('No active organization'), { statusCode: 403 });
  }
  return tenant as TenantContext & { organizationId: string; role: NonNullable<TenantContext['role']> };
}
```

- [ ] **Step 2: Update existing callers in server.ts**

In `apps/api/src/server.ts`, the existing `/v1/overview` and `/v1/audit-events` handlers call `requireTenant(request)` and then read `tenant.organizationId`. Replace those calls with `requireOrg(request)` so they still 403 when the user has no org:

```ts
// at the top of server.ts add
import { registerAuth, requireOrg } from './auth/context.js';
```

In `/v1/overview` and `/v1/audit-events`, change:

```ts
const tenant = requireTenant(request);
```

to:

```ts
const tenant = requireOrg(request);
```

(Leave `/v1/me` using `requireTenant` since it must work without an org.)

- [ ] **Step 3: Update /v1/me to handle no-membership case**

In `apps/api/src/server.ts`, replace the existing `/v1/me` handler with:

```ts
app.get('/v1/me', async (request) => {
  const tenant = requireTenant(request);
  const user = await prisma.user.findUniqueOrThrow({
    where: { id: tenant.userId },
    include: {
      memberships: {
        include: { organization: true },
        orderBy: { createdAt: 'asc' },
      },
    },
  });
  return {
    user: {
      id: user.id,
      email: user.email,
      displayName: user.displayName,
      identityProvider: user.identityProvider,
    },
    organizations: user.memberships.map((m) => ({
      id: m.organizationId,
      name: m.organization.name,
      slug: m.organization.slug,
      role: m.role,
    })),
    activeOrganizationId: tenant.organizationId,
  };
});
```

(Behaviorally: returns 200 with `organizations: []` for new users; the web app routes them to `/onboarding`.)

- [ ] **Step 4: Typecheck**

```bash
npm --workspace apps/api run typecheck 2>&1 | tail -10
```

Expected: no errors.

- [ ] **Step 5: Commit**

```bash
git add apps/api/src/auth/context.ts apps/api/src/server.ts
git commit -m "feat(api): cookie+bearer auth, no auto-org for real users, requireOrg helper"
```

---

### Task 7: Build login + callback + logout routes

**Files:**
- Create: `apps/api/src/auth/login.ts`
- Create: `apps/api/src/auth/callback.ts`
- Create: `apps/api/src/auth/logout.ts`
- Create: `apps/api/src/auth/routes.ts`
- Create: `apps/api/src/auth/callback.test.ts`

- [ ] **Step 1: Implement login**

```ts
// apps/api/src/auth/login.ts
import type { FastifyReply, FastifyRequest } from 'fastify';
import type { AppConfig } from '../config/env.js';
import {
  generateCodeVerifier,
  codeChallengeFromVerifier,
  signState,
} from './pkce.js';
import { pkceCookieOptions } from './cookie.js';

export function makeLoginHandler(config: AppConfig) {
  return async function loginHandler(
    request: FastifyRequest<{ Querystring: { next?: string } }>,
    reply: FastifyReply,
  ) {
    const verifier = generateCodeVerifier();
    const challenge = await codeChallengeFromVerifier(verifier);
    const state = signState(
      { next: request.query.next ?? '/workspace', nonce: Math.random().toString(36) },
      config.STATE_SIGNING_SECRET,
    );

    reply.setCookie(config.PKCE_COOKIE_NAME, verifier, pkceCookieOptions(config));

    const url = new URL(`${config.COGNITO_HOSTED_UI_DOMAIN}/oauth2/authorize`);
    url.searchParams.set('response_type', 'code');
    url.searchParams.set('client_id', config.COGNITO_CLIENT_ID ?? '');
    url.searchParams.set('redirect_uri', config.COGNITO_REDIRECT_URI);
    url.searchParams.set('scope', 'openid email profile');
    url.searchParams.set('code_challenge', challenge);
    url.searchParams.set('code_challenge_method', 'S256');
    url.searchParams.set('state', state);

    return reply.redirect(url.toString(), 302);
  };
}
```

- [ ] **Step 2: Implement callback**

```ts
// apps/api/src/auth/callback.ts
import type { FastifyReply, FastifyRequest } from 'fastify';
import type { AppConfig } from '../config/env.js';
import { verifyState } from './pkce.js';
import {
  sessionCookieOptions,
  clearCookieOptions,
} from './cookie.js';

export interface TokenResponse {
  id_token: string;
  access_token: string;
  refresh_token?: string;
  expires_in: number;
  token_type: 'Bearer';
}

export async function exchangeCodeForTokens(
  code: string,
  verifier: string,
  config: AppConfig,
  fetchImpl: typeof fetch = fetch,
): Promise<TokenResponse> {
  const body = new URLSearchParams({
    grant_type: 'authorization_code',
    client_id: config.COGNITO_CLIENT_ID ?? '',
    code,
    redirect_uri: config.COGNITO_REDIRECT_URI,
    code_verifier: verifier,
  });
  const headers: Record<string, string> = {
    'content-type': 'application/x-www-form-urlencoded',
  };
  if (config.COGNITO_CLIENT_SECRET) {
    const basic = Buffer.from(
      `${config.COGNITO_CLIENT_ID}:${config.COGNITO_CLIENT_SECRET}`,
    ).toString('base64');
    headers.authorization = `Basic ${basic}`;
  }
  const res = await fetchImpl(`${config.COGNITO_HOSTED_UI_DOMAIN}/oauth2/token`, {
    method: 'POST',
    headers,
    body,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Token exchange failed (${res.status}): ${text}`);
  }
  return (await res.json()) as TokenResponse;
}

export function makeCallbackHandler(config: AppConfig) {
  return async function callbackHandler(
    request: FastifyRequest<{ Querystring: { code?: string; state?: string; error?: string } }>,
    reply: FastifyReply,
  ) {
    const { code, state, error } = request.query;
    if (error) return reply.code(400).send({ error });
    if (!code || !state) return reply.code(400).send({ error: 'Missing code or state' });

    const decoded = verifyState(state, config.STATE_SIGNING_SECRET);
    if (!decoded) return reply.code(400).send({ error: 'Invalid state' });

    const verifier = request.cookies?.[config.PKCE_COOKIE_NAME];
    if (!verifier) return reply.code(400).send({ error: 'Missing PKCE verifier' });

    const tokens = await exchangeCodeForTokens(code, verifier, config);

    reply.clearCookie(config.PKCE_COOKIE_NAME, clearCookieOptions(config));
    reply.setCookie(
      config.SESSION_COOKIE_NAME,
      tokens.id_token,
      sessionCookieOptions(config),
    );

    const next = typeof decoded.next === 'string' ? decoded.next : '/workspace';
    return reply.redirect(`${config.WEB_ORIGIN}${next}`, 302);
  };
}
```

- [ ] **Step 3: Implement logout**

```ts
// apps/api/src/auth/logout.ts
import type { FastifyReply, FastifyRequest } from 'fastify';
import type { AppConfig } from '../config/env.js';
import { clearCookieOptions } from './cookie.js';

export function makeLogoutHandler(config: AppConfig) {
  return async function logoutHandler(_request: FastifyRequest, reply: FastifyReply) {
    reply.clearCookie(config.SESSION_COOKIE_NAME, clearCookieOptions(config));
    const url = new URL(`${config.COGNITO_HOSTED_UI_DOMAIN}/logout`);
    url.searchParams.set('client_id', config.COGNITO_CLIENT_ID ?? '');
    url.searchParams.set('logout_uri', config.COGNITO_LOGOUT_URI);
    return reply.redirect(url.toString(), 302);
  };
}
```

- [ ] **Step 4: Wire the routes**

```ts
// apps/api/src/auth/routes.ts
import type { FastifyInstance } from 'fastify';
import type { AppConfig } from '../config/env.js';
import { makeLoginHandler } from './login.js';
import { makeCallbackHandler } from './callback.js';
import { makeLogoutHandler } from './logout.js';

export async function registerAuthRoutes(app: FastifyInstance, config: AppConfig) {
  app.get('/v1/auth/login', makeLoginHandler(config));
  app.get('/v1/auth/callback', makeCallbackHandler(config));
  app.post('/v1/auth/logout', makeLogoutHandler(config));
}
```

- [ ] **Step 5: Write the callback unit test**

```ts
// apps/api/src/auth/callback.test.ts
import { describe, it, expect, vi } from 'vitest';
import { exchangeCodeForTokens } from './callback';
import { loadConfig } from '../config/env';

const config = loadConfig();

describe('exchangeCodeForTokens', () => {
  it('POSTs form-urlencoded body to /oauth2/token and returns parsed JSON', async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          id_token: 'id.jwt',
          access_token: 'a.jwt',
          expires_in: 3600,
          token_type: 'Bearer',
        }),
        { status: 200, headers: { 'content-type': 'application/json' } },
      ),
    );
    const tokens = await exchangeCodeForTokens('code-xyz', 'verifier-abc', config, mockFetch);
    expect(tokens.id_token).toBe('id.jwt');
    expect(mockFetch).toHaveBeenCalledOnce();
    const [url, opts] = mockFetch.mock.calls[0] as [string, RequestInit];
    expect(url).toContain('/oauth2/token');
    expect(opts.method).toBe('POST');
    const body = (opts.body as URLSearchParams).toString();
    expect(body).toContain('grant_type=authorization_code');
    expect(body).toContain('code=code-xyz');
    expect(body).toContain('code_verifier=verifier-abc');
  });

  it('throws when the IdP returns non-2xx', async () => {
    const mockFetch = vi.fn().mockResolvedValue(new Response('bad', { status: 400 }));
    await expect(exchangeCodeForTokens('c', 'v', config, mockFetch)).rejects.toThrow(/400/);
  });
});
```

- [ ] **Step 6: Run all api tests**

```bash
npm --workspace apps/api run test 2>&1 | tail -15
```

Expected: PASS — pkce (6), cookie (4), callback (2). Total 12.

- [ ] **Step 7: Commit**

```bash
git add apps/api/src/auth/login.ts apps/api/src/auth/callback.ts apps/api/src/auth/logout.ts apps/api/src/auth/routes.ts apps/api/src/auth/callback.test.ts
git commit -m "feat(api): Cognito login/callback/logout routes with PKCE"
```

---

### Task 8: Organization creation route (TDD)

**Files:**
- Create: `apps/api/src/organizations/routes.ts`
- Create: `apps/api/src/organizations/routes.test.ts`

- [ ] **Step 1: Write failing tests using supertest**

```ts
// apps/api/src/organizations/routes.test.ts
import { describe, it, expect, beforeEach } from 'vitest';
import Fastify from 'fastify';
import cookie from '@fastify/cookie';
import sensible from '@fastify/sensible';
import { registerAuth } from '../auth/context.js';
import { registerOrganizationRoutes } from './routes.js';
import { loadConfig } from '../config/env.js';
import { prisma } from '../plugins/prisma.js';

const config = loadConfig();

async function buildApp() {
  const app = Fastify();
  await app.register(sensible);
  await app.register(cookie);
  await registerAuth(app, config);
  await registerOrganizationRoutes(app, config);
  await app.ready();
  return app;
}

const DEV_BEARER = 'dev-token';

describe('POST /v1/organizations', () => {
  beforeEach(async () => {
    // Reset Dev Operators artefacts so each test starts clean.
    await prisma.membership.deleteMany({});
    await prisma.organization.deleteMany({});
    await prisma.user.deleteMany({});
  });

  it('creates org + owner membership for the current user', async () => {
    const app = await buildApp();
    const res = await app.inject({
      method: 'POST',
      url: '/v1/organizations',
      headers: { authorization: `Bearer ${DEV_BEARER}` },
      payload: { name: 'Acme Corp', slug: 'acme' },
    });
    expect(res.statusCode).toBe(201);
    const body = res.json();
    expect(body.organization.slug).toBe('acme');
    expect(body.organization.name).toBe('Acme Corp');
    const membership = await prisma.membership.findFirst({
      where: { organizationId: body.organization.id },
    });
    expect(membership?.role).toBe('owner');
  });

  it('rejects duplicate slug with 409', async () => {
    const app = await buildApp();
    await app.inject({
      method: 'POST',
      url: '/v1/organizations',
      headers: { authorization: `Bearer ${DEV_BEARER}` },
      payload: { name: 'Acme', slug: 'acme' },
    });
    const res2 = await app.inject({
      method: 'POST',
      url: '/v1/organizations',
      headers: { authorization: `Bearer ${DEV_BEARER}` },
      payload: { name: 'Acme 2', slug: 'acme' },
    });
    expect(res2.statusCode).toBe(409);
  });

  it('rejects invalid slug with 400', async () => {
    const app = await buildApp();
    const res = await app.inject({
      method: 'POST',
      url: '/v1/organizations',
      headers: { authorization: `Bearer ${DEV_BEARER}` },
      payload: { name: 'Acme', slug: 'INVALID SLUG' },
    });
    expect(res.statusCode).toBe(400);
  });
});
```

- [ ] **Step 2: Run — should fail**

```bash
npm --workspace apps/api run test -- src/organizations 2>&1 | tail -15
```

Expected: FAIL (module not found).

- [ ] **Step 3: Implement the routes**

```ts
// apps/api/src/organizations/routes.ts
import type { FastifyInstance } from 'fastify';
import { z } from 'zod';
import type { AppConfig } from '../config/env.js';
import { requireTenant } from '../auth/context.js';
import { prisma } from '../plugins/prisma.js';

const CreateOrgSchema = z.object({
  name: z.string().min(2).max(80),
  slug: z
    .string()
    .min(2)
    .max(40)
    .regex(/^[a-z0-9]+(-[a-z0-9]+)*$/, 'Slug must be kebab-case, a-z 0-9 only'),
});

export async function registerOrganizationRoutes(app: FastifyInstance, _config: AppConfig) {
  app.post('/v1/organizations', async (request, reply) => {
    const tenant = requireTenant(request);
    const parsed = CreateOrgSchema.safeParse(request.body);
    if (!parsed.success) {
      return reply.code(400).send({
        error: 'invalid_input',
        details: parsed.error.flatten().fieldErrors,
      });
    }
    const { name, slug } = parsed.data;

    const existing = await prisma.organization.findUnique({ where: { slug } });
    if (existing) return reply.code(409).send({ error: 'slug_taken' });

    const org = await prisma.organization.create({
      data: {
        name,
        slug,
        memberships: {
          create: { userId: tenant.userId, role: 'owner', status: 'active' },
        },
      },
    });

    return reply.code(201).send({
      organization: { id: org.id, name: org.name, slug: org.slug },
    });
  });
}
```

- [ ] **Step 4: Register cookie + auth routes + organization routes in server.ts**

`@fastify/cookie` **must register BEFORE `registerAuth`** because the updated auth/context.ts reads `request.cookies`. Order matters.

Open `apps/api/src/server.ts`. Add imports at the top with the other imports:

```ts
import cookie from '@fastify/cookie';
import { registerAuthRoutes } from './auth/routes.js';
import { registerOrganizationRoutes } from './organizations/routes.js';
```

Then in the bootstrap section, ensure this exact ordering of `await app.register(...)` calls:

```ts
await app.register(sensible);
await app.register(helmet);
await app.register(cors, { origin: config.WEB_ORIGIN, credentials: true });
await app.register(rateLimit, { max: 300, timeWindow: '1 minute' });
await app.register(cookie);                  // NEW — before registerAuth
await registerAuth(app, config);             // reads request.cookies
await registerAuthRoutes(app, config);       // NEW — login/callback/logout
await registerGatewayRoutes(app, config);
await registerOrganizationRoutes(app, config); // NEW — POST /v1/organizations
```

(`registerGatewayRoutes` is the existing call; keep it where it is.)

- [ ] **Step 5: Run — should pass (requires a real DB or test DB; if no DB available, mark this task blocked and surface to user)**

```bash
npm --workspace apps/api run test -- src/organizations 2>&1 | tail -15
```

Expected: PASS (3 cases).

If the test environment does not have a Postgres database reachable via `DATABASE_URL`, document this in the commit and request a test DB be wired up (the user runs `npm run dev:local` which already starts Postgres via docker-compose).

- [ ] **Step 6: Commit**

```bash
git add apps/api/src/organizations/routes.ts apps/api/src/organizations/routes.test.ts apps/api/src/server.ts
git commit -m "feat(api): POST /v1/organizations + register cookie plugin and auth routes"
```

---

### Task 9: Install web test runner + add web deps

**Files:**
- Modify: `apps/web/package.json`
- Modify: `apps/web/tsconfig.json`
- Modify: `apps/web/vite.config.ts`
- Create: `apps/web/vitest.config.ts`
- Create: `apps/web/tests/setup.ts`

- [ ] **Step 1: Install runtime + dev deps**

```bash
cd /opt/projects/operator.autometa.tech
npm --workspace apps/web install react-router-dom@^6.30.0 @tanstack/react-query@^5.60.0
npm --workspace apps/web install -D vitest@^3.0.0 @testing-library/react@^16.0.0 @testing-library/jest-dom@^6.6.0 happy-dom@^17.0.0
```

- [ ] **Step 2: Add test scripts to apps/web/package.json**

```json
    "test": "vitest run",
    "test:watch": "vitest"
```

- [ ] **Step 3: Configure @/ path alias in apps/web/tsconfig.json**

Inside `compilerOptions`, add:

```json
    "baseUrl": ".",
    "paths": {
      "@/*": ["src/*"]
    }
```

- [ ] **Step 4: Mirror the alias in apps/web/vite.config.ts**

```ts
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'node:path';

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { '@': path.resolve(__dirname, './src') },
  },
  server: { host: '0.0.0.0', port: 5173 },
});
```

- [ ] **Step 5: Create apps/web/vitest.config.ts**

```ts
import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import path from 'node:path';

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'happy-dom',
    globals: true,
    setupFiles: ['./tests/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
  },
  resolve: {
    alias: { '@': path.resolve(__dirname, './src') },
  },
});
```

- [ ] **Step 6: Create apps/web/tests/setup.ts**

```ts
import '@testing-library/jest-dom/vitest';
```

- [ ] **Step 7: Sanity-check**

```bash
npm --workspace apps/web run test 2>&1 | tail -10
```

Expected: "No test files found".

- [ ] **Step 8: Commit**

```bash
git add apps/web/package.json apps/web/tsconfig.json apps/web/vite.config.ts apps/web/vitest.config.ts apps/web/tests/setup.ts package-lock.json
git commit -m "chore(web): add react-router, react-query, vitest, testing-library"
```

---

### Task 10: Theme tokens from operator-theme.json

**Files:**
- Create: `apps/web/src/theme.ts`
- Modify: `apps/web/src/styles.css`

- [ ] **Step 1: Read the theme JSON**

```bash
cat /opt/projects/operator.autometa.tech/design/operator-theme.json
```

- [ ] **Step 2: Create theme.ts that re-exports the JSON typed**

```ts
// apps/web/src/theme.ts
import themeJson from '../../../design/operator-theme.json';

export const theme = themeJson as typeof themeJson;
export const cssVariables = theme.cssVariables;

/** Apply theme CSS variables to a root element (default: documentElement). */
export function applyTheme(root: HTMLElement = document.documentElement) {
  for (const [k, v] of Object.entries(cssVariables)) {
    root.style.setProperty(k, v);
  }
}
```

- [ ] **Step 3: Replace styles.css with a minimal global stylesheet wired to the variables**

Open `apps/web/src/styles.css` and **replace its contents** with:

```css
/* apps/web/src/styles.css */

:root {
  /* defaults overwritten by applyTheme() at runtime */
  --background: #0d1117;
  --foreground: #ffffff;
  --card: #171d21;
  --card-foreground: #ffffff;
  --primary: #00e5aa;
  --primary-foreground: #06110e;
  --secondary: #1c2329;
  --secondary-foreground: #d0d8e0;
  --muted: #1e2428;
  --muted-foreground: #8b949e;
  --accent: #44b5ff;
  --destructive: #ff6070;
  --border: #30363d;
  --input: #272e34;
  --ring: #00e5aa;
  --radius: 8px;
}

*, *::before, *::after { box-sizing: border-box; }

html, body, #root { height: 100%; }

body {
  margin: 0;
  background: var(--background);
  color: var(--foreground);
  font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont,
    'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
  font-size: 14px;
  line-height: 1.45;
  -webkit-font-smoothing: antialiased;
}

a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }

button { font: inherit; cursor: pointer; }

/* Utility classes used by sidebar + cards */
.panel {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: var(--radius);
}
.btn-primary {
  background: var(--primary);
  color: var(--primary-foreground);
  border: 0;
  padding: 8px 14px;
  border-radius: var(--radius);
  font-weight: 600;
}
.btn-secondary {
  background: var(--secondary);
  color: var(--secondary-foreground);
  border: 1px solid var(--border);
  padding: 8px 14px;
  border-radius: var(--radius);
}
```

- [ ] **Step 4: Commit**

```bash
git add apps/web/src/theme.ts apps/web/src/styles.css
git commit -m "feat(web): theme tokens + minimal global stylesheet from operator-theme.json"
```

---

### Task 11: API client + queries

**Files:**
- Create: `apps/web/src/api/client.ts`
- Create: `apps/web/src/api/queries.ts`

- [ ] **Step 1: Create the fetch wrapper**

```ts
// apps/web/src/api/client.ts
const API_ORIGIN = (import.meta.env.VITE_API_ORIGIN as string | undefined) ?? '';

export class ApiError extends Error {
  constructor(public status: number, public body: unknown) {
    super(`API ${status}`);
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${API_ORIGIN}${path}`, {
    method,
    credentials: 'include',
    headers: body ? { 'content-type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  const parsed = text ? (JSON.parse(text) as unknown) : null;
  if (!res.ok) throw new ApiError(res.status, parsed);
  return parsed as T;
}

export const api = {
  get: <T>(p: string) => request<T>('GET', p),
  post: <T>(p: string, b?: unknown) => request<T>('POST', p, b),
  del: <T>(p: string) => request<T>('DELETE', p),
};
```

- [ ] **Step 2: Create the queries module**

```ts
// apps/web/src/api/queries.ts
import { api } from './client';

export interface MeResponse {
  user: {
    id: string;
    email: string;
    displayName: string | null;
    identityProvider: string;
  };
  organizations: Array<{
    id: string;
    name: string;
    slug: string;
    role: 'owner' | 'admin' | 'operator' | 'viewer';
  }>;
  activeOrganizationId: string | null;
}

export function fetchMe(): Promise<MeResponse> {
  return api.get<MeResponse>('/v1/me');
}

export interface CreateOrgRequest {
  name: string;
  slug: string;
}

export interface CreateOrgResponse {
  organization: { id: string; name: string; slug: string };
}

export function createOrganization(input: CreateOrgRequest): Promise<CreateOrgResponse> {
  return api.post<CreateOrgResponse>('/v1/organizations', input);
}
```

- [ ] **Step 3: Commit**

```bash
git add apps/web/src/api/client.ts apps/web/src/api/queries.ts
git commit -m "feat(web): API client with credentials:include + me/createOrg helpers"
```

---

### Task 12: AuthProvider + RequireAuth (TDD on redirect)

**Files:**
- Create: `apps/web/src/auth/AuthProvider.tsx`
- Create: `apps/web/src/auth/RequireAuth.tsx`
- Create: `apps/web/src/auth/AuthProvider.test.tsx`

- [ ] **Step 1: Write failing test for redirect-on-401**

```tsx
// apps/web/src/auth/AuthProvider.test.tsx
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { AuthProvider } from './AuthProvider';
import { RequireAuth } from './RequireAuth';

beforeEach(() => {
  vi.restoreAllMocks();
});

function Guarded() {
  return <div>guarded content</div>;
}

function LoginStub() {
  return <div>login page</div>;
}

describe('RequireAuth', () => {
  it('redirects to /login when /v1/me returns 401', async () => {
    vi.spyOn(global, 'fetch').mockResolvedValueOnce(
      new Response('unauthorized', { status: 401 }),
    );
    render(
      <MemoryRouter initialEntries={['/workspace']}>
        <AuthProvider>
          <Routes>
            <Route
              path="/workspace"
              element={
                <RequireAuth>
                  <Guarded />
                </RequireAuth>
              }
            />
            <Route path="/login" element={<LoginStub />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    );
    await waitFor(() => expect(screen.getByText('login page')).toBeInTheDocument());
  });

  it('renders children when /v1/me returns user with org', async () => {
    vi.spyOn(global, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          user: { id: 'u1', email: 'e@e.com', displayName: null, identityProvider: 'cognito' },
          organizations: [{ id: 'o1', name: 'Acme', slug: 'acme', role: 'owner' }],
          activeOrganizationId: 'o1',
        }),
        { status: 200, headers: { 'content-type': 'application/json' } },
      ),
    );
    render(
      <MemoryRouter initialEntries={['/workspace']}>
        <AuthProvider>
          <Routes>
            <Route
              path="/workspace"
              element={
                <RequireAuth>
                  <Guarded />
                </RequireAuth>
              }
            />
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    );
    await waitFor(() => expect(screen.getByText('guarded content')).toBeInTheDocument());
  });
});
```

- [ ] **Step 2: Run — should fail**

```bash
npm --workspace apps/web run test -- src/auth 2>&1 | tail -15
```

Expected: FAIL.

- [ ] **Step 3: Implement AuthProvider**

```tsx
// apps/web/src/auth/AuthProvider.tsx
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { fetchMe, type MeResponse } from '@/api/queries';
import { ApiError } from '@/api/client';

type AuthState =
  | { status: 'loading' }
  | { status: 'unauthenticated' }
  | { status: 'authenticated'; me: MeResponse };

const AuthContext = createContext<AuthState>({ status: 'loading' });

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: 'loading' });

  useEffect(() => {
    let alive = true;
    fetchMe()
      .then((me) => alive && setState({ status: 'authenticated', me }))
      .catch((err) => {
        if (!alive) return;
        if (err instanceof ApiError && err.status === 401) {
          setState({ status: 'unauthenticated' });
        } else {
          setState({ status: 'unauthenticated' });
        }
      });
    return () => {
      alive = false;
    };
  }, []);

  return <AuthContext.Provider value={state}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
```

- [ ] **Step 4: Implement RequireAuth**

```tsx
// apps/web/src/auth/RequireAuth.tsx
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from './AuthProvider';
import type { ReactNode } from 'react';

export function RequireAuth({ children }: { children: ReactNode }) {
  const state = useAuth();
  const location = useLocation();
  if (state.status === 'loading') return null;
  if (state.status === 'unauthenticated') {
    const next = encodeURIComponent(location.pathname + location.search);
    return <Navigate to={`/login?next=${next}`} replace />;
  }
  return <>{children}</>;
}
```

- [ ] **Step 5: Run — should pass**

```bash
npm --workspace apps/web run test -- src/auth 2>&1 | tail -15
```

Expected: PASS (2 cases).

- [ ] **Step 6: Commit**

```bash
git add apps/web/src/auth/AuthProvider.tsx apps/web/src/auth/RequireAuth.tsx apps/web/src/auth/AuthProvider.test.tsx
git commit -m "feat(web): AuthProvider + RequireAuth (loads /v1/me, redirects on 401)"
```

---

### Task 13: Apps catalog (hardcoded for M2)

**Files:**
- Create: `apps/web/src/lib/apps.ts`
- Create: `apps/web/src/lib/apps.test.ts`

- [ ] **Step 1: Write failing tests**

```ts
// apps/web/src/lib/apps.test.ts
import { describe, it, expect } from 'vitest';
import { getOperatorApps } from './apps';

describe('getOperatorApps', () => {
  const apps = getOperatorApps();

  it('contains splunk-ninja as the only available app', () => {
    const available = apps.filter((a) => a.status === 'available');
    expect(available).toHaveLength(1);
    expect(available[0].slug).toBe('splunk-ninja');
  });

  it('contains at least three coming-soon apps', () => {
    const cs = apps.filter((a) => a.status === 'coming-soon');
    expect(cs.length).toBeGreaterThanOrEqual(3);
  });
});
```

- [ ] **Step 2: Run — should fail**

```bash
npm --workspace apps/web run test -- src/lib/apps 2>&1 | tail -10
```

Expected: FAIL.

- [ ] **Step 3: Implement**

```ts
// apps/web/src/lib/apps.ts

export type AppStatus = 'available' | 'coming-soon';
export type AppTier = 'starter' | 'pro' | 'enterprise';

export interface OperatorApp {
  slug: string;
  name: string;
  tagline: string;
  status: AppStatus;
  tier: AppTier;
  platform: string;
  icon: string;
}

const APPS: OperatorApp[] = [
  {
    slug: 'splunk-ninja',
    name: 'Splunk Ninja',
    tagline: 'AI agents for Splunk dashboards, ML monitoring, and telemetry optimisation.',
    status: 'available',
    tier: 'starter',
    platform: 'splunk',
    icon: 'Zap',
  },
  {
    slug: 'elastic-ninja',
    name: 'Elastic Ninja',
    tagline: 'Same agents, Elastic-native.',
    status: 'coming-soon',
    tier: 'pro',
    platform: 'elastic',
    icon: 'Search',
  },
  {
    slug: 'datadog-ninja',
    name: 'Datadog Ninja',
    tagline: 'Dashboards and SLO troubleshooting for Datadog.',
    status: 'coming-soon',
    tier: 'pro',
    platform: 'datadog',
    icon: 'Activity',
  },
  {
    slug: 'snowflake-ninja',
    name: 'Snowflake Ninja',
    tagline: 'Query and cost optimisation for Snowflake.',
    status: 'coming-soon',
    tier: 'pro',
    platform: 'snowflake',
    icon: 'Database',
  },
];

export function getOperatorApps(): OperatorApp[] {
  return APPS;
}
```

- [ ] **Step 4: Run — should pass**

```bash
npm --workspace apps/web run test -- src/lib/apps 2>&1 | tail -10
```

Expected: PASS (2 cases).

- [ ] **Step 5: Commit**

```bash
git add apps/web/src/lib/apps.ts apps/web/src/lib/apps.test.ts
git commit -m "feat(web): hardcoded apps catalog for M2 (splunk-ninja + 3 coming-soon)"
```

---

### Task 14: Sidebar + AppCard components

**Files:**
- Create: `apps/web/src/components/workspace/Sidebar.tsx`
- Create: `apps/web/src/components/workspace/AppCard.tsx`
- Create: `apps/web/src/components/Spinner.tsx`

- [ ] **Step 1: Spinner**

```tsx
// apps/web/src/components/Spinner.tsx
export function Spinner({ size = 16 }: { size?: number }) {
  return (
    <span
      style={{
        display: 'inline-block',
        width: size,
        height: size,
        border: `2px solid var(--muted)`,
        borderTopColor: 'var(--primary)',
        borderRadius: '50%',
        animation: 'spin 0.8s linear infinite',
      }}
      aria-label="Loading"
    />
  );
}
```

Also append to `apps/web/src/styles.css`:

```css
@keyframes spin { to { transform: rotate(360deg); } }
```

- [ ] **Step 2: Sidebar**

```tsx
// apps/web/src/components/workspace/Sidebar.tsx
import { NavLink, useParams } from 'react-router-dom';

const NAV = [
  { to: 'apps', label: 'Apps' },
  { to: 'connectors', label: 'Connectors' },
  { to: 'members', label: 'Members' },
  { to: 'usage', label: 'Usage' },
  { to: 'audit', label: 'Audit log' },
  { to: 'settings', label: 'Settings' },
] as const;

interface SidebarProps {
  organizations: Array<{ id: string; name: string; slug: string }>;
  activeOrganizationId: string | null;
  onSwitchOrg: (orgId: string) => void;
}

export function Sidebar({ organizations, activeOrganizationId, onSwitchOrg }: SidebarProps) {
  const { orgSlug } = useParams();
  return (
    <aside
      style={{
        width: 220,
        background: 'var(--card)',
        borderRight: '1px solid var(--border)',
        padding: 16,
        display: 'flex',
        flexDirection: 'column',
        gap: 12,
      }}
    >
      <div style={{ fontSize: 18, fontWeight: 700 }}>
        autoMETA<span style={{ color: 'var(--primary)' }}>.</span>
      </div>
      <select
        value={activeOrganizationId ?? ''}
        onChange={(e) => onSwitchOrg(e.target.value)}
        className="btn-secondary"
        style={{ width: '100%' }}
        aria-label="Switch organization"
      >
        {organizations.map((o) => (
          <option key={o.id} value={o.id}>
            {o.name}
          </option>
        ))}
      </select>
      <nav aria-label="Workspace navigation" style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
        {NAV.map((item) => (
          <NavLink
            key={item.to}
            to={`/workspace/${orgSlug}/${item.to}`}
            style={({ isActive }) => ({
              padding: '8px 10px',
              borderRadius: 'var(--radius)',
              color: isActive ? 'var(--primary)' : 'var(--foreground)',
              background: isActive ? 'rgba(0, 229, 170, 0.08)' : 'transparent',
              borderLeft: isActive ? '2px solid var(--primary)' : '2px solid transparent',
              textDecoration: 'none',
            })}
          >
            {item.label}
          </NavLink>
        ))}
      </nav>
      <form
        action={`${import.meta.env.VITE_API_ORIGIN ?? ''}/v1/auth/logout`}
        method="post"
        style={{ marginTop: 'auto' }}
      >
        <button type="submit" className="btn-secondary" style={{ width: '100%' }}>
          Log out
        </button>
      </form>
    </aside>
  );
}
```

- [ ] **Step 3: AppCard**

```tsx
// apps/web/src/components/workspace/AppCard.tsx
import type { OperatorApp } from '@/lib/apps';

export function AppCard({
  app,
  installed,
  onClick,
}: {
  app: OperatorApp;
  installed?: boolean;
  onClick?: () => void;
}) {
  const cs = app.status === 'coming-soon';
  return (
    <button
      type="button"
      onClick={onClick}
      className="panel"
      style={{
        padding: 14,
        textAlign: 'left',
        background: installed ? 'var(--card)' : 'var(--card)',
        border: installed ? '1px solid var(--primary)' : '1px solid var(--border)',
        boxShadow: installed ? '0 0 0 1px rgba(0, 229, 170, 0.3)' : undefined,
        opacity: cs ? 0.7 : 1,
        cursor: cs ? 'not-allowed' : 'pointer',
      }}
      disabled={cs}
      aria-label={`${app.name}${installed ? ' (installed)' : cs ? ' (coming soon)' : ' (available)'}`}
    >
      <span
        style={{
          fontSize: 10,
          letterSpacing: '0.06em',
          textTransform: 'uppercase',
          color: installed ? 'var(--primary-foreground)' : cs ? 'var(--muted-foreground)' : 'var(--foreground)',
          background: installed ? 'var(--primary)' : cs ? 'var(--input)' : 'var(--secondary)',
          padding: '2px 6px',
          borderRadius: 4,
          fontWeight: 700,
          display: 'inline-block',
        }}
      >
        {installed ? 'Installed' : cs ? 'Coming soon' : 'Available'}
      </span>
      <h3 style={{ margin: '8px 0 4px', fontSize: 16 }}>{app.name}</h3>
      <p style={{ margin: 0, fontSize: 12, color: 'var(--muted-foreground)' }}>{app.tagline}</p>
    </button>
  );
}
```

- [ ] **Step 4: Typecheck**

```bash
npm --workspace apps/web run typecheck
```

Expected: no errors.

- [ ] **Step 5: Commit**

```bash
git add apps/web/src/components/workspace/Sidebar.tsx apps/web/src/components/workspace/AppCard.tsx apps/web/src/components/Spinner.tsx apps/web/src/styles.css
git commit -m "feat(web): Sidebar (org switcher + nav + logout), AppCard, Spinner"
```

---

### Task 15: Pages — Login, Callback, Onboarding

**Files:**
- Create: `apps/web/src/pages/LoginPage.tsx`
- Create: `apps/web/src/pages/CallbackPage.tsx`
- Create: `apps/web/src/pages/OnboardingPage.tsx`

- [ ] **Step 1: LoginPage**

```tsx
// apps/web/src/pages/LoginPage.tsx
import { useSearchParams } from 'react-router-dom';

const API = (import.meta.env.VITE_API_ORIGIN as string | undefined) ?? '';

export function LoginPage() {
  const [params] = useSearchParams();
  const next = params.get('next') ?? '/workspace';
  const loginUrl = `${API}/v1/auth/login?next=${encodeURIComponent(next)}`;

  return (
    <main style={{ display: 'grid', placeItems: 'center', height: '100vh' }}>
      <section className="panel" style={{ padding: 32, maxWidth: 400, width: '100%' }}>
        <h1 style={{ margin: 0 }}>autoMETA Operator</h1>
        <p style={{ color: 'var(--muted-foreground)' }}>Sign in to continue.</p>
        <a href={loginUrl} className="btn-primary" style={{ display: 'block', textAlign: 'center', marginTop: 24 }}>
          Sign in with Google
        </a>
        <p style={{ fontSize: 12, color: 'var(--muted-foreground)', marginTop: 24 }}>
          By signing in, you agree to the terms of service.
        </p>
      </section>
    </main>
  );
}
```

- [ ] **Step 2: CallbackPage**

```tsx
// apps/web/src/pages/CallbackPage.tsx
import { useEffect } from 'react';
import { Spinner } from '@/components/Spinner';

export function CallbackPage() {
  // The API handles the redirect server-side after token exchange.
  // If this page renders, the user landed here directly — bounce to login.
  useEffect(() => {
    window.location.replace('/login');
  }, []);

  return (
    <main style={{ display: 'grid', placeItems: 'center', height: '100vh' }}>
      <Spinner size={24} />
    </main>
  );
}
```

- [ ] **Step 3: OnboardingPage**

```tsx
// apps/web/src/pages/OnboardingPage.tsx
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { createOrganization } from '@/api/queries';
import { ApiError } from '@/api/client';
import { Spinner } from '@/components/Spinner';

function slugify(name: string): string {
  return name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 40);
}

export function OnboardingPage() {
  const navigate = useNavigate();
  const [name, setName] = useState('');
  const [slug, setSlug] = useState('');
  const [touchedSlug, setTouchedSlug] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const effectiveSlug = touchedSlug ? slug : slugify(name);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const res = await createOrganization({ name, slug: effectiveSlug });
      navigate(`/workspace/${res.organization.slug}/apps`, { replace: true });
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setError('That slug is taken — pick another.');
      } else if (err instanceof ApiError && err.status === 400) {
        setError('Slug must be lowercase letters, numbers, and dashes only.');
      } else {
        setError('Could not create organization. Try again.');
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main style={{ display: 'grid', placeItems: 'center', height: '100vh' }}>
      <section className="panel" style={{ padding: 32, maxWidth: 480, width: '100%' }}>
        <h1 style={{ margin: 0 }}>Welcome to autoMETA Operator</h1>
        <p style={{ color: 'var(--muted-foreground)' }}>
          Name your organization to get started.
        </p>
        <form onSubmit={onSubmit} style={{ marginTop: 24, display: 'flex', flexDirection: 'column', gap: 16 }}>
          <label style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            <span style={{ fontSize: 12, color: 'var(--muted-foreground)' }}>Organization name</span>
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Acme Corp"
              style={{
                background: 'var(--input)',
                border: '1px solid var(--border)',
                color: 'var(--foreground)',
                padding: 8,
                borderRadius: 'var(--radius)',
              }}
            />
          </label>
          <label style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            <span style={{ fontSize: 12, color: 'var(--muted-foreground)' }}>URL slug</span>
            <input
              required
              value={effectiveSlug}
              onChange={(e) => {
                setSlug(e.target.value);
                setTouchedSlug(true);
              }}
              placeholder="acme"
              pattern="^[a-z0-9]+(-[a-z0-9]+)*$"
              style={{
                background: 'var(--input)',
                border: '1px solid var(--border)',
                color: 'var(--foreground)',
                padding: 8,
                borderRadius: 'var(--radius)',
                fontFamily: 'ui-monospace, SFMono-Regular, monospace',
              }}
            />
            <span style={{ fontSize: 11, color: 'var(--muted-foreground)' }}>
              operator.autometa.tech/workspace/<strong>{effectiveSlug || 'your-org'}</strong>
            </span>
          </label>
          {error && <p style={{ color: 'var(--destructive)', fontSize: 12, margin: 0 }}>{error}</p>}
          <button type="submit" className="btn-primary" disabled={submitting}>
            {submitting ? <Spinner size={14} /> : 'Create organization'}
          </button>
        </form>
      </section>
    </main>
  );
}
```

- [ ] **Step 4: Commit**

```bash
git add apps/web/src/pages/LoginPage.tsx apps/web/src/pages/CallbackPage.tsx apps/web/src/pages/OnboardingPage.tsx
git commit -m "feat(web): LoginPage, CallbackPage, OnboardingPage"
```

---

### Task 16: WorkspaceLayout + AppsLauncherPage + skeleton pages

**Files:**
- Create: `apps/web/src/pages/workspace/WorkspaceLayout.tsx`
- Create: `apps/web/src/pages/workspace/AppsLauncherPage.tsx`
- Create: `apps/web/src/pages/workspace/SkeletonPage.tsx`
- Create: `apps/web/src/pages/workspace/ConnectorsPage.tsx`
- Create: `apps/web/src/pages/workspace/MembersPage.tsx`
- Create: `apps/web/src/pages/workspace/UsagePage.tsx`
- Create: `apps/web/src/pages/workspace/AuditPage.tsx`
- Create: `apps/web/src/pages/workspace/SettingsPage.tsx`

- [ ] **Step 1: WorkspaceLayout**

```tsx
// apps/web/src/pages/workspace/WorkspaceLayout.tsx
import { Navigate, Outlet, useNavigate, useParams } from 'react-router-dom';
import { useAuth } from '@/auth/AuthProvider';
import { Sidebar } from '@/components/workspace/Sidebar';
import { Spinner } from '@/components/Spinner';

export function WorkspaceLayout() {
  const state = useAuth();
  const navigate = useNavigate();
  const { orgSlug } = useParams();

  if (state.status === 'loading') {
    return (
      <main style={{ display: 'grid', placeItems: 'center', height: '100vh' }}>
        <Spinner size={24} />
      </main>
    );
  }
  if (state.status === 'unauthenticated') {
    return <Navigate to="/login" replace />;
  }
  const orgs = state.me.organizations;
  if (orgs.length === 0) {
    return <Navigate to="/onboarding" replace />;
  }
  const targetOrg = orgs.find((o) => o.slug === orgSlug) ?? orgs[0];
  if (!orgSlug || targetOrg.slug !== orgSlug) {
    return <Navigate to={`/workspace/${targetOrg.slug}/apps`} replace />;
  }

  return (
    <div style={{ display: 'flex', height: '100vh' }}>
      <Sidebar
        organizations={orgs.map(({ id, name, slug }) => ({ id, name, slug }))}
        activeOrganizationId={targetOrg.id}
        onSwitchOrg={(orgId) => {
          const next = orgs.find((o) => o.id === orgId);
          if (next) navigate(`/workspace/${next.slug}/apps`);
        }}
      />
      <main style={{ flex: 1, padding: 24, overflow: 'auto' }}>
        <Outlet />
      </main>
    </div>
  );
}
```

- [ ] **Step 2: AppsLauncherPage**

```tsx
// apps/web/src/pages/workspace/AppsLauncherPage.tsx
import { AppCard } from '@/components/workspace/AppCard';
import { getOperatorApps } from '@/lib/apps';

export function AppsLauncherPage() {
  const apps = getOperatorApps();
  const available = apps.filter((a) => a.status === 'available');
  const comingSoon = apps.filter((a) => a.status === 'coming-soon');

  return (
    <div>
      <header style={{ marginBottom: 24 }}>
        <h1 style={{ margin: 0 }}>Apps</h1>
        <p style={{ color: 'var(--muted-foreground)' }}>
          Activate the apps you want to run against your connected platforms.
        </p>
      </header>

      <section aria-label="Available apps" style={{ marginBottom: 32 }}>
        <h2 style={{ fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.06em', color: 'var(--muted-foreground)' }}>
          Available
        </h2>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))',
            gap: 12,
            marginTop: 8,
          }}
        >
          {available.map((app) => (
            <AppCard key={app.slug} app={app} installed={false} />
          ))}
        </div>
      </section>

      <section aria-label="Coming soon apps">
        <h2 style={{ fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.06em', color: 'var(--muted-foreground)' }}>
          Coming soon
        </h2>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))',
            gap: 12,
            marginTop: 8,
          }}
        >
          {comingSoon.map((app) => (
            <AppCard key={app.slug} app={app} />
          ))}
        </div>
      </section>
    </div>
  );
}
```

- [ ] **Step 3: SkeletonPage + 5 wrappers**

```tsx
// apps/web/src/pages/workspace/SkeletonPage.tsx
export function SkeletonPage({ title, blurb }: { title: string; blurb: string }) {
  return (
    <div>
      <h1 style={{ margin: 0 }}>{title}</h1>
      <p style={{ color: 'var(--muted-foreground)' }}>{blurb}</p>
      <section
        className="panel"
        style={{
          marginTop: 24,
          padding: 24,
          background: 'var(--card)',
          color: 'var(--muted-foreground)',
          textAlign: 'center',
        }}
      >
        Coming in a later milestone.
      </section>
    </div>
  );
}
```

Then the five wrappers:

```tsx
// apps/web/src/pages/workspace/ConnectorsPage.tsx
import { SkeletonPage } from './SkeletonPage';
export function ConnectorsPage() {
  return <SkeletonPage title="Connectors" blurb="Manage data-source connections for this organization." />;
}
```

```tsx
// apps/web/src/pages/workspace/MembersPage.tsx
import { SkeletonPage } from './SkeletonPage';
export function MembersPage() {
  return <SkeletonPage title="Members" blurb="Invite teammates and manage roles." />;
}
```

```tsx
// apps/web/src/pages/workspace/UsagePage.tsx
import { SkeletonPage } from './SkeletonPage';
export function UsagePage() {
  return <SkeletonPage title="Usage" blurb="Workflow runs, token usage, and estimated cost." />;
}
```

```tsx
// apps/web/src/pages/workspace/AuditPage.tsx
import { SkeletonPage } from './SkeletonPage';
export function AuditPage() {
  return <SkeletonPage title="Audit log" blurb="Every change in this organization, in order." />;
}
```

```tsx
// apps/web/src/pages/workspace/SettingsPage.tsx
import { SkeletonPage } from './SkeletonPage';
export function SettingsPage() {
  return <SkeletonPage title="Settings" blurb="Organization name, tier, and danger zone." />;
}
```

- [ ] **Step 4: Typecheck**

```bash
npm --workspace apps/web run typecheck
```

Expected: no errors.

- [ ] **Step 5: Commit**

```bash
git add apps/web/src/pages/workspace/
git commit -m "feat(web): WorkspaceLayout + AppsLauncherPage + 5 skeleton pages"
```

---

### Task 17: App component + replace main.tsx

**Files:**
- Create: `apps/web/src/App.tsx`
- Modify: `apps/web/src/main.tsx`
- Modify: `apps/web/index.html`

- [ ] **Step 1: App.tsx with router**

```tsx
// apps/web/src/App.tsx
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from '@/auth/AuthProvider';
import { LoginPage } from '@/pages/LoginPage';
import { CallbackPage } from '@/pages/CallbackPage';
import { OnboardingPage } from '@/pages/OnboardingPage';
import { WorkspaceLayout } from '@/pages/workspace/WorkspaceLayout';
import { AppsLauncherPage } from '@/pages/workspace/AppsLauncherPage';
import { ConnectorsPage } from '@/pages/workspace/ConnectorsPage';
import { MembersPage } from '@/pages/workspace/MembersPage';
import { UsagePage } from '@/pages/workspace/UsagePage';
import { AuditPage } from '@/pages/workspace/AuditPage';
import { SettingsPage } from '@/pages/workspace/SettingsPage';

export function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/" element={<Navigate to="/workspace" replace />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/callback" element={<CallbackPage />} />
          <Route path="/onboarding" element={<OnboardingPage />} />
          <Route path="/workspace" element={<WorkspaceLayout />}>
            <Route index element={<Navigate to="apps" replace />} />
            <Route path="apps" element={<AppsLauncherPage />} />
            <Route path="connectors" element={<ConnectorsPage />} />
            <Route path="members" element={<MembersPage />} />
            <Route path="usage" element={<UsagePage />} />
            <Route path="audit" element={<AuditPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>
          <Route path="/workspace/:orgSlug" element={<WorkspaceLayout />}>
            <Route index element={<Navigate to="apps" replace />} />
            <Route path="apps" element={<AppsLauncherPage />} />
            <Route path="connectors" element={<ConnectorsPage />} />
            <Route path="members" element={<MembersPage />} />
            <Route path="usage" element={<UsagePage />} />
            <Route path="audit" element={<AuditPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/workspace" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
```

- [ ] **Step 2: main.tsx — replace entirely**

```tsx
// apps/web/src/main.tsx
import React from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import { applyTheme } from './theme';
import './styles.css';

applyTheme();

createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
```

- [ ] **Step 3: index.html — title update**

Replace the `<title>autoMETA Operator</title>` line with the same value (no change needed if it already matches); ensure `lang="en"` is set on `<html>`.

- [ ] **Step 4: Typecheck and build**

```bash
npm --workspace apps/web run typecheck
npm --workspace apps/web run build
```

Expected: both succeed.

- [ ] **Step 5: Commit**

```bash
git add apps/web/src/App.tsx apps/web/src/main.tsx apps/web/index.html
git commit -m "feat(web): replace static mock with React Router app + AuthProvider"
```

---

### Task 18: Dev wiring + manual smoke test

**Files:**
- Create or modify: `docker-compose.yml` (only if env additions needed; usually existing compose covers it)
- Modify: `apps/web/.env.example` (or create) with `VITE_API_ORIGIN`

- [ ] **Step 1: Set VITE_API_ORIGIN**

Create or modify `apps/web/.env.example`:

```
VITE_API_ORIGIN=http://localhost:4000
```

Copy to `apps/web/.env.local` for dev:

```bash
cp /opt/projects/operator.autometa.tech/apps/web/.env.example /opt/projects/operator.autometa.tech/apps/web/.env.local
```

- [ ] **Step 2: Start the stack**

```bash
cd /opt/projects/operator.autometa.tech
npm run dev:local
```

Wait until you see API listening on 4000 and web on 5173. (Press Ctrl-C in this turn before continuing — the stack runs in foreground.)

- [ ] **Step 3: Smoke-test with the dev bypass**

In a separate terminal:

```bash
# Verify /v1/me returns 200 with dev-token (this also creates the dev org)
curl -sS -H "Authorization: Bearer dev-token" http://localhost:4000/v1/me | head -20
```

Expected: JSON with `organizations: [{slug: 'dev-operators', ...}]`.

```bash
# Verify unauthenticated /v1/me returns 401
curl -sS -o /dev/null -w "%{http_code}\n" http://localhost:4000/v1/me
```

Expected: `401`.

```bash
# Verify /v1/auth/login redirects to Cognito
curl -sS -o /dev/null -w "%{http_code} %{redirect_url}\n" http://localhost:4000/v1/auth/login
```

Expected: `302` and a Cognito Hosted UI URL (or matching the placeholder env value in dev).

Stop the dev stack.

- [ ] **Step 4: Commit dev wiring**

```bash
git add apps/web/.env.example
git commit -m "chore(web): VITE_API_ORIGIN env scaffold for dev"
```

---

### Task 19: M2 acceptance verification (Playwright)

**Files:**
- Create: `tests/e2e/operator.spec.ts` (at the repo root of operator.autometa.tech)
- Create: `playwright.config.ts` (at the repo root of operator.autometa.tech)

This task runs the M2 acceptance checks the spec lists. The Cognito step is mocked at the API level (use the dev-token bypass on the API side and set a session cookie directly via a test endpoint).

- [ ] **Step 1: Install Playwright**

```bash
cd /opt/projects/operator.autometa.tech
npm install -D @playwright/test@^1.50.0
npx playwright install --with-deps chromium
```

- [ ] **Step 2: Add a dev-only login helper to the API**

In `apps/api/src/auth/routes.ts`, append a dev-only test route:

```ts
import type { AppConfig } from '../config/env.js';
import { sessionCookieOptions } from './cookie.js';

// existing imports + registerAuthRoutes function above…

// inside registerAuthRoutes, append:
  if (config.NODE_ENV !== 'production') {
    app.post('/v1/auth/dev-login', async (_req, reply) => {
      // Issues a session cookie containing the literal "dev-token" which
      // the existing auth/oidc verifyBearerToken bypass accepts in dev.
      reply.setCookie(config.SESSION_COOKIE_NAME, 'dev-token', sessionCookieOptions(config));
      return reply.code(204).send();
    });
  }
```

Add `/v1/auth/dev-login` to the `UNAUTHENTICATED_PATHS` set in `apps/api/src/auth/context.ts`.

Typecheck and commit:

```bash
npm --workspace apps/api run typecheck
git add apps/api/src/auth/routes.ts apps/api/src/auth/context.ts
git commit -m "test(api): dev-only /v1/auth/dev-login helper for E2E"
```

- [ ] **Step 3: playwright.config.ts**

Create at the repo root of operator.autometa.tech:

```ts
import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests/e2e',
  fullyParallel: false,
  retries: 0,
  reporter: 'list',
  use: {
    baseURL: 'http://localhost:5173',
    headless: true,
    ignoreHTTPSErrors: true,
  },
  webServer: {
    command: 'npm run dev:local',
    url: 'http://localhost:5173',
    reuseExistingServer: true,
    timeout: 120_000,
  },
});
```

- [ ] **Step 4: E2E spec**

```ts
// tests/e2e/operator.spec.ts
import { test, expect } from '@playwright/test';

const API = 'http://localhost:4000';
const WEB = 'http://localhost:5173';

async function devLogin(page: import('@playwright/test').Page) {
  // POST to API dev-login; the cookie will be set on operator.autometa.tech
  // (in dev: localhost). Then navigate.
  await page.context().request.post(`${API}/v1/auth/dev-login`);
}

test('Unauthenticated user lands on /login', async ({ page }) => {
  await page.goto(`${WEB}/workspace`);
  await expect(page).toHaveURL(/\/login/);
  await expect(page.getByRole('heading', { name: /autoMETA Operator/i })).toBeVisible();
});

test('Login button has href pointing at /v1/auth/login', async ({ page }) => {
  await page.goto(`${WEB}/login`);
  const link = page.getByRole('link', { name: /Sign in with Google/i });
  await expect(link).toBeVisible();
  const href = await link.getAttribute('href');
  expect(href).toContain('/v1/auth/login');
});

test('Authenticated dev user lands on workspace/dev-operators/apps', async ({ page, context }) => {
  await devLogin(page);
  await page.goto(`${WEB}/workspace`);
  await expect(page).toHaveURL(/\/workspace\/dev-operators\/apps/);
  await expect(page.getByRole('heading', { name: 'Apps' })).toBeVisible();
  await expect(page.getByRole('button', { name: /Splunk Ninja/i })).toBeVisible();
});

test('Workspace nav items render skeleton pages', async ({ page }) => {
  await devLogin(page);
  await page.goto(`${WEB}/workspace/dev-operators/connectors`);
  await expect(page.getByRole('heading', { name: 'Connectors' })).toBeVisible();

  for (const route of ['members', 'usage', 'audit', 'settings'] as const) {
    await page.goto(`${WEB}/workspace/dev-operators/${route}`);
    await expect(page.locator('h1')).toBeVisible();
  }
});

test('Coming-soon app card is disabled', async ({ page }) => {
  await devLogin(page);
  await page.goto(`${WEB}/workspace/dev-operators/apps`);
  const elastic = page.getByRole('button', { name: /Elastic Ninja/i });
  await expect(elastic).toBeDisabled();
});

test('Logout clears cookie and returns to login', async ({ page, context }) => {
  await devLogin(page);
  await page.goto(`${WEB}/workspace/dev-operators/apps`);
  // Submitting the logout form posts to /v1/auth/logout
  await page.getByRole('button', { name: /Log out/i }).click();
  // The API redirects to Cognito logout in prod; in dev the cookie should be cleared.
  const cookies = await context.cookies(API);
  const session = cookies.find((c) => c.name === '__sn_session');
  expect(session?.value ?? '').toBe('');
});
```

- [ ] **Step 5: Run the suite**

```bash
npx playwright test
```

Expected: all 6 tests pass.

- [ ] **Step 6: Verify the rest of the M2 spec checklist by inspection**

The spec §12 M2 checklist items not covered automatically:

- "Cognito Hosted UI redirects from /login" — manual: visit `/v1/auth/login` in a browser with COGNITO_HOSTED_UI_DOMAIN set to a real Cognito domain; you should see Google in the IdP list.
- "Google federation login completes" — requires a real Cognito + Google IdP. Document as deferred-to-staging.
- "First-login user lands on /onboarding, can create org" — manual: log in with a new Cognito user, follow the flow.

Record outcomes in the commit message.

- [ ] **Step 7: Commit**

```bash
git add tests/e2e/operator.spec.ts playwright.config.ts package.json package-lock.json
git commit -m "test(e2e): M2 Playwright suite — auth gate, launcher, skeletons, logout"
```

---

## Acceptance — M2 done when:

- [ ] All 19 tasks committed
- [ ] `npm --workspace apps/api run test` exits 0
- [ ] `npm --workspace apps/web run test` exits 0
- [ ] `npx playwright test` exits 0
- [ ] `npm run build` succeeds at the monorepo root
- [ ] Spec §12 M2 checklist all items checked off (manual items recorded in the verification commit message)
- [ ] No regression in the existing `/v1/overview` or `/v1/audit-events` endpoints (they still return 403 when no org is active, via `requireOrg`)

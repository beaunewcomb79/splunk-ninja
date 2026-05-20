# M1 — Marketing Apps Catalog (www.autometa.tech) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an `/apps` catalog page and an `/apps/[slug]` detail page to the existing `www.autometa.tech` Next.js marketing site, with nav additions for `Apps` and `Log in →`. The catalog showcases Splunk Ninja (available) plus three placeholder apps (coming soon), captures email interest, and links the `Log in →` button to `operator.autometa.tech/login` (placeholder until M2 ships).

**Architecture:** Purely additive to the existing site — no design system, layout, route, or component is modified except the two nav files. App content lives as MDX in `content/apps/`, parsed by a new `apps.ts` loader that mirrors the existing `blog.ts` pattern. Pages reuse existing `GlassCard`, `GlassPanel`, `GlassButton`, `GlassContainer` primitives.

**Tech Stack:** Next.js 16 (App Router), React 19, Tailwind v4, MDX via `@next/mdx`, `gray-matter` for frontmatter, `motion/react` for animation, Resend for transactional email, Zod for validation. New dev dependency: **Vitest 3 + @testing-library/react + happy-dom** for unit testing the loader and pure components.

**Spec reference:** `docs/superpowers/specs/2026-05-18-autometa-portal-design.md` §4, §8, §12 (M1 checklist).

**Working directory for every task:** `/opt/projects/www.autometa.tech`

---

## File Structure

### Created

| Path | Responsibility |
|---|---|
| `content/apps/splunk-ninja.mdx` | Splunk Ninja app frontmatter + detail page body content |
| `content/apps/elastic-ninja.mdx` | Elastic Ninja "coming soon" frontmatter (no body content) |
| `content/apps/datadog-ninja.mdx` | Datadog Ninja "coming soon" frontmatter |
| `content/apps/snowflake-ninja.mdx` | Snowflake Ninja "coming soon" frontmatter |
| `src/types/app.ts` | `AppMeta` type definition |
| `src/lib/apps.ts` | `getAllApps()`, `getAppBySlug()` MDX loader (mirrors `blog.ts`) |
| `src/lib/apps.test.ts` | Vitest unit tests for the loader |
| `src/lib/actions/captureInterest.ts` | Resend-backed server action — "notify me when X ships" email capture |
| `src/components/apps/AppCard.tsx` | Catalog card (featured + standard variants) |
| `src/components/apps/PricingTiers.tsx` | Three-tier matrix component (Starter / Pro / Enterprise) |
| `src/components/apps/AppDetailHero.tsx` | Detail-page hero section with name + tagline + dual CTAs |
| `src/components/apps/ComingSoonModal.tsx` | Email-capture dialog opened from coming-soon cards |
| `src/app/apps/page.tsx` | The `/apps` catalog route — hero + featured card + grid + pricing |
| `src/app/apps/[slug]/page.tsx` | The `/apps/[slug]` detail route — hero + MDX body + pricing + FAQ |
| `vitest.config.ts` | Vitest config (happy-dom, jsdom, `@/` path alias) |
| `tests/setup.ts` | Testing-library setup (registers DOM matchers) |

### Modified

| Path | Change |
|---|---|
| `src/components/nav/NavBar.tsx` | Add `Apps` to `NAV_ITEMS`; add desktop `Log in →` GlassButton next to "Book a Discovery Call" |
| `src/components/nav/HamburgerMenu.tsx` | Accept new `cta?: { label: string; href: string }` prop and render it as a `GlassButton` above the existing "Book a Discovery Call" button |
| `src/app/sitemap.ts` | Add `/apps` and `/apps/[slug]` routes generated from `getAllApps()` |
| `package.json` | Add devDependencies: `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, `happy-dom`; add `test`, `test:watch` scripts |

### Not modified (verify before starting)

- Existing pages: `src/app/page.tsx`, `src/app/about/page.tsx`, `src/app/projects/page.tsx`, `src/app/blog/page.tsx`, `src/app/contact/page.tsx`, `src/app/privacy/page.tsx`
- Design tokens: `tailwind.config.*` / `globals.css`
- Existing components in `src/components/ui/*`

---

## Tasks

### Task 1: Install test runner + scripts

**Files:**
- Modify: `package.json`
- Create: `vitest.config.ts`
- Create: `tests/setup.ts`

- [ ] **Step 1: Install Vitest and testing libraries**

```bash
cd /opt/projects/www.autometa.tech
npm install -D vitest@^3.0.0 @testing-library/react@^16.0.0 @testing-library/jest-dom@^6.6.0 happy-dom@^17.0.0 @vitejs/plugin-react@^4.4.0
```

Expected: completes without errors; `node_modules/.bin/vitest` exists.

- [ ] **Step 2: Add test scripts to package.json**

Open `package.json`. In the `"scripts"` object, add:

```json
    "test": "vitest run",
    "test:watch": "vitest"
```

- [ ] **Step 3: Create vitest.config.ts at project root**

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
    include: ['src/**/*.test.{ts,tsx}', 'tests/**/*.test.{ts,tsx}'],
  },
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
});
```

- [ ] **Step 4: Create tests/setup.ts**

```ts
import '@testing-library/jest-dom/vitest';
```

- [ ] **Step 5: Sanity-check the runner**

```bash
npx vitest run --reporter=verbose 2>&1 | head -20
```

Expected: vitest reports "No test files found, exiting with code 0" (this is OK — we add tests next).

- [ ] **Step 6: Commit**

```bash
git add package.json package-lock.json vitest.config.ts tests/setup.ts
git commit -m "chore: add vitest + testing-library for unit tests"
```

---

### Task 2: Define AppMeta type

**Files:**
- Create: `src/types/app.ts`

- [ ] **Step 1: Create the type file**

```ts
// src/types/app.ts

export type AppStatus = 'available' | 'coming-soon';
export type AppTier = 'starter' | 'pro' | 'enterprise';
export type AppPlatform =
  | 'splunk'
  | 'elastic'
  | 'datadog'
  | 'snowflake'
  | 'cloudwatch'
  | 'grafana'
  | 'bigquery';

export interface AppMeta {
  slug: string;
  title: string;
  tagline: string;
  status: AppStatus;
  tier: AppTier;
  platform: AppPlatform;
  /** Featured apps render full-width on the catalog. */
  featured?: boolean;
  /** Marketing one-liner shown on cards. */
  summary: string;
  /** Lucide icon name used to render the app's mark. */
  icon?: string;
}
```

- [ ] **Step 2: Commit**

```bash
git add src/types/app.ts
git commit -m "feat(types): add AppMeta type definition"
```

---

### Task 3: Build apps.ts MDX loader (TDD)

**Files:**
- Create: `src/lib/apps.test.ts`
- Create: `src/lib/apps.ts`
- Create: `content/apps/.gitkeep` (so the directory exists during testing)

- [ ] **Step 1: Ensure content/apps exists**

```bash
mkdir -p /opt/projects/www.autometa.tech/content/apps
touch /opt/projects/www.autometa.tech/content/apps/.gitkeep
```

- [ ] **Step 2: Write failing tests**

Create `src/lib/apps.test.ts`:

```ts
import { describe, it, expect, beforeAll, afterAll } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';
import { getAllApps, getAppBySlug } from './apps';

const APPS_DIR = path.join(process.cwd(), 'content', 'apps');
const FIXTURE_FILES = ['__fixture-alpha.mdx', '__fixture-beta.mdx'];

beforeAll(() => {
  if (!fs.existsSync(APPS_DIR)) fs.mkdirSync(APPS_DIR, { recursive: true });
  fs.writeFileSync(
    path.join(APPS_DIR, '__fixture-alpha.mdx'),
    `---
title: "Alpha App"
tagline: "Alpha tagline"
summary: "Alpha summary"
status: "available"
tier: "starter"
platform: "splunk"
featured: true
icon: "Zap"
---

# Alpha body
`,
  );
  fs.writeFileSync(
    path.join(APPS_DIR, '__fixture-beta.mdx'),
    `---
title: "Beta App"
tagline: "Beta tagline"
summary: "Beta summary"
status: "coming-soon"
tier: "pro"
platform: "elastic"
---

# Beta body
`,
  );
});

afterAll(() => {
  for (const f of FIXTURE_FILES) {
    const p = path.join(APPS_DIR, f);
    if (fs.existsSync(p)) fs.unlinkSync(p);
  }
});

describe('getAllApps', () => {
  it('returns all apps in the content/apps directory', () => {
    const apps = getAllApps().filter((a) => a.slug.startsWith('__fixture'));
    expect(apps).toHaveLength(2);
  });

  it('parses frontmatter into AppMeta', () => {
    const apps = getAllApps();
    const alpha = apps.find((a) => a.slug === '__fixture-alpha');
    expect(alpha).toMatchObject({
      slug: '__fixture-alpha',
      title: 'Alpha App',
      tagline: 'Alpha tagline',
      summary: 'Alpha summary',
      status: 'available',
      tier: 'starter',
      platform: 'splunk',
      featured: true,
      icon: 'Zap',
    });
  });

  it('sorts available before coming-soon, then alpha by title', () => {
    const apps = getAllApps().filter((a) => a.slug.startsWith('__fixture'));
    expect(apps.map((a) => a.slug)).toEqual([
      '__fixture-alpha',
      '__fixture-beta',
    ]);
  });
});

describe('getAppBySlug', () => {
  it('returns the matching app', () => {
    const app = getAppBySlug('__fixture-beta');
    expect(app?.title).toBe('Beta App');
  });

  it('returns undefined for unknown slug', () => {
    expect(getAppBySlug('does-not-exist')).toBeUndefined();
  });
});
```

- [ ] **Step 3: Run tests to confirm they fail**

```bash
npx vitest run src/lib/apps.test.ts 2>&1 | tail -20
```

Expected: FAIL — `Cannot find module './apps'` or similar (apps.ts doesn't exist yet).

- [ ] **Step 4: Implement the loader**

Create `src/lib/apps.ts`:

```ts
import fs from 'node:fs';
import path from 'node:path';
import matter from 'gray-matter';
import type { AppMeta, AppStatus, AppTier, AppPlatform } from '@/types/app';

const APPS_DIR = path.join(process.cwd(), 'content', 'apps');

function parseFile(filePath: string, slug: string): AppMeta {
  const raw = fs.readFileSync(filePath, 'utf8');
  const { data } = matter(raw);
  return {
    slug,
    title: data.title as string,
    tagline: data.tagline as string,
    summary: data.summary as string,
    status: data.status as AppStatus,
    tier: (data.tier as AppTier) ?? 'starter',
    platform: data.platform as AppPlatform,
    featured: (data.featured as boolean | undefined) ?? false,
    icon: data.icon as string | undefined,
  };
}

export function getAllApps(): AppMeta[] {
  if (!fs.existsSync(APPS_DIR)) return [];

  const files = fs.readdirSync(APPS_DIR).filter((f) => f.endsWith('.mdx'));
  const apps = files.map((file) => {
    const slug = file.replace(/\.mdx$/, '');
    return parseFile(path.join(APPS_DIR, file), slug);
  });

  return apps.sort((a, b) => {
    // available first, then coming-soon
    if (a.status !== b.status) return a.status === 'available' ? -1 : 1;
    return a.title.localeCompare(b.title);
  });
}

export function getAppBySlug(slug: string): AppMeta | undefined {
  const filePath = path.join(APPS_DIR, `${slug}.mdx`);
  if (!fs.existsSync(filePath)) return undefined;
  return parseFile(filePath, slug);
}
```

- [ ] **Step 5: Run tests to confirm they pass**

```bash
npx vitest run src/lib/apps.test.ts 2>&1 | tail -20
```

Expected: PASS — all 5 test cases green.

- [ ] **Step 6: Commit**

```bash
git add src/lib/apps.ts src/lib/apps.test.ts content/apps/.gitkeep
git commit -m "feat(apps): add MDX loader for content/apps with unit tests"
```

---

### Task 4: Author the four MDX content files

**Files:**
- Create: `content/apps/splunk-ninja.mdx`
- Create: `content/apps/elastic-ninja.mdx`
- Create: `content/apps/datadog-ninja.mdx`
- Create: `content/apps/snowflake-ninja.mdx`

- [ ] **Step 1: Create splunk-ninja.mdx (the featured, available app)**

```mdx
---
title: "Splunk Ninja"
tagline: "AI agents that build dashboards, monitor ML, and tame your Splunk telemetry"
summary: "An AI-powered Dashboard Studio builder, ML drift and quality monitoring, ES enrichment, and telemetry optimization — all preconfigured for Splunk."
status: "available"
tier: "starter"
platform: "splunk"
featured: true
icon: "Zap"
---

## What Splunk Ninja does

Splunk Ninja turns natural-language requests into production Dashboard Studio dashboards, monitors your ML pipelines for drift and data-quality regressions, enriches Enterprise Security notable events with behavioural baselines, and continuously suggests telemetry optimisations. It runs as a hosted SaaS on top of *your* Splunk — your search data stays in Splunk; we orchestrate the agents.

### Dashboard Studio Builder

Describe what you want to see. The agent discovers the right indexes, sourcetypes, and fields via MCP, writes the SPL, picks the right visualisations, applies a theme, and ships a validated Dashboard Studio JSON file ready to deploy.

### ML Monitoring Suite

Five purpose-built agents:

- **Drift detection** — statistical drift monitoring on saved searches
- **Data quality** — schema profiling and anomaly surfacing per index + sourcetype
- **ML model lifecycle** — train, version, and score models
- **ES enrichment** — risk scoring and behavioural baselines on notable events
- **Feedback loop** — correlate findings, recommend and execute remediation

### Telemetry Optimisation

Continuous review of your search workloads with concrete recommendations to lower SPL cost, cardinality, and TCO.

## How it works

You connect Splunk Ninja to your Splunk over HTTPS using a service-account token. The agents run on Autometa's infrastructure; the only data ever sent over the wire is the search results the agent explicitly needs to do its job. Nothing is persisted outside your Splunk except workflow telemetry (token counts, audit records).

For environments that cannot allow inbound network access, the **Enterprise** plan ships the entire stack as a Docker package you run inside your own VPC.

## FAQ

**Does Splunk Ninja need my Splunk to be internet-reachable?**
For the hosted plans, yes — over HTTPS with a token you control. The Enterprise plan removes this requirement: same agents, your network, your infrastructure.

**Which versions of Splunk are supported?**
Splunk 9.4 and newer (Splunk Cloud and Splunk Enterprise). The dashboards we build use 9.4-safe Dashboard Studio JSON so they remain compatible with future versions.

**Can I export everything I build?**
Yes. Dashboards, themes, optimisations — everything is owned by you, exportable as JSON/XML, and continues to work if you cancel.
```

- [ ] **Step 2: Create elastic-ninja.mdx (coming soon)**

```mdx
---
title: "Elastic Ninja"
tagline: "Same agents, Elastic-native"
summary: "Dashboard builder, ML monitoring, and search optimisation built for Elastic and OpenSearch."
status: "coming-soon"
tier: "pro"
platform: "elastic"
icon: "Search"
---
```

- [ ] **Step 3: Create datadog-ninja.mdx (coming soon)**

```mdx
---
title: "Datadog Ninja"
tagline: "AI agents for Datadog dashboards and SLO troubleshooting"
summary: "Dashboard builder, alert tuning, and on-call agents for Datadog."
status: "coming-soon"
tier: "pro"
platform: "datadog"
icon: "Activity"
---
```

- [ ] **Step 4: Create snowflake-ninja.mdx (coming soon)**

```mdx
---
title: "Snowflake Ninja"
tagline: "Query and cost optimisation agents for Snowflake"
summary: "Optimise query patterns, warehouse sizing, and cost attribution on Snowflake."
status: "coming-soon"
tier: "pro"
platform: "snowflake"
icon: "Database"
---
```

- [ ] **Step 5: Sanity-check via the loader**

```bash
npx tsx -e "import('./src/lib/apps.ts').then(m => console.log(m.getAllApps().map(a => a.slug)))"
```

Expected output: `[ 'splunk-ninja', 'datadog-ninja', 'elastic-ninja', 'snowflake-ninja' ]` (available first, then alphabetical).

- [ ] **Step 6: Commit**

```bash
git add content/apps/
git commit -m "content(apps): add Splunk Ninja + three coming-soon app MDX files"
```

---

### Task 5: Build AppCard component

**Files:**
- Create: `src/components/apps/AppCard.tsx`

- [ ] **Step 1: Create the component**

```tsx
// src/components/apps/AppCard.tsx
import Link from 'next/link';
import { GlassCard } from '@/components/ui/GlassCard';
import { GlassButton } from '@/components/ui/GlassButton';
import { cn } from '@/lib/cn';
import type { AppMeta } from '@/types/app';

interface AppCardProps {
  app: AppMeta;
  /** Override card click target — defaults to /apps/[slug] for available apps; opens modal for coming-soon (handled by parent). */
  onComingSoonClick?: (app: AppMeta) => void;
}

const STATUS_PILL: Record<AppMeta['status'], { label: string; cls: string }> = {
  available: {
    label: 'Available now',
    cls: 'text-brand-amber bg-brand-amber/10',
  },
  'coming-soon': {
    label: 'Coming soon',
    cls: 'text-stone-300 bg-white/5',
  },
};

export function AppCard({ app, onComingSoonClick }: AppCardProps) {
  const isAvailable = app.status === 'available';
  const isFeatured = !!app.featured;
  const pill = STATUS_PILL[app.status];

  const Inner = (
    <GlassCard
      depth="mid"
      className={cn(
        'transition-all duration-300 group-hover:border-brand-amber/20 group-hover:shadow-glass-hover h-full flex flex-col',
        isFeatured && 'min-h-[180px] md:min-h-[220px]',
      )}
    >
      <span
        className={cn(
          'inline-block self-start px-2 py-0.5 rounded-full text-xs font-bold',
          pill.cls,
        )}
      >
        {pill.label}
      </span>

      <h3
        className={cn(
          'mt-3 font-display font-bold text-stone-100 leading-snug group-hover:text-brand-amber transition-colors duration-150',
          isFeatured ? 'text-2xl md:text-3xl' : 'text-lg',
        )}
      >
        {app.title}
      </h3>

      <p
        className={cn(
          'mt-2 text-stone-400 leading-relaxed',
          isFeatured ? 'text-base md:text-lg' : 'text-sm line-clamp-3',
        )}
      >
        {app.summary}
      </p>

      {isAvailable && isFeatured && (
        <div className="mt-auto pt-4">
          <GlassButton variant="primary" size="md">
            Launch Splunk Ninja →
          </GlassButton>
        </div>
      )}
    </GlassCard>
  );

  if (isAvailable) {
    return (
      <Link
        href={`/apps/${app.slug}`}
        className="group block focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-amber rounded-glass"
      >
        {Inner}
      </Link>
    );
  }

  return (
    <button
      type="button"
      onClick={() => onComingSoonClick?.(app)}
      className="group block text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-amber rounded-glass"
    >
      {Inner}
    </button>
  );
}
```

- [ ] **Step 2: Verify TypeScript compiles**

```bash
npx tsc --noEmit
```

Expected: no errors.

- [ ] **Step 3: Commit**

```bash
git add src/components/apps/AppCard.tsx
git commit -m "feat(apps): add AppCard component (featured + standard + coming-soon variants)"
```

---

### Task 6: Build PricingTiers component

**Files:**
- Create: `src/components/apps/PricingTiers.tsx`

- [ ] **Step 1: Create the component**

```tsx
// src/components/apps/PricingTiers.tsx
import { GlassCard } from '@/components/ui/GlassCard';
import { GlassButton } from '@/components/ui/GlassButton';
import { cn } from '@/lib/cn';

interface Tier {
  id: 'starter' | 'pro' | 'enterprise';
  name: string;
  price: string;
  priceNote: string;
  features: string[];
  cta: { label: string; href: string };
  highlight?: boolean;
  selfHost?: boolean;
}

const TIERS: Tier[] = [
  {
    id: 'starter',
    name: 'Starter',
    price: 'Free',
    priceNote: 'during beta',
    features: [
      '1 platform connector',
      '1 user',
      '100 workflow runs / month',
      'Community support',
    ],
    cta: { label: 'Start free', href: 'https://operator.autometa.tech/login?next=/onboarding' },
  },
  {
    id: 'pro',
    name: 'Pro',
    price: '$299',
    priceNote: 'per month',
    features: [
      '5 platform connectors',
      '10 users',
      '5000 workflow runs / month',
      'Email support',
      'Multiple apps when available',
    ],
    cta: { label: 'Start Pro', href: 'https://operator.autometa.tech/login?next=/onboarding&intent=pro' },
    highlight: true,
  },
  {
    id: 'enterprise',
    name: 'Enterprise',
    price: 'Contact us',
    priceNote: 'self-host included',
    features: [
      'Unlimited connectors and users',
      'SSO + audit log export',
      'Priority support',
      'Run the entire stack inside your VPC',
    ],
    cta: { label: 'Contact sales', href: '/contact?intent=enterprise' },
    selfHost: true,
  },
];

export function PricingTiers() {
  return (
    <section aria-labelledby="pricing-heading" className="mt-16">
      <header className="mb-8 text-center">
        <h2 id="pricing-heading" className="font-display text-3xl font-bold text-stone-100">
          Pricing
        </h2>
        <p className="mt-2 text-stone-400">Start free. Upgrade when you need more.</p>
      </header>

      <div className="grid gap-6 md:grid-cols-3">
        {TIERS.map((tier) => (
          <GlassCard
            key={tier.id}
            depth={tier.highlight ? 'front' : 'mid'}
            className={cn(
              'flex flex-col',
              tier.highlight && 'border-brand-amber/30 shadow-glass-hover',
            )}
          >
            <h3 className="font-display text-xl font-bold text-stone-100">{tier.name}</h3>
            <div className="mt-2 flex items-baseline gap-2">
              <span className="font-display text-3xl font-bold text-stone-100">{tier.price}</span>
              <span className="text-sm text-stone-500">{tier.priceNote}</span>
            </div>

            <ul className="mt-6 space-y-2 text-sm text-stone-300 flex-1">
              {tier.features.map((f) => (
                <li key={f} className="flex items-start gap-2">
                  <span aria-hidden="true" className="text-brand-amber">✓</span>
                  <span>{f}</span>
                </li>
              ))}
            </ul>

            {tier.selfHost && (
              <p className="mt-4 text-xs uppercase tracking-wide text-brand-sky">
                Run it inside your VPC
              </p>
            )}

            <div className="mt-6">
              <a href={tier.cta.href} className="block">
                <GlassButton
                  variant={tier.highlight ? 'primary' : 'secondary'}
                  size="md"
                  className="w-full"
                >
                  {tier.cta.label}
                </GlassButton>
              </a>
            </div>
          </GlassCard>
        ))}
      </div>
    </section>
  );
}
```

- [ ] **Step 2: Verify TypeScript compiles**

```bash
npx tsc --noEmit
```

Expected: no errors.

- [ ] **Step 3: Commit**

```bash
git add src/components/apps/PricingTiers.tsx
git commit -m "feat(apps): add PricingTiers component (Starter / Pro / Enterprise)"
```

---

### Task 7: Build captureInterest server action

**Files:**
- Create: `src/lib/actions/captureInterest.ts`

This mirrors the existing `src/lib/actions/contact.ts` pattern: server action with Zod validation, Resend email.

- [ ] **Step 1: Create the action**

```ts
// src/lib/actions/captureInterest.ts
'use server';

import { Resend } from 'resend';
import { z } from 'zod';

const resend = new Resend(process.env.RESEND_API_KEY);

const InterestSchema = z.object({
  email: z.string().email('Please enter a valid email address'),
  appSlug: z.string().min(1, 'Missing app slug'),
  appTitle: z.string().min(1, 'Missing app title'),
});

export type InterestState = {
  status: 'idle' | 'success' | 'error' | 'validation_error';
  message?: string;
  errors?: Partial<Record<keyof z.infer<typeof InterestSchema>, string>>;
};

export async function submitInterest(
  _prev: InterestState,
  formData: FormData,
): Promise<InterestState> {
  if (!process.env.RESEND_API_KEY) {
    return {
      status: 'error',
      message:
        'Email service is not configured. Please email beau@autometa.tech directly.',
    };
  }

  const raw = Object.fromEntries(formData.entries());
  const result = InterestSchema.safeParse(raw);

  if (!result.success) {
    const fieldErrors = result.error.flatten().fieldErrors;
    return {
      status: 'validation_error',
      errors: Object.fromEntries(
        Object.entries(fieldErrors).map(([k, v]) => [k, v?.[0] ?? '']),
      ) as InterestState['errors'],
    };
  }

  const { email, appSlug, appTitle } = result.data;

  try {
    const { error } = await resend.emails.send({
      from: 'Autometa Apps <hello@autometa.tech>',
      to: ['beau@autometa.tech'],
      subject: `Interest: ${appTitle}`,
      text: [
        `New "notify me" signup for an upcoming app.`,
        ``,
        `App:    ${appTitle} (${appSlug})`,
        `Email:  ${email}`,
      ].join('\n'),
      replyTo: email,
    });

    if (error) {
      return { status: 'error', message: 'Could not send. Please try again.' };
    }

    return { status: 'success', message: `Thanks — we'll email ${email} when ${appTitle} ships.` };
  } catch {
    return { status: 'error', message: 'Could not send. Please try again.' };
  }
}
```

- [ ] **Step 2: Typecheck**

```bash
npx tsc --noEmit
```

Expected: no errors.

- [ ] **Step 3: Commit**

```bash
git add src/lib/actions/captureInterest.ts
git commit -m "feat(apps): add captureInterest server action for coming-soon email signup"
```

---

### Task 8: Build ComingSoonModal component

**Files:**
- Create: `src/components/apps/ComingSoonModal.tsx`

- [ ] **Step 1: Create the modal**

```tsx
// src/components/apps/ComingSoonModal.tsx
'use client';

import { useEffect, useRef, useState } from 'react';
import { useActionState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { GlassPanel } from '@/components/ui/GlassPanel';
import { GlassButton } from '@/components/ui/GlassButton';
import { cn } from '@/lib/cn';
import { submitInterest, type InterestState } from '@/lib/actions/captureInterest';
import type { AppMeta } from '@/types/app';

const INITIAL_STATE: InterestState = { status: 'idle' };

export function ComingSoonModal({
  app,
  open,
  onClose,
}: {
  app: AppMeta | null;
  open: boolean;
  onClose: () => void;
}) {
  const [state, formAction, pending] = useActionState(submitInterest, INITIAL_STATE);
  const [email, setEmail] = useState('');
  const dialogRef = useRef<HTMLDivElement | null>(null);

  // Reset state when modal opens/closes or app changes
  useEffect(() => {
    if (open) setEmail('');
  }, [open, app?.slug]);

  // Close on Escape
  useEffect(() => {
    if (!open) return;
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose();
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && app && (
        <>
          <motion.div
            key="backdrop"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-40 bg-dark-base/70 backdrop-blur-sm"
            onClick={onClose}
          />
          <motion.div
            key="dialog"
            ref={dialogRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby="cs-title"
            initial={{ opacity: 0, scale: 0.96, y: 8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 8 }}
            className="fixed left-1/2 top-1/2 z-50 w-[92vw] max-w-md -translate-x-1/2 -translate-y-1/2"
          >
            <GlassPanel className="p-6 md:p-8">
              <h2 id="cs-title" className="font-display text-2xl font-bold text-stone-100">
                {app.title} is coming soon
              </h2>
              <p className="mt-2 text-sm text-stone-400">
                Drop your email and we'll let you know when it ships.
              </p>

              {state.status === 'success' ? (
                <div className="mt-6">
                  <p className="text-brand-sky">{state.message}</p>
                  <div className="mt-4">
                    <GlassButton variant="secondary" size="md" onClick={onClose}>
                      Close
                    </GlassButton>
                  </div>
                </div>
              ) : (
                <form action={formAction} className="mt-6 flex flex-col gap-3">
                  <input type="hidden" name="appSlug" value={app.slug} />
                  <input type="hidden" name="appTitle" value={app.title} />
                  <label className="flex flex-col gap-1">
                    <span className="text-xs text-stone-500">Email</span>
                    <input
                      type="email"
                      name="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="you@company.com"
                      className={cn(
                        'glass-base glass-front rounded-glass px-3 py-2 text-stone-100 placeholder:text-stone-500 outline-none focus:ring-2 focus:ring-brand-amber',
                      )}
                    />
                    {state.errors?.email && (
                      <span className="text-xs text-red-400">{state.errors.email}</span>
                    )}
                  </label>

                  {state.status === 'error' && (
                    <p className="text-xs text-red-400">{state.message}</p>
                  )}

                  <div className="mt-2 flex gap-3 justify-end">
                    <GlassButton type="button" variant="secondary" size="md" onClick={onClose}>
                      Cancel
                    </GlassButton>
                    <GlassButton type="submit" variant="primary" size="md" disabled={pending}>
                      {pending ? 'Sending…' : 'Notify me'}
                    </GlassButton>
                  </div>
                </form>
              )}
            </GlassPanel>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
```

- [ ] **Step 2: Typecheck**

```bash
npx tsc --noEmit
```

Expected: no errors. If `GlassButton` does not accept `type` or `disabled` props, inspect `src/components/ui/GlassButton.tsx` and add the prop pass-through there as a tiny additive change (then commit it separately).

- [ ] **Step 3: Commit**

```bash
git add src/components/apps/ComingSoonModal.tsx
git commit -m "feat(apps): add ComingSoonModal for email-interest capture"
```

---

### Task 9: Build AppDetailHero component

**Files:**
- Create: `src/components/apps/AppDetailHero.tsx`

- [ ] **Step 1: Create the hero**

```tsx
// src/components/apps/AppDetailHero.tsx
import { GlassContainer } from '@/components/ui/GlassContainer';
import { GlassButton } from '@/components/ui/GlassButton';
import type { AppMeta } from '@/types/app';

const OPERATOR_LOGIN = 'https://operator.autometa.tech/login';

export function AppDetailHero({ app }: { app: AppMeta }) {
  const isAvailable = app.status === 'available';
  const launchHref = `${OPERATOR_LOGIN}?next=/workspace/me/apps/${app.slug}`;
  const demoHref = '/contact?intent=demo';

  return (
    <GlassContainer className="py-12 md:py-20">
      <p className="font-display text-xs uppercase tracking-[0.18em] text-brand-amber">
        Autometa Apps
      </p>
      <h1 className="mt-3 font-display text-4xl md:text-6xl font-bold text-stone-100">
        {app.title}
      </h1>
      <p className="mt-4 max-w-2xl text-lg md:text-xl text-stone-300">{app.tagline}</p>

      <div className="mt-8 flex flex-wrap gap-3">
        {isAvailable ? (
          <>
            <a href={launchHref}>
              <GlassButton variant="primary" size="lg">
                Launch {app.title} →
              </GlassButton>
            </a>
            <a href={demoHref}>
              <GlassButton variant="secondary" size="lg">
                Book a demo
              </GlassButton>
            </a>
          </>
        ) : (
          <a href="/contact?intent=interest">
            <GlassButton variant="primary" size="lg">
              Get early access
            </GlassButton>
          </a>
        )}
      </div>
    </GlassContainer>
  );
}
```

- [ ] **Step 2: Typecheck**

```bash
npx tsc --noEmit
```

Expected: no errors.

- [ ] **Step 3: Commit**

```bash
git add src/components/apps/AppDetailHero.tsx
git commit -m "feat(apps): add AppDetailHero with primary/secondary CTAs"
```

---

### Task 10: Build the /apps catalog page

**Files:**
- Create: `src/app/apps/page.tsx`
- Create: `src/app/apps/AppsCatalogClient.tsx` (client wrapper because the coming-soon click handler needs `useState`)

- [ ] **Step 1: Create the client wrapper**

```tsx
// src/app/apps/AppsCatalogClient.tsx
'use client';

import { useState } from 'react';
import { AppCard } from '@/components/apps/AppCard';
import { ComingSoonModal } from '@/components/apps/ComingSoonModal';
import type { AppMeta } from '@/types/app';

export function AppsCatalogClient({ apps }: { apps: AppMeta[] }) {
  const [modalApp, setModalApp] = useState<AppMeta | null>(null);

  const featured = apps.filter((a) => a.featured);
  const rest = apps.filter((a) => !a.featured);

  return (
    <>
      {featured.length > 0 && (
        <section aria-label="Featured apps" className="mb-8 grid gap-6">
          {featured.map((app) => (
            <AppCard key={app.slug} app={app} onComingSoonClick={setModalApp} />
          ))}
        </section>
      )}

      {rest.length > 0 && (
        <section aria-label="More apps" className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {rest.map((app) => (
            <AppCard key={app.slug} app={app} onComingSoonClick={setModalApp} />
          ))}
        </section>
      )}

      <ComingSoonModal app={modalApp} open={!!modalApp} onClose={() => setModalApp(null)} />
    </>
  );
}
```

- [ ] **Step 2: Create the page (Server Component — reads from disk)**

```tsx
// src/app/apps/page.tsx
import type { Metadata } from 'next';
import { GlassContainer } from '@/components/ui/GlassContainer';
import { GlassButton } from '@/components/ui/GlassButton';
import { PricingTiers } from '@/components/apps/PricingTiers';
import { getAllApps } from '@/lib/apps';
import { AppsCatalogClient } from './AppsCatalogClient';

export const metadata: Metadata = {
  title: 'Apps | Autometa',
  description:
    'AI agents for the platforms you already run. Splunk Ninja available now; Elastic, Datadog, and Snowflake coming soon.',
  alternates: { canonical: 'https://www.autometa.tech/apps' },
  openGraph: {
    title: 'Apps | Autometa',
    description: 'AI agents for the platforms you already run.',
    url: 'https://www.autometa.tech/apps',
    siteName: 'Autometa',
    type: 'website',
  },
};

export default function AppsPage() {
  const apps = getAllApps();

  return (
    <main className="mx-auto max-w-6xl px-4 py-12 md:py-16">
      <GlassContainer className="text-center py-10">
        <p className="font-display text-xs uppercase tracking-[0.18em] text-brand-amber">
          Autometa Apps
        </p>
        <h1 className="mt-3 font-display text-4xl md:text-5xl font-bold text-stone-100">
          AI agents for the platforms you already run
        </h1>
        <p className="mt-4 max-w-2xl mx-auto text-base md:text-lg text-stone-300">
          Connect your data platform. Pick an app. Let the agents do the work.
        </p>
        <div className="mt-6 flex justify-center gap-3">
          <a href="https://operator.autometa.tech/login?next=/workspace">
            <GlassButton variant="primary" size="md">Try Splunk Ninja →</GlassButton>
          </a>
          <a href="/contact">
            <GlassButton variant="secondary" size="md">Book a Discovery Call</GlassButton>
          </a>
        </div>
      </GlassContainer>

      <div className="mt-12">
        <AppsCatalogClient apps={apps} />
      </div>

      <PricingTiers />
    </main>
  );
}
```

- [ ] **Step 3: Run the dev server, hit the route**

```bash
npm run dev
```

In another terminal:

```bash
curl -sS http://localhost:3000/apps | grep -E "Splunk Ninja|Coming soon|Pricing" | head -5
```

Expected: matches for "Splunk Ninja", "Coming soon", "Pricing" appear in HTML.

Stop the dev server when verified.

- [ ] **Step 4: Commit**

```bash
git add src/app/apps/page.tsx src/app/apps/AppsCatalogClient.tsx
git commit -m "feat(apps): /apps catalog page — hero, featured card, grid, pricing"
```

---

### Task 11: Build the /apps/[slug] detail page

**Files:**
- Create: `src/app/apps/[slug]/page.tsx`

- [ ] **Step 1: Create the dynamic route**

```tsx
// src/app/apps/[slug]/page.tsx
import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { AppDetailHero } from '@/components/apps/AppDetailHero';
import { PricingTiers } from '@/components/apps/PricingTiers';
import { getAllApps, getAppBySlug } from '@/lib/apps';

export async function generateStaticParams() {
  return getAllApps().map((app) => ({ slug: app.slug }));
}

export async function generateMetadata(
  { params }: { params: Promise<{ slug: string }> },
): Promise<Metadata> {
  const { slug } = await params;
  const app = getAppBySlug(slug);
  if (!app) return { title: 'Apps | Autometa' };

  return {
    title: `${app.title} | Autometa Apps`,
    description: app.summary,
    alternates: { canonical: `https://www.autometa.tech/apps/${app.slug}` },
    openGraph: {
      title: `${app.title} | Autometa Apps`,
      description: app.summary,
      url: `https://www.autometa.tech/apps/${app.slug}`,
      siteName: 'Autometa',
      type: 'website',
    },
  };
}

export default async function AppDetailPage(
  { params }: { params: Promise<{ slug: string }> },
) {
  const { slug } = await params;
  const app = getAppBySlug(slug);
  if (!app) notFound();

  // Dynamically import the MDX module so the body content renders with the
  // app's `mdx-components.tsx` styling.
  let MDXContent: React.ComponentType<Record<string, unknown>> | null = null;
  try {
    const mod = (await import(`../../../../content/apps/${slug}.mdx`)) as {
      default: React.ComponentType<Record<string, unknown>>;
    };
    MDXContent = mod.default;
  } catch {
    MDXContent = null;
  }

  return (
    <main className="mx-auto max-w-4xl px-4 py-12 md:py-16">
      <AppDetailHero app={app} />

      {MDXContent && (
        <article className="prose-glass mt-12">
          <MDXContent />
        </article>
      )}

      <PricingTiers />
    </main>
  );
}
```

- [ ] **Step 2: Verify the dynamic MDX import works**

Restart dev server, then:

```bash
npm run dev
```

In another terminal:

```bash
curl -sS http://localhost:3000/apps/splunk-ninja | grep -E "What Splunk Ninja does|Dashboard Studio Builder|FAQ" | head -3
```

Expected: matches for those headings appear (proving the MDX body rendered).

- [ ] **Step 3: Verify the 404 path**

```bash
curl -sS -o /dev/null -w "%{http_code}\n" http://localhost:3000/apps/does-not-exist
```

Expected: `404`.

Stop the dev server.

- [ ] **Step 4: Commit**

```bash
git add src/app/apps/[slug]/page.tsx
git commit -m "feat(apps): /apps/[slug] dynamic detail page with MDX body"
```

---

### Task 12: Modify NavBar — add Apps link + Log in button

**Files:**
- Modify: `src/components/nav/NavBar.tsx`

- [ ] **Step 1: Apply the changes**

Open `src/components/nav/NavBar.tsx`. Make exactly these two edits:

Edit A — replace the `NAV_ITEMS` array with the version below (adds `Apps` between `Projects` and `Blog`):

```ts
const NAV_ITEMS = [
  { label: 'Home', href: '/' },
  { label: 'About', href: '/about' },
  { label: 'Projects', href: '/projects' },
  { label: 'Apps', href: '/apps' },
  { label: 'Blog', href: '/blog' },
  { label: 'Contact', href: '/contact' },
] as const;
```

Edit B — in the right-side action row inside the `<header>` JSX, replace the block starting with the `<GlassButton ... Book a Discovery Call ...>` with the version below (adds `Log in →` immediately before it):

```tsx
        {/* Right side: Log in + CTA + ThemeToggle + Hamburger */}
        <div className="flex items-center gap-2">
          <a
            href="https://operator.autometa.tech/login"
            className="hidden md:inline-flex"
            aria-label="Log in to Autometa Apps"
          >
            <GlassButton variant="secondary" size="sm">
              Log in →
            </GlassButton>
          </a>
          <GlassButton
            variant="primary"
            size="sm"
            className="hidden md:inline-flex"
          >
            Book a Discovery Call
          </GlassButton>
          <ThemeToggle />
          {/* Hamburger — mobile only */}
          <div className="md:hidden">
            <HamburgerMenu
              items={NAV_ITEMS}
              cta={{ label: 'Log in →', href: 'https://operator.autometa.tech/login' }}
            />
          </div>
        </div>
```

(The `cta` prop is added in Task 13.)

- [ ] **Step 2: Typecheck**

```bash
npx tsc --noEmit
```

Expected: a single error about `HamburgerMenu` not accepting `cta` — that's expected. We add the prop in Task 13.

- [ ] **Step 3: Commit (leave the typecheck error for the next task)**

```bash
git add src/components/nav/NavBar.tsx
git commit -m "feat(nav): add Apps link and desktop Log in button (mobile in next commit)"
```

---

### Task 13: Modify HamburgerMenu — accept CTA prop

**Files:**
- Modify: `src/components/nav/HamburgerMenu.tsx`

- [ ] **Step 1: Apply the change**

Open `src/components/nav/HamburgerMenu.tsx`. Replace the `HamburgerMenu` component's props type and the bottom CTA section as follows:

Find the function signature:

```tsx
export function HamburgerMenu({
  items,
}: {
  items: ReadonlyArray<{ label: string; href: string }>;
}) {
```

Replace with:

```tsx
export function HamburgerMenu({
  items,
  cta,
}: {
  items: ReadonlyArray<{ label: string; href: string }>;
  cta?: { label: string; href: string };
}) {
```

Find the existing bottom CTA block inside the `<motion.nav>`:

```tsx
              <div className="mt-6">
                <GlassButton variant="primary" size="md" className="w-full">
                  Book a Discovery Call
                </GlassButton>
              </div>
```

Replace with:

```tsx
              <div className="mt-6 space-y-3">
                {cta && (
                  <a
                    href={cta.href}
                    onClick={() => setIsOpen(false)}
                    className="block"
                    aria-label={cta.label}
                  >
                    <GlassButton variant="secondary" size="md" className="w-full">
                      {cta.label}
                    </GlassButton>
                  </a>
                )}
                <GlassButton variant="primary" size="md" className="w-full">
                  Book a Discovery Call
                </GlassButton>
              </div>
```

- [ ] **Step 2: Typecheck (should now pass)**

```bash
npx tsc --noEmit
```

Expected: no errors.

- [ ] **Step 3: Commit**

```bash
git add src/components/nav/HamburgerMenu.tsx
git commit -m "feat(nav): HamburgerMenu accepts optional CTA prop for mobile Log in"
```

---

### Task 14: Update sitemap.ts to include apps routes

**Files:**
- Modify: `src/app/sitemap.ts`

- [ ] **Step 1: Apply the change**

Open `src/app/sitemap.ts`. Make two edits:

Edit A — at the top, add `getAllApps` import next to the `getAllPosts` import:

```ts
import { getAllPosts } from '@/lib/blog';
import { getAllApps } from '@/lib/apps';
```

Edit B — at the end, insert apps routes between the `staticRoutes` declaration and the `blogRoutes` declaration, then include them in the final array:

```ts
  const staticRoutes: MetadataRoute.Sitemap = [
    // … existing static routes …
    {
      url: `${SITE_URL}/apps`,
      lastModified: new Date(),
      changeFrequency: 'weekly',
      priority: 0.9,
    },
  ];

  const apps = getAllApps();
  const appRoutes: MetadataRoute.Sitemap = apps.map((app) => ({
    url: `${SITE_URL}/apps/${app.slug}`,
    lastModified: new Date(),
    changeFrequency: 'monthly',
    priority: 0.7,
  }));

  const posts = getAllPosts();
  const blogRoutes: MetadataRoute.Sitemap = posts.map((post) => ({
    url: `${SITE_URL}/blog/${post.slug}`,
    lastModified: new Date(post.date),
    changeFrequency: 'monthly',
    priority: 0.7,
  }));

  return [...staticRoutes, ...appRoutes, ...blogRoutes];
```

(Keep the existing six entries in `staticRoutes` — only the `/apps` entry is new, appended at the end of the array.)

- [ ] **Step 2: Verify**

```bash
npm run dev
```

```bash
curl -sS http://localhost:3000/sitemap.xml | grep -E "/apps|/apps/splunk-ninja" | head -5
```

Expected: at least entries for `/apps` and `/apps/splunk-ninja` appear. Stop the dev server.

- [ ] **Step 3: Commit**

```bash
git add src/app/sitemap.ts
git commit -m "feat(sitemap): include /apps catalog + all app detail routes"
```

---

### Task 15: M1 acceptance verification (Playwright)

**Files:**
- Create: `tests/e2e/apps.spec.ts`

The user-facing checklist for M1 lives in the spec §12. This task runs a Playwright script that automates the visual+functional checks against `npm run dev` and produces a green/red report.

- [ ] **Step 1: Install Playwright (if not already)**

```bash
npm install -D @playwright/test@^1.50.0
npx playwright install --with-deps chromium
```

- [ ] **Step 2: Add playwright.config.ts at project root**

```ts
import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests/e2e',
  fullyParallel: true,
  retries: 0,
  reporter: 'list',
  use: {
    baseURL: 'http://localhost:3000',
    headless: true,
  },
  webServer: {
    command: 'npm run dev',
    url: 'http://localhost:3000',
    reuseExistingServer: true,
    timeout: 60_000,
  },
});
```

- [ ] **Step 3: Write the M1 spec**

```ts
// tests/e2e/apps.spec.ts
import { test, expect } from '@playwright/test';

test('/apps catalog renders featured + coming-soon + pricing', async ({ page }) => {
  await page.goto('/apps');
  await expect(page.getByRole('heading', { name: /Splunk Ninja/i })).toBeVisible();
  await expect(page.getByText(/Available now/i)).toBeVisible();
  await expect(page.getByText(/Coming soon/i).first()).toBeVisible();
  await expect(page.getByRole('heading', { name: /Pricing/i })).toBeVisible();
});

test('/apps/splunk-ninja detail renders hero + MDX body + pricing', async ({ page }) => {
  await page.goto('/apps/splunk-ninja');
  await expect(page.getByRole('heading', { name: /Splunk Ninja/i, level: 1 })).toBeVisible();
  await expect(page.getByText(/What Splunk Ninja does/i)).toBeVisible();
  await expect(page.getByText(/ML Monitoring Suite/i)).toBeVisible();
  await expect(page.getByRole('heading', { name: /Pricing/i })).toBeVisible();
});

test('Nav has Apps link, Log in button routes to operator', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('link', { name: 'Apps' })).toBeVisible();
  const loginCta = page.getByRole('link', { name: /Log in/i }).first();
  await expect(loginCta).toBeVisible();
  await expect(loginCta).toHaveAttribute('href', /operator\.autometa\.tech\/login/);
});

test('Apps link is highlighted as active on /apps', async ({ page }) => {
  await page.goto('/apps');
  const appsLink = page.getByRole('link', { name: 'Apps' });
  await expect(appsLink).toHaveClass(/text-brand-amber/);
});

test('Coming-soon card opens modal with email input', async ({ page }) => {
  await page.goto('/apps');
  await page.getByRole('button', { name: /Elastic Ninja/i }).click();
  await expect(page.getByRole('dialog', { name: /Elastic Ninja is coming soon/i })).toBeVisible();
  await expect(page.getByPlaceholder(/you@company\.com/)).toBeVisible();
});

test('Sitemap includes apps routes', async ({ page, request }) => {
  const xml = await (await request.get('/sitemap.xml')).text();
  expect(xml).toContain('/apps');
  expect(xml).toContain('/apps/splunk-ninja');
});

test('Unknown app slug returns 404', async ({ request }) => {
  const res = await request.get('/apps/does-not-exist');
  expect(res.status()).toBe(404);
});
```

- [ ] **Step 4: Run the suite**

```bash
npx playwright test
```

Expected: all 7 tests pass.

- [ ] **Step 5: Manually verify the items on the M1 checklist that can't be automated**

Open `http://localhost:3000/apps` in a real browser and confirm:

- Visual: the Splunk Ninja card looks featured (full-width, larger type)
- Lighthouse perf score on `/apps` is no worse than `/blog`'s baseline (record both)
- The coming-soon modal submit, with `RESEND_API_KEY` configured, actually sends an email

Record results in a brief comment for the commit message.

- [ ] **Step 6: Commit**

```bash
git add tests/e2e/apps.spec.ts playwright.config.ts package.json package-lock.json
git commit -m "test(e2e): M1 Playwright suite — catalog, detail, nav, modal, sitemap"
```

---

## Acceptance — M1 done when:

- [ ] All 15 tasks committed
- [ ] `npx vitest run` exits 0
- [ ] `npx playwright test` exits 0
- [ ] `npm run build` completes without error
- [ ] Spec §12 M1 checklist all items checked off
- [ ] No existing route/page/component changed outside `NavBar.tsx`, `HamburgerMenu.tsx`, `sitemap.ts` (verify via `git diff main --stat`)

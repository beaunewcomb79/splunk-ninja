# Roadmap: Splunk Ninja UI

See `.planning/milestones/` for shipped and in-progress milestone roadmaps.
The current active milestone is **v3.4 Dashboard Lifecycle & Polish Completion** —
see `.planning/milestones/v3.4-ROADMAP.md`.

## Backlog

Unsequenced ideas captured for future planning. Promote to active milestone via
`/gsd-review-backlog` when ready.

### Phase 999.1: Public-Readiness — Open-Source Prep (BACKLOG)

**Goal:** Address blockers and judgment calls before flipping the GitHub repo from private to public.

**Requirements:** TBD (captured 2026-04-24 from pre-public audit; see discovery context below)

**Plans:** 0 plans

Plans:
- [ ] TBD (promote with `/gsd-review-backlog` when ready)

**Discovery context (2026-04-24 audit):**

1. **Add LICENSE file** — HARD BLOCKER. Repo has none, so "all rights reserved" by default and nobody can legally fork/use. Pick MIT (simple default) or Apache 2.0.

2. **Siemens attribution cleanup** — JUDGMENT CALL. Three commits in `main` history are authored by the work email `beau.newcomb.ext@siemens.com`:
   - `c8d4c32 feat: add Splunk 9.4.x universal compatibility and Siemens theme` (foundational — can't just drop)
   - `687ecc1 fix: Siemens theme refinements and dashboard search improvements`
   - `4c6292e Fix applist eval`

   And these Siemens-branded files are in the current tree:
   - `themes/siemens.json`
   - `themes/SIE_Color-swatches_Digital.ase`
   - `projects/Ninja_Lab/test/reviews/splunk_usage_stats_siemens-review.json`

   Decisions needed: (a) confirm publishing rights (no Siemens IP claim), (b) rewrite authorship to personal email via `git filter-repo` if you want the work-email association removed, (c) keep or remove Siemens-branded files in the tree.

3. **Harden `bootstrap/` for untrusted public traffic** — NICE-TO-HAVE. `bootstrap/lambda_function.py` exposes `init.autometa.tech` via AWS Lambda, reads tokens from Parameter Store. Once the repo is public and the URL is crawlable, re-verify rate limiting, token validation edge cases, and Parameter Store access logs.

4. **Final README polish pass** — MINOR. Current README is substantive; one read-through for cold-audience framing (external developer discovering the repo) rather than internal context.

5. **`.planning/` content review** — JUDGMENT CALL. As of 2026-04-24 `.planning/` is tracked (so GSD state can travel between machines). Full dev process — plans, debug sessions, pitfalls, verifications, strategic decisions — is in git history. For many people this is a positive (transparency/portfolio), but review the content for anything you'd rather not publish: internal-only thinking, candid critiques, early spec noise, or anything that names specific customers/environments. If any items should not go public, either scrub them from history before flipping public OR move them to a separate private `.planning/` ignore before committing.

**Audit findings that need NO action:**
- No hardcoded secrets in tracked files or history
- No internal/corporate hostnames leaked
- `.mcp.json` (contains a real Splunk bearer token locally) is untracked and was never pushed to origin
- No `.env`, `.pem`, `.key`, or credential files tracked
- Repo size sensible (14 MB `.git`, 352 tracked files)

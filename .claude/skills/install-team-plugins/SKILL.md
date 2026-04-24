---
name: install-team-plugins
description: Install (or dry-run preview) the team's standard Claude Code plugin set (claude-hud, playwright, superpowers, frontend-design, skill-creator, agent-sdk-dev, and GSD) on a fresh machine with marketplace-first install and git-clone fallback. Use whenever the user mentions setting up plugins, onboarding a teammate, configuring a new laptop/dev container, "the team plugin list", previewing/dry-running a plugin install, or asks to install any subset of these specific plugins — even when they don't explicitly say "install team plugins."
---

# Install Team Plugins

Install the team's standard Claude Code plugin set, with full bootstrap (runtime deps included) and a git-clone fallback for environments where the marketplace fetch fails. Supports a **dry-run mode** that prints every command without executing anything — useful for reviewing what will change before running for real.

## Mode detection

Before doing anything, decide whether the user wants a real install or a dry-run preview.

- **Dry-run triggers:** "dry run", "dry-run", "preview", "what would", "show me what", "just tell me", "don't actually install", "--dry-run". If any of these appear in the prompt, set `DRY_RUN=true`.
- **Real install triggers:** "install", "set up", "onboard", "bootstrap". Default to real install if the user is unambiguous.
- **If ambiguous,** use `AskUserQuestion` with two options: "Dry-run (preview only)" vs "Actually install" before starting.

In dry-run mode:
- Still run read-only preflight checks (`claude --version`, `git --version`, `node --version`, reading `installed_plugins.json`) — these don't modify state.
- Still show the opt-out prompt so the user can narrow the scope being previewed.
- For every step that would modify state (`claude plugin install`, `claude plugin marketplace add`, `git clone`, `npx get-shit-done-cc@latest`, post-install dep commands), **print the command** with a `DRY-RUN:` prefix instead of executing it. Include the full command exactly as it would be run.
- Simulate the decision tree: assume each primary install would succeed and show the expected path, then at the end note "fallbacks (B) and (C) would run only if (A) fails — not shown."
- Produce the same summary format at the end, labeled as "Dry-run summary — no changes made."

## Plugin manifest

| Plugin | Category | Marketplace name | Source repo | Post-install deps |
|---|---|---|---|---|
| `claude-hud` | Essentials | `claude-hud` | `jarrodwatts/claude-hud` | — |
| `playwright` | Essentials | `claude-plugins-official` | `anthropics/claude-plugins-official` | `npx playwright install chromium` |
| `superpowers` | Project Management | `claude-plugins-official` | `anthropics/claude-plugins-official` | — |
| `frontend-design` | Development | `claude-plugins-official` | `anthropics/claude-plugins-official` | — |
| `skill-creator` | Development | `claude-plugins-official` | `anthropics/claude-plugins-official` | — |
| `agent-sdk-dev` | Development | `claude-plugins-official` | `anthropics/claude-plugins-official` | — |
| **GSD** | Project Management | *(not a Claude plugin)* | `gsd-build/get-shit-done` | Node.js 18+ |

GSD installs differently — see the "GSD install" section below.

## Workflow

### 1. Preflight

Check tools required for install + fallback:

```bash
claude --version   # CLI must be present — abort if missing
git --version      # needed for clone fallback
node --version     # needed for GSD + playwright browsers
```

If `claude` is missing, stop and tell the user to install Claude Code first. If `git` or `node` are missing, note it — you may skip plugins that need them and report at the end rather than failing.

Get installed state via **`claude plugin list`** (authoritative — reflects enabled/disabled and scope). Parse the output for lines matching `<name>@<marketplace>` to build the installed set. Only fall back to reading `~/.claude/plugins/installed_plugins.json` if the CLI command fails or isn't available. For GSD (not a Claude plugin), detect separately: `test -f ~/.claude/get-shit-done/VERSION`.

### 2. Confirm selection

Classify every plugin in the manifest into one of two buckets based on preflight state:

- **Not installed** — eligible for install.
- **Already installed** — *not* eligible for install by default. Don't re-run `claude plugin install` on these unless the user explicitly opts in to a reinstall. Installing over an existing install is a deliberate choice, not a default.

Ask up to two questions via `AskUserQuestion`:

**Question 1** (only if the "not installed" bucket is non-empty): *"Which plugins should I SKIP installing?"* with `multiSelect: true`, one option per not-installed plugin. Empty answer = install all of them.

**Question 2** (only if the "already installed" bucket is non-empty): *"Which already-installed plugins should I REINSTALL?"* with `multiSelect: true`, one option per installed plugin. Empty answer = reinstall none.

`AskUserQuestion` caps at 4 options per question. If a bucket has >4 plugins, first ask a meta-choice ("Install/Reinstall all / none / Pick individually"), then only drill into per-plugin selection if the user picks "Pick individually" — splitting across follow-up questions as needed.

The final install set = *(not-installed minus skipped)* ∪ *(installed plugins the user ticked for reinstall)*.

### 3. Install loop (for each plugin not skipped)

Follow this decision tree per plugin. Don't abort the run on a single failure — log and continue.

> **Dry-run mode:** if `DRY_RUN=true`, print each command below with a `DRY-RUN:` prefix instead of executing. Assume path (A) would succeed; note that (B) and (C) are fallbacks not exercised in a dry run.

#### Claude Code plugins (six of the seven)

```
(R) IF the plugin is in the reinstall set:
      claude plugin uninstall <name>
      │
      ├─ success ──► continue to (A)
      │
      └─ failure ──► skip this plugin, record as failed, DO NOT attempt install
                     (a failed uninstall means the existing install is in an
                      unexpected state — installing on top could corrupt it
                      further; surface the error and let the user investigate)

(A) claude plugin install <name>@<marketplace>
    │
    ├─ success ──► record, run post-install deps, continue to next
    │
    └─ failure ──► (B)

(B) claude plugin marketplace add <github-shorthand>   # e.g. jarrodwatts/claude-hud
    retry (A)
    │
    ├─ success ──► record, run post-install deps, continue
    │
    └─ failure (network, GitHub unreachable, auth) ──► (C)

(C) git clone https://github.com/<repo> /tmp/marketplace-<name>-src
    claude plugin marketplace add /tmp/marketplace-<name>-src
    retry (A)
    │
    ├─ success ──► record, run post-install deps, continue
    │
    └─ failure ──► report error verbatim, move on
```

Why this order: the CLI's marketplace flow is what keeps `claude plugin update/uninstall` working later. Bypassing it by dumping files into `~/.claude/plugins/cache/` breaks that machinery, so prefer to keep the CLI in charge even in fallback — just point it at a local clone instead of the network.

#### GSD install

GSD is an npx-based installer, not a Claude Code plugin. Its install *is* a command, not a registry lookup:

```
(A) npx get-shit-done-cc@latest        # interactive — let the user answer prompts
    │
    ├─ success ──► done
    │
    └─ failure ──► (B)

(B) git clone https://github.com/gsd-build/get-shit-done /tmp/gsd-src
    cd /tmp/gsd-src
    check README.md for the current manual install entry point (it changes across versions)
    run it
```

Do not pipe `yes` into the `npx` command — answering interactive prompts with `y` can corrupt setup (e.g. picking the wrong runtime).

**Reinstall semantics for GSD:** no pre-uninstall step. The npx installer is designed to be re-runnable — it detects the existing install at `~/.claude/get-shit-done/` and offers its own update/reinstall flow. Tell the user this upfront so they know the prompts they'll see are coming from GSD itself, not from the skill.

### 4. Post-install dependencies

After a successful install, run the plugin's post-install bootstrap from the manifest:

- **playwright** → `npx playwright install chromium` caches a browser build the MCP server expects. If Node is missing, print a warning with the exact command instead of failing.
- Others currently have no post-install step. Check the manifest each time — it may grow.

### 5. Summary

At the end:

```bash
claude plugin list                     # show current state
ls ~/.claude/skills/gsd-* 2>/dev/null  # confirm GSD landed if attempted
```

Print a three-line summary: installed, skipped, failed. For each failure, include the exact command that was tried and the error output so the user can investigate without digging through the transcript.

If any plugin registers a statusline, MCP server, or new slash commands, flag that Claude Code may need a restart to pick them up. Better to over-remind than to have the user wonder why `/sp` doesn't work yet.

## Known pitfalls

- **Marketplace name collisions.** If a marketplace with the same name is already registered but points at a different source, `claude plugin marketplace add` fails with a duplicate error. Don't clobber — read `~/.claude/plugins/known_marketplaces.json` first and skip the add step if the entry matches; report a conflict to the user if it doesn't.
- **Monorepo marketplace.** `playwright`, `superpowers`, `frontend-design`, `skill-creator`, and `agent-sdk-dev` all live in the one `anthropics/claude-plugins-official` repo. Register that marketplace once, not five times.
- **Scope.** Team plugins belong at user scope (the CLI default) so they're available in every repo. Don't pass `-s project` unless the user asks — project scope pins a plugin to the repo you happen to be in.
- **Already-installed plugins.** `claude plugin install` on an already-installed plugin is usually a no-op, but in some versions it errors. Treat "already installed" as success, not failure.
- **GSD interactive prompts.** The npx installer asks questions (runtime, which editor integrations, etc.). If the user ran the skill autonomously, pause and tell them GSD needs a hands-on install — don't try to answer prompts blindly.

## Adding or removing plugins

The manifest is the contract. To add a plugin, add a row to the manifest table and — if it needs one — a post-install step. The install loop is generic and will pick it up. Don't hardcode plugin names into the install logic.

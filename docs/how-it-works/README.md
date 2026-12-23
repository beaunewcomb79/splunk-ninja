# How Splunk Ninja works: the interactive page

A React and Tailwind page, in the autoMETA theme, that follows one dashboard request from the Splunk search head,
through the agent gateway, to Claude and back. It also shows what a build cost, the agent pipeline and the learning loop.

## Run it

```bash
cd docs/how-it-works
npm install
npm run dev
```

`npm run build` writes a static site to `dist/`. Paths are relative, so it can be hosted in any folder.

## Publish it

It lives at https://www.autometa.tech/splunk-ninja, as static files inside the autometa.tech site:

```bash
npm run build -- --base=/splunk-ninja/ --outDir=/opt/projects/www.autometa.tech/public/splunk-ninja --emptyOutDir
```

Then deploy autometa.tech the usual way (its `deploy-autometa` skill). A rewrite in its `next.config.ts` serves the page.

## Update the images in the main README

Open the page with `?still=architecture` or `?still=agents`, and capture the `#still` element at 2x. Save over
`assets/how-it-works-architecture.png` and `assets/how-it-works-agents.png`.

## Where the facts come from

| On the page | In the code |
|---|---|
| Request, answers and event stream | `agent-gateway/src/ui/router.py`, `agent-gateway/src/ui/session.py` |
| Interview (Claude Haiku, up to four questions) | `agent-gateway/src/ui/interview.py` |
| Model for each agent | the `model:` line in `.claude/agents/*.md` |
| Viz Tuner is the second pass of the Optimizer | `.claude/agents/dashboard-optimizer.md` |
| Validator is a script, with no AI | `scripts/validate-dashboard.py` |
| Publishing, and saving the build record with its cost | `apps_source/Splunk_Ninja/ui-src/src/hooks/useWorkflowSSE.ts` |
| Learning loop | `.claude/commands/dash/studio/fix.md`, and the `learned:` lines in `.claude/agents` |

Edit `src/data/architecture.ts` and `src/data/agents.ts` when any of these change.

## Credits

`src/tokens.css`, `src/components.css` and `src/components/noise.ts` are copies from the autometa.tech repo.
Mona Sans is under the SIL Open Font License (`public/fonts/OFL.txt`). Line icons are from Lucide (ISC). Logos are from
gilbarbara/logos, Devicon and Simple Icons, and belong to their owners.

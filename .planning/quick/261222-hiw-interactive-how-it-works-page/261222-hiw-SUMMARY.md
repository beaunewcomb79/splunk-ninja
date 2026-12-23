# Quick task 261222-hiw: interactive "How Splunk Ninja works" page

**Status:** live at https://www.autometa.tech/splunk-ninja. Not committed.

- `docs/how-it-works/`: React 19, Tailwind 4 and Vite page in the autoMETA theme. Architecture walk-through, build cost, agent pipeline, learning loop, stack.
- `assets/how-it-works-architecture.png`, `assets/how-it-works-agents.png`: stills captured from the page.
- `README.md`: new "How It Works" section with both stills and a link to the page.

Run inline at the user's direction, without planner or executor subagents.

**Hosting:** static files in the www.autometa.tech repo (`public/splunk-ninja`) and a rewrite in its `next.config.ts`. Both are uncommitted there.

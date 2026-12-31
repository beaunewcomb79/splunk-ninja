# Quick task 261222-hiw: interactive "How Splunk Ninja works" page

**Status:** live at https://www.autometa.tech/splunk-ninja.

- `docs/how-it-works/`: React 19, Tailwind 4 and Vite page in the autoMETA theme. Architecture walk-through, build cost, agent pipeline, learning loop, stack.
- `assets/how-it-works-architecture.png`, `assets/how-it-works-agents.png`: stills captured from the page.
- `README.md`: new "How It Works" section with both stills and a link to the page.

Run inline at the user's direction, without planner or executor subagents.

**Hosting:** static files in the www.autometa.tech repo (`public/splunk-ninja`) and a rewrite in its `next.config.ts`.

**2026-12-31:** the page opens with five clickable agent boxes. Each shows a description and lights up its part of the technical diagram. The separate agents section was merged into the top.

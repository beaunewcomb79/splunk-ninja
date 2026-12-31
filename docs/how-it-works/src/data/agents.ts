export type Agent = { name: string; model: string; does: string; detail: string; file: string; reads: string }

export const AGENTS: Agent[] = [
  { name: 'Builder', model: 'Claude Opus', does: 'Finds the data and lays out the panels', detail: 'Looks up your indexes and fields, writes each search and tests it on your live data. Then it places the panels, tabs and filters. Color is left blank on purpose, because that job belongs to someone else.', file: '.claude/agents/dashboard-builder.md', reads: 'splunk_get_indexes\nsplunk_get_metadata\nsplunk_get_knowledge_objects\nsplunk_run_query' },
  { name: 'Optimizer', model: 'Claude Haiku', does: 'Makes the searches share the work', detail: 'Spots panels that ask Splunk nearly the same thing and feeds them from one base search. It drops searches nobody uses, gives the rest clear names, and tests them again to be sure they still return data.', file: '.claude/agents/dashboard-optimizer.md', reads: 'Phase A: Optimize Search Architecture' },
  { name: 'Viz Tuner', model: 'Claude Haiku', does: 'Makes each chart say what it means', detail: 'Works out what every panel is for, such as errors, latency or a ranking. Then it sets the sparkline, axis, legend, units and stacking to suit. It runs as the second pass of the Optimizer agent.', file: '.claude/agents/dashboard-optimizer.md', reads: 'Phase B: Tune Visualization Options' },
  { name: 'Theme Builder', model: 'Claude Haiku', does: 'Gives color a job', detail: 'Applies the theme you picked by meaning. Errors look like errors, healthy looks healthy, and each tab gets its own lead color so they don\u2019t blur together.', file: '.claude/agents/theme-builder.md', reads: 'Never use "none" for chart stackMode\nNever use "medium" for table fontSize' },
  { name: 'Validator', model: 'Python, no AI', does: 'Checks everything before you see it', detail: 'A strict script checks the structure, the links between panels and searches, the tokens, and the values Splunk 9.4 accepts. If something fails, it gets fixed and checked again until it passes.', file: 'scripts/validate-dashboard.py', reads: 'python3 scripts/validate-dashboard.py <dashboard>.json' },
]

export type Lesson = { ask: string; steps: [string, string, string, string]; file: string; rule: string; date: string }

/** The rules and dates are real lines from .claude/agents. The builds around them are examples. */
export const LESSONS: Lesson[] = [
  {
    ask: 'A chart Splunk refuses',
    steps: ['The Validator stops a chart with its stack mode set to "none". Splunk 9.4 rejects that value.', 'The agent changes it to "auto" and runs the checks again.', 'One line goes into the Theme Builder\u2019s instructions, with the date.', 'Every build after this one reads that line before it starts.'],
    file: '.claude/agents/theme-builder.md', rule: 'Never use "none" for chart stackMode', date: '2026-03-31',
  },
  {
    ask: 'A table that won\u2019t load',
    steps: ['The Validator stops a table with its font size set to "medium", which isn\u2019t a real option.', 'The agent changes it to "default" and runs the checks again.', 'The allowed sizes are written into the Theme Builder\u2019s instructions.', 'The next table starts with a size that works.'],
    file: '.claude/agents/theme-builder.md', rule: 'Never use "medium" for table fontSize', date: '2026-03-31',
  },
  {
    ask: 'A filter with no results',
    steps: ['You open a dashboard and a dropdown says "No results". You press Fix.', 'The agent finds the cause: the dropdown was sharing a search. It gets its own back.', 'The Optimizer\u2019s instructions now say to leave dropdown searches alone.', 'The next dashboard keeps its filters working.'],
    file: '.claude/agents/dashboard-optimizer.md', rule: 'Never convert a ds.search that backs an input.dropdown into a ds.chain', date: '2026-05-01',
  },
]

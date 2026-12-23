export type Agent = { name: string; model: string; icon: string; does: string; detail: string }

export const AGENTS: Agent[] = [
  { name: 'Builder', model: 'Claude Opus', icon: 'hammer', does: 'Finds the data and lays out the panels', detail: 'Looks up your indexes and fields, writes and tests each search, then places the panels, tabs and filters. Color is left blank on purpose. That job belongs to someone else.' },
  { name: 'Optimizer', model: 'Claude Haiku', icon: 'gauge', does: 'Makes the searches share the work', detail: 'Spots panels asking Splunk nearly the same thing and feeds them from one base search. Drops searches nobody uses, gives the rest clear names and tests them again.' },
  { name: 'Viz Tuner', model: 'Claude Haiku', icon: 'sliders', does: 'Makes each chart say what it means', detail: 'Works out what every panel is for, then sets the sparkline, axis, legend, units and stacking to suit. It runs as the second pass of the Optimizer agent.' },
  { name: 'Theme Builder', model: 'Claude Haiku', icon: 'palette', does: 'Gives color a job', detail: 'Applies the theme you picked by meaning. Errors look like errors, healthy looks healthy, and each tab gets its own lead color so they don\u2019t blur together.' },
  { name: 'Validator', model: 'Python, no AI', icon: 'shield', does: 'Checks everything before you see it', detail: 'A strict script checks structure, links between panels and searches, tokens, and the values Splunk 9.4 accepts. If something fails, it gets fixed and checked again.' },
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

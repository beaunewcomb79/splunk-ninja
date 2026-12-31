import { AGENTS } from './agents'

/** Everything on the map comes from the code in this repo. File references are in README.md. */
export type NodeId = 'app' | 'studio' | 'kv' | 'mcp' | 'index' | 'rest' | 'sse' | 'session' | 'sdk' | 'file' | 'validator' | 'anthropic' | 'opus' | 'haiku' | 'sonnet'
export type WireId = 'request' | 'open' | 'start' | 'opus' | 'haiku' | 'ask' | 'data' | 'file' | 'check' | 'fix' | 'events' | 'stream' | 'publish' | 'cost' | 'log' | 'ml' | 'mlThink'

export const MAP_HEIGHT = 618

export type MapNode = { id: NodeId; zone: 'splunk' | 'gateway' | 'claude'; x: number; y: number; w: number; h: number; icon: string; name: string; tech: string }

export const NODES: MapNode[] = [
  { id: 'app', zone: 'splunk', x: 14, y: 60, w: 312, h: 80, icon: 'react', name: 'Splunk Ninja app', tech: 'React 19, TypeScript, Tailwind CSS' },
  { id: 'studio', zone: 'splunk', x: 14, y: 164, w: 312, h: 56, icon: 'chart', name: 'Dashboard Studio', tech: 'Where the finished dashboard opens' },
  { id: 'kv', zone: 'splunk', x: 14, y: 228, w: 312, h: 56, icon: 'database', name: 'KV Store', tech: 'Every build, its version and cost' },
  { id: 'mcp', zone: 'splunk', x: 14, y: 296, w: 312, h: 56, icon: 'mcp', name: 'Splunk MCP server', tech: 'Indexes, fields and live searches' },
  { id: 'index', zone: 'splunk', x: 14, y: 548, w: 312, h: 56, icon: 'activity', name: 'index=ninja', tech: 'Agent activity you can search' },
  { id: 'rest', zone: 'gateway', x: 474, y: 60, w: 292, h: 56, icon: 'fastapi-icon', name: 'REST API', tech: 'FastAPI on Python 3.11' },
  { id: 'sse', zone: 'gateway', x: 474, y: 128, w: 292, h: 56, icon: 'stream', name: 'Event stream', tech: 'Server-Sent Events (SSE)' },
  { id: 'session', zone: 'gateway', x: 474, y: 212, w: 292, h: 56, icon: 'python', name: 'Session manager', tech: 'Follows each agent, start to finish' },
  { id: 'sdk', zone: 'gateway', x: 474, y: 296, w: 292, h: 56, icon: 'claude-icon', name: 'Claude Agent SDK', tech: 'Runs the dashboard agents' },
  { id: 'file', zone: 'gateway', x: 474, y: 380, w: 292, h: 56, icon: 'file', name: 'Dashboard file', tech: 'Passed from agent to agent' },
  { id: 'validator', zone: 'gateway', x: 474, y: 464, w: 292, h: 56, icon: 'shield', name: 'Validator script', tech: 'Python rules, no AI' },
  { id: 'anthropic', zone: 'gateway', x: 474, y: 548, w: 292, h: 56, icon: 'anthropic', name: 'Anthropic SDK', tech: 'Runs the ML alert agents' },
  { id: 'opus', zone: 'claude', x: 904, y: 228, w: 258, h: 56, icon: 'claude-icon', name: 'Claude Opus', tech: 'Builds the dashboard' },
  { id: 'haiku', zone: 'claude', x: 904, y: 296, w: 258, h: 56, icon: 'claude-icon', name: 'Claude Haiku', tech: 'Interviews, tunes, themes' },
  { id: 'sonnet', zone: 'claude', x: 904, y: 548, w: 258, h: 56, icon: 'claude-icon', name: 'Claude Sonnet', tech: 'Reviews and ML alerts' },
]

/** `both` puts an arrow at each end: the two sides talk back and forth. */
export const WIRES: Record<WireId, { d: string; both?: boolean; label?: { x: number; y: number; text: string } }> = {
  request: { d: 'M326 88 H474', label: { x: 400, y: 78, text: 'REST, JSON' } },
  stream: { d: 'M474 156 H400 V122 H326', label: { x: 400, y: 178, text: 'SSE' } },
  open: { d: 'M766 88 H784 V240 H766' },
  events: { d: 'M620 212 V184' },
  start: { d: 'M620 268 V296' },
  opus: { d: 'M766 312 H860 V256 H904', both: true, label: { x: 832, y: 246, text: 'HTTPS' } },
  haiku: { d: 'M766 328 H904', both: true },
  ask: { d: 'M474 314 H326', label: { x: 400, y: 304, text: 'MCP' } },
  data: { d: 'M326 333 H474' },
  file: { d: 'M620 352 V380', both: true },
  check: { d: 'M620 436 V464' },
  fix: { d: 'M766 492 H784 V344 H766' },
  log: { d: 'M490 352 V366 H400 V576 H326', label: { x: 366, y: 598, text: 'HEC' } },
  ml: { d: 'M474 576 H400' },
  mlThink: { d: 'M766 576 H904' },
  publish: { d: 'M170 140 V164' },
  cost: { d: 'M14 100 H6 V256 H14' },
}

export type Step = {
  name: string; title: string; body: string; nodes: NodeId[]; wires: WireId[]
  /** What a node is doing at this step, in place of its usual line. */
  doing?: Partial<Record<NodeId, string>>
  /** Position in AGENTS, for the five steps that are agents. */
  agent?: number
  shot?: { src: string; alt: string; ring?: boolean }
  code?: { label: string; text: string }
}

const agent = (i: number, code: string, at: Pick<Step, 'nodes' | 'wires' | 'doing'>): Step => ({
  name: AGENTS[i].name, title: AGENTS[i].does, body: AGENTS[i].detail, agent: i, code: { label: code, text: AGENTS[i].reads }, ...at,
})

export const STEPS: Step[] = [
  {
    name: 'You ask', title: 'You describe the dashboard, inside Splunk',
    body: 'The app is a normal Splunk page built in React. Pick a project and a theme, then say what you want to see. Claude Haiku can ask up to four quick questions before anything gets built.',
    nodes: ['app', 'rest'], wires: ['request'], shot: { src: 'create', alt: 'The Create Dashboard form in Splunk Ninja, with a theme carousel' },
  },
  {
    name: 'The gateway starts', title: 'The gateway takes the request and keeps you posted',
    body: 'FastAPI gives the build its own ID and starts a session. From here every step streams back to your browser as it happens. If the network drops, the stream picks up from the last event it sent.',
    nodes: ['rest', 'session', 'sdk', 'sse', 'app'], wires: ['open', 'start', 'events', 'stream'],
    code: { label: 'What the browser sends', text: 'POST /ui/run\n\n{\n  "command": "dash:studio:create",\n  "arguments": "A KPI dashboard for the web tier...",\n  "splunk_user": "admin"\n}' },
  },
  agent(0, 'Splunk tools it calls', { nodes: ['sdk', 'opus', 'mcp', 'file'], wires: ['opus', 'ask', 'data', 'file'], doing: { sdk: 'Running the Builder', mcp: 'Testing each search on live data', file: 'Gets searches, panels, layout' } }),
  agent(1, 'In its instructions', { nodes: ['sdk', 'haiku', 'mcp', 'file'], wires: ['haiku', 'ask', 'data', 'file'], doing: { sdk: 'Running the Optimizer', mcp: 'Testing the merged searches', file: 'Many searches become a few' } }),
  agent(2, 'In its instructions', { nodes: ['sdk', 'haiku', 'file'], wires: ['haiku', 'file'], doing: { sdk: 'Still the Optimizer, second pass', file: 'Gets axes, legends, units, trends' } }),
  agent(3, 'Two rules it has learned', { nodes: ['sdk', 'haiku', 'file'], wires: ['haiku', 'file'], doing: { sdk: 'Running the Theme Builder', file: 'Gets its colors' } }),
  agent(4, 'The command it runs', { nodes: ['file', 'validator', 'sdk'], wires: ['check', 'fix'], doing: { sdk: 'Fixes whatever didn\u2019t pass', file: 'Checked line by line', validator: 'Pass, or back for a fix' } }),
  {
    name: 'It goes live', title: 'Your own Splunk login publishes it',
    body: 'The finished dashboard arrives in your browser, and the app saves it to Splunk using the session you are already signed in with. Your Splunk permissions apply. No restart.',
    nodes: ['sse', 'app', 'studio'], wires: ['stream', 'publish'], shot: { src: 'overview', alt: 'A finished multi-tab dashboard in Splunk showing devices, stores, events and sessions' },
  },
  {
    name: 'The bill is kept', title: 'What it cost stays with the build',
    body: 'Token use, time and dollars are saved next to the dashboard, along with its version and theme. The agents\u2019 activity goes to a Splunk index, so you can search it later.',
    nodes: ['app', 'kv', 'sdk', 'index'], wires: ['cost', 'log'], shot: { src: 'builds', alt: 'The builds list in Splunk Ninja showing a dashboard that cost $5.21', ring: true },
  },
]

/** Where each agent sits in STEPS. */
export const AGENT_STEPS = STEPS.flatMap((s, i) => (s.agent === undefined ? [] : [i]))

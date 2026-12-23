/** Everything on the map comes from the code in this repo. File references are in README.md. */
export type NodeId = 'app' | 'studio' | 'kv' | 'mcp' | 'index' | 'rest' | 'sse' | 'session' | 'sdk' | 'anthropic' | 'opus' | 'haiku' | 'sonnet'
export type WireId = 'request' | 'open' | 'start' | 'think' | 'answer' | 'ask' | 'data' | 'events' | 'stream' | 'publish' | 'cost' | 'log' | 'ml' | 'mlThink'

export type MapNode = { id: NodeId; zone: 'splunk' | 'gateway' | 'claude'; x: number; y: number; w: number; h: number; icon: string; name: string; tech: string }

export const NODES: MapNode[] = [
  { id: 'app', zone: 'splunk', x: 14, y: 72, w: 312, h: 96, icon: 'react', name: 'Splunk Ninja app', tech: 'React 19, TypeScript, Tailwind CSS' },
  { id: 'studio', zone: 'splunk', x: 14, y: 204, w: 312, h: 64, icon: 'chart', name: 'Dashboard Studio', tech: 'Where the finished dashboard opens' },
  { id: 'kv', zone: 'splunk', x: 14, y: 296, w: 312, h: 64, icon: 'database', name: 'KV Store', tech: 'Every build, its version and cost' },
  { id: 'mcp', zone: 'splunk', x: 14, y: 404, w: 312, h: 64, icon: 'mcp', name: 'Splunk MCP server', tech: 'Indexes, fields and live searches' },
  { id: 'index', zone: 'splunk', x: 14, y: 500, w: 312, h: 64, icon: 'activity', name: 'index=ninja', tech: 'Agent activity you can search' },
  { id: 'rest', zone: 'gateway', x: 474, y: 72, w: 292, h: 64, icon: 'fastapi-icon', name: 'REST API', tech: 'FastAPI on Python 3.11' },
  { id: 'sse', zone: 'gateway', x: 474, y: 152, w: 292, h: 64, icon: 'stream', name: 'Event stream', tech: 'Server-Sent Events (SSE)' },
  { id: 'session', zone: 'gateway', x: 474, y: 276, w: 292, h: 64, icon: 'python', name: 'Session manager', tech: 'Follows each agent, start to finish' },
  { id: 'sdk', zone: 'gateway', x: 474, y: 404, w: 292, h: 64, icon: 'claude-icon', name: 'Claude Agent SDK', tech: 'Runs the dashboard agents' },
  { id: 'anthropic', zone: 'gateway', x: 474, y: 500, w: 292, h: 64, icon: 'anthropic', name: 'Anthropic SDK', tech: 'Runs the ML alert agents' },
  { id: 'opus', zone: 'claude', x: 904, y: 324, w: 258, h: 64, icon: 'claude-icon', name: 'Claude Opus', tech: 'Builds the dashboard' },
  { id: 'haiku', zone: 'claude', x: 904, y: 404, w: 258, h: 64, icon: 'claude-icon', name: 'Claude Haiku', tech: 'Interviews, tunes, themes' },
  { id: 'sonnet', zone: 'claude', x: 904, y: 500, w: 258, h: 64, icon: 'claude-icon', name: 'Claude Sonnet', tech: 'Reviews and ML alerts' },
]

export const WIRES: Record<WireId, { d: string; label?: { x: number; y: number; text: string } }> = {
  request: { d: 'M326 104 H474', label: { x: 400, y: 94, text: 'REST, JSON' } },
  stream: { d: 'M474 184 H400 V140 H326', label: { x: 400, y: 206, text: 'SSE' } },
  open: { d: 'M766 104 H784 V308 H766' },
  events: { d: 'M620 276 V216' },
  start: { d: 'M620 340 V404' },
  think: { d: 'M766 426 H860 V356 H904', label: { x: 838, y: 346, text: 'HTTPS' } },
  answer: { d: 'M904 446 H766' },
  ask: { d: 'M474 426 H326', label: { x: 400, y: 416, text: 'MCP' } },
  data: { d: 'M326 446 H474' },
  log: { d: 'M500 468 V484 H400 V532 H326', label: { x: 366, y: 554, text: 'HEC' } },
  ml: { d: 'M474 532 H400' },
  mlThink: { d: 'M766 532 H904' },
  publish: { d: 'M170 168 V204' },
  cost: { d: 'M14 120 H6 V328 H14' },
}

export type Step = { name: string; title: string; body: string; nodes: NodeId[]; wires: WireId[]; shot?: { src: string; alt: string; ring?: boolean }; code?: { label: string; text: string } }

export const STEPS: Step[] = [
  {
    name: 'You ask', title: 'You describe the dashboard, inside Splunk',
    body: 'The app is a normal Splunk page built in React. Pick a project and a theme, then say what you want to see. Claude Haiku can ask up to four quick questions before anything gets built.',
    nodes: ['app', 'rest'], wires: ['request'], shot: { src: 'create', alt: 'The Create Dashboard form in Splunk Ninja, with a theme carousel' },
  },
  {
    name: 'A session opens', title: 'The gateway takes the request',
    body: 'FastAPI checks the access token, gives the build its own ID and starts a session. From here the gateway keeps track of which agent is working, what it touches and what it spends.',
    nodes: ['rest', 'session', 'sdk'], wires: ['open', 'start'],
    code: { label: 'What the browser sends', text: 'POST /ui/run\n\n{\n  "command": "dash:studio:create",\n  "arguments": "A KPI dashboard for the web tier...",\n  "splunk_user": "admin"\n}' },
  },
  {
    name: 'Claude thinks', title: 'Each agent works through Claude',
    body: 'The Claude Agent SDK gives every agent its own instructions, its own tools and the right size of model. Opus does the heavy building. Haiku handles the faster passes that follow.',
    nodes: ['sdk', 'opus', 'haiku'], wires: ['think', 'answer'],
    code: { label: 'Set per agent, in plain text', text: 'dashboard-builder.md     model: opus\ndashboard-optimizer.md   model: haiku\ntheme-builder.md         model: haiku' },
  },
  {
    name: 'Searches get tested', title: 'Searches run on your data first',
    body: 'Agents look up your real indexes and fields through the Splunk MCP server, then run each search to see that it returns something. A search earns its panel.',
    nodes: ['sdk', 'mcp'], wires: ['ask', 'data'],
    code: { label: 'Tools the agents call', text: 'splunk_get_indexes\nsplunk_get_metadata\nsplunk_get_knowledge_objects\nsplunk_run_query' },
  },
  {
    name: 'You watch', title: 'Progress streams back as it happens',
    body: 'The gateway pushes every step to your browser over one open connection. If the network drops, the stream picks up from the last event it sent. The same activity lands in a Splunk index, so you can search it later.',
    nodes: ['session', 'sse', 'app', 'sdk', 'index'], wires: ['events', 'stream', 'log'],
    code: { label: 'Events on GET /ui/stream/{session}', text: 'agent_start\ntool_use\nprogress\nquestion\nagent_complete\nbuild_output\ncomplete' },
  },
  {
    name: 'It goes live', title: 'Your own Splunk login publishes it',
    body: 'The finished dashboard arrives in your browser, and the app saves it to Splunk using the session you are already signed in with. Your Splunk permissions apply. No restart.',
    nodes: ['app', 'studio'], wires: ['publish'], shot: { src: 'overview', alt: 'A finished multi-tab dashboard in Splunk showing devices, stores, events and sessions' },
  },
  {
    name: 'The bill is kept', title: 'What it cost stays with the build',
    body: 'Token use, time and dollars are saved next to the dashboard in the KV Store, along with its version and theme.',
    nodes: ['app', 'kv'], wires: ['cost'], shot: { src: 'builds', alt: 'The builds list in Splunk Ninja showing a dashboard that cost $5.21', ring: true },
  },
]

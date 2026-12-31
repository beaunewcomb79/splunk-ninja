// A stand-in for the gateway and for the few Splunk endpoints the UI needs, so the
// control plane can be tried without Splunk, Claude or any cost.
//
//   npm run mock -- [flags]     then, in another terminal:   npm run dev
//
// Flags (also switchable while running: curl -X POST localhost:18443/mock -d '{"failSave":true}')
//   --fail-save      Splunk refuses the dashboard view (HTTP 500)
//   --fail-record    Splunk takes the view, KV Store refuses the build record
//   --kv-down        KV Store check fails, so new builds are blocked
//   --interrupt      the gateway "crashes" during the second stage and comes back
//   --slow           40 s without events in the first stage, only heartbeats
//   --give-up <s>    seconds to wait for a save before the run ends as not_saved (default 600)
//   --speed <n>      play the build n times faster (default 1)
//   --port <n>       default 18443
//
// It implements agent-gateway/EVENTS.md. When that contract changes, change this too.

import { createReadStream, existsSync, readdirSync, readFileSync } from 'node:fs'
import { createServer } from 'node:http'
import { createHash, randomBytes } from 'node:crypto'
import { dirname, join, normalize } from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseArgs } from 'node:util'

const HERE = dirname(fileURLToPath(import.meta.url))
const STATIC = join(HERE, '../../appserver/static')
const THEMES = join(HERE, '../../../../themes')

const { values: args } = parseArgs({
  options: {
    'fail-save': { type: 'boolean' }, 'fail-record': { type: 'boolean' }, 'kv-down': { type: 'boolean' },
    interrupt: { type: 'boolean' }, slow: { type: 'boolean' },
    'give-up': { type: 'string', default: '600' }, speed: { type: 'string', default: '1' }, port: { type: 'string', default: '18443' },
  },
})
const flags = {
  failSave: !!args['fail-save'], failRecord: !!args['fail-record'], kvDown: !!args['kv-down'],
  interrupt: !!args.interrupt, slow: !!args.slow, giveUp: Number(args['give-up']), speed: Number(args.speed),
}
const HEARTBEAT_MS = 15_000
const CLAIM_MS = 60_000
const FORM_KEY = 'mock-form-key'

const runs = new Map()
let down = false

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms / flags.speed))
const now = () => Date.now() / 1000
const round = (n) => Math.round(n * 1000) / 1000

// ── Runs ─────────────────────────────────────────────────────────────────────

class Cancelled extends Error {}

class Run {
  constructor(command, argumentText, user, resumes = null) {
    this.id = randomBytes(6).toString('hex')
    Object.assign(this, { command, args: argumentText, user, resumes })
    this.events = []
    this.viewers = new Set()
    this.question = null
    this.claim = null
    this.cancelled = false
    this.costs = []
    runs.set(this.id, this)
  }

  emit(type, fields = {}) {
    const event = { v: 1, seq: this.events.length + 1, run_id: this.id, ts: round(now()), type, ...fields }
    this.events.push(event)
    for (const res of this.viewers) sendEvent(res, event)
    if (type === 'run_finished') {
      for (const res of this.viewers) res.end()
      this.viewers.clear()
    }
  }

  last(type) { return this.events.findLast((e) => e.type === type) }
  get finished() { return this.events.at(-1)?.type === 'run_finished' }
  get saved() { return this.last('save_result')?.ok === true }

  async wait(ms) {
    await sleep(ms)
    if (this.cancelled) throw new Cancelled()
  }

  summary() {
    const start = this.last('run_started')
    const end = this.finished ? this.last('run_finished') : null
    const stage = this.last('stage_started')
    return {
      run_id: this.id, command: this.command, title: start?.title ?? '', user: this.user,
      status: end ? 'finished' : this.last('artifact') ? 'saving' : this.question ? 'paused' : 'running',
      outcome: end?.outcome ?? null, reason: end?.reason ?? null,
      started_at: start?.ts ?? now(), finished_at: end?.ts ?? null,
      current_stage: end ? null : (stage?.stage ?? null), last_seq: this.events.length,
      can_resume: end?.can_resume ?? false, resume_stage: end?.resume_stage ?? null,
      target: start?.target ?? null, usage: end?.usage ?? null, saved: this.saved,
    }
  }
}

function usage(model, cost, input, cacheRead, output, turns) {
  const write = Math.round(input * 1.4)
  const total = input + cacheRead + write
  return {
    model, models: [model], input_tokens: input, cache_read_tokens: cacheRead, cache_write_tokens: write,
    output_tokens: output, total_input_tokens: total, cache_hit_rate: round(cacheRead / total),
    cost_usd: cost, turns,
  }
}

function totalUsage(parts) {
  const sum = (key) => round(parts.reduce((n, p) => n + p[key], 0))
  const top = parts.toSorted((a, b) => b.cost_usd - a.cost_usd)[0]
  return {
    model: top?.model ?? '', models: [...new Set(parts.map((p) => p.model))],
    input_tokens: sum('input_tokens'), cache_read_tokens: sum('cache_read_tokens'),
    cache_write_tokens: sum('cache_write_tokens'), output_tokens: sum('output_tokens'),
    total_input_tokens: sum('total_input_tokens'),
    cache_hit_rate: round(sum('cache_read_tokens') / (sum('total_input_tokens') || 1)),
    cost_usd: sum('cost_usd'), turns: sum('turns'),
  }
}

const STAGES = [
  { key: 'builder', label: 'Build', description: 'Finds the data, tests the searches and builds the dashboard.', model: 'opus' },
  { key: 'optimizer', label: 'Optimize', description: 'Merges duplicate searches.', model: 'haiku' },
  { key: 'tuner', label: 'Tune panels', description: 'Sets chart options for each panel.', model: 'sonnet' },
  { key: 'theme', label: 'Theme', description: 'Applies the colors of the chosen theme.', model: 'haiku' },
  { key: 'save', label: 'Save', description: 'Saves the dashboard to Splunk and checks it.', model: null },
]
const MODEL_IDS = { opus: 'claude-opus-mock-1', sonnet: 'claude-sonnet-mock-1', haiku: 'claude-haiku-mock-1' }
const VALID = { ok: true, errors: [], warnings: [] }
let activityCount = 0

async function tool(run, stage, name, message, detail, ms, result = {}) {
  const base = { stage, activity_id: `t${++activityCount}`, kind: 'tool', tool: name }
  run.emit('activity', { ...base, status: 'running', message, detail, duration_ms: null, rows: null })
  await run.wait(ms)
  run.emit('activity', { ...base, status: result.status ?? 'ok', message: result.message ?? null, detail: result.detail ?? null, duration_ms: ms, rows: result.rows ?? null })
}

function say(run, stage, message) {
  run.emit('activity', { stage, activity_id: `m${++activityCount}`, kind: 'text', status: 'ok', tool: null, message, detail: null, duration_ms: null, rows: null })
}

const milestone = (run, stage, key, label, state = 'ok', detail = null) => run.emit('milestone', { stage, key, label, state, detail })

function startStage(run, stage, attempt = 1) {
  const { model } = STAGES.find((s) => s.key === stage) ?? { model: 'sonnet' }
  run.emit('stage_started', { stage, model, effort: model ? 'medium' : null, attempt })
  return Date.now()
}

function finishStage(run, stage, startedMs, cost, fields = {}) {
  if (cost) run.costs.push(cost)
  run.emit('stage_finished', {
    stage, status: 'complete', reason: null, kept_previous: false, summary: null,
    duration_ms: Date.now() - startedMs, usage: cost ?? null, validation: null, ...fields,
  })
}

const PLAY = {
  async builder(run) {
    const t = startStage(run, 'builder')
    await run.wait(800)
    say(run, 'builder', 'Looking at what the web access data contains before choosing panels.')
    await tool(run, 'builder', 'splunk_fields', 'Reading the fields of autometa:access', 'index=autometa sourcetype=autometa:access | head 1000 | fieldsummary', 2200, { rows: 34 })
    milestone(run, 'builder', 'data', 'Found the data', 'ok', 'autometa:access, 34 fields')
    if (!run.args.includes('--quick')) {
      await ask(run, 'builder', [
        {
          question: 'Which time range should the dashboard open with?', header: 'Time range', multiSelect: false,
          options: [
            { label: 'Last 24 hours', description: 'Good for daily checks' },
            { label: 'Last 7 days', description: 'Shows weekly patterns' },
          ],
        },
        {
          question: 'Which filters do you want at the top?', header: 'Filters', multiSelect: true,
          options: [{ label: 'Host' }, { label: 'Status code' }, { label: 'Path' }],
        },
      ])
    }
    if (flags.slow) await run.wait(40_000)
    const searches = [
      ['Counting requests per hour', 'index=autometa sourcetype=autometa:access | timechart span=1h count', 24],
      ['Finding the slowest paths', 'index=autometa sourcetype=autometa:access | stats p95(response_ms) as p95 by path | sort - p95 | head 10', 10],
      ['Counting errors by status', 'index=autometa sourcetype=autometa:access status>=400 | stats count by status', 6],
    ]
    for (const [i, [message, spl, rows]] of searches.entries()) {
      await tool(run, 'builder', 'splunk_search', message, spl, 1500 + i * 400, { rows })
      milestone(run, 'builder', 'searches', `Tested ${i + 1} ${i ? 'searches' : 'search'}`)
    }
    await tool(run, 'builder', 'Bash', 'Running a shell command', 'rm -rf build/', 200, { status: 'denied', message: 'Shell command not allowed' })
    await tool(run, 'builder', 'Write', 'Writing the dashboard file', 'web-traffic.json', 1200)
    milestone(run, 'builder', 'validation', 'Validation passed', 'ok', '8 panels, 5 data sources')
    finishStage(run, 'builder', t, usage(MODEL_IDS.opus, 0.612, 8200, 214_000, 9100, 14), { validation: VALID })
  },

  async optimizer(run) {
    let t = startStage(run, 'optimizer')
    await tool(run, 'optimizer', 'Read', 'Reading the dashboard', null, 700)
    if (flags.interrupt) return crash(run)
    await tool(run, 'optimizer', 'Edit', 'Merging three searches into one base search', null, 1300)
    milestone(run, 'optimizer', 'validation', 'Validation failed', 'error', 'ds_errors extends a missing search')
    finishStage(run, 'optimizer', t, usage(MODEL_IDS.haiku, 0.031, 2100, 38_000, 1500, 5), {
      status: 'failed', reason: 'ds_errors extends ds_base, which does not exist',
      validation: { ok: false, errors: ['ds_errors extends ds_base, which does not exist'], warnings: [] },
    })
    await run.wait(900)
    t = startStage(run, 'optimizer', 2)
    await tool(run, 'optimizer', 'Edit', 'Repairing the base search', null, 1600)
    milestone(run, 'optimizer', 'merged', 'Merged 3 searches into 1')
    milestone(run, 'optimizer', 'validation', 'Validation passed')
    finishStage(run, 'optimizer', t, usage(MODEL_IDS.haiku, 0.018, 900, 41_000, 1100, 3), { validation: VALID })
  },

  async tuner(run) {
    const t = startStage(run, 'tuner')
    await tool(run, 'tuner', 'Read', 'Reading the dashboard', null, 500)
    await tool(run, 'tuner', 'Edit', 'Setting axes and number formats', null, 2100)
    milestone(run, 'tuner', 'panels', 'Tuned 8 panels')
    if (!run.args.includes('--keep')) {
      finishStage(run, 'tuner', t, usage(MODEL_IDS.sonnet, 0.094, 1800, 52_000, 2600, 6), { validation: VALID })
      return
    }
    finishStage(run, 'tuner', t, usage(MODEL_IDS.sonnet, 0.094, 1800, 52_000, 2600, 6), {
      status: 'failed', kept_previous: true, reason: 'The tuned version did not pass validation twice.',
    })
    run.warnings = ['Tune panels failed, so the dashboard keeps the version from Optimize.']
  },

  async theme(run) {
    const t = startStage(run, 'theme')
    await tool(run, 'theme', 'Edit', 'Applying the theme colors', null, 1500)
    milestone(run, 'theme', 'colors', 'Colored 8 panels')
    finishStage(run, 'theme', t, usage(MODEL_IDS.haiku, 0.022, 700, 33_000, 1900, 3), { validation: VALID })
  },

  async command(run) {
    const t = startStage(run, 'command')
    await tool(run, 'command', 'Read', 'Reading the dashboard', null, 900)
    await tool(run, 'command', 'validate', 'Checking structure and references', null, 1400)
    finishStage(run, 'command', t, usage(MODEL_IDS.haiku, 0.008, 400, 12_000, 300, 2))
  },
}

async function ask(run, stage, questions) {
  const id = `q${randomBytes(3).toString('hex')}`
  run.emit('question', { stage, question_id: id, questions })
  await new Promise((resolve) => { run.question = { id, stage, resolve } })
  if (run.cancelled) throw new Cancelled()
}

function targetOf(argumentText) {
  const flag = (name) => argumentText.match(new RegExp(`--${name}\\s+(\\S+)`))?.[1]
  const name = flag('name') ?? 'web-traffic'
  const theme = flag('theme') ?? 'default'
  const project = flag('project') ?? 'demo'
  const seq = Number(flag('build-seq') ?? 1)
  const hash = createHash('sha256').update(`${name}|${theme}|${project}`).digest('hex').slice(0, 8)
  const viewName = `${name}--${theme}--b${seq}--${hash}`
  const path = `projects/${project}/dashboards/${viewName}`
  return {
    project, dashboard_name: name, theme, build_seq: seq, hash, view_name: viewName,
    json_path: `${path}.json`, xml_path: `${path}.xml`,
  }
}

async function play(run) {
  const resumeAt = run.resumes?.last('run_finished').resume_stage
  const buildsDashboard = !/validate|review|pull/.test(run.command)
  const quick = run.args.includes('--quick')
  const themed = /--theme\s+(?!none\b)\S/.test(run.args)
  let carried = resumeAt != null
  const stages = (buildsDashboard ? STAGES : [{ key: 'command', label: 'Validate', description: 'Runs the command.', model: 'haiku' }])
    .map((s) => {
      if (s.key === resumeAt) carried = false
      const skip = quick && ['optimizer', 'tuner', 'theme'].includes(s.key) ? 'Quick test'
        : s.key === 'theme' && !themed ? 'No theme chosen' : null
      return { effort: null, ...s, state: skip ? 'skipped' : carried ? 'carried' : 'pending', skip_reason: skip }
    })
  const prompt = run.args.replace(/\s--[\w-]+(\s+(?!--)\S+)?/g, '').trim()
  const target = buildsDashboard ? targetOf(run.args) : null
  const priorParts = run.resumes?.costs ?? []
  run.prior = priorParts.length ? { usage: totalUsage(priorParts), duration_ms: run.resumes.last('run_finished').duration_ms } : null
  run.emit('run_started', {
    command: run.command, title: buildsDashboard ? target.dashboard_name.replaceAll('-', ' ').replace(/^./, (c) => c.toUpperCase()) : 'Validate web traffic',
    prompt, arguments: run.args, user: run.user, stages, target,
    resumed_from: run.resumes?.id ?? null, prior: run.prior, app_version: 'mock', sdk_version: 'mock',
  })

  try {
    for (const s of stages) {
      if (s.state === 'pending' && s.key !== 'save') await PLAY[s.key](run)
      if (run.finished) return
    }
    if (!buildsDashboard) {
      finish(run, 'success', { result: 'Checked web-traffic.json\n\n  0 errors\n  1 warning: viz_table has no description' })
      return
    }
    run.emit('artifact', { view_name: target.view_name, app: 'Splunk_Ninja', json_path: target.json_path, xml_path: target.xml_path, panels: 8, data_sources: 5 })
    run.saveStarted = startStage(run, 'save')
    setTimeout(() => giveUpSaving(run, 'No browser confirmed the save in time. The files are kept.'), flags.giveUp * 1000)
  } catch (err) {
    if (!(err instanceof Cancelled)) throw err
    const stage = run.last('stage_started').stage
    if (run.last('stage_finished')?.stage !== stage) {
      run.emit('stage_finished', { stage, status: 'cancelled', reason: null, kept_previous: false, summary: null, duration_ms: 3000, usage: null, validation: null })
    }
    finish(run, 'cancelled')
  }
}

function finish(run, outcome, fields = {}) {
  run.emit('run_finished', {
    outcome, reason: null, warnings: run.warnings ?? [],
    duration_ms: Math.round(((run.last('run_finished')?.ts ?? now()) - run.events[0].ts) * 1000),
    usage: totalUsage(run.costs), can_resume: false, resume_stage: null, result: null, ...fields,
  })
}

function giveUpSaving(run, reason) {
  if (run.finished) return
  finishStage(run, 'save', run.saveStarted, null, { status: 'failed', reason: 'No save was confirmed.' })
  finish(run, 'not_saved', { reason })
}

/** Drop every connection, answer nothing for a while, then come back and close the run. */
function crash(run) {
  flags.interrupt = false
  down = true
  for (const res of run.viewers) res.destroy()
  run.viewers.clear()
  const { stage } = run.last('stage_started')
  const lastTs = run.events.at(-1).ts
  setTimeout(() => {
    down = false
    finish(run, 'interrupted', {
      reason: 'The gateway stopped while this build was running.', can_resume: true, resume_stage: stage,
      duration_ms: Math.round((lastTs - run.events[0].ts) * 1000),
    })
  }, 9000)
  return new Promise(() => {})
}

// ── HTTP ─────────────────────────────────────────────────────────────────────

function send(res, status, body, headers = {}) {
  res.writeHead(status, { 'Content-Type': 'application/json', ...headers })
  res.end(JSON.stringify(body))
}

function sendEvent(res, event) {
  res.write(`id: ${event.seq}\nevent: ${event.type}\ndata: ${JSON.stringify(event)}\n\n`)
}

function readBody(req) {
  return new Promise((resolve) => {
    let text = ''
    req.on('data', (chunk) => { text += chunk })
    req.on('end', () => resolve(text))
  })
}

function ready() {
  const ok = (message, required = true) => ({ state: 'ok', required, message, fix: null })
  const checks = {
    kv_store: flags.kvDown
      ? {
          state: 'error', required: true, fix: '/opt/splunk/bin/splunk restart',
          message: "Splunk's KV Store is not running, so builds cannot be saved.",
        }
      : ok('KV Store is ready.'),
    splunk: ok('Splunk is reachable.'),
    log_delivery: ok('Logs reach Splunk.', false),
    claude: ok('Claude is signed in.'),
  }
  return { ready: !flags.kvDown, checks, versions: { app: 'mock', sdk: 'mock', claude_code: 'mock' }, uptime_s: 1 }
}

/** The run a new page should show. */
const active = () => [...runs.values()].findLast((r) => !r.finished)
/** The run that blocks a new one. A run that only waits to be saved does not. */
const building = () => [...runs.values()].find((r) => !r.finished && !r.last('artifact'))
const started = (run) => ({ run_id: run.id, session_id: run.id, status: 'running' })

function stream(req, res, url, run) {
  const after = Number(req.headers['last-event-id'] ?? url.searchParams.get('after') ?? 0)
  res.writeHead(200, { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-cache' })
  res.flushHeaders()
  for (const event of run.events) if (event.seq > after) sendEvent(res, event)
  if (run.finished) return res.end()
  run.viewers.add(res)
  const beat = setInterval(() => res.write(`event: heartbeat\ndata: ${JSON.stringify({ type: 'heartbeat', ts: now() })}\n\n`), HEARTBEAT_MS)
  req.on('close', () => { clearInterval(beat); run.viewers.delete(res) })
}

function saveResult(run, body) {
  if (run.claim?.client !== body.client_id) return [409, { detail: 'Another tab holds the save.' }]
  const { ok, view_saved, record_saved, url, error } = body
  const wasFinished = run.finished
  run.claim = null
  run.emit('save_result', { ok, view_saved, record_saved, url, error })
  if (ok) {
    if (!wasFinished) finishStage(run, 'save', run.saveStarted)
    finish(run, run.warnings ? 'success_with_warnings' : 'success')
  } else if (wasFinished) {
    finish(run, 'not_saved', { reason: run.last('run_finished').reason })
  }
  return [200, { status: ok ? 'saved' : 'saving' }]
}

async function gateway(req, res, url, body) {
  const { pathname: path } = url
  const json = body && req.headers['content-type']?.includes('json') ? JSON.parse(body) : {}

  if (path === '/ui/health') return send(res, 200, { status: 'ok' })
  if (path === '/ui/ready') return send(res, 200, ready())
  if (path === '/ui/agents') return send(res, 200, [])
  if (path === '/ui/commands') {
    return send(res, 200, ['create', 'update', 'fix', 'optimize', 'validate', 'theme'].map((slug) => ({
      name: `dash:studio:${slug}`, namespace: 'dash:studio', slug, description: `Mock ${slug} command`,
    })))
  }
  if (path === '/ui/context') return send(res, 200, { projects: ['demo', 'test'], indexes: ['autometa'], dashboards: ['projects/demo/dashboards/web-traffic--default--b1--abcd1234.json'] })
  if (path === '/ui/themes') return send(res, 200, themes())
  if (path === '/ui/interview') {
    return send(res, 200, { understanding: { data_sources: ['autometa:access'], visualizations: ['Line chart'], layout: ['Absolute'], filters: [] }, questions: [] })
  }

  if (path === '/ui/run' && req.method === 'POST') {
    if (flags.kvDown) return send(res, 503, { detail: { error: 'not_ready', checks: ready().checks } })
    if (building()) return send(res, 409, { detail: 'A run is already active.' })
    const run = new Run(json.command, json.arguments, json.splunk_user)
    void play(run)
    return send(res, 200, started(run))
  }
  if (path === '/ui/runs/active') return send(res, 200, { run: active()?.summary() ?? null })
  if (path === '/ui/runs') {
    const limit = Number(url.searchParams.get('limit') ?? 20)
    return send(res, 200, { runs: [...runs.values()].reverse().slice(0, limit).map((r) => r.summary()) })
  }

  const match = path.match(/^\/ui\/(stream|answer|cancel|runs)\/(\w+)(?:\/([\w-]+))?$/)
  const run = match && runs.get(match[2])
  if (!run) return send(res, 404, { detail: 'Not found' })
  const action = match[1] === 'runs' ? (match[3] ?? 'summary') : match[1]

  switch (action) {
    case 'stream': return stream(req, res, url, run)
    case 'summary': return send(res, 200, run.summary())
    case 'answer': {
      const { question } = run
      if (question?.id !== json.question_id) return send(res, 409, { detail: 'That question is not waiting for an answer any more.' })
      run.question = null
      run.emit('question_answered', { stage: question.stage, question_id: question.id, answers: json.answers })
      question.resolve()
      return send(res, 200, { status: 'answered' })
    }
    case 'cancel':
      // Claude needs a moment to stop.
      await new Promise((resolve) => setTimeout(resolve, 1500))
      run.cancelled = true
      run.question?.resolve()
      run.question = null
      while (!run.finished && !run.last('artifact')) await new Promise((resolve) => setTimeout(resolve, 100))
      if (!run.finished) giveUpSaving(run, 'You stopped the build before it was saved. The files are kept.')
      return send(res, 200, { status: 'cancelled' })
    case 'resume': {
      if (building()) return send(res, 409, { detail: 'A run is already active.' })
      const next = new Run(run.command, run.args, run.user, run)
      void play(next)
      return send(res, 200, started(next))
    }
    case 'artifact': {
      const { target } = run.last('run_started')
      return send(res, 200, {
        view_name: target.view_name, app: 'Splunk_Ninja', xml: `<dashboard version="2"><label>${target.dashboard_name}</label></dashboard>`,
        json: {}, target, usage: totalUsage(run.costs), prior: run.prior, prompt: run.events[0].prompt, arguments: run.args,
        duration_ms: Math.round((run.last('artifact').ts - run.events[0].ts) * 1000),
      })
    }
    case 'save-claim': {
      const free = !run.claim || run.claim.client === json.client_id || run.claim.until < Date.now()
      if (free) run.claim = { client: json.client_id, until: Date.now() + CLAIM_MS }
      return send(res, 200, { granted: free })
    }
    case 'save-result': return send(res, ...saveResult(run, json))
    default: return send(res, 404, { detail: 'Not found' })
  }
}

const THEME_KEYS = ['name', 'description', 'seriesColors', 'status', 'backgrounds', 'text']
function themes() {
  if (!existsSync(THEMES)) return []
  return readdirSync(THEMES).filter((f) => f.endsWith('.json')).map((f) => {
    const theme = JSON.parse(readFileSync(join(THEMES, f), 'utf8'))
    return Object.fromEntries(THEME_KEYS.map((k) => [k, k === 'name' ? f.replace('.json', '') : theme[k]]))
  })
}

// ── Splunk Web ───────────────────────────────────────────────────────────────

const views = new Map()
const records = new Map([
  // Two builds from before full input was recorded, one of them without a model.
  oldBuild('error-overview', 'aaaa1111', { model: 'claude-opus-old', input_tokens: 41, output_tokens: 8200, cost_usd: 1.12, duration_ms: 412_000 }),
  oldBuild('license-usage', 'bbbb2222', { model: 'unknown', input_tokens: 23, output_tokens: 5100, cost_usd: 0.74, duration_ms: 233_000 }),
])

function oldBuild(name, hash, usage) {
  const at = '2026-12-01T15:00:00.000Z'
  const view = `${name}--default--b1--${hash}`
  return [`${hash}-b1`, {
    _key: `${hash}-b1`, hash_id: `${hash}-b1`, dashboard_name: name, view_name: view, build_seq: 1, parent_seq: null,
    identity_hash: hash, display_label: 'v1', version: '1', theme: 'default', timestamp: at, created_at: at, updated_at: at,
    project: 'demo', prompt_summary: name, file_path: `projects/demo/dashboards/${view}.json`, splunk_app_target: 'Splunk_Ninja', ...usage,
  }]
}

function splunk(req, res, url, body) {
  const path = url.pathname.replace('/en-US/splunkd/__raw', '')
  const isWrite = req.method !== 'GET'
  // Splunk Web refuses writes without the form key from its cookie.
  if (isWrite && req.headers['x-splunk-form-key'] !== FORM_KEY) return send(res, 401, { messages: [{ text: 'CSRF validation failed' }] })

  if (path === '/services/authentication/current-context') return send(res, 200, { entry: [{ content: { username: 'demo' } }] })
  if (path === '/services/apps/local') return send(res, 200, { entry: [] })
  if (path.endsWith('/_reload')) return send(res, 200, {})

  const view = path.match(/\/data\/ui\/views(?:\/([^/]+))?$/)
  if (view) {
    const form = new URLSearchParams(body)
    const name = view[1] ? decodeURIComponent(view[1]) : form.get('name')
    if (!isWrite) return views.has(name) ? send(res, 200, { entry: [{ name, content: { 'eai:data': views.get(name) } }] }) : send(res, 404, {})
    if (req.method === 'DELETE') return send(res, views.delete(name) ? 200 : 404, {})
    if (flags.failSave) return send(res, 500, {})
    if (view[1] && !views.has(name)) return send(res, 404, {})
    views.set(name, form.get('eai:data'))
    return send(res, 201, {})
  }

  const kv = path.match(/\/storage\/collections\/data\/(\w+)(?:\/([^/]+))?$/)
  if (!kv) return send(res, 404, {})
  if (flags.kvDown) return send(res, 503, {})
  if (kv[1] === 'ninja_gateway_connections') {
    return send(res, 200, isWrite ? {} : [{ gateway_url: `http://127.0.0.1:${args.port}`, auth_token: 'mock' }])
  }
  const key = kv[2] && decodeURIComponent(kv[2])
  if (!isWrite) return key ? (records.has(key) ? send(res, 200, records.get(key)) : send(res, 404, {})) : send(res, 200, [...records.values()])
  if (flags.failRecord) return send(res, 503, {})
  const record = JSON.parse(body)
  records.set(key ?? record._key, record)
  return send(res, 200, { _key: record._key })
}

const screenshots = new Map()

const server = createServer(async (req, res) => {
  const url = new URL(req.url, 'http://mock')
  const path = url.pathname
  if (down && !path.startsWith('/en-US') && !path.startsWith('/static')) return req.socket.destroy()

  res.setHeader('Access-Control-Allow-Origin', '*')
  res.setHeader('Access-Control-Allow-Headers', 'Authorization, Content-Type')
  if (req.method === 'OPTIONS') return res.writeHead(204).end()
  const body = await readBody(req)

  if (path === '/mock') {
    Object.assign(flags, body ? JSON.parse(body) : {})
    return send(res, 200, flags)
  }
  if (path === '/ui/screenshots/selfie') {
    const { hash_id: id, png_b64: png } = JSON.parse(body)
    screenshots.set(`${id}--selfie.png`, Buffer.from(png, 'base64'))
    return send(res, 200, {})
  }
  if (path.startsWith('/ui/screenshots/')) {
    const name = decodeURIComponent(path.split('/')[3])
    if (path.endsWith('/status')) return send(res, 200, { playwright: false, selfie: screenshots.has(`${name}--selfie.png`) })
    if (!screenshots.has(name)) return send(res, 404, {})
    return res.writeHead(200, { 'Content-Type': 'image/png' }).end(screenshots.get(name))
  }
  if (path.startsWith('/ui/')) return gateway(req, res, url, body)

  res.setHeader('Set-Cookie', `splunkweb_csrf_token_8000=${FORM_KEY}; Path=/`)
  if (path.startsWith('/en-US/splunkd/')) return splunk(req, res, url, body)
  if (path.startsWith('/en-US/app/')) {
    res.writeHead(200, { 'Content-Type': 'text/html' })
    return res.end(`<body style="margin:0;background:#fff;font:20px sans-serif"><div style="height:150px">Splunk bar</div><h1 style="padding:40px">${path.split('/').pop().replace(/[^\w-]/g, '')}</h1></body>`)
  }
  const file = normalize(path.replace('/static/app/Splunk_Ninja/', ''))
  if (path.startsWith('/static/') && !file.startsWith('..') && existsSync(join(STATIC, file))) {
    return createReadStream(join(STATIC, file)).pipe(res)
  }
  return send(res, 404, {})
})

server.listen(Number(args.port), '127.0.0.1', () => {
  console.log(`Mock gateway on http://127.0.0.1:${args.port}`, flags)
})

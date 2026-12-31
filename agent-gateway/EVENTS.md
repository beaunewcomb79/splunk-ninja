# Run events: the contract between the gateway and its viewers

One build is one **run**. The gateway appends every event of a run to
`agent-gateway/runs/<run_id>/events.jsonl` and streams the same objects to any
number of viewers. The log is the only source of truth: a viewer that applies
all events from `seq` 1 in order has the complete, correct state. Nothing is
ever inferred from message text.

## Envelope

```jsonc
{ "v": 1, "seq": 17, "run_id": "…", "ts": 1798726848.53, "type": "milestone", "stage": "builder", … }
```

- `seq` starts at 1 and has no gaps. SSE frames use it as `id:`.
- `ts` is epoch seconds (float).
- `stage` is present on every stage-scoped event and is always a `key` from
  `run_started.stages`.
- Heartbeats are SSE frames `event: heartbeat` **without an `id:` line**, every
  15 s, so they never move the browser's `Last-Event-ID`.

## Event types

| type | fields |
|---|---|
| `run_started` | `command`, `title`, `prompt`, `arguments`, `user`, `stages[]`, `target` or null, `resumed_from` or null, `prior` or null, `app_version`, `sdk_version`, `claude_code_version` |
| `stage_started` | `stage`, `model` (alias, null for system stages), `effort`, `attempt` |
| `activity` | `stage`, `activity_id`, `kind`: `text` \| `tool`, `status`: `running` \| `ok` \| `error` \| `denied`, `tool`, `message`, `detail`, `duration_ms`, `rows` |
| `milestone` | `stage`, `key`, `label`, `state`: `ok` \| `warn` \| `error`, `detail` |
| `question` | `stage`, `question_id`, `questions[]` |
| `question_answered` | `stage`, `question_id`, `answers` |
| `stage_finished` | `stage`, `status`: `complete` \| `failed` \| `cancelled`, `reason`, `kept_previous`, `summary`, `duration_ms`, `usage`, `validation` |
| `artifact` | `view_name`, `app`, `json_path`, `xml_path`, `panels`, `data_sources` (content is fetched from `GET /ui/runs/{id}/artifact`) |
| `save_result` | `ok`, `view_saved`, `record_saved`, `url`, `error` |
| `run_finished` | `outcome`, `reason`, `warnings[]`, `duration_ms`, `usage`, `can_resume`, `resume_stage`, `result` |

Repeats are meaningful:

- The same `activity_id` arriving again **updates** that activity (tool started → tool ended).
- The same (`stage`, `key`) milestone arriving again **replaces** the earlier one
  ("Tested 3 searches" → "Tested 6 searches").
- A stage starts once. When Python sends a stage's result back to be fixed, the `validation`
  milestone turns to `warn` and is replaced when the fix has passed.
- `reason` on a `complete` stage says what was not as planned, for example that it ran out of time
  but left a good result. It is also in `run_finished.warnings`.

### Shapes

```ts
type StageKey = 'builder' | 'optimizer' | 'tuner' | 'theme' | 'command' | 'validate' | 'save'

interface StageInfo {            // run_started.stages[]
  key: StageKey
  label: string                  // "Build", "Optimize", "Tune panels", "Theme", "Save"
  description: string            // one plain sentence
  model: string | null           // alias; null = Python, no AI
  effort: string | null
  state: 'pending' | 'skipped' | 'carried'   // carried = done in the run this one resumes
  skip_reason: string | null
}

interface Target { project: string; dashboard_name: string; theme: string; build_seq: number
                   hash: string; view_name: string; json_path: string; xml_path: string }

interface Usage {
  model: string                  // exact model id that did most of the work
  models: string[]
  input_tokens: number           // uncached input
  cache_read_tokens: number
  cache_write_tokens: number
  output_tokens: number
  total_input_tokens: number     // the three input kinds added up
  cache_hit_rate: number         // cache_read / total_input, 0..1
  cost_usd: number
  turns: number
}

interface Question { question: string; header: string; multiSelect: boolean
                     options: { label: string; description?: string }[] }

interface Prior {                // what the resumed runs before this one add up to
  usage: Usage | null; duration_ms: number; warnings: string[]
}

interface Validation { ok: boolean; errors: string[]; warnings: string[] }
```

`outcome` is one of:

| outcome | meaning |
|---|---|
| `success` | every stage passed and, when there is a dashboard, Splunk confirmed the view and the build record |
| `success_with_warnings` | same, but a later stage failed and the last valid version was kept; see `warnings` |
| `not_saved` | the dashboard was built but no save was confirmed; retry with the save endpoints |
| `failed` | no usable result; see `reason` |
| `cancelled` | the user stopped it |
| `interrupted` | the gateway stopped mid-run; see `can_resume` |

`run_finished` is the last event of a run, with one exception: saving a
`not_saved` run later appends `save_result` and another `run_finished`, with the
corrected outcome when the save worked.

## Life of a build

```
run_started → stage_started(builder) → activity/milestone… → stage_finished(builder)
            → optimizer → tuner → theme
            → artifact → stage_started(save)
            → save_result → stage_finished(save) → run_finished
```

The **browser** saves the dashboard, as the signed-in Splunk user. It claims the
save so that two open tabs do not both write, saves the view and the KV Store
build record, checks both, and reports the result. A failed save keeps the run in
status `saving`, so the user can retry. If nothing is confirmed for 10 minutes
the run finishes as `not_saved`. The run folder keeps its own copy of the
dashboard, so it can still be saved later.

## Endpoints

All need `Authorization: Bearer <token>`; the stream also accepts `?token=`.

| Endpoint | Body → response |
|---|---|
| `POST /ui/run` | `{command, arguments, splunk_user}` → `{run_id, session_id, status}`; 409 while another run is building (one that only waits to be saved does not block), 503 with `{detail:{error:"not_ready", checks}}` when a required check fails |
| `GET /ui/stream/{run_id}?after=N` | SSE. Replays every event with `seq > N` (default 0), then follows. `Last-Event-ID` wins over `after`. Closes after `run_finished` |
| `GET /ui/runs/active` | `{run: RunSummary \| null}`: the running, paused or saving run |
| `GET /ui/runs?limit=20` | `{runs: RunSummary[]}`, newest first |
| `GET /ui/runs/{id}` | `RunSummary` |
| `POST /ui/answer/{run_id}` | `{question_id, answers: {[question text]: string}}`; multi-select labels joined with `", "` → `{status:"answered"}`; 409 when that question is not waiting |
| `POST /ui/cancel/{run_id}` | → `{status}`; returns once Claude has stopped |
| `POST /ui/runs/{id}/resume` | → `{run_id, session_id, status}`: a new run that starts at `resume_stage` |
| `GET /ui/runs/{id}/artifact` | `{view_name, app, xml, json, target, usage, prior, prompt, arguments, duration_ms}`; `usage` is null when this run called no model |
| `POST /ui/runs/{id}/save-claim` | `{client_id}` → `{granted: boolean}`; a claim lasts 60 s, the same `client_id` may renew |
| `POST /ui/runs/{id}/save-result` | `{client_id, ok, view_saved, record_saved, url, error}` → `{status}` |
| `GET /ui/ready` | see below |

```ts
interface RunSummary {
  run_id: string; command: string; title: string; user: string
  status: 'running' | 'paused' | 'saving' | 'finished'
  outcome: string | null; reason: string | null
  started_at: number; finished_at: number | null
  current_stage: string | null; last_seq: number
  can_resume: boolean; resume_stage: string | null
  target: Target | null; usage: Usage | null; saved: boolean
}

interface Ready {                 // HTTP 200 always; read `ready`
  ready: boolean                  // false = do not start builds
  checks: { [name in 'kv_store' | 'splunk' | 'log_delivery' | 'claude']: {
    state: 'ok' | 'warn' | 'error'
    required: boolean             // error on a required check blocks new builds
    message: string               // plain sentence for the user
    fix: string | null            // command or action that fixes it
    details?: object              // e.g. log_delivery: {queued, sent, retried, dropped, spooled}
  } }
  versions: { app: string; sdk: string; claude_code: string }
  uptime_s: number
}
```

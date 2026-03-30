# Phase 5: Feedback Loop Agent — Implementation Plan

## Context

Phase 5 is the meta-agent that closes the loop across all prior modules. It reads findings from the drift, data quality, ML lifecycle, and ES agents, correlates them to identify root causes, builds action plans, and executes automated responses (model retraining, model pausing, threshold adjustments, notifications). The design spec describes it as the "immune system" of the suite.

**The key property that makes Phase 5 distinct from the others:** it does not analyze raw Splunk data — it analyzes the *outputs* of the other agents (the findings they wrote to `index=ml_analytics`). It is a second-order agent that operates on structured signals from the monitoring layer.

**Dependencies on all prior phases:**
- Phase 1 (Drift): reads `ninja:drift:finding` events; the `report_id` field links drift findings to quality findings on the same data source
- Phase 2 (Data Quality): reads `ninja:quality:finding` events; if a data quality finding coincides with drift on the same `report_id`, that's a pipeline problem signal
- Phase 3 (ML Lifecycle): dispatches retrain requests by constructing an `AlertPayload` and calling `router.dispatch()` — requires a reference to the `HookRouter` instance
- Phase 4 (ES): reads `ninja:es:enrichment` events; ES anomalies coinciding with data quality drops are detected as cascading impact
- Uses `ninja_ml_models` KV Store (to pause models)
- Uses `ninja_ml_watches` KV Store (to adjust watch configs / thresholds)

**`set_router()` coupling:** Because `FeedbackAgent.trigger_model_retrain` needs to dispatch work to `MLLifecycleAgent`, it requires a reference to the `HookRouter`. This is injected via `set_router()` called from `main.py` after all modules are registered. If `set_router()` is not called, `trigger_model_retrain` returns an error explaining the missing dependency.

---

## Architecture

```
Splunk Scheduled Search (e.g., "Find high-severity findings from last 24h") →
  Alert fires → POST /hooks/alert (module="feedback") →
    HookRouter dispatches to FeedbackAgent →
      asyncio.to_thread runs Claude Agent SDK session →
        Claude queries ml_analytics, correlates findings, creates action plan →
          Automated actions: dispatch retrain → HookRouter → MLLifecycleAgent
                             pause model → KV Store write
                             adjust threshold → KV Store write
                             notify → HEC write
          Audit trail written via HEC (ninja:feedback:action)
```

**Optional parameters that modify behavior:**
- `force_actions=true` — allows Claude to execute actions that would normally require human review
- `dry_run=true` — Claude creates action plans but does not execute them; only writes "would have done" events

**`build_context()` pre-population:** If the alert payload already contains pre-fetched findings in `payload.results`, Claude can skip the `query_recent_findings` call and work directly from the pre-fetched data. This is useful when the triggering Splunk search is itself a findings summary query.

---

## System Prompt

The agent is instructed as the "immune system" of the ML analytics suite — conservative, specific, and auditable. The governing principles:

- **Conservative:** prefer recommendations over automatic actions for high-impact changes
- **Specific:** cite finding IDs, report IDs, and statistical evidence in every decision
- **Auditable:** log every action taken *and* every action skipped with justification
- **Never take destructive actions** (delete models, disable monitoring) without overwhelming evidence
- **For critical ES threshold adjustments:** recommend only, never auto-apply

**Severity escalation table in the system prompt:**

| Severity | Response |
|----------|---------|
| info | Log observation, no action |
| low | Log and recommend — human review |
| medium | Execute safe automated actions (retrain, non-critical threshold adjust) |
| high | Pause affected models, notify operators, execute safe remediations |
| critical | Pause all affected pipelines, escalate notification, create incident event |

---

## Tools

| Tool | Purpose | ML Library Functions | I/O |
|------|---------|---------------------|-----|
| `query_recent_findings` | Search `index=ml_analytics sourcetype=ninja:*:finding` with severity filter and optional module filter; group results by module and report_id | None (builds and runs SPL) | Splunk query |
| `correlate_findings` | Analyze grouped findings for cross-module correlation patterns; returns typed correlations with recommended actions | None (pure Python pattern matching) | Pure compute |
| `trigger_model_retrain` | Construct an `AlertPayload` with `action=retrain` and dispatch to MLLifecycleAgent via `router.dispatch()` | None | Internal gateway dispatch + HEC write |
| `pause_model` | Set `status=paused` on a model in KV Store; log audit event via HEC | None | KV Store read+write (`ninja_ml_models`) + HEC write |
| `update_watch_config` | Modify a drift/quality watch configuration (threshold, enabled, focus_fields) in KV Store; field whitelist prevents accidental overwrites | None | KV Store read+write (`ninja_ml_watches`) + HEC write |
| `create_action_plan` | Convert correlations output into a prioritized, annotated list of actions with auto_executable flags | None (pure Python mapping) | Pure compute |
| `execute_action` | Dispatch a single action from the plan by calling the appropriate tool (retrain, pause, adjust_threshold, notify); composes with other tools | None | Delegates to other tools |
| `write_feedback_event` | Write an audit event to HEC documenting what was done and why | None | HEC write (`ninja:feedback:action`) |

---

## Data Contracts

### KV Store: `ninja_ml_models` (read/write)

The feedback agent reads and writes the `status` field:
- `pause_model` sets `status="paused"` and adds `paused_at`, `paused_reason`, `paused_by`, `previous_status`
- Paused models are not used for scoring by the MLLifecycleAgent (the lifecycle agent is responsible for checking status before scoring)

### KV Store: `ninja_ml_watches` (read/write)

Key: `report_id`

The feedback agent updates watch configurations to reduce noise:
```json
{
  "report_id": "auth_failure_watch",
  "threshold": 0.25,
  "enabled": true,
  "focus_fields": ["src_ip", "user"],
  "min_severity": "medium",
  "notes": "Feedback agent adjustment: noisy threshold on low-severity findings",
  "updated_at": "2026-03-29T15:00:00Z",
  "updated_by": "feedback_agent"
}
```

Allowed update fields (enforced by whitelist): `threshold`, `enabled`, `focus_fields`, `min_severity`, `notes`, `sensitivity`, `check_interval`.

### HEC: `index=ml_analytics`

**Sourcetype: `ninja:feedback:action`**

Written by `write_feedback_event`, `trigger_model_retrain`, `pause_model`, and `update_watch_config`. Every action taken by the feedback agent produces at least one event here. Schema:
```json
{
  "trigger_findings": [{"report_id": "...", "module": "drift", "severity": "high"}],
  "action_taken": "Dispatched retrain for model threat_scorer_v2",
  "result": "task_id=ml_lifecycle:retrain_threat_scorer:42",
  "agent": "feedback",
  "timestamp": "2026-03-29T15:00:00Z"
}
```

### Findings Read: `index=ml_analytics sourcetype=ninja:*:finding`

Fields consumed: `module`, `report_id`, `finding_type`, `field`, `severity`, `description`, `recommendation`, `_time_str`.

The query in `query_recent_findings` uses `ninja:*:finding` wildcard to pull from all four module finding sourcetypes in a single search.

---

## Key Implementation Decisions

### `correlate_findings` — three correlation patterns

The tool implements exactly three heuristic correlation patterns:

1. **Same `report_id` across multiple modules** — e.g., drift + quality on `report_id="auth_failures_v2"` → `pipeline_problem`, recommended action: `retrain_model`. Drift + ML lifecycle → `model_degradation`. ES + quality → `cascading_impact`. Anything else multi-module → `multi_module_issue`.

2. **≥3 fields drifting in the same report** — suggests an upstream schema change rather than individual field issues. Reported as `upstream_change`, always `high` severity.

3. **≥5 findings on a single report where ≥70% are info/low** — reported as `noisy_threshold`, `adjust_threshold` recommended.

These are intentionally simple rules. Claude's reasoning layer is expected to apply additional judgment when deciding whether and how to execute actions.

### `create_action_plan` — auto_executable flag

Each action in the plan has an `auto_executable` boolean. The logic: retrain and notify are auto-executable for priority ≤ 3 (medium severity or higher). Pause is auto-executable only for priority ≤ 2 (high/critical). Threshold adjustment for critical ES correlations is never auto-executable. Claude is instructed in the system prompt to respect this flag and not override it without `force_actions=true`.

### `execute_action` — composition pattern

`execute_action` is a dispatch tool that internally calls the other tools (`trigger_model_retrain`, `pause_model`, `update_watch_config`). This allows Claude to call a single tool to execute a plan item rather than managing the orchestration itself. The tool also computes follow-up recommendations (e.g., "schedule model unpause after data quality issues are resolved").

### Internal dispatch via `router.dispatch()`

`trigger_model_retrain` constructs a synthetic `AlertPayload` with `module="ml_lifecycle"` and `action="retrain"`, then calls `router.dispatch(retrain_payload)` — the same dispatch path used by real Splunk alert actions. This means the retrain runs through the normal concurrency queue and benefits from the same timeout and error handling as external requests. The `router` reference is captured in the tool closure when `_make_tools()` is called.

### Tools are rebuilt when `set_router()` is called

`set_router()` sets `self._tools = None`, forcing a rebuild of the closure list on the next `get_tools()` call. This ensures the `router` variable captured in the `trigger_model_retrain` closure is the current router reference, not `None` from before initialization.

### Conservative defaults enforced at two levels

1. The system prompt instructs Claude to be conservative
2. `create_action_plan` enforces `auto_executable=False` for high-impact actions based on action type + severity, regardless of what Claude reasons

This defense-in-depth approach means even if Claude's reasoning produces an overly aggressive action plan, `execute_action` will still not auto-apply non-executable actions unless `force_actions=true` was passed in the alert payload.

### `dry_run` mode

When `dry_run=true` is passed in payload params, Claude is instructed to create action plans but not call `execute_action`. It should only call `write_feedback_event` to log "would have done X". This mode is useful for auditing what the feedback agent *would* do before enabling automation.

---

## Files

| File | Lines | Role |
|------|-------|------|
| `agent-gateway/src/agents/feedback.py` | 1059 | Full module implementation — agent class, `set_router()`, 8 tools, factory function |

The module depends on (but does not modify):
- `agent-gateway/src/agents/base.py` — `BaseModule` base class
- `agent-gateway/src/router.py` — `HookRouter.dispatch()` (injected via `set_router()`)
- `agent-gateway/src/splunk/models.py` — `AlertPayload` (constructed for retrain dispatch)
- `agent-gateway/src/splunk/hec.py` — `HECWriter.send_event()`
- `agent-gateway/src/splunk/client.py` — `SplunkClient.run_query()`, `get_kv()`, `put_kv()`

---

## Verification

**Setup:** All four prior modules must be running and have produced findings in `index=ml_analytics`.

**Correlation test (pipeline problem pattern):**
1. Ensure both drift and quality findings exist for the same `report_id` in `index=ml_analytics`
2. POST to gateway: `{"module": "feedback", "params": {"time_range": "-24h", "min_severity": "medium"}}`
3. Verify `correlate_findings` output contains a `pipeline_problem` correlation with `recommended_action=retrain_model`

**Retrain dispatch test:**
1. Ensure a model exists in `ninja_ml_models` with `status=active`
2. Run the feedback agent with a high-severity drift finding for that model's data source
3. Verify the retrain was dispatched: `index=ml_analytics sourcetype=ninja:feedback:action action=trigger_retrain`
4. Verify a new retrain task appears: `index=ml_analytics sourcetype=ninja:model:event type=trained` with a newer timestamp

**Pause model test:**
1. Run the feedback agent with a critical quality finding (required field disappeared)
2. Verify `index=ml_analytics sourcetype=ninja:feedback:action action=pause_model`
3. Verify `| inputlookup ninja_ml_models | where status="paused"` shows the affected model

**Dry run test:**
1. POST with `dry_run=true`
2. Verify no KV Store changes were made
3. Verify `index=ml_analytics sourcetype=ninja:feedback:action` contains events describing what *would* have been done

**Threshold adjustment test:**
1. Generate ≥5 low-severity findings for the same `report_id` to trigger the `noisy_threshold` pattern
2. Run the feedback agent
3. Verify `| inputlookup ninja_ml_watches | where report_id="<that report>"` contains updated config

# Phase 4: Observability - Context

**Gathered:** 2026-04-13
**Status:** Ready for planning

<domain>
## Phase Boundary

HEC logging pipeline that captures all workflow events (start, step, question, answer, error, complete) and LLM metrics (tokens, latency, cost) to Splunk, plus a Dashboard Studio activity dashboard showing run counts, error rates, average duration, and LLM token usage. LogsView React page links to the dashboard and shows summary stats. Splunk user identity included in all events for audit trail.

</domain>

<decisions>
## Implementation Decisions

### HEC Logging Architecture
- **D-33:** Instrument session manager `_enqueue_event` to dual-write — every SSE event simultaneously goes to browser (via queue) and Splunk (via HEC). No separate logging layer needed.
- **D-34:** Structured JSON HEC events with fields: `session_id`, `agent_name`, `step_name`, `status`, `timestamp`, `duration_ms`, `event_type` (start/step/question/answer/error/complete), `splunk_user`, plus optional LLM fields: `model`, `input_tokens`, `output_tokens`, `latency_ms`, `cost_usd`
- **D-35:** Parse LLM token metrics from Claude CLI stream-json `result` event — extract `usage.input_tokens`, `usage.output_tokens`, `total_cost_usd` and log as a separate HEC event
- **D-36:** Include Splunk user identity in HEC events — React app extracts current user from Splunk session and passes in API calls (e.g., POST /ui/run includes `splunk_user` field)

### Activity Dashboard
- **D-37:** Dashboard Studio JSON — built with existing dashboard pipeline, deployed as a view in Splunk_Ninja app. 4 panels: agent run counts (timechart), error rates (single value + trend), average duration (bar chart by command), LLM token usage (timechart)
- **D-38:** Dashboard accessible via Splunk nav bar + linked from LogsView React page
- **D-39:** LogsView React page shows today's summary card (run count, error rate, avg duration) plus a link to the full Dashboard Studio dashboard

### Index & Data Setup
- **D-40:** Skip index creation — index will already exist in the environment
- **D-41:** Reuse existing `SPLUNK_HEC_TOKEN` — do NOT set `index` field in HEC events. Let the HEC token's default index routing decide the destination.
- **D-42:** `source=ninja:gateway`, `sourcetype=ninja:activity` for all HEC events

### Claude's Discretion
- HEC event batching/flushing strategy (immediate vs buffered)
- Dashboard time range picker default
- Summary card refresh interval on LogsView
- How to extract Splunk username from the browser session (cookie parsing, REST API, or session header)

</decisions>

<canonical_refs>
## Canonical References

### Requirements
- `.planning/REQUIREMENTS.md` — LOG-01 through LOG-05

### Phase 2 foundation (extend these)
- `agent-gateway/src/ui/session.py` — `_enqueue_event` function to instrument with HEC writes
- `agent-gateway/src/ui/router.py` — Add `splunk_user` parameter to `/ui/run` endpoint
- `agent-gateway/src/splunk/hec.py` — Existing HEC writer (async batch)
- `apps_source/Splunk_Ninja/ui-src/src/views/LogsView.tsx` — Placeholder to replace with summary + link
- `apps_source/Splunk_Ninja/ui-src/src/lib/splunk.ts` — Add Splunk user extraction helper

### Existing HEC patterns
- `agent-gateway/src/splunk/hec.py` — AsyncHECWriter with batch flush
- `agent-gateway/src/splunk/hec_logging.py` — HECLoggingHandler (reference for structured event format)

### Dashboard pipeline
- `scripts/deploy-dashboard.sh` — Deploy script
- `references/dashboard-studio-schema.md` — Schema reference
- `templates/` — Dashboard templates

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `agent-gateway/src/splunk/hec.py`: AsyncHECWriter — proven batch HEC writer, reuse directly
- `agent-gateway/src/splunk/hec_logging.py`: Structured JSON event format pattern
- `session.py`: `_enqueue_event` — single point to instrument for HEC dual-write
- Dashboard pipeline: `/dash:studio:create` can build the activity dashboard

### Integration Points
- `session.py:_enqueue_event` — add HEC write alongside queue put
- `session.py:_route_stream_json_line` — extract LLM metrics from `result` event
- `router.py:run_workflow` — accept `splunk_user` in RunRequest body
- `LogsView.tsx` — replace placeholder with summary + dashboard link
- Splunk nav — add activity dashboard entry

</code_context>

<specifics>
## Specific Ideas

No specific requirements beyond the decisions above.

</specifics>

<deferred>
## Deferred Ideas

- KV Store settings not persisting (reported during Phase 2/3 testing) — investigate separately
- Pipeline DAG not updating during deploy commands — may need broader step detection

</deferred>

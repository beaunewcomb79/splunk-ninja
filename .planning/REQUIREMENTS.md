# Requirements: Splunk Ninja UI

**Defined:** 2026-04-16
**Core Value:** Users can execute any dashboard workflow from the Splunk web UI with real-time interactive feedback — no CLI required.

## v3.0 Requirements

### SDK Hook Logging

- [ ] **HOOK-01**: All 9 SDK hook callbacks (PreToolUse, PostToolUse, PostToolUseFailure, SubagentStart, SubagentStop, PreCompact, Stop, Notification, UserPromptSubmit) write structured events to HEC as `ninja:agent:hook`
- [ ] **HOOK-02**: Per-tool timing — `pre_tool_use` records start timestamp, `post_tool_use` computes `tool_duration_ms` via pairing by `tool_use_id`
- [ ] **HOOK-03**: Per-step timing — `subagent_start` records start timestamp, `subagent_stop` computes `step_duration_ms` via pairing by `agent_id`

### SDK Message Logging

- [ ] **MSG-01**: ThinkingBlock content logged to HEC as `ninja:agent:message` with `thinking_preview` (first 500 chars)
- [ ] **MSG-02**: ToolResultBlock logged with `result_preview`, `result_size`, `is_error` — currently silently discarded
- [ ] **MSG-03**: TaskStartedMessage, TaskProgressMessage, TaskNotificationMessage logged with task metadata
- [ ] **MSG-04**: RateLimitEvent logged with `status`, `utilization`, `resets_at`
- [ ] **MSG-05**: ResultMessage enhanced with full fields (`num_turns`, `stop_reason`, `total_cost_usd`, `duration_api_ms`)

### Session Lifecycle

- [ ] **LIFE-01**: `session_start` event emitted on session creation with command, arguments, SDK/gateway versions
- [ ] **LIFE-02**: `session_end` event emitted on terminal state with total duration, cost, tokens, steps completed
- [ ] **LIFE-03**: `context_usage` snapshots emitted periodically or on step transitions

### Gateway Logging

- [ ] **GW-01**: All gateway Python modules (router, interview, introspect, session, main) log through HECLoggingHandler to Splunk
- [ ] **GW-02**: Claude Agent SDK Python logger wired to HECLoggingHandler

### Verbosity Control

- [ ] **VERB-01**: SSE→HEC dual-write (current D-33 pattern) becomes configurable — off by default, enabled via `HEC_VERBOSE` env var or gateway config
- [ ] **VERB-02**: When verbose is off, only hook/message/lifecycle events go to HEC — SSE mirror events are suppressed

### UI Progress

- [ ] **UI-01**: TaskProgressMessage surfaced as SSE `subagent_progress` events showing what the sub-agent is doing right now
- [ ] **UI-02**: Chat bubbles display sub-agent activity during previously-silent build periods

## Out of Scope

| Feature | Reason |
|---------|--------|
| Token-level streaming (StreamEvent) | High volume, behind STREAM_LOGGING flag — future |
| Custom Splunk dashboard for telemetry | Use ad-hoc searches first, build dashboard if needed |
| Alert actions on telemetry events | Wait for sufficient data volume to tune thresholds |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| HOOK-01 | Phase 38 | Pending |
| HOOK-02 | Phase 38 | Pending |
| HOOK-03 | Phase 38 | Pending |
| MSG-01 | Phase 39 | Pending |
| MSG-02 | Phase 39 | Pending |
| MSG-03 | Phase 39 | Pending |
| MSG-04 | Phase 39 | Pending |
| MSG-05 | Phase 39 | Pending |
| LIFE-01 | Phase 40 | Pending |
| LIFE-02 | Phase 40 | Pending |
| LIFE-03 | Phase 40 | Pending |
| GW-01 | Phase 40 | Pending |
| GW-02 | Phase 40 | Pending |
| VERB-01 | Phase 41 | Pending |
| VERB-02 | Phase 41 | Pending |
| UI-01 | Phase 42 | Pending |
| UI-02 | Phase 42 | Pending |

**Coverage:**
- v3.0 requirements: 17 total
- Mapped to phases: 17
- Unmapped: 0

---
*Requirements defined: 2026-04-16*

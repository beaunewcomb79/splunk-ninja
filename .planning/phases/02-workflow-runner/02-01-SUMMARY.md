---
phase: 02-workflow-runner
plan: "01"
subsystem: gateway-backend
tags: [session-management, sse, subprocess, introspection, kvstore]
dependency_graph:
  requires: [01-foundation]
  provides: [workflow-session-manager, agent-introspection, command-introspection, kv-run-history-schema]
  affects: [agent-gateway/src/ui/router.py, apps_source/Splunk_Ninja]
tech_stack:
  added: []
  patterns: [asyncio-subprocess, sse-event-queue, dataclass-session-state, yaml-frontmatter-parse, kvstore-schema]
key_files:
  created:
    - agent-gateway/src/ui/session.py
    - agent-gateway/src/ui/introspect.py
  modified:
    - apps_source/Splunk_Ninja/default/collections.conf
    - apps_source/Splunk_Ninja/default/transforms.conf
decisions:
  - "asyncio.wait_for (not asyncio.timeout) used throughout for Python 3.9 host compatibility"
  - "inject_answer validates PAUSED_FOR_QUESTION status before stdin write (T-02-01)"
  - "HTTPException imported locally in WorkflowSessionManager to avoid circular FastAPI dependency"
  - "load_commands filters to dash/studio namespace only (D-16: dashboard commands for v1)"
metrics:
  duration: "3 minutes"
  completed: "2026-04-13"
  tasks_completed: 2
  files_created: 2
  files_modified: 2
---

# Phase 02 Plan 01: Gateway Backend — Session Management and Introspection Summary

Workflow session manager and introspection modules enabling Claude CLI subprocess execution with stream-json SSE bridging, AskUserQuestion Q&A injection, and KV Store run history schema.

## What Was Built

### agent-gateway/src/ui/session.py (497 lines)

The core backend engine for Phase 2 workflow execution:

- **WorkflowStatus enum** — 5 values: RUNNING, PAUSED_FOR_QUESTION, COMPLETE, ERROR, CANCELLED
- **SessionInfo dataclass** — holds subprocess handle, asyncio.Queue (SSE dispatch), deque(maxlen=500) event buffer (GW-08), asyncio.Event Q&A gate, pending_question payload, output_files, and current_step
- **WorkflowSessionManager** — single-session lifecycle with asyncio.Lock guard (D-08, T-02-03); methods: get_session, get_active_session, create_session (409 on conflict), cancel_session (SIGTERM + kill fallback), inject_answer (PAUSED validation T-02-01), get_events_after (Last-Event-ID replay)
- **_run_agent_task** — spawns `claude --print --verbose --output-format stream-json --input-format stream-json --dangerously-skip-permissions` via asyncio.create_subprocess_exec; routes stream-json lines to 6 SSE event types; suspends readline loop on AskUserQuestion until answer injected
- **_stream_with_watchdog** — async generator using asyncio.wait_for (not asyncio.timeout) for Python 3.9 compatibility; raises TimeoutError after 60s silence (GW-09)
- **_enqueue_event** — monotonic counter, buffer append + queue.put for SSE consumers
- **format_sse** — RFC 8895 framing: `id: N\nevent: type\ndata: json\n\n`
- **PIPELINE_STEPS** — ["Builder", "Optimizer", "Viz Tuner", "Theme Builder", "Validator", "Deploy"]

### agent-gateway/src/ui/introspect.py (109 lines)

Static discovery of agent and command metadata at gateway startup:

- **load_commands(commands_root, namespace_filter="dash/studio")** — walks `**/*.md`, filters by namespace_filter path component (D-16), derives namespace from directory path, strips `$ARGUMENTS` suffix from first line, returns sorted list of `{name, namespace, slug, description, file}` dicts
- **load_agents(agents_root)** — walks `*.md`, extracts YAML frontmatter via regex, parses simple key:value pairs, returns sorted list of `{name, description, model, file}` dicts

### KV Store Schema

- `apps_source/Splunk_Ninja/default/collections.conf` — `[ninja_workflow_runs]` collection (D-17)
- `apps_source/Splunk_Ninja/default/transforms.conf` — `[ninja_workflow_runs]` lookup with fields: session_id, command, arguments, status, started_at, finished_at, duration_ms, output_files, error_message

## Verification Results

```
session.py imports and basic tests passed
Commands loaded: 10 (all dash:studio/* commands found)
Agents loaded: 10 (all .claude/agents/*.md parsed)
introspect.py tests passed
[ninja_workflow_runs] present in both collections.conf and transforms.conf
All imports OK
No asyncio.timeout() calls (Python 3.9 safe)
```

## Commits

| Task | Commit | Description |
|------|--------|-------------|
| 1 | 1981edd | feat(02-01): add WorkflowSessionManager and SessionInfo to session.py |
| 2 | 342c2b1 | feat(02-01): add introspect.py and KV Store schema for workflow run history |

## Deviations from Plan

None — plan executed exactly as written.

The `asyncio.timeout` check in acceptance criteria flagged a docstring reference (not actual code). The actual implementation correctly uses `asyncio.wait_for` throughout. HTTPException was imported locally inside WorkflowSessionManager methods rather than at module top-level to avoid a circular import with FastAPI when session.py is imported before the app is initialized.

## Known Stubs

None. No data flows to UI rendering from this module yet — `session.py` and `introspect.py` are backend-only. The KV Store schema is declarative configuration, not stub data.

## Threat Flags

All new surfaces were declared in the plan's threat model:

| Threat | Mitigation Implemented |
|--------|----------------------|
| T-02-01 Tampering via stdin write | inject_answer validates status == PAUSED_FOR_QUESTION; raises 409 otherwise |
| T-02-03 Concurrent session DoS | asyncio.Lock + 1-session limit; 409 on conflict |
| T-02-05 Hung subprocess | _stream_with_watchdog: asyncio.wait_for timeout=60; SIGTERM + kill fallback |

## Self-Check: PASSED

| Check | Result |
|-------|--------|
| agent-gateway/src/ui/session.py | FOUND |
| agent-gateway/src/ui/introspect.py | FOUND |
| apps_source/Splunk_Ninja/default/collections.conf | FOUND |
| apps_source/Splunk_Ninja/default/transforms.conf | FOUND |
| .planning/phases/02-workflow-runner/02-01-SUMMARY.md | FOUND |
| commit 1981edd | FOUND |
| commit 342c2b1 | FOUND |

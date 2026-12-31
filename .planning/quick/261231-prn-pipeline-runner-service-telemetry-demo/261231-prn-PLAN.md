---
phase: quick-261231-prn
plan: 01
type: execute
autonomous: true
must_haves:
  truths:
    - "The gateway's Python code runs the dashboard stages; no lead agent."
    - "The UI shows only events the gateway emitted, never guesses from text."
    - "The gateway runs under PM2 as splunk-ninja-gateway and recovers from a crash and a freeze."
    - "One build's cost and tokens agree in the SDK result, ninja:run, ninja:stage and the Usage page."
---

# Quick Task 261231-prn: pipeline runner, gateway service, telemetry, demo

Approved by Beau on 2026-12-31. Decisions: Python runs the stages; KV Store down only warns and
blocks new builds; the five ML alert agents stay as they are; the demo uses
`index=autometa sourcetype=autometa:access` only.

## Pieces, one commit each

1. **SDK and models**: pin `claude-agent-sdk` and `anthropic`, lock file, bundled Claude Code,
   `src/pipeline/models.py`.
2. **Service**: PM2, clean environment, hang protection, `/ui/ready`, gateway token.
3. **Runner**: `src/pipeline/`, run log on disk, handoff file, in-process Splunk tools, write guard,
   retry and last-valid fallback, resume. Event contract: `agent-gateway/EVENTS.md`.
4. **UI**: reducer over the event log, milestones, honest finish, reattach, readiness banner.
5. **Telemetry**: `ninja:run`, `ninja:stage`, `ninja:tool`, delivery with retry and spool, props,
   status dashboard fix, Gateway Activity dashboard, Usage page numbers.
6. **Demo**: MP4 and stills in `screenshots/demo_<date>/`.

## Verification

Baseline and new build of the same prompt, compared on time, cost and tokens; tests for each new
behaviour; crash, freeze, cancel, reload, failed save, log outage and KV Store warning exercised for real.

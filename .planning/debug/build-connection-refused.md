---
status: root_cause_found
trigger: "Dashboard build step fails with API Error: Unable to connect to API (ConnectionRefused). Started this morning. Gateway launched from Claude Code session. Sandbox allowlist fix (adding 'claude' to tool_allowlist.csv) did not resolve."
created: 2026-05-05T10:05:00Z
updated: 2026-05-05T10:15:00Z
---

## Symptoms

- **Expected**: Dashboard build pipeline completes Builder step successfully
- **Actual**: Build step fails with "API Error: Unable to connect to API (ConnectionRefused)"
- **Error**: API Error: Unable to connect to API (ConnectionRefused)
- **Timeline**: Started this morning. Was working before. Added `claude,contains_match` to Apple sandbox tool_allowlist.csv but error persists.
- **Reproduction**: Trigger any dashboard build from the Splunk Ninja UI

## Context

- Gateway started from within Claude Code session (inherits Apple sandbox)
- `claude` CLI added to `/Users/beaunewcomb/.claude/apple/tool_allowlist.csv` — sandbox bypass confirmed working for direct `claude` invocations
- Agent SDK (`claude-agent-sdk` v0.1.72) spawns `claude` via `SubprocessCLITransport` — a subprocess of the gateway process
- Gateway runs via uvicorn, launched from Claude Code slash command
- The subprocess spawned by the SDK may inherit a different sandbox context than direct shell invocations

## Current Focus

hypothesis: "Gateway holds stale APPLE_CLAUDE_CODE_PORT from a dead Claude Code session; spawned claude subprocess routes API through dead proxy"
test: "Compare gateway elapsed time vs current Claude Code session elapsed time"
expecting: "Gateway is much older than current session, confirming it inherited env from a previous session"
next_action: "Fix: restart gateway from current session, OR make gateway refresh APPLE_CLAUDE_CODE_* env vars before spawning SDK"

## Evidence

- timestamp: 2026-05-05
  finding: "Gateway PID 3737 has been running 8h33m. Current Claude Code session PID 37967 is only 5m51s old (port 7674). Gateway was launched by a PREVIOUS session whose proxy port is now dead."

- timestamp: 2026-05-05
  finding: "claude-spawned-process.sb sandbox restricts ALL network to localhost:APPLE_CLAUDE_CODE_PORT only. SubprocessCLITransport inherits env from parent (os.environ minus CLAUDECODE). Gateway's env has stale port from dead session."

- timestamp: 2026-05-05
  finding: "SDK transport line 406: inherited_env = {k: v for k, v in os.environ.items() if k != 'CLAUDECODE'} — passes parent env (including APPLE_CLAUDE_CODE_PORT) to spawned claude process"

## Eliminated

- hypothesis: "claude CLI not in PATH or not found"
  evidence: shutil.which("claude") resolves to /opt/homebrew/bin/claude
  timestamp: 2026-05-05

- hypothesis: "Anthropic API unreachable from this network"
  evidence: curl -sI https://api.anthropic.com returns 200
  timestamp: 2026-05-05

- hypothesis: "tool_allowlist.csv not applied to SDK subprocess"
  evidence: "The allowlist controls Claude Code's Bash tool sandbox-exec wrapper. The real issue is the spawned claude process self-sandboxes and routes API through a dead proxy port inherited from stale env."
  timestamp: 2026-05-05

## Resolution

root_cause: "Gateway process holds stale APPLE_CLAUDE_CODE_PORT env var from a previous (now dead) Claude Code session. When SDK spawns `claude` subprocess, it inherits this stale port. The spawned claude self-sandboxes (claude-spawned-process.sb) restricting network to only localhost:<stale_port>. Since that proxy no longer exists, API calls get ConnectionRefused."

fix_options:
  - immediate: "Restart the gateway from the current Claude Code session — it will inherit the correct APPLE_CLAUDE_CODE_PORT=7674"
  - robust: "Modify _run_agent_task() to inject current APPLE_CLAUDE_CODE_* env vars into ClaudeAgentOptions.env, reading them fresh from a known source (e.g., the active Claude session's env file or a refresh mechanism)"
  - alternative: "Launch gateway outside Claude Code entirely (no sandbox) OR set ANTHROPIC_API_KEY to bypass OAuth/proxy auth completely"

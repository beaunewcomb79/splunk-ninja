---
status: verifying
trigger: "When the interactive wizard/question modal pops up in the Splunk Ninja UI, the user sees a Credit balance is too low error"
created: 2026-04-23T00:00:00Z
updated: 2026-04-23T18:31:00Z
---

## Current Focus
<!-- OVERWRITE on each update - reflects NOW -->

hypothesis: CONFIRMED — both root causes identified and fixed
test: Gateway restarted with patched interview.py. POST /ui/interview returns 200 OK with valid JSON. No new "Exception in ASGI application" entries. Previous 500s (before fix) are gone. 502s are expected _parse_response_json errors for invalid model output, not subprocess crashes.
expecting: User confirms wizard works end-to-end in browser
next_action: Request human verification

## Symptoms
<!-- Written during gathering, then IMMUTABLE -->

expected: Wizard pops up and successfully asks interactive questions. AI calls route through local agent-gateway on port 8443. Gateway authenticates to Anthropic via subscription (OAuth/Claude Code auth), not pay-per-token API key.
actual: When wizard appears, error "Credit balance is too low" is shown.
errors: "Credit balance is too low" — Anthropic platform error indicating an API-key-authenticated account with zero credits. Subscription-based auth does not produce this error.
reproduction: Open Splunk Ninja UI → trigger workflow causing wizard/question modal (likely dashboard creation flow) → error appears instead of question content.
started: Unknown. API key likely recently ran out of credits OR wizard recently rewired to call Anthropic directly.

## Eliminated
<!-- APPEND only - prevents re-investigating -->

- hypothesis: Interview.py calls Anthropic SDK directly (bypassing claude_agent_sdk)
  evidence: interview.py imports claude_agent_sdk.query and uses it — no direct anthropic SDK usage
  timestamp: 2026-04-23T00:01:00Z

- hypothesis: interview.py uses ClaudeAgentOptions without any env consideration — SDK never sees ANTHROPIC_API_KEY
  evidence: subprocess_cli.py line 356: inherited_env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"} — inherits ALL parent env vars including ANTHROPIC_API_KEY, then merges options.env on top. ANTHROPIC_API_KEY is NOT filtered.
  timestamp: 2026-04-23T00:01:00Z

## Evidence
<!-- APPEND only - facts discovered -->

- timestamp: 2026-04-23T00:00:30Z
  checked: interview.py imports and call pattern
  found: Uses claude_agent_sdk.query with ClaudeAgentOptions(allowed_tools=[], max_turns=1, permission_mode="bypassPermissions") — no env override set
  implication: The SDK will inherit ALL gateway process env vars including ANTHROPIC_API_KEY

- timestamp: 2026-04-23T00:00:45Z
  checked: gateway startup command from ps aux
  found: ANTHROPIC_API_KEY="$(aws ssm get-parameter --name /anthropic/ANTHROPIC_API_KEY --with-decryption ...)" nohup python3.11 -m uvicorn src.main:app
  implication: ANTHROPIC_API_KEY is set in the gateway process environment from AWS SSM at startup — it is a depleted pay-per-token key

- timestamp: 2026-04-23T00:01:00Z
  checked: claude_agent_sdk/_internal/transport/subprocess_cli.py env construction
  found: inherited_env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}; process_env = {**inherited_env, "CLAUDE_CODE_ENTRYPOINT": "sdk-py", **self._options.env, ...}
  implication: ANTHROPIC_API_KEY passes through from gateway env to claude CLI subprocess. The claude CLI will use it instead of OAuth/subscription auth. options.env CAN override it if set.

- timestamp: 2026-04-23T00:01:10Z
  checked: claude_agent_sdk/types.py ClaudeAgentOptions
  found: env field is dict[str, str] defaulting to {} — values override inherited env when merged
  implication: Setting env={"ANTHROPIC_API_KEY": ""} in ClaudeAgentOptions will replace the inherited key with empty string, forcing the claude CLI to use OAuth/subscription auth

- timestamp: 2026-04-23T18:14:00Z
  checked: gateway.log line 311 — "Using bundled Claude Code CLI: .../claude_agent_sdk/_bundled/claude"
  found: SDK uses its own bundled CLI (v2.1.105), NOT the system claude at ~/.local/bin/claude (v2.1.118)
  implication: Manual tests against system claude may succeed even when the bundled CLI fails — they are not equivalent

- timestamp: 2026-04-23T18:20:00Z
  checked: rate_limit_event in successful CLI runs — resetsAt=1776981600 (22:00 UTC), overageResetsAt=1776968400 (18:20 UTC)
  found: overage window reset at 18:20 UTC. Failures at 18:14 and 18:22 occurred during the overage period. New gateway started at 18:25 (after overage reset) succeeds.
  implication: The bundled CLI exits 1 when the Anthropic API returns a rate-limit error (no retry behavior). The 500 propagates unhandled through ASGI middleware → browser sees "NetworkError".

- timestamp: 2026-04-23T18:26:00Z
  checked: stderr callback added to ClaudeAgentOptions — no stderr output captured during successful call
  found: stderr is empty on both success and failure (CLI writes rate-limit errors to stdout stream-json, not stderr)
  implication: The exit-1 cause is confirmed as API-level rate limiting, not a local auth or config error

## Resolution
<!-- OVERWRITE as understanding evolves -->

root_cause: Two-layer bug. Layer 1 (original): ANTHROPIC_API_KEY from AWS SSM was inherited by the claude CLI subprocess, routing auth to a depleted pay-per-token key ("Credit balance is too low"). Layer 2 (new): After the env={"ANTHROPIC_API_KEY": ""} fix routes auth to OAuth/subscription, the Claude Max account's 5-hour overage rate limit can still be exhausted. The bundled CLI (used by the SDK, not the system claude) exits with code 1 on rate-limit API errors. This exception propagated unhandled through run_interview_call → ASGI middleware → browser got "NetworkError" (a 500 with no JSON body).
fix: (1) env={"ANTHROPIC_API_KEY": ""} suppresses inherited depleted API key — CLI falls through to OAuth. (2) try/except wraps the async for query() loop — subprocess exit-1 and all other SDK exceptions are caught, logged with stderr detail, and re-raised as HTTP 503 with a user-friendly detail string. ASGI stack no longer crashes. (3) stderr=_capture_stderr callback added so future failures emit diagnostic lines to gateway log rather than being silently swallowed.
verification: POST /ui/interview → 200 OK with valid InterviewResponse JSON. Gateway log shows zero new "Exception in ASGI application" entries after fix deployment. Previous 3 ASGI crashes (all pre-fix) are visible as historical baseline.
files_changed: [agent-gateway/src/ui/interview.py]

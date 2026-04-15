# Requirements: Splunk Ninja UI

**Defined:** 2026-04-15
**Core Value:** Users can execute any dashboard workflow from the Splunk web UI with real-time interactive feedback — no CLI required.

## v2.1 Requirements

### Agent SDK Rewrite

- [ ] **SDK-20**: session.py _run_agent_task uses claude-agent-sdk ClaudeSDKClient with Python 3.11 instead of CLI subprocess
- [ ] **SDK-21**: Agent markdown files loaded via read_text() as system prompts — self-learning preserved
- [ ] **SDK-22**: MCP servers wired via setting_sources=["project"] from .mcp.json
- [ ] **SDK-23**: Q&A mechanism uses canUseTool callback (not stdin injection)
- [ ] **SDK-24**: Gateway starts with python3.11 instead of python3

### Message Formatting

- [ ] **MSG-01**: Server-side _format_tool_message() in session.py produces human-readable text for all tool calls — Read/Write show file paths, Bash shows truncated command, Agent shows subagent name, Splunk MCP shows SPL query
- [ ] **MSG-02**: Chat bubbles display formatted messages from the gateway — no raw JSON tool_input visible to users
- [ ] **MSG-03**: tool_use SSE events include a formatted `message` field alongside raw `tool`/`input` fields

### Interview Fix

- [ ] **INT-20**: Interview overlay dismisses when user clicks "Build Dashboard" — pageState transitions from 'interviewing' to 'running'

## Out of Scope

| Feature | Reason |
|---------|--------|
| Extended thinking / ThinkingIndicator | Confirm agent behavior first |
| New SSE event types (agent_start etc) | Keep existing types working first, add in v2.2 |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| SDK-20 | Phase 27 | Pending |
| SDK-21 | Phase 27 | Pending |
| SDK-22 | Phase 27 | Pending |
| SDK-23 | Phase 27 | Pending |
| SDK-24 | Phase 27 | Pending |
| MSG-01 | Phase 28 | Pending |
| MSG-02 | Phase 28 | Pending |
| MSG-03 | Phase 28 | Pending |
| INT-20 | Phase 29 | Pending |

**Coverage:**
- v2.1 requirements: 9 total
- Mapped to phases: 9
- Unmapped: 0

---
*Requirements defined: 2026-04-15*

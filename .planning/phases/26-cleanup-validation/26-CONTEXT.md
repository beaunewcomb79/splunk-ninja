# Phase 26: Cleanup + Validation - Context

**Gathered:** 2026-04-15
**Status:** Ready for planning
**Mode:** Auto-generated (cleanup phase)

<domain>
## Phase Boundary

Update deprecated model IDs to current versions (claude-opus-4-6, claude-sonnet-4-6). Remove dead subprocess code from session.py (stream-json parser, watchdog, stdin pipe). Run production build. Restart gateway.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
- Grep for deprecated model ID strings: claude-3-5-sonnet, claude-3-haiku, claude-3-5-haiku
- Replace with current: claude-opus-4-6, claude-sonnet-4-6, claude-haiku-4-5-20251001
- Remove dead code: _stream_with_watchdog (if still exists), _route_stream_json_line (if still exists), any stdin pipe code, SUBAGENT_TO_STEP, SCRIPT_TO_STEP
- Production build (npm run build)
- Restart gateway

</decisions>

<code_context>
## Existing Code Insights

Previous phases already removed most dead code. This phase catches any remnants.

</code_context>

<specifics>
## Specific Ideas

Quick phase — mostly grep + replace + verify.

</specifics>

<deferred>
## Deferred Ideas

None.

</deferred>

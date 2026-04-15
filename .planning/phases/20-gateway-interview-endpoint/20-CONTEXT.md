# Phase 20: Gateway Interview Endpoint - Context

**Gathered:** 2026-04-15
**Status:** Ready for planning
**Mode:** Auto-generated (infrastructure phase)

<domain>
## Phase Boundary

Add POST /ui/interview endpoint to the gateway that accepts the user's prompt + context (app, theme, layout), calls AsyncAnthropic with claude-3-5-haiku directly (not CLI subprocess), and returns structured JSON with understanding sections and 2-4 clarifying questions. The agent prompt enforces a hard cap of 4 questions and returns structured output.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
Key research findings:
- Use AsyncAnthropic.messages.create directly — not CLI subprocess (1-3s faster)
- Model: claude-3-5-haiku-20241022
- Response: structured JSON with understanding sections + questions array (max 4)
- Endpoint: POST /ui/interview in router.py
- Wire AsyncAnthropic client in FastAPI lifespan (app.state.anthropic_client)
- Pydantic response model for structured output contract
- System prompt: analyze the user's dashboard prompt + context, identify gaps, generate targeted questions
- Each question should have: text, suggested options (2-4), and allow free-text

</decisions>

<code_context>
## Existing Code Insights

From research: agent-gateway/src/ui/router.py has the /ui/ routes. AsyncAnthropic is available via anthropic 0.86.0. Existing pattern in src/agents/ for direct SDK usage.

</code_context>

<specifics>
## Specific Ideas

No SSE needed for interview — single synchronous call returning JSON.

</specifics>

<deferred>
## Deferred Ideas

None.

</deferred>

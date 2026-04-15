# Phase 21: Interview Overlay UI - Context

**Gathered:** 2026-04-15
**Status:** Ready for planning
**Mode:** Auto-generated (fully autonomous)

<domain>
## Phase Boundary

Build the Ninja interview overlay that intercepts "Create Dashboard", calls /ui/interview, shows structured understanding card, presents clarifying questions with buttons + free text, shows refined prompt for approval in editable textarea, and hands off to the build pipeline. Include "Skip Interview" escape hatch and session cleanup on unmount.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
Key research findings:
- Add 'interviewing' as 4th pageState in DashboardsView
- interviewStore (separate Zustand store) — NOT workflowStore
- NinjaInterviewOverlay component rendered as absolute inset-0 z-20 overlay on blurred form
- Sub-components: UnderstandingCard, ClarifyingQuestionPanel, RefinedPromptCard
- Interview call is synchronous fetch to /ui/interview (returns JSON, not SSE)
- Questions rendered as clickable buttons + free-text input
- Refined prompt in editable textarea with "Build Dashboard" CTA
- "Skip Interview" always visible — bypasses to build with original prompt
- useEffect cleanup cancels interview on overlay close
- Transition: interviewStore.reset() THEN workflowStore.startSession(buildId)

</decisions>

<code_context>
## Existing Code Insights

From research + existing code: DashboardsView has pageState (grid/form/running), running overlay pattern with blur. CreateWizard calls onRun. Gateway /ui/interview endpoint just built in Phase 20.

</code_context>

<specifics>
## Specific Ideas

- Understanding card sections: Data Sources, Visualizations, Layout, Filters (parsed from interview response)
- "Ninja is reviewing your prompt..." loading state while /ui/interview call runs
- Questions one at a time with button options

</specifics>

<deferred>
## Deferred Ideas

- Ninja hero illustration (Phase 22)

</deferred>

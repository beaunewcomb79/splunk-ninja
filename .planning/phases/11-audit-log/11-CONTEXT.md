# Phase 11: Audit Log - Context

**Gathered:** 2026-04-14
**Status:** Ready for planning
**Mode:** Auto-generated (discuss skipped — clear requirements from research)

<domain>
## Phase Boundary

Build a per-agent audit log displayed below the pipeline DAG. Each agent gets an accordion section showing timestamped, readable entries of what it did during workflow execution. Replace the flat log terminal with a structured audit view grouped by agent.

</domain>

<decisions>
## Implementation Decisions

### Claude's Discretion
All implementation choices are at Claude's discretion. Key research findings to guide decisions:

- Replace `logLines: string[]` in workflowStore with `agentLogs: Record<string, LogEntry[]>` for per-agent grouping
- Accordion sections per agent (labeled with agent name), expandable to show chronological entries
- Each entry shows timestamp + readable action/output text (not raw SSE JSON)
- Uses the shared `useWorkflowSSE` hook from Phase 10 — hook populates `agentLogs` based on `event.step`
- LogPanel component should be updated or replaced to render accordion-style audit log
- Glass design system applies (glass-panel, existing tokens)

</decisions>

<code_context>
## Existing Code Insights

Codebase context will be gathered during plan-phase research.

</code_context>

<specifics>
## Specific Ideas

No specific requirements beyond ROADMAP success criteria and research recommendations.

</specifics>

<deferred>
## Deferred Ideas

None.

</deferred>

# Requirements: Splunk Ninja UI

**Defined:** 2026-04-15
**Core Value:** Users can execute any dashboard workflow from the Splunk web UI with real-time interactive feedback — no CLI required.

## v1.5 Requirements

### Gateway Interview

- [ ] **INT-01**: POST /ui/interview endpoint accepts prompt + context (app, theme, layout) and returns structured JSON with understanding sections and 2-4 clarifying questions
- [ ] **INT-02**: Interview uses AsyncAnthropic with claude-3-5-haiku directly (not CLI subprocess) for fast response
- [ ] **INT-03**: Interview agent prompt enforces a hard cap of 4 questions and returns structured output

### Interview Overlay

- [ ] **INT-04**: Clicking "Create Dashboard" opens a Ninja interview overlay instead of going straight to the build pipeline — form blurs behind it
- [ ] **INT-05**: Overlay shows a structured understanding card: "Here's what I understand..." with parsed sections (data sources, visualizations, layout, filters)
- [ ] **INT-06**: Clarifying questions rendered with clickable option buttons and free-text input
- [ ] **INT-07**: After Q&A, refined prompt shown in an editable textarea for user to approve or modify
- [ ] **INT-08**: "Build Dashboard" button on the approval card sends the refined prompt to the build pipeline
- [ ] **INT-09**: "Skip Interview" option always visible — goes directly to build with the original prompt
- [ ] **INT-10**: Interview session cleaned up on overlay close (no orphaned subprocess)

### Ninja Hero

- [ ] **INT-11**: Ninja hero SVG illustration displayed in the upper left of the interview overlay
- [ ] **INT-12**: SVG is inline (Vite ?react transform) — no external image requests (Splunk CSP safe)

## Out of Scope

| Feature | Reason |
|---------|--------|
| Animated Rive character | Static SVG sufficient for v1; Rive deferred to v2 if demand |
| Multi-turn conversation | Batch questions (2-4) in one call; conversation deferred to v2 |
| MCP-backed interview questions | Interview uses prompt context only; MCP data discovery deferred |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| INT-01 | Phase 20 | Pending |
| INT-02 | Phase 20 | Pending |
| INT-03 | Phase 20 | Pending |
| INT-04 | Phase 21 | Pending |
| INT-05 | Phase 21 | Pending |
| INT-06 | Phase 21 | Pending |
| INT-07 | Phase 21 | Pending |
| INT-08 | Phase 21 | Pending |
| INT-09 | Phase 21 | Pending |
| INT-10 | Phase 21 | Pending |
| INT-11 | Phase 22 | Pending |
| INT-12 | Phase 22 | Pending |

**Coverage:**
- v1.5 requirements: 12 total
- Mapped to phases: 12
- Unmapped: 0

---
*Requirements defined: 2026-04-15*

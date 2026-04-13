---
plan: 05-01
phase: 05-tech-debt-settings
status: complete
---
# Plan 05-01: Fix duration_ms, remove dead props, env-aware CORS

## What Was Built
- workflowStore: sessionStartedAt field tracks when workflow started
- WorkflowRunner: computes duration_ms from timestamps in complete/error/cancel
- DeployButton: commandName dead prop removed
- OutputCard: selectedCommand dead prop removed
- config.py: GATEWAY_CORS_ORIGINS env var with field_validator for comma parsing
- docker-compose.yml: GATEWAY_CORS_ORIGINS passthrough

## Self-Check
- [x] sessionStartedAt in workflowStore
- [x] duration_ms computed (not null) in 3 handlers
- [x] No commandName in DeployButton
- [x] No selectedCommand in OutputCard
- [x] GATEWAY_CORS_ORIGINS in config.py and docker-compose.yml
- [x] TypeScript compiles clean

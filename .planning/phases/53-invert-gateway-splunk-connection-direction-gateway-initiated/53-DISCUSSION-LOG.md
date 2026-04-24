# Phase 53: Invert Gateway-Splunk Connection Direction — Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-04-24
**Phase:** 53-invert-gateway-splunk-connection-direction-gateway-initiated
**Areas discussed:** Filesystem-dependent endpoints, Build output delivery

---

## Filesystem-Dependent Endpoints

| Option | Description | Selected |
|--------|-------------|----------|
| Gateway keeps filesystem endpoints | Gateway stays authority for disk ops. React takes pure REST proxies only. | |
| React reads via gateway, writes via Splunk | Gateway exposes read-only FS endpoints. React calls Splunk REST for writes. | |
| You decide | Claude picks best fit | |
| Other (user freeform) | "Anything that requires reading or affecting Splunk needs to happen in React. The gateway shouldn't ever scan the local filesystem because Splunk may not be installed there." | ✓ |

**User's choice:** All Splunk interactions move to React. Gateway has no filesystem access — gateway and Splunk are on different machines.
**Notes:** This was the pivotal decision. The user's preprod architecture has the gateway on a laptop and Splunk in AWS, making any filesystem assumption invalid.

---

## Build Output Delivery

| Option | Description | Selected |
|--------|-------------|----------|
| SSE payload + React deploys | Gateway streams JSON/XML via SSE. React receives and deploys to Splunk via REST. | ✓ |
| Gateway REST call to Splunk | Gateway calls Splunk REST directly (not filesystem). Requires SPLUNK_PASSWORD. | |
| You decide | Claude picks based on constraints | |

**User's choice:** SSE payload + React deploys
**Notes:** Consistent with the "gateway never talks to Splunk" principle. All deploy operations happen from the React app using session auth.

---

## Claude's Discretion

- Migration strategy (incremental vs all-at-once)
- SSE event format for build output delivery
- Whether SplunkConfig is fully removed or kept optional for ML modules

## Deferred Ideas

- ML module Splunk client auth story (separate from UI proxy inversion)
- HEC write path (separate concern)

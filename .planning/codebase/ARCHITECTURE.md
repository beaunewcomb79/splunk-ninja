# Architecture

**Analysis Date:** 2026-04-12

## Pattern Overview

**Overall:** Multi-agent service-oriented system with specialized agent layers orchestrating dashboard pipelines and ML analytics

**Key Characteristics:**
- **Separation of Concerns** — Each agent owns a discrete stage (builder, optimizer, tuner, theme, validator)
- **Tool-based Agent Pattern** — Claude agents drive analysis/decisions and call tools for implementation
- **Gateway Architecture** — FastAPI webhook dispatcher coordinates async agent execution with concurrency limits
- **Schema-Driven Generation** — Dashboard Studio JSON/XML generation follows Splunk 9.4+ spec schema
- **ML Module Pattern** — Pluggable statistical/ML modules (drift, anomaly, data quality, causal) execute in agent threads

---

## Layers

**Dashboard Creation Tier:**
- **Purpose:** Transform natural language requirements into production-ready Dashboard Studio dashboards
- **Location:** `.claude/commands/dash/studio/`, `.claude/agents/dashboard-*.md`
- **Contains:** Agent specifications for builder, optimizer, viz tuner, theme builder, validator
- **Depends on:** Splunk MCP (data discovery), validation script, theme library
- **Used by:** User commands `/dash:studio:create`, `/dash:studio:update`, `/dash:studio:optimize`, `/dash:studio:theme`

**ML Analytics Gateway:**
- **Purpose:** Receive alert webhooks from Splunk, dispatch to analytical modules, write findings via HEC
- **Location:** `agent-gateway/src/`
- **Contains:** FastAPI app, hook router, module agents (drift, data quality, ML lifecycle, ES, feedback)
- **Depends on:** Anthropic SDK (Claude), Splunk REST client, HEC writer, ML library (numpy/scipy/sklearn)
- **Used by:** Splunk alert actions, scheduled searches, webhook listeners

**ML Analytics Library:**
- **Purpose:** Implement statistical and ML algorithms for anomaly/drift/quality detection
- **Location:** `agent-gateway/src/ml/` (~3,700 lines, 14 modules)
- **Contains:** Core (statistics, drift, anomaly, timeseries, features), Deep Learning (autoencoder, sequence, embeddings), NLP (log clustering, text analysis, similarity), Causal (causality, correlation graph, Bayesian)
- **Depends on:** numpy, scipy, scikit-learn; optional: torch, sentence-transformers, drain3, networkx, pgmpy
- **Used by:** Module agents via tool functions decorated with `@beta_tool`

**Splunk Integration Layer:**
- **Purpose:** Connect to Splunk REST API, HEC, KV Store, and MCP server
- **Location:** `agent-gateway/src/splunk/`, `.mcp.json`
- **Contains:** REST client, HEC writer, data models (AlertPayload, Finding, Action, ModuleResult), MCP server configuration
- **Depends on:** httpx (async HTTP), Pydantic (validation), Splunk MCP server (remote Splunk queries)
- **Used by:** All agents, dashboard builder for data discovery

**Configuration & Orchestration:**
- **Purpose:** Manage settings, module registration, task tracking, rate limiting
- **Location:** `agent-gateway/src/config.py`, `agent-gateway/src/main.py`, `agent-gateway/src/router.py`
- **Contains:** Settings (Pydantic), lifespan management, HookRouter with task tracking, module factory functions
- **Depends on:** Pydantic Settings (environment-based config)
- **Used by:** FastAPI lifespan, webhook handlers, status endpoints

**Script-based Tools:**
- **Purpose:** Standalone utilities for dashboard validation, deployment, theme application, and design analysis
- **Location:** `scripts/`
- **Contains:** `validate-dashboard.py` (700+ lines), `deploy-dashboard.sh`, `color-engine.py`, `design-analyzer.py`, `apply-theme.py`, `setup-apps.py`
- **Depends on:** JSON/XML parsing, subprocess execution, Splunk REST
- **Used by:** Dashboard agents, CI/CD pipelines, manual validation workflows

**Reference & Knowledge Base:**
- **Purpose:** Provide schema specs, design guidelines, and best practices to agents
- **Location:** `references/`, `.claude/agents/`
- **Contains:** Dashboard Studio schema (27KB), design style guide, viz options guide, color semantics, Splunk 9.4 compatibility guide
- **Depends on:** None (read-only knowledge)
- **Used by:** All agents at startup

---

## Data Flow

**Dashboard Creation Pipeline:**

1. **User Input** → `/dash:studio:create` command with natural language description
2. **Planning Phase** → Interactive questions via MCP data discovery (indexes, fields, saved searches)
3. **Dashboard Builder Agent** → Tests SPL via MCP, generates Dashboard Studio JSON (colors = #000000)
4. **Optimizer Agent** → Consolidates duplicate searches, removes orphans, renames IDs, tests via MCP
5. **Viz Tuner Agent** → Classifies panel intent (error, latency, trend), sets viz options (sparklines, stack modes, legends)
6. **Theme Builder Agent** → Semantic color assignment to panels, updates sparkline/trend/rangeValue colors
7. **Validator Script** → Structural checks, cross-references, type validation, anti-pattern detection
8. **Deployment** → Copy XML to `/opt/splunk/etc/apps/<app>/local/data/ui/views/`, reload via REST

**ML Analytics Workflow:**

1. **Splunk Scheduled Search fires** → Custom alert action (Splunk_Ninja) triggered
2. **Alert Action sends webhook** → FastAPI gateway receives POST to `/webhook/{module_id}`
3. **HookRouter dispatches** → Looks up module by name, acquires semaphore slot (max 3 concurrent)
4. **Module Agent runs** → Claude tool session with module's system prompt + tools
5. **Tools execute (sync)** → Call ML functions (drift tests, anomaly detection, etc.) in thread pool
6. **Findings written** → Tool writes to HEC and KV Store during execution
7. **Final message parsed** → ModuleResult extracted and stored, task marked complete

**State Management:**
- **Dashboard state:** Stored as JSON in `apps/<app>/dashboards/`, XML deployment envelope on Splunk filesystem
- **ML baselines:** KV Store collections (per module) store historical profiles, thresholds, model parameters
- **Task tracking:** In-memory dict in HookRouter, expired entries evicted per max_task_history (default 200)
- **Configuration:** Environment variables, Pydantic Settings, Splunk integration config in `.mcp.json`

---

## Key Abstractions

**BaseModule (Abstract Agent Class):**
- **Purpose:** Define contract for all ML analytical modules
- **Examples:** `DriftAgent`, `DataQualityAgent`, `MLLifecycleAgent`, `ESAgent`, `FeedbackAgent`
- **Pattern:** Implements `get_tools()` (return list of @beta_tool functions) and `build_context()` (transform alert to prompt)
- **Location:** `agent-gateway/src/agents/base.py`

**HookRouter (Task Dispatcher):**
- **Purpose:** Route alerts to correct module, enforce concurrency limits, track task state
- **Pattern:** Registry of BaseModule instances, asyncio.Semaphore for bounded concurrency, in-memory task history
- **Location:** `agent-gateway/src/router.py`

**Pydantic Data Models:**
- **Purpose:** Validate incoming payloads and structure findings/actions
- **Examples:** `AlertPayload` (webhook input), `Finding` (analytical result), `Action` (side effect), `ModuleResult` (summary)
- **Location:** `agent-gateway/src/splunk/models.py`

**SplunkClient (Async REST Wrapper):**
- **Purpose:** Query Splunk REST API for saved searches, KV collections, metadata
- **Pattern:** Async context manager, pooled HTTP connections, automatic retry logic
- **Location:** `agent-gateway/src/splunk/client.py`

**HECWriter (HTTP Event Collector):**
- **Purpose:** Batch write findings and logs to Splunk index via HEC
- **Pattern:** Async batch writer, automatic flush on timer, structured JSON events
- **Location:** `agent-gateway/src/splunk/hec.py`

**ML Feature Profiler (FieldProfile):**
- **Purpose:** Analyze field distribution (numeric, categorical, text, timestamp)
- **Pattern:** Dataclass with computed properties (min, max, mean, stdev, cardinality, entropy)
- **Location:** `agent-gateway/src/ml/features.py`

---

## Entry Points

**FastAPI Application:**
- **Location:** `agent-gateway/src/main.py`
- **Triggers:** Docker container startup, `uvicorn src.main:app --host 0.0.0.0 --port 8443`
- **Responsibilities:** Lifespan management, logger setup, module registration, HEC logging handler initialization

**Webhook Endpoint:**
- **Location:** `/webhook/{module_id}` route in `agent-gateway/src/main.py`
- **Triggers:** POST from Splunk alert action with AlertPayload JSON
- **Responsibilities:** Validate payload, enqueue task in HookRouter, return task_id immediately

**Status Endpoint:**
- **Location:** `/status/{task_id}` route in `agent-gateway/src/main.py`
- **Triggers:** GET requests from Splunk or external monitor
- **Responsibilities:** Return TaskInfo dict with current status, result, or error

**Dashboard Builder Command:**
- **Location:** `.claude/commands/dash/studio/create.md`
- **Triggers:** `/dash:studio:create` user command
- **Responsibilities:** Parse arguments, run planning phase, dispatch to builder → optimizer → tuner → theme → validator chain

**Validator Script:**
- **Location:** `scripts/validate-dashboard.py`
- **Triggers:** `python3 scripts/validate-dashboard.py <file> [--live]`
- **Responsibilities:** Structural checks (JSON parse, ID references, viz types), optional MCP tests, anti-pattern detection

**Deploy Script:**
- **Location:** `scripts/deploy-dashboard.sh`
- **Triggers:** `SPLUNK_APP=<app> ./scripts/deploy-dashboard.sh <json_file> <base_name> <theme_name> [dark|light]`
- **Responsibilities:** Copy XML to Splunk filesystem, increment version, reload views endpoint

---

## Error Handling

**Strategy:** Graceful degradation with structured error reporting

**Patterns:**
- **Agent Tool Failures:** If a tool raises an exception, Claude's tool runner catches it, Claude receives the error, and can retry with a modified approach
- **Splunk Connection Errors:** Async client includes automatic retry with exponential backoff; if all retries fail, exception propagates and is logged to HEC
- **Validation Failures:** Validator script reports all issues (don't fail fast), groups by category, and sends back to offending agent for correction
- **ML Numerical Errors:** Core algorithms gracefully degrade (e.g., if PyTorch unavailable, skip autoencoder, use sklearn alternatives)
- **Missing Fields:** Drift detection skips fields it can't profile and reports in findings; doesn't block the overall run

---

## Cross-Cutting Concerns

**Logging:** 
- Gateway logs to stdout (format: `timestamp level name: message`) and HEC simultaneously via `HECLoggingHandler`
- Agent task execution logged with module name, task_id, and timings
- ML algorithm execution logged at debug level (field profiling, test selection, result interpretation)

**Validation:** 
- Pydantic models validate all input at boundary (AlertPayload, request bodies)
- Dashboard JSON validated against schema (types, required fields, array sizes)
- SPL queries validated via MCP against live Splunk instance (syntax, field existence, time range)

**Authentication:** 
- Splunk REST: Bearer token from `.mcp.json` (Splunk MCP server handles auth)
- HEC: Token from environment `SPLUNK_HEC_TOKEN`, HTTP header `Authorization: Splunk <token>`
- Agent Gateway: No external auth (runs on localhost in Docker, webhook URL kept private)

**Rate Limiting:**
- Semaphore in HookRouter limits concurrent agents (default 3)
- Task history bounded (default 200 entries) to prevent memory growth
- HEC writer batches events (default 100) with time flush (default 5s)

**Observability:**
- Task status tracked in TaskInfo (started_at, finished_at, status string, error field)
- Findings written to `index=ml_analytics` with rich structured data (p-values, test stats, recommendations)
- Actions logged (hec_write, kv_update) so audit trail is complete
- Gateway logs forwarded to `index=_internal` via HEC for operational monitoring

---

*Architecture analysis: 2026-04-12*

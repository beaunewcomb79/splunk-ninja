# ML & Analytics Agent Suite — Design Spec & Implementation Plan

## Context

The splunk-ninja project has a mature dashboard pipeline (9 agents, 15 commands, 5 Python scripts) but zero ML/analytics infrastructure. The user wants to build a suite of ML-powered agents that actively monitor Splunk data for drift, anomalies, and quality issues — with deep learning, NLP, and causal analysis capabilities. This is the foundation module of a broader ML agent suite that will eventually include model lifecycle management, Enterprise Security integration, and automated feedback loops.

**Design decisions (user-approved):**
- Execution: Splunk-native scheduling → custom alert action → webhook → Agent SDK
- Output: Back into Splunk (dedicated index + KV Store)
- Analytics: Full ML stack (numpy/scipy/sklearn + PyTorch + NLP + causal)
- Deployment: Separate Docker container
- Architecture: Agent Gateway pattern (single FastAPI + Agent SDK service)
- Build order: Gateway+TA+Drift first, then Quality → ML Lifecycle → ES → Feedback

---

## Architecture Overview

```
Splunk Scheduled Search → Alert Fires → Custom Alert Action (TA-Splunk_Ninja) →
  HTTP POST to Agent Gateway (Docker container, FastAPI + Claude Agent SDK) →
    Hook Router dispatches to module agent →
      Claude Agent reasons with ML tools → writes findings back to Splunk via HEC
```

The Agent Gateway is a persistent Python service that:
1. Receives webhooks from Splunk alert actions
2. Routes to the appropriate module agent (drift, quality, ML lifecycle, ES, feedback)
3. Each module spawns a Claude Agent SDK session with specialized tools
4. Claude chooses which ML functions to run, interprets results, writes human-readable findings
5. Results go back to Splunk via HEC (`index=ml_analytics`) and KV Store

**Key principle: Claude does the thinking, Python does the math.**

---

## Project Structure

```
splunk-ninja/
├── agent-gateway/                      # NEW: Agent Gateway service
│   ├── Dockerfile
│   ├── docker-compose.yml
│   ├── requirements.txt
│   ├── pyproject.toml
│   ├── src/
│   │   ├── main.py                     # FastAPI app + uvicorn entry point
│   │   ├── router.py                   # Hook router — dispatches to modules
│   │   ├── config.py                   # Environment config
│   │   ├── splunk/
│   │   │   ├── client.py               # REST API client (query, KV store)
│   │   │   ├── models.py               # Pydantic models for Splunk data
│   │   │   └── hec.py                  # HTTP Event Collector for writing results
│   │   ├── ml/
│   │   │   ├── drift.py                # KS, Chi², PSI, JSD, ADWIN, Wasserstein
│   │   │   ├── anomaly.py              # Isolation Forest, Z-Score, MAD, DBSCAN, LOF
│   │   │   ├── timeseries.py           # STL, changepoint (PELT), seasonality (FFT)
│   │   │   ├── statistics.py           # Hypothesis tests, distribution fitting
│   │   │   ├── features.py             # Field profiling from Splunk results
│   │   │   ├── autoencoder.py          # [torch] Reconstruction-error anomaly detection
│   │   │   ├── sequence.py             # [torch] LSTM temporal pattern modeling
│   │   │   ├── embeddings.py           # [torch] Sentence-transformer log embeddings
│   │   │   ├── log_clustering.py       # [drain3] Drain log template mining
│   │   │   ├── text_analysis.py        # Regex discovery, entity extraction, TF-IDF
│   │   │   ├── similarity.py           # Semantic distance between event sets
│   │   │   ├── causality.py            # Granger causality, temporal precedence
│   │   │   ├── correlation_graph.py    # [networkx] Relationship mapping, PageRank
│   │   │   └── bayesian.py             # [pgmpy] Bayesian networks for root cause
│   │   ├── agents/
│   │   │   ├── base.py                 # Base module class + common tools
│   │   │   ├── drift_agent.py          # Module 1: Data drift detection
│   │   │   ├── data_quality.py         # Module 3: Data quality monitoring
│   │   │   ├── ml_lifecycle.py         # Module 2: ML model lifecycle
│   │   │   ├── es_agent.py             # Module 4: Enterprise Security
│   │   │   └── feedback.py             # Module 5: Feedback loops
│   │   └── reports/
│   │       ├── renderer.py             # Human-readable report formatting
│   │       └── templates/              # Report templates
│   └── tests/
│       ├── test_drift.py
│       ├── test_anomaly.py
│       ├── test_router.py
│       └── conftest.py
│
├── TA-Splunk_Ninja/                    # NEW: Splunk Technology Add-on
│   ├── default/
│   │   ├── app.conf
│   │   ├── alert_actions.conf          # "Send to Ninja ML Gateway" action
│   │   ├── savedsearches.conf          # Pre-built drift monitoring searches
│   │   └── transforms.conf             # KV Store collection definitions
│   ├── bin/
│   │   └── ninja_ml_alert.py           # Alert action script (POST to gateway)
│   ├── README/
│   │   └── alert_actions.conf.spec
│   └── metadata/
│       └── default.meta
│
├── .claude/commands/ml/                # NEW: Claude Code slash commands
│   ├── drift/
│   │   ├── watch.md                    # /ml:drift:watch <saved_search>
│   │   ├── status.md                   # /ml:drift:status
│   │   └── report.md                   # /ml:drift:report <search>
│   └── gateway/
│       ├── start.md                    # /ml:gateway:start
│       └── status.md                   # /ml:gateway:status
│
├── .claude/agents/                     # Existing (untouched)
├── .claude/commands/dash/              # Existing (untouched)
├── scripts/                            # Existing (untouched)
├── themes/                             # Existing (untouched)
├── apps/                               # Existing (untouched)
├── templates/                          # Existing (untouched)
└── references/
    └── ml-suite-architecture.md        # NEW: Architecture reference
```

---

## Agent Gateway Service

### FastAPI Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/hooks/alert` | POST | Receive Splunk alert action payloads |
| `/hooks/drift` | POST | Manual drift check trigger |
| `/hooks/retrain` | POST | Trigger model retraining |
| `/health` | GET | Container health check |
| `/status` | GET | Module statuses + recent findings |

### Request Flow

1. Alert action POSTs JSON to `/hooks/alert`
2. Router parses payload, identifies target module from `module` field
3. Returns `202 Accepted` immediately (Splunk alert actions have 60s timeout)
4. Enqueues task for async processing via `asyncio.create_task()`
5. Agent Dispatcher spawns Claude Agent SDK session with:
   - Module-specific system prompt
   - Search results from the alert payload
   - Historical baselines fetched from KV Store
   - ML library functions as Agent SDK tools
6. Claude agent reasons, calls tools, produces findings
7. Findings written to Splunk via HEC + baselines updated in KV Store

### Concurrency

- asyncio task queue with configurable max concurrent agents (default: 3)
- Prevents Anthropic API rate limit issues
- Tasks queued FIFO; status visible via GET `/status`

### Authentication

- Gateway accepts Bearer token (generated via `/sys:mcp:token` pattern)
- Splunk alert action includes token in Authorization header
- Mutual TLS optional for production deployments

---

## Module Interface

```python
class BaseModule:
    name: str                    # "drift", "ml_lifecycle", etc.
    description: str
    system_prompt: str           # Agent SDK system prompt
    accepts: list[str]           # Alert types handled

    def get_tools() -> list[Tool]       # Agent SDK tools
    def build_context(payload) -> str   # Transform alert → agent context
    def handle(payload) -> ModuleResult # Main entry point
    def health() -> dict                # Health status

class ModuleResult:
    module: str
    report_id: str
    timestamp: datetime
    severity: str               # info/low/medium/high/critical
    summary: str                # Human-readable 1-2 sentences
    findings: list[Finding]
    actions_taken: list[Action]
    metrics: dict

class Finding:
    type: str                   # mean_shift, distribution_drift, etc.
    field: str
    severity: str
    description: str            # Claude-generated explanation
    evidence: dict              # p-value, test statistic, etc.
    recommendation: str
```

---

## Shared ML Library

### Core (always installed): numpy, scipy, scikit-learn

| Module | Algorithms | Input → Output |
|--------|-----------|----------------|
| `drift.py` | KS test, Chi², PSI, JSD, ADWIN, Wasserstein | Two arrays → test stat + p-value + drift boolean |
| `anomaly.py` | Isolation Forest, Z-Score, MAD, DBSCAN, LOF | Data array + method → anomaly scores + flagged indices |
| `timeseries.py` | STL decomposition, PELT changepoints, FFT seasonality, LOWESS | Time-indexed data → components + change points + forecast |
| `statistics.py` | t-test, Mann-Whitney U, Pearson/Spearman, distribution fitting | Arrays → test results with confidence intervals |
| `features.py` | Field profiling, distribution snapshots, cardinality, null rates | Splunk results → FieldProfile objects |

### Extended (optional extras):

| Module | Dep | Algorithms |
|--------|-----|-----------|
| `autoencoder.py` | torch | Reconstruction-error anomaly detection on high-dimensional events |
| `sequence.py` | torch | LSTM for temporal pattern modeling, sequence drift |
| `embeddings.py` | torch, sentence-transformers | Log message embeddings, cosine similarity, cluster emergence |
| `log_clustering.py` | drain3 | Drain log template mining, template drift, frequency shifts |
| `text_analysis.py` | — | Regex discovery, entity extraction, vocabulary drift, TF-IDF |
| `similarity.py` | — | Semantic distance between event sets |
| `causality.py` | — | Granger causality, temporal precedence analysis |
| `correlation_graph.py` | networkx | Correlation graphs, PageRank for influential drifting fields |
| `bayesian.py` | pgmpy | Bayesian networks, conditional probability shifts |

### Graceful Degradation

Extended modules check for deps at import time. Missing deps → tools not registered → Claude adapts to available tools.

```python
# pip install ninja-ml[deep,nlp,causal]
# core: numpy scipy scikit-learn fastapi uvicorn anthropic pydantic httpx
# deep: torch sentence-transformers
# nlp: drain3
# causal: networkx pgmpy
```

### Docker Images

- `ninja-ml:core` (~500MB) — scipy/sklearn/fastapi
- `ninja-ml:full` (~3GB) — adds PyTorch, sentence-transformers
- `ninja-ml:full-gpu` — from pytorch/pytorch CUDA base

---

## The Five Modules

### Module 1: Drift Detection Agent (Phase 1)

**Mission:** Monitor Splunk reports for statistical drift in field distributions, volumes, cardinality, and temporal patterns.

**Triggers:**
- Splunk scheduled search → alert action → `module: "drift"`
- Manual: `/ml:drift:watch <saved_search>`
- Ad-hoc: `/ml:drift:report <search>`

**Agent Tools:**
- `profile_fields(results)` — auto-detect types, compute stats
- `get_baseline(report_id)` — fetch from KV Store
- `compute_drift(baseline, current, method)` — run drift test
- `detect_anomalies(data, method)` — run anomaly detection
- `decompose_timeseries(data)` — STL + changepoints
- `detect_changepoints(data)` — PELT algorithm
- `cluster_logs(messages)` — Drain log templating
- `compute_embeddings(messages)` — semantic similarity
- `find_root_cause(drift_fields, data)` — correlation graph + Granger
- `update_baseline(report_id, new_baseline)` — rolling update
- `write_finding(finding)` — HEC to index=ml_analytics

**What Claude Does:**
1. Profile all fields (numeric/categorical/text/timestamp)
2. Fetch historical baseline from KV Store
3. Run appropriate drift tests per field type
4. Run anomaly detection on multi-field feature vectors
5. If drift detected: identify root cause via correlation graph
6. Assign severity based on magnitude + field importance
7. Write human-readable findings to Splunk via HEC
8. Update rolling baseline

### Module 2: ML Model Lifecycle (Phase 3)

**Mission:** Build, train, version, serve, and monitor ML models on Splunk data.

**Capabilities:** Train models from SPL queries, version artifacts, deploy as scoring searches, monitor accuracy, A/B testing (champion/challenger), SHAP explanations.

### Module 3: Data Quality Monitor (Phase 2)

**Mission:** Monitor structural health — schema evolution, field coverage, null rates, volume anomalies, latency, format compliance, sourcetype mixing.

**Key difference from drift:** Drift = statistical distribution analysis. Quality = structural pipeline health.

### Module 4: Enterprise Security Agent (Phase 4)

**Mission:** ML threat scoring, behavioral baselines, notable event enrichment, adaptive correlation search thresholds, attack sequence detection.

**Requires:** Splunk Enterprise Security installed.

### Module 5: Feedback Loop Agent (Phase 5)

**Mission:** Meta-agent that reads findings from all other modules and orchestrates responses — model retraining, threshold adjustment, dashboard updates via existing `/dash:studio:*` pipeline.

---

## Splunk Integration

### TA-Splunk_Ninja

**alert_actions.conf:**
- Action: `ninja_ml_gateway` — "Send to Ninja ML Gateway"
- Parameters: `gateway_url`, `module`, `severity_threshold`
- Payload format: JSON (results + metadata + params)

**transforms.conf (KV Store collections):**

| Collection | Purpose | Key |
|-----------|---------|-----|
| `ninja_ml_baselines` | Rolling field profiles per report | report_id |
| `ninja_ml_watch_config` | Monitor configuration + thresholds | report_id |
| `ninja_ml_models` | ML model registry | model_id |
| `ninja_ml_findings` | Recent findings summary | finding_id |

**savedsearches.conf:** Pre-built drift monitoring searches for common patterns (auth failures, volume tracking, error rate monitoring).

### HEC Event Taxonomy (index=ml_analytics)

| Sourcetype | Module | Purpose |
|-----------|--------|---------|
| `ninja:drift:finding` | Drift | Detection results |
| `ninja:drift:baseline` | Drift | Baseline update audit trail |
| `ninja:quality:finding` | Quality | Data quality issues |
| `ninja:quality:schema` | Quality | Schema snapshots |
| `ninja:model:event` | ML Lifecycle | Train/deploy/retire events |
| `ninja:model:score` | ML Lifecycle | Prediction scores |
| `ninja:es:enrichment` | ES | Notable enrichments |
| `ninja:es:risk` | ES | Risk score modifications |
| `ninja:feedback:action` | Feedback | Actions taken |
| `ninja:gateway:health` | Gateway | Health metrics |
| `ninja:gateway:audit` | Gateway | API call audit |

---

## Dependencies

```
# requirements.txt (core)
numpy>=1.24
scipy>=1.11
scikit-learn>=1.3
fastapi>=0.100
uvicorn>=0.23
anthropic>=0.40          # Claude Agent SDK
pydantic>=2.0
httpx>=0.25

# Optional extras
# [deep]
torch>=2.0
sentence-transformers>=2.2

# [nlp]
drain3>=0.9

# [causal]
networkx>=3.1
pgmpy>=0.0.21
```

---

## Phase 1 Implementation Plan (Gateway + TA + Drift Agent)

### Step 1: Project scaffolding
- Create `agent-gateway/` directory structure
- Create `pyproject.toml` with core + optional dependencies
- Create `Dockerfile` (multi-stage: core + full)
- Create `docker-compose.yml` (gateway + environment config)
- Create `.claude/commands/ml/` command stubs

**Files:**
- `agent-gateway/pyproject.toml`
- `agent-gateway/Dockerfile`
- `agent-gateway/docker-compose.yml`
- `agent-gateway/src/__init__.py`
- `agent-gateway/src/config.py`

### Step 2: Splunk client layer
- REST API client (query execution, KV store CRUD)
- HEC writer (async event submission)
- Pydantic models for Splunk payloads

**Files:**
- `agent-gateway/src/splunk/client.py`
- `agent-gateway/src/splunk/hec.py`
- `agent-gateway/src/splunk/models.py`

### Step 3: ML library (core)
- drift.py — KS, Chi², PSI, JSD
- anomaly.py — Isolation Forest, Z-Score, MAD
- timeseries.py — STL decomposition, changepoints
- statistics.py — hypothesis tests, distribution fitting
- features.py — field profiling from Splunk results

**Files:**
- `agent-gateway/src/ml/drift.py`
- `agent-gateway/src/ml/anomaly.py`
- `agent-gateway/src/ml/timeseries.py`
- `agent-gateway/src/ml/statistics.py`
- `agent-gateway/src/ml/features.py`

### Step 4: Agent SDK integration
- Base module class with common tools (Splunk + ML)
- Agent dispatcher with asyncio task queue
- Tool definitions that wrap ML library + Splunk client

**Files:**
- `agent-gateway/src/agents/base.py`

### Step 5: FastAPI gateway + router
- HTTP endpoints (hooks, health, status)
- Hook router with module registry
- Authentication (bearer token)

**Files:**
- `agent-gateway/src/main.py`
- `agent-gateway/src/router.py`

### Step 6: Drift Detection Agent
- System prompt (drift specialist instructions)
- Module-specific tools (profile, drift, baseline management)
- Finding generation with severity assignment

**Files:**
- `agent-gateway/src/agents/drift_agent.py`

### Step 7: Splunk TA
- Alert action configuration
- Alert action script (POST to gateway)
- KV Store collection definitions
- Pre-built saved searches

**Files:**
- `TA-Splunk_Ninja/default/app.conf`
- `TA-Splunk_Ninja/default/alert_actions.conf`
- `TA-Splunk_Ninja/default/transforms.conf`
- `TA-Splunk_Ninja/default/savedsearches.conf`
- `TA-Splunk_Ninja/bin/ninja_ml_alert.py`
- `TA-Splunk_Ninja/metadata/default.meta`

### Step 8: Claude Code commands
- `/ml:drift:watch` — configure monitoring for a saved search
- `/ml:drift:status` — check active monitors and recent findings
- `/ml:drift:report` — ad-hoc drift analysis
- `/ml:gateway:start` — start the Docker container
- `/ml:gateway:status` — check gateway health

**Files:**
- `.claude/commands/ml/drift/watch.md`
- `.claude/commands/ml/drift/status.md`
- `.claude/commands/ml/drift/report.md`
- `.claude/commands/ml/gateway/start.md`
- `.claude/commands/ml/gateway/status.md`

### Step 9: Tests
- Unit tests for ML library (drift, anomaly, timeseries, statistics)
- Integration test for router + module dispatch
- End-to-end test: mock alert → gateway → drift agent → HEC output

**Files:**
- `agent-gateway/tests/conftest.py`
- `agent-gateway/tests/test_drift.py`
- `agent-gateway/tests/test_anomaly.py`
- `agent-gateway/tests/test_router.py`
- `agent-gateway/tests/test_e2e.py`

### Step 10: ML library extended (deep learning, NLP, causal)
- autoencoder.py, sequence.py, embeddings.py
- log_clustering.py, text_analysis.py, similarity.py
- causality.py, correlation_graph.py, bayesian.py

**Files:**
- `agent-gateway/src/ml/autoencoder.py`
- `agent-gateway/src/ml/sequence.py`
- `agent-gateway/src/ml/embeddings.py`
- `agent-gateway/src/ml/log_clustering.py`
- `agent-gateway/src/ml/text_analysis.py`
- `agent-gateway/src/ml/similarity.py`
- `agent-gateway/src/ml/causality.py`
- `agent-gateway/src/ml/correlation_graph.py`
- `agent-gateway/src/ml/bayesian.py`

---

## Verification

### Unit tests
```bash
cd agent-gateway && pip install -e ".[dev]" && pytest tests/ -v
```

### Integration test (Docker)
```bash
docker compose up -d
curl http://localhost:8443/health  # Should return {"status": "ok"}
```

### End-to-end test (with Splunk)
1. Deploy TA-Splunk_Ninja to Splunk
2. Create a test saved search with the alert action
3. Run the search manually
4. Check `index=ml_analytics sourcetype=ninja:drift:finding` for results
5. Check KV Store `ninja_ml_baselines` for baseline entry

### Claude Code commands
```bash
/ml:gateway:start        # Start container
/ml:gateway:status       # Verify health
/ml:drift:watch "My Saved Search"  # Configure monitoring
/ml:drift:status         # See active monitors
```

---

## Visual Mockups

Design visuals from the brainstorming session are preserved at:
```
.superpowers/brainstorm/578777-1774732739/content/
├── scope-decomposition.html
├── architecture-approaches.html
├── design-section1-structure.html
├── design-section2-gateway.html
├── design-section3-modules-ml.html
├── design-section3b-ml-expanded.html
├── design-section4-five-modules.html
└── design-section5-splunk-integration.html
```

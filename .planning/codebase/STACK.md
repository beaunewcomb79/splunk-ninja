# Technology Stack

**Analysis Date:** 2026-04-12

## Languages

**Primary:**
- Python 3.11+ - ML analytics, agent gateway, validation scripts, build tooling

**Secondary:**
- JSON - Dashboard Studio definitions, theme configurations, templates
- Shell (Bash) - Deployment scripts (`deploy-dashboard.sh`)
- YAML - Docker Compose configuration, project metadata

## Runtime

**Environment:**
- Python 3.11 (slim Docker image from `python:3.11-slim`)
- Docker - Container orchestration for ML Agent Gateway

**Package Manager:**
- pip - Python dependency management
- Lockfile: `pyproject.toml` with pinned versions in `[project.optional-dependencies]`

## Frameworks

**Core:**
- FastAPI 0.100+ - REST API framework for Agent Gateway (`/opt/projects/splunk-ninja/agent-gateway/src/main.py`)
- Uvicorn 0.23+ - ASGI server hosting FastAPI at port 8443 (`agent-gateway/Dockerfile`)

**ML & Data Science:**
- scikit-learn 1.3+ - Core ML algorithms (Isolation Forest, KS tests, chi-squared, MAD, DBSCAN, LOF)
- NumPy 1.24+ - Numerical computations
- SciPy 1.11+ - Statistical testing (KS tests, PSI, chi-squared, Wasserstein distance, Jensen-Shannon divergence)

**Deep Learning (Optional):**
- PyTorch 2.0+ - Neural networks (autoencoder, LSTM sequence models, optional)
- sentence-transformers 2.2+ - Text embeddings for semantic similarity (optional)

**NLP (Optional):**
- Drain3 0.9+ - Log template mining from raw events (optional)

**Causal Analysis (Optional):**
- NetworkX 3.1+ - Correlation graphs, PageRank analysis (optional)
- pgmpy 0.0.21+ - Bayesian network inference (optional)

**API & HTTP:**
- httpx 0.25+ - Async HTTP client for REST API calls to Splunk

**Configuration & Validation:**
- Pydantic 2.0+ - Data validation and type safety (`/opt/projects/splunk-ninja/agent-gateway/src/config.py`)
- pydantic-settings 2.0+ - Environment variable configuration

**Agent Framework:**
- Anthropic SDK (anthropic 0.40+) - Claude API integration with tool runner (`/opt/projects/splunk-ninja/agent-gateway/src/agents/base.py`)

**Testing:**
- pytest 7.0+ - Test runner
- pytest-asyncio 0.21+ - Async test support
- pytest-cov 4.0+ - Coverage reporting

**Build & Development:**
- setuptools 68.0+ - Python packaging

## Key Dependencies

**Critical:**
- anthropic 0.40+ - Why it matters: Enables agentic tool runner for Claude-driven ML analysis. Core to agent decision-making and function invocation.
- fastapi 0.100+ - Why it matters: Powers the ML Agent Gateway REST API that receives Splunk webhooks and routes them to module agents.
- httpx 0.25+ - Why it matters: Async HTTP client for both Splunk REST API calls (jobs/export, KV Store CRUD) and HEC writes.

**Infrastructure:**
- numpy 1.24+ - Foundation for all numerical/statistical computations across drift, anomaly, timeseries modules
- scipy 1.11+ - Statistical tests (KS, PSI, chi-squared) critical to drift detection accuracy
- scikit-learn 1.3+ - Isolation Forest, outlier detection, feature engineering
- uvicorn 0.23+ - ASGI server for gateway (single-threaded event loop management critical for asyncio-to-thread task dispatch)
- pydantic 2.0+ - Configuration and payload validation; prevents malformed alerts from crashing the gateway

## Configuration

**Environment:**
Agent Gateway reads from environment variables at startup via Pydantic settings:
- `SPLUNK_HOST` (default: "splunk") - Splunk instance hostname/IP
- `SPLUNK_REST_PORT` (default: 8089) - REST API port
- `SPLUNK_HEC_PORT` (default: 8088) - HTTP Event Collector port
- `SPLUNK_USERNAME` (default: "admin") - REST API authentication
- `SPLUNK_PASSWORD` (required) - REST API authentication
- `SPLUNK_HEC_TOKEN` (required) - HEC authorization token
- `ANTHROPIC_API_KEY` (required) - Claude API access
- `GATEWAY_PORT` (default: 8443) - Port the gateway listens on
- `GATEWAY_TOKEN` (optional) - Bearer token for gateway authentication
- `MAX_CONCURRENT_AGENTS` (default: 3) - Semaphore limit for parallel agent execution
- `MAX_PAYLOAD_MB` (default: 10) - Alert payload size limit before rejection
- `LOG_LEVEL` (default: "INFO") - Logging verbosity (DEBUG, INFO, WARNING, ERROR)

Optional `.env` file at `agent-gateway/.env` is loaded but not required. Settings singleton pattern (`get_settings()`) caches configuration once at startup.

**Build:**
- `agent-gateway/Dockerfile` - Two-stage build: `core` (base deps only, ~500MB) and `full` (with deep+nlp+causal extras, ~3GB)
- `agent-gateway/docker-compose.yml` - Service definition with environment variable pass-through
- `agent-gateway/pyproject.toml` - Python project metadata and dependency groups:
  - Base: numpy, scipy, scikit-learn, fastapi, uvicorn, anthropic, pydantic, httpx
  - `[deep]`: torch, sentence-transformers
  - `[nlp]`: drain3
  - `[causal]`: networkx, pgmpy
  - `[all]`: all extras combined
  - `[dev]`: pytest, pytest-asyncio, pytest-cov

## Platform Requirements

**Development:**
- Python 3.11+ installed locally or Docker
- Splunk Enterprise 9.4+ running with REST API and HEC enabled
- Anthropic API key (subscription required)
- Splunk MCP Server app (v2.0+) for query testing in dashboard agents

**Production:**
- Splunk Enterprise 9.4+ (dashboard compatibility target)
- Docker runtime for Agent Gateway container
- Network access to:
  - Splunk REST API (port 8089, default)
  - Splunk HEC (port 8088, default)
  - Anthropic API (https://api.anthropic.com)
- Minimum 512MB RAM for core gateway; 2GB+ recommended with deep learning extras
- SSL/TLS certificates for gateway HTTPS listener (port 8443)

---

*Stack analysis: 2026-04-12*

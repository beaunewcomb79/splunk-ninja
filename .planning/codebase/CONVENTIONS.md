# Coding Conventions

**Analysis Date:** 2026-04-12

## Naming Patterns

### Files

**Python scripts:**
- Lowercase with hyphens: `validate-dashboard.py`, `deploy-dashboard.sh`, `apply-theme.py`
- Location: `scripts/` directory
- Modules with underscores in `src/` hierarchy (e.g., `src/ml/drift.py`, `src/agents/base.py`)

**Dashboard JSON/XML:**
- Filename format: `<name>--<theme>--v<N>.json` (double hyphens separate parts, no leading zeros in version)
- Examples: `splunk-usage-stats--liquidglass--v1.json`, `my-dash--default--v2.json`
- Location: `apps/<app>/dashboards/`

**Shell scripts:**
- Kebab-case with `.sh` extension: `deploy-dashboard.sh`
- Executable with shebang: `#!/usr/bin/env bash`

### Data Source IDs

**Prefix:** `ds_`
- Base searches: `ds_base`, `ds_events`
- Derived/chained: `ds_totalEvents`, `ds_hostCount`, `ds_peakEvents`
- Pattern: Descriptive camelCase suffix (e.g., `ds_byHost`, `ds_areaTotal`)
- Reference: `templates/01-kpi-single-values.json`

### Visualization IDs

**Prefix:** `viz_`
- Chart types: `viz_lineChart`, `viz_areaChart`, `viz_table`
- Single values: `viz_totalEvents`, `viz_avgTime`, `viz_peakEvents`
- Supporting: `viz_sparkline`, `viz_trend`
- Pattern: Descriptive camelCase suffix (e.g., `viz_hostLine`, `viz_statusDistribution`)
- Reference: `templates/01-kpi-single-values.json`, `templates/02-timeseries-monitoring.json`

### Input IDs

**Prefix:** `input_`
- Dropdowns: `input_host`, `input_environment`, `input_service`
- Time range: `input_timerange` (if custom, though global_time is preferred)
- Pattern: Descriptive camelCase suffix (e.g., `input_severity`, `input_sourcetype`)
- Reference: `templates/02-timeseries-monitoring.json`

### Python Classes

**Module agents:**
- Inherit from `BaseModule` (e.g., `DriftModule`, `DataQualityModule`)
- Location: `agent-gateway/src/agents/`
- Required class attributes:
  - `name: str` — lowercase, matches module filename
  - `description: str` — human-readable purpose
  - `system_prompt: str` — Claude instruction text
- Reference: `agent-gateway/src/agents/base.py`

**Pydantic models:**
- `Settings`, `AlertPayload`, `ModuleResult`, `AlertMetadata` in `src/splunk/models.py`
- Config models: `SplunkConfig`, `GatewayConfig`, `AnthropicConfig` in `src/config.py`

**Test classes:**
- Descriptive `Test<FunctionName>` naming (e.g., `TestPopulationStabilityIndex`, `TestRegisterModule`)
- Location: `agent-gateway/tests/test_<module>.py`
- Reference: `agent-gateway/tests/test_router.py`, `agent-gateway/tests/test_drift.py`

### Python Functions

**Utilities (scripts):**
- Snake_case: `load_json()`, `save_json()`, `classify_panel()`, `apply_theme()`
- Private/internal: Leading underscore `_update_range_config()`, `_linear()`, `_srgb()`

**Tools (Anthropic @beta_tool decorated):**
- Snake_case: `analyze_drift()`, `compute_anomaly_scores()`, `enrich_event()`
- Docstring includes brief tool description for Claude

**Splunk REST/query methods:**
- Snake_case: `run_query()`, `save_view()`, `get_searches()`
- Location: `agent-gateway/src/splunk/client.py`

**ML algorithms:**
- Snake_case, algorithm name prominent: `population_stability_index()`, `isolation_forest()`, `jensen_shannon_divergence()`
- Reference: `agent-gateway/src/ml/drift.py`, `agent-gateway/src/ml/anomaly.py`

### Python Variables

**Constants:**
- UPPERCASE_WITH_UNDERSCORES: `MAX_VERSION`, `VALID_VIZ_TYPES`, `VIZ_REQUIRES_DATASOURCE`
- Collections as sets/dicts: `REQUIRED_TOP_KEYS`, `VALID_INPUT_TYPES`, `BINARY_EXTENSIONS`
- Reference: `scripts/validate-dashboard.py` lines 30-102

**Collections:**
- Descriptive plural: `errors`, `warnings`, `results`, `visualizations`, `datasources`
- Abbreviations acceptable: `viz` (visualization), `ds` (datasource), `hec` (HTTP Event Collector)
- Reference: `scripts/validate-dashboard.py` functions

**Loop variables:**
- Meaningful when possible: `viz_id`, `ds_id`, `viz_type`, `viz_def`
- Acceptable short: `i`, `n` in mathematical/indexing contexts
- Reference: `agent-gateway/src/ml/anomaly.py`

## Code Style

### Formatting

**Python:**
- No linting config (no `.flake8`, `.pylintrc`, `pyproject.toml[tool.black]`)
- Implicitly follows Python convention: 4-space indents, max ~100-120 line width
- Observed: double newlines between functions, logical sections separated with `# ──` comments
- Reference: `scripts/validate-dashboard.py` (section headers like `# ── Data Sources ──`)

**Shell scripts:**
- `set -euo pipefail` at top (exit on error, undefined vars, pipe failures)
- 4-space indentation
- Double-quote all variable expansions: `"${VAR}"` or `"$VAR"`
- Reference: `scripts/deploy-dashboard.sh` line 32

**JSON:**
- 4-space indentation in pretty-printed output
- Consistent key ordering (dataSources → visualizations → inputs → defaults → layout)
- Reference: templates and dashboard JSON files use `json.dump(data, indent=4)`

### Docstrings

**Module-level (docstring at file top):**
```python
"""
Module purpose one-liner.

Detailed description including:
- Key classes/functions
- Usage examples
- Important notes
"""
```
- Reference: `scripts/validate-dashboard.py` (lines 1-17), `apply-theme.py` (lines 1-10)

**Function docstrings:**
- One-liner summary (imperative mood: "Validate a dashboard" not "Validates")
- Args/Returns sections for non-obvious parameters
- Reference: `scripts/validate-dashboard.py::validate_dashboard()` (line 105-106)

**Tool docstrings (Anthropic @beta_tool):**
- Explicitly describe what Claude sees: "Detect statistical drift in field distribution"
- Include example return format
- Reference: agent-gateway source (not shown but follows pattern)

### Comments

**When to comment:**
- Algorithm explanation: OKLCH color math, drift detection formulas
- Non-obvious logic: why a check is done a certain way, workarounds
- Bug notes/TODOs that would be in CONCERNS.md

**Section headers:**
- Use `# ──────────────────────────────────────────────────────────────────────`
- With label: `# ── Data Sources ──`
- Reference: `scripts/validate-dashboard.py` lines 168, 217, 247, 283, 384, 402, 423

**Avoid:**
- Obvious comments restating code: `i += 1  # increment i`
- Over-commenting: each line gets a comment

## Import Organization

**Python order:**
1. `from __future__ import annotations` (if type hints needed)
2. Standard library (alphabetical): `import json`, `import os`, `import re`, `import sys`, `import urllib.error`
3. Third-party (alphabetical): `import anthropic`, `import numpy as np`, `import pytest`
4. Local/relative: `from src.config import Settings`, `from .agents.base import BaseModule`

**Example:**
```python
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import numpy as np
import pytest

from src.config import Settings
from src.splunk.models import AlertPayload
```
- Reference: `agent-gateway/tests/test_router.py` (lines 1-16)

**Path aliases:**
- Relative imports within agent-gateway: `from src.agents.base import BaseModule`
- No `sys.path` manipulation — rely on `pyproject.toml` build config
- Reference: `pyproject.toml` defines `testpaths = ["tests"]`

## Error Handling

**Validation scripts (cli, non-async):**
- Return tuple `(errors: list, warnings: list)` — no exceptions for validation failures
- Validation failures logged/printed, not raised
- Only raise for unrecoverable: file not found, JSON syntax error, cannot connect to service
- Reference: `scripts/validate-dashboard.py::validate_dashboard()` (returns tuple at line 106)

**Module agents (async):**
- Raise exceptions during `handle()` — router catches and marks task failed
- Tool functions catch exceptions, format as findings, return result (don't propagate)
- Reference: `agent-gateway/src/router.py` (error handling in dispatch)

**REST/Splunk operations:**
- `urllib.error.HTTPError` caught, error message extracted from response body
- SSL verification disabled for localhost (development), enabled for remote
- Reference: `scripts/validate-dashboard.py::live_validate()` (lines 553-562)

**Configuration:**
- Missing required env vars: log warning, provide sensible defaults where possible
- Invalid config: raise early (e.g., `ValueError`, `pydantic.ValidationError`)
- Reference: `scripts/setup-apps.py::resolve_config()` (lines 59-79)

## Logging

**Framework:**
- Python `logging` module (standard library)
- Logger name: `logging.getLogger(f"ninja.{self.name}")` for modules
- Reference: `agent-gateway/src/agents/base.py` line 63

**Levels used:**
- `info`: Normal operation milestones ("Deploying as: ...", "Copied: ...")
- `warning`: Recoverable issues ("unresolved placeholders", "approaching 7MB limit")
- `error`: Handled errors logged before returning failure
- Reference: `scripts/deploy-dashboard.sh` uses `echo` for non-critical output

**Patterns:**
- Deployment scripts use stdout (`print()`, `echo`) for user-facing messages
- Module agents use logger (`self.logger.info()`, `self.logger.error()`)
- Keep logs concise — avoid per-iteration logging in loops

## Modules & Imports

**Public vs. Private:**
- Functions starting with `_` are internal (e.g., `_update_range_config()`, `_linear()`)
- Single module files in `scripts/` are standalone — no internal modules within scripts
- `src/` packages have clear internal (`ml/`, `agents/`) and public API

**Circular imports:**
- Avoid by using `TYPE_CHECKING` guards for type hints
- Reference: `from __future__ import annotations` enables lazy evaluation

## Code Patterns

### Validation Pattern (non-async)

```python
def validate_thing(filepath):
    """Validate X. Returns (errors, warnings) lists."""
    errors = []
    warnings = []
    
    try:
        data = load_file(filepath)
    except FileNotFoundError:
        return [f"File not found: {filepath}"], []
    
    # Perform checks
    if not valid:
        errors.append("Specific error message")
    
    if warning_condition:
        warnings.append("Specific warning")
    
    return errors, warnings

# Main
errors, warnings = validate_thing(path)
if errors:
    print_errors(errors)
    sys.exit(1)
elif warnings:
    print_warnings(warnings)
    sys.exit(0)
```

### Data Source Chaining Pattern (Dashboard JSON)

```json
{
    "dataSources": {
        "ds_base": {
            "type": "ds.search",
            "options": {
                "query": "expensive base search"
            }
        },
        "ds_total": {
            "type": "ds.chain",
            "options": {
                "extend": "ds_base",
                "query": "| stats sum(...)"
            }
        }
    }
}
```
- Base search once, extend with lightweight aggregations
- Reference: `templates/01-kpi-single-values.json`

### Semantic Panel Classification (Theme Builder)

```python
def classify_panel(viz_id, viz, datasources):
    """Determine semantic meaning: negative, positive, latency, rate, neutral."""
    title = viz.get('title', '').lower()
    query_text = extract_query(viz, datasources)
    combined = title + ' ' + query_text
    
    if any(w in combined for w in ['fail', 'error', 'critical']):
        return 'negative'
    elif any(w in combined for w in ['latency', 'response time']):
        return 'latency'
    # ... more checks
    return 'neutral'
```
- Used by theme builder to assign appropriate colors to panels
- Reference: `scripts/apply-theme.py::classify_panel()` (lines 28-55)

### Token Syntax Validation Pattern

```python
json_str = json.dumps(data)
tokens = re.findall(r'\$([^$]+)\$', json_str)
for token in tokens:
    if len(token) > 64:  # Skip cross-field matches
        continue
    clean = re.sub(r'\|[shun]$', '', token)  # Remove token filters
    if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_.]*$', clean):
        errors.append(f"Suspicious token syntax: '${token}$'")
```
- Validates token naming and filters
- Reference: `scripts/validate-dashboard.py` (lines 402-421)

### 9.4.x Compatibility Checks

```python
# stackMode: "none" is rejected by 9.4.x — use "auto"
if opts.get("stackMode") == "none":
    errors.append(f"... use \"auto\" instead (9.4.x rejects \"none\")")

# 8-char hex in color fields — use rgba()
HEX8_PATTERN = re.compile(r'^#[0-9a-fA-F]{8}$')
if isinstance(val, str) and HEX8_PATTERN.match(val):
    errors.append(f"... use rgba() format instead")
```
- All Splunk 9.4.x-safe defaults used in generated dashboards
- Reference: `scripts/validate-dashboard.py` (lines 423-473)

---

*Convention analysis: 2026-04-12*

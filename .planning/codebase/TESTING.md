# Testing Patterns

**Analysis Date:** 2026-04-12

## Test Framework

**Runner:**
- pytest 7.0+ (defined in `pyproject.toml` line 23)
- Config: `agent-gateway/pyproject.toml[tool.pytest.ini_options]`
- Location: `agent-gateway/tests/`

**Async support:**
- `pytest-asyncio >= 0.21` (line 23)
- Automatic asyncio mode enabled: `asyncio_mode = "auto"` (line 31)
- Tests marked with `@pytest.mark.asyncio` automatically run in event loop

**Assertion library:**
- pytest built-in assertions (`assert`, `assert x == y`)
- Approximate matching: `pytest.approx()` for floating-point
- Reference: `agent-gateway/tests/test_drift.py` line 35: `assert result["psi"] == pytest.approx(0.0, abs=0.05)`

**Suppressed warnings:**
```
filterwarnings = [
    "ignore::DeprecationWarning:pytest_asyncio",
    "ignore::PendingDeprecationWarning",
]
```

**Run commands:**
```bash
pytest tests/                      # Run all tests
pytest -v tests/                   # Verbose output
pytest -k test_name tests/         # Run specific test
pytest --tb=short tests/           # Short traceback
pytest --cov=src tests/            # Coverage report (with pytest-cov)
```

## Test File Organization

**Location pattern:**
- Mirrors source structure: `agent-gateway/tests/test_<module>.py`
- Example: `agent-gateway/src/ml/drift.py` → `agent-gateway/tests/test_drift.py`
- Example: `agent-gateway/src/agents/base.py` → (no standalone test; tested via `test_router.py`)

**Files present:**
- `agent-gateway/tests/conftest.py` — Shared pytest fixtures
- `agent-gateway/tests/test_router.py` — HookRouter registration, dispatch, concurrency
- `agent-gateway/tests/test_drift.py` — Statistical drift detection (PSI, JSD, volume)
- `agent-gateway/tests/test_anomaly.py` — Anomaly detection algorithms
- `agent-gateway/tests/test_data_quality.py` — Data quality monitoring
- `agent-gateway/tests/test_e2e.py` — End-to-end alert flow
- `agent-gateway/tests/test_es_agent.py` — Enterprise Security enrichment
- `agent-gateway/tests/test_feedback.py` — Feedback loop aggregation
- `agent-gateway/tests/test_ml_lifecycle.py` — ML model training and scoring
- `agent-gateway/tests/test_statistics.py` — Statistical computations

## Test Structure

**Suite organization:**
```python
"""One-line docstring of what module is tested.

More details about scope and key areas covered.
"""

from __future__ import annotations

import pytest

from src.module import function_under_test


# ---------------------------------------------------------------------------
# Section header with dashes (for readability)
# ---------------------------------------------------------------------------


class TestFunctionName:
    """Test suite for a specific function or class."""
    
    def test_simple_case_description(self):
        """One-line test purpose (imperative: 'raises', 'returns', 'detects')."""
        # Setup
        input_data = ...
        
        # Act
        result = function_under_test(input_data)
        
        # Assert
        assert result == expected_value
    
    @pytest.mark.asyncio
    async def test_async_case(self):
        """Async test using @pytest.mark.asyncio decorator."""
        result = await async_function()
        assert result.status == "completed"
```

**Pattern: AAA (Arrange-Act-Assert):**
- Setup data and mocks
- Call function/method
- Assert results match expectations
- Reference: `agent-gateway/tests/test_router.py` (lines 87-102)

**Naming:**
- Imperative one-liners: "raises ValueError", "returns None", "detects drift"
- Not: "test that raises" or just "raises"
- Full sentence OK: "Validation returns tuple of (errors, warnings) lists"

**Test class structure:**
```python
class TestRegisterModule:
    def test_register_module(self):
        """A module can be registered."""
        
    def test_register_duplicate_raises(self):
        """Registering same name twice raises ValueError."""
```
- One class per logical grouping (registration, dispatch, status, concurrency)
- Reference: `agent-gateway/tests/test_router.py` (lines 87, 96, 104, 124, 212, 254)

## Mocking

**Framework:**
- `unittest.mock` (standard library)
- `AsyncMock` for async functions
- `MagicMock` for sync objects

**Pattern for module agents:**
```python
from unittest.mock import AsyncMock, MagicMock

class MockModule(BaseModule):
    """Minimal BaseModule for testing without real Splunk clients."""
    
    name = "mock"
    description = "Test module"
    system_prompt = "Test prompt"
    
    def __init__(self, result=None, raise_exc=None):
        self.settings = MagicMock()
        self.splunk = MagicMock()
        self.hec = MagicMock()
        self.logger = MagicMock()
        self._result = result
        self._raise_exc = raise_exc
    
    def get_tools(self):
        return []
    
    async def build_context(self, payload):
        return "test context"
    
    async def handle(self, payload):
        if self._raise_exc:
            raise self._raise_exc
        if self._result:
            return self._result
        # Default response
        return ModuleResult(...)
```
- Reference: `agent-gateway/tests/test_router.py` (lines 24-60)

**Mocking settings/config:**
```python
splunk_cfg = MagicMock(spec=SplunkConfig)
splunk_cfg.host = "localhost"
splunk_cfg.rest_port = 8089
splunk_cfg.username = "admin"
splunk_cfg.password = "test-password"
# Don't include real secrets

s = MagicMock(spec=Settings)
s.splunk = splunk_cfg
```
- Use `spec=ClassName` to enforce interface
- Set attributes to safe test values
- Reference: `agent-gateway/tests/conftest.py` (lines 96-122)

**What to mock:**
- External services: Splunk REST API, Anthropic API, HEC
- Configuration: Settings, credentials
- I/O: File system, network requests
- Database: Queries, transactions (use fixtures instead when possible)

**What NOT to mock:**
- Pure functions (math, drift detection, anomaly scoring)
- Data validation logic
- Core business logic — test with real data fixtures
- Reference: `test_drift.py` tests drift algorithms with real numpy arrays, not mocks

## Fixtures and Factories

**Shared fixtures (conftest.py):**
```python
@pytest.fixture
def sample_results() -> list[dict]:
    """Example Splunk search results with mixed field types."""
    rng = np.random.default_rng(42)
    rows = []
    for i in range(50):
        rows.append({
            "_time": f"2024-01-{(i % 28) + 1:02d}T12:00:00",
            "host": ["web-01", "web-02"][i % 2],
            "bytes": int(rng.integers(100, 5000)),
        })
    return rows

@pytest.fixture
def numeric_data() -> np.ndarray:
    """Simple 1-D numeric array from N(50, 10)."""
    rng = np.random.default_rng(7)
    return rng.normal(loc=50.0, scale=10.0, size=200)
```
- Deterministic (seeded RNG) for reproducibility
- Realistic data shapes/types (simulate actual Splunk results)
- Reference: `agent-gateway/tests/conftest.py` (lines 19-89)

**Test data patterns:**
- Baseline and shifted distributions: `numeric_data`, `numeric_data_shifted`
- Categorical with normal and anomalous: `categorical_data`, `categorical_data_shifted`
- Full payload objects: `alert_payload` fixture (line 131-152)

**Factory functions (in-test helpers):**
```python
def _make_payload(module="mock", report_id="rpt-001"):
    return AlertPayload(
        module=module,
        report_id=report_id,
        search_name="Test Search",
    )

def _make_result(module="mock", report_id="rpt-001"):
    return ModuleResult(...)
```
- Used in router tests to create many test cases
- Reference: `agent-gateway/tests/test_router.py` (lines 63-79)

**Location:**
- `agent-gateway/tests/conftest.py` — Global fixtures available to all tests
- Individual test modules — Local factories and fixtures used only there
- Reference: Fixtures from conftest auto-discovered by pytest

## Coverage

**Requirements:**
- Soft target: core business logic should have >80% coverage
- No hard enforcement in CI (tools configured but not strict)
- Config: `pyproject.toml` includes `pytest-cov>=4.0` in dev dependencies

**View coverage:**
```bash
pytest --cov=src --cov-report=term-missing tests/
pytest --cov=src --cov-report=html tests/
# Opens htmlcov/index.html in browser
```

**Excluded from coverage:**
- Main entry points (`if __name__ == "__main__"`)
- Obvious error branches (e.g., impossible conditions)
- CLI argument parsing (tested manually)

## Test Types

**Unit Tests:**
- Single function/method in isolation
- Fast (< 100ms each)
- Use mocks for dependencies
- Example: `TestPopulationStabilityIndex` (test_drift.py) — just math
- Reference: `agent-gateway/tests/test_drift.py` (lines 23-82)

**Integration Tests:**
- Multiple components together (router + modules, client + HEC)
- Mock only external services (Splunk, Anthropic)
- Moderate speed (100ms - 1s)
- Example: `TestDispatch` (test_router.py) — router calling modules
- Reference: `agent-gateway/tests/test_router.py` (lines 124-205)

**End-to-end Tests:**
- Full alert payload through router to module to findings
- Minimal mocking — test real data transformations
- Slower (1-5s)
- File: `agent-gateway/tests/test_e2e.py` (covers full alert processing)

**Async Tests:**
- Mark with `@pytest.mark.asyncio`
- Use `AsyncMock` for async dependencies
- Check concurrency with `asyncio.sleep()` for timing sensitivity
- Example: Router dispatch and task tracking (test_router.py lines 124+)

## Common Patterns

### Async Testing

```python
@pytest.mark.asyncio
class TestDispatch:
    async def test_dispatch_creates_task(self):
        """dispatch() returns a task_id string immediately."""
        router = HookRouter()
        router.register(MockModule())
        payload = _make_payload()
        
        task_id = await router.dispatch(payload)
        
        assert isinstance(task_id, str)
        assert len(task_id) > 0
    
    async def test_concurrent_limit_respected(self):
        """Semaphore limits simultaneous agents."""
        router = HookRouter(max_concurrent=2)
        router.register(MockModule())
        
        task_ids = []
        for i in range(5):
            tid = await router.dispatch(_make_payload(report_id=f"rpt-{i}"))
            task_ids.append(tid)
        
        await asyncio.sleep(0.5)  # Let tasks complete
        
        statuses = [router.get_task(tid).status for tid in task_ids]
        assert all(s in ("completed", "failed") for s in statuses)
```
- Each test is fully async
- Wait for background tasks with `await asyncio.sleep()`
- Reference: `agent-gateway/tests/test_router.py` (lines 254-276)

### Error Testing

```python
class TestValidation:
    def test_missing_field_raises(self):
        """Missing required field raises ValueError."""
        with pytest.raises(ValueError, match="field_name"):
            validate_payload({})  # Missing field
    
    def test_invalid_type_raises(self):
        """Non-dict payload raises TypeError."""
        with pytest.raises(TypeError):
            validate_payload("not a dict")
```
- Use `pytest.raises(ExceptionType, match="pattern")`
- Match part of error message for specificity
- Reference: `test_router.py` line 101 `pytest.raises(ValueError, match="already registered")`

### Parametrized Tests

```python
@pytest.mark.parametrize("input_val,expected", [
    ([], False),
    ([1.0], True),
    ([1, 2, 3], True),
])
def test_is_valid(input_val, expected):
    result = is_valid(input_val)
    assert result == expected
```
- Tests multiple cases in one function
- Shown as separate tests in pytest output
- Not heavily used in current codebase, but pattern available

### Fixtures with Parametrization

```python
@pytest.fixture(params=[2, 3, 5])
def prime_count(request):
    return request.param

def test_with_multiple_primes(prime_count):
    # Runs 3 times: prime_count = 2, 3, 5
    result = some_function(prime_count)
    assert result is not None
```
- Not used in current tests, but pattern available for future

## Performance Considerations

**Test execution:**
- All tests should complete in < 10 seconds total
- Individual unit tests: < 100ms
- Individual async tests: < 500ms
- Slow tests: add `@pytest.mark.slow` and skip in CI if needed

**Avoiding slow paths:**
- Use small fixtures (50 samples, not 10K)
- Seed RNG deterministically (avoid random test data generation delays)
- Mock slow I/O (Splunk queries, API calls)

**Parallelization:**
- Not configured in `pyproject.toml` (no pytest-xdist)
- Could add with `pytest-xdist` if test suite grows

## Example Test Run Output

```
agent-gateway/tests$ pytest -v

test_router.py::TestRegisterModule::test_register_module PASSED
test_router.py::TestRegisterModule::test_register_duplicate_raises PASSED
test_router.py::TestRegisterModule::test_register_multiple_different_modules PASSED
test_router.py::TestDispatch::test_dispatch_unknown_module PASSED
test_router.py::TestDispatch::test_dispatch_creates_task PASSED
test_router.py::TestDispatch::test_dispatch_task_completes PASSED
test_router.py::TestDispatch::test_dispatch_task_failed_on_exception PASSED
...

====== 47 passed in 3.24s ======
```

## Special Test Utilities

**Helpers in conftest.py (available to all tests):**
- `sample_results` — 50 rows of realistic Splunk data
- `numeric_data`, `numeric_data_shifted` — Normal distributions for drift testing
- `categorical_data`, `categorical_data_shifted` — Count dicts for categorical tests
- `settings` — Mocked Settings object with safe defaults
- `alert_payload` — Realistic AlertPayload for module testing

**Patterns for new tests:**
1. Define test class with `Test<Subject>` name
2. Use existing fixtures from `conftest.py`
3. Create local factories (`_make_*()`) for complex payloads
4. Mark async tests with `@pytest.mark.asyncio`
5. Use `pytest.raises()` for exception testing
6. Use `pytest.approx()` for float comparisons

---

*Testing analysis: 2026-04-12*

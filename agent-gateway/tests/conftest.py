"""Shared pytest fixtures for the ML Agent Gateway test suite."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import numpy as np
import pytest

from src.config import AnthropicConfig, GatewayConfig, Settings, SplunkConfig
from src.splunk.models import AlertMetadata, AlertPayload

# Tests must behave the same whether or not this checkout has a real .env.
for _config in (SplunkConfig, GatewayConfig, AnthropicConfig):
    _config.model_config["env_file"] = None


# ---------------------------------------------------------------------------
# Splunk search result fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_results() -> list[dict]:
    """Example Splunk search results with mixed field types."""
    rng = np.random.default_rng(42)
    rows = []
    statuses = ["200", "200", "200", "404", "500"]
    methods = ["GET", "GET", "POST", "DELETE"]
    hosts = ["web-01", "web-02", "web-03"]

    for i in range(50):
        rows.append(
            {
                "_time": f"2024-01-{(i % 28) + 1:02d}T12:00:00",
                "host": hosts[i % len(hosts)],
                "status": statuses[i % len(statuses)],
                "method": methods[i % len(methods)],
                "bytes": int(rng.integers(100, 5000)),
                "response_time": float(round(rng.uniform(0.01, 2.5), 3)),
                "count": int(rng.integers(1, 100)),
            }
        )
    return rows


# ---------------------------------------------------------------------------
# Numeric array fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def numeric_data() -> np.ndarray:
    """Simple 1-D numeric array drawn from N(50, 10)."""
    rng = np.random.default_rng(7)
    return rng.normal(loc=50.0, scale=10.0, size=200)


@pytest.fixture
def numeric_data_shifted() -> np.ndarray:
    """1-D numeric array drawn from a clearly different distribution N(80, 15)."""
    rng = np.random.default_rng(13)
    return rng.normal(loc=80.0, scale=15.0, size=200)


# ---------------------------------------------------------------------------
# Categorical data fixture
# ---------------------------------------------------------------------------


@pytest.fixture
def categorical_data() -> dict:
    """Value counts dict resembling HTTP status code distribution."""
    return {
        "200": 800,
        "301": 50,
        "404": 80,
        "500": 20,
        "503": 10,
    }


@pytest.fixture
def categorical_data_shifted() -> dict:
    """Shifted distribution — 404s spike, new status 529 appears."""
    return {
        "200": 500,
        "301": 40,
        "404": 310,
        "500": 30,
        "529": 80,
    }


# ---------------------------------------------------------------------------
# Settings / config fixture
# ---------------------------------------------------------------------------


@pytest.fixture
def settings() -> Settings:
    """Mock Settings object with safe test values."""
    splunk_cfg = MagicMock(spec=SplunkConfig)
    splunk_cfg.host = "localhost"
    splunk_cfg.rest_port = 8089
    splunk_cfg.hec_port = 8088
    splunk_cfg.username = "admin"
    splunk_cfg.password = "test-password"
    splunk_cfg.hec_token = "test-hec-token"
    splunk_cfg.verify_ssl = False

    gw_cfg = MagicMock(spec=GatewayConfig)
    gw_cfg.port = 8443
    gw_cfg.token = None
    gw_cfg.max_concurrent_agents = 3
    gw_cfg.log_level = "INFO"

    anthropic_cfg = MagicMock(spec=AnthropicConfig)
    anthropic_cfg.api_key = "test-api-key"
    anthropic_cfg.model = "claude-sonnet-4-20250514"

    s = MagicMock(spec=Settings)
    s.splunk = splunk_cfg
    s.gateway = gw_cfg
    s.anthropic = anthropic_cfg
    return s


# ---------------------------------------------------------------------------
# AlertPayload fixture
# ---------------------------------------------------------------------------


@pytest.fixture
def alert_payload() -> AlertPayload:
    """Sample AlertPayload as sent by a Splunk alert action."""
    return AlertPayload(
        module="drift",
        report_id="report-http-status-001",
        search_name="HTTP Status Distribution Monitor",
        app="Splunk_Ninja",
        results=[
            {"status": "200", "count": "450"},
            {"status": "404", "count": "95"},
            {"status": "500", "count": "12"},
        ],
        metadata=AlertMetadata(
            sid="scheduler__admin__search__RMD5abc_at_1700000000_0",
            earliest_time="-24h@h",
            latest_time="now",
            result_count=3,
            run_time=0.42,
            server_host="splunk.example.com",
        ),
        params={"sensitivity": "medium"},
    )

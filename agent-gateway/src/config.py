"""
Environment-based configuration for the ML Agent Gateway.

All settings are read from environment variables. Required fields have no
default and will raise a ValidationError at startup if unset.
"""

from __future__ import annotations

from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class SplunkConfig(BaseSettings):
    """Connection details for the Splunk instance."""

    model_config = SettingsConfigDict(env_prefix="SPLUNK_", env_file=".env", extra="ignore")

    host: str = Field(default="splunk", description="Splunk hostname or IP")
    rest_port: int = Field(default=8089, description="Splunk REST API port")
    hec_port: int = Field(default=8088, description="Splunk HEC port")
    username: str = Field(default="admin", description="Splunk username")
    password: str = Field(default="", description="Splunk REST API password (optional — only used by ML module agents; UI proxy endpoints removed in Phase 53)")
    hec_token: str = Field(default="", description="Splunk HEC token (optional — only used for telemetry writes; empty disables HEC)")
    verify_ssl: bool = Field(default=False, description="Verify Splunk TLS certificate")

    def require_auth(self) -> tuple[str, str]:
        """Return (username, password) tuple or raise if password is not configured.

        After Phase 53, this is only called by ML module agents (drift, data quality,
        etc.) — the UI proxy endpoints that previously called this were removed.
        """
        if not self.password:
            raise RuntimeError(
                "SPLUNK_PASSWORD is not set. After Phase 53, this is only needed by "
                "ML module agents. The React app uses session auth for all Splunk "
                "REST operations."
            )
        return (self.username, self.password)


class GatewayConfig(BaseSettings):
    """Gateway service settings."""

    model_config = SettingsConfigDict(env_prefix="GATEWAY_", env_file=".env", extra="ignore")

    bind: str = Field(default="127.0.0.1", description="Address the gateway listens on")
    port: int = Field(default=8443, description="Port the gateway listens on")
    token: str | None = Field(default=None, description="Bearer token for gateway auth")
    max_concurrent_agents: int = Field(
        default=3,
        alias="MAX_CONCURRENT_AGENTS",
        description="Maximum number of agents running in parallel",
    )
    log_level: str = Field(
        default="INFO",
        alias="LOG_LEVEL",
        description="Logging level (DEBUG, INFO, WARNING, ERROR)",
    )
    max_payload_mb: float = Field(
        default=10.0,
        alias="MAX_PAYLOAD_MB",
        description="Maximum alert payload size in MB (default 10MB). Rejects payloads larger than this before agent processing.",
    )
    cors_origins: list[str] = Field(
        default=["*"],
        alias="GATEWAY_CORS_ORIGINS",
        description="Allowed CORS origins for Splunk Web cross-origin requests to the gateway",
    )
    hec_allowed_hosts: str = Field(
        default="",
        description="Comma-separated hosts (or host:port) that alerts may name as their HEC "
                    "return path. Empty allows any host when GATEWAY_TOKEN is set, and none "
                    "when it is not. The gateway's own Splunk HEC address is always allowed.",
    )
    hec_verbose: bool = Field(
        default=False,
        alias="HEC_VERBOSE",
        description="Mirror SSE events to HEC as ninja:activity (D-33 dual-write). "
                    "Off by default — structured telemetry (hook/message/lifecycle) "
                    "always flows regardless of this setting.",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, v: Any) -> list[str]:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v


class AnthropicConfig(BaseSettings):
    """Anthropic API settings."""

    model_config = SettingsConfigDict(env_prefix="ANTHROPIC_", env_file=".env", extra="ignore")

    # Optional: when unset, claude-agent-sdk falls back to the claude CLI's
    # OAuth credentials (~/.claude/.credentials.json) for subscription-based
    # auth. ML-module code paths that call AsyncAnthropic directly will fail
    # at runtime if no key is present — those require API credits.
    api_key: str = Field(default="", description="Anthropic API key (optional — empty = use claude CLI subscription auth)")
    model: str = Field(
        default="claude-sonnet-4-20250514",
        description="Claude model ID to use for agent reasoning",
    )


class Settings(BaseSettings):
    """
    Top-level application settings.

    Composes SplunkConfig, GatewayConfig, and AnthropicConfig. Instantiate
    once at application startup and inject via FastAPI dependency.

    Example::

        from src.config import Settings
        settings = Settings()
    """

    model_config = SettingsConfigDict(extra="ignore")

    splunk: SplunkConfig = Field(default_factory=SplunkConfig)
    gateway: GatewayConfig = Field(default_factory=GatewayConfig)
    anthropic: AnthropicConfig = Field(default_factory=AnthropicConfig)


# Convenience singleton — import and use directly where DI is not needed.
# For FastAPI routes, prefer injecting via Depends(get_settings).
_settings: Settings | None = None


def get_settings() -> Settings:
    """Return the cached Settings singleton, constructing it on first call."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings

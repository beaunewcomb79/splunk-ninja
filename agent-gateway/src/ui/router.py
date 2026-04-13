"""
UI APIRouter — gateway endpoints for the Splunk Ninja React UI.

Provides:
  GET  /ui/health   — public liveness probe (no auth required — GW-11)
  GET  /ui/config   — authenticated config endpoint (GW-02, placeholder for Phase 2)

Auth: mirrors the verify_token pattern from main.py without importing from it
(avoids circular imports). When GATEWAY_TOKEN is unset, auth is disabled (dev mode).
"""

from __future__ import annotations

import time

from fastapi import APIRouter, Header, HTTPException

from src.config import get_settings

# ── Router ──────────────────────────────────────────────────────────────────

ui_router = APIRouter(prefix="/ui", tags=["ui"])


# ── Auth dependency ──────────────────────────────────────────────────────────

async def _verify_ui_token(authorization: str | None = Header(None)) -> None:
    """Validate ``Authorization: Bearer <token>`` for protected /ui/* routes.

    Mirrors the logic from src.main.verify_token without importing from main
    to avoid circular imports (main.py imports from ui/router.py).

    When ``GATEWAY_TOKEN`` is unset the endpoint is open (dev mode).
    Returns 401 for missing/malformed header, 403 for invalid token.
    """
    settings = get_settings()
    if not settings.gateway.token:
        # No token configured — auth disabled (dev mode).
        return

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid Authorization header. Expected: Bearer <token>",
        )

    token = authorization.removeprefix("Bearer ")
    if token != settings.gateway.token:
        raise HTTPException(status_code=403, detail="Invalid bearer token")


# ── Endpoints ────────────────────────────────────────────────────────────────

from fastapi import Depends  # noqa: E402  (after router definition to keep imports grouped)


@ui_router.get("/health")
async def ui_health() -> dict:
    """Public liveness probe for the UI gateway.

    Returns ``status``, ``service``, and ``timestamp`` so the React UI health
    indicator (GW-11) can confirm the gateway is reachable without requiring
    credentials.
    """
    return {
        "status": "ok",
        "service": "ninja-ui-gateway",
        "timestamp": time.time(),
    }


@ui_router.get("/config", dependencies=[Depends(_verify_ui_token)])
async def ui_config() -> dict:
    """Return UI configuration (authenticated — GW-02).

    Placeholder for Phase 2 — returns a minimal response to confirm bearer
    token auth is working on /ui/* routes.
    """
    return {"message": "UI config endpoint — implementation in Phase 2"}

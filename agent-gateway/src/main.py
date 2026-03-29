"""
FastAPI application — the ML Agent Gateway entry point.

Receives webhooks from Splunk alert actions, validates the payload,
and dispatches to the appropriate module agent via the
:class:`~src.router.HookRouter`.

Start with::

    uvicorn src.main:app --host 0.0.0.0 --port 8443
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException

from src.agents.data_quality import create_data_quality_agent
from src.agents.drift_agent import create_drift_agent
from src.agents.es_agent import create_es_agent
from src.agents.feedback import create_feedback_agent
from src.agents.ml_lifecycle import create_ml_lifecycle_agent
from src.config import Settings, get_settings
from src.router import HookRouter
from src.splunk.client import SplunkClient
from src.splunk.hec import HECWriter
from src.splunk.models import AlertPayload

logger = logging.getLogger(__name__)


# ------------------------------------------------------------------
# Application lifespan (startup / shutdown)
# ------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialise shared resources on startup; tear down on shutdown."""
    settings = get_settings()

    # Configure root logger
    logging.basicConfig(
        level=getattr(logging, settings.gateway.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    logger.info("Starting Ninja ML Agent Gateway")

    splunk = SplunkClient(settings.splunk)
    hec = HECWriter(settings.splunk)
    router = HookRouter(max_concurrent=settings.gateway.max_concurrent_agents)

    # Register module agents
    drift = create_drift_agent(settings, splunk, hec)
    router.register(drift)

    quality = create_data_quality_agent(settings, splunk, hec)
    router.register(quality)

    ml_lifecycle = create_ml_lifecycle_agent(settings, splunk, hec)
    router.register(ml_lifecycle)

    es = create_es_agent(settings, splunk, hec)
    router.register(es)

    # Feedback agent is registered LAST — it needs the router reference
    # so it can dispatch internal requests to other modules.
    feedback = create_feedback_agent(settings, splunk, hec)
    feedback.set_router(router)
    router.register(feedback)

    # Store on app.state so route handlers can access them.
    app.state.router = router
    app.state.splunk = splunk
    app.state.hec = hec
    app.state.settings = settings

    logger.info(
        "Gateway ready — port=%d max_concurrent=%d model=%s",
        settings.gateway.port,
        settings.gateway.max_concurrent_agents,
        settings.anthropic.model,
    )

    yield  # ---- application is running ----

    logger.info("Shutting down — closing clients")
    await splunk.close()
    await hec.close()


# ------------------------------------------------------------------
# FastAPI app
# ------------------------------------------------------------------

app = FastAPI(
    title="Ninja ML Agent Gateway",
    description=(
        "ML Analytics Agent Gateway for Splunk Ninja.  "
        "Receives alert webhooks and dispatches to specialised module agents."
    ),
    version="0.1.0",
    lifespan=lifespan,
)


# ------------------------------------------------------------------
# Authentication dependency
# ------------------------------------------------------------------

async def verify_token(authorization: str | None = Header(None)) -> None:
    """Validate the ``Authorization: Bearer <token>`` header.

    When ``GATEWAY_TOKEN`` is unset the endpoint is open (development
    mode).  When set, requests must present a matching bearer token.
    """
    settings = get_settings()
    if not settings.gateway.token:
        # No token configured — auth disabled (dev mode).
        return

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid Authorization header.  Expected: Bearer <token>",
        )

    token = authorization.removeprefix("Bearer ")
    if token != settings.gateway.token:
        raise HTTPException(status_code=403, detail="Invalid bearer token")


# ------------------------------------------------------------------
# Endpoints
# ------------------------------------------------------------------

@app.get("/health")
async def health() -> dict[str, str]:
    """Liveness probe — always returns 200 if the process is up."""
    return {"status": "ok", "service": "ninja-ml-gateway"}


@app.get("/status")
async def status() -> dict[str, Any]:
    """Return registered modules, running tasks, and recent history."""
    router: HookRouter = app.state.router
    return router.get_status()


@app.post(
    "/hooks/alert",
    dependencies=[Depends(verify_token)],
    status_code=202,
)
async def hooks_alert(payload: AlertPayload) -> dict[str, str]:
    """Generic alert webhook — routes to the module named in ``payload.module``.

    Returns HTTP 202 with a ``task_id`` for subsequent polling via
    ``GET /tasks/{task_id}``.
    """
    router: HookRouter = app.state.router
    try:
        task_id = await router.dispatch(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"status": "accepted", "task_id": task_id}


@app.post(
    "/hooks/drift",
    dependencies=[Depends(verify_token)],
    status_code=202,
)
async def hooks_drift(payload: AlertPayload) -> dict[str, str]:
    """Convenience endpoint — forces ``module`` to ``"drift"``."""
    payload.module = "drift"
    return await hooks_alert(payload)


@app.post(
    "/hooks/quality",
    dependencies=[Depends(verify_token)],
    status_code=202,
)
async def hooks_quality(payload: AlertPayload) -> dict[str, str]:
    """Convenience endpoint — forces ``module`` to ``"data_quality"``."""
    payload.module = "data_quality"
    return await hooks_alert(payload)


@app.post(
    "/hooks/retrain",
    dependencies=[Depends(verify_token)],
    status_code=202,
)
async def hooks_retrain(payload: AlertPayload) -> dict[str, str]:
    """Convenience endpoint — forces ``module`` to ``"ml_lifecycle"``."""
    payload.module = "ml_lifecycle"
    return await hooks_alert(payload)


@app.post(
    "/hooks/es",
    dependencies=[Depends(verify_token)],
    status_code=202,
)
async def hooks_es(payload: AlertPayload) -> dict[str, str]:
    """Convenience endpoint — forces ``module`` to ``"es"``."""
    payload.module = "es"
    return await hooks_alert(payload)


@app.post(
    "/hooks/feedback",
    dependencies=[Depends(verify_token)],
    status_code=202,
)
async def hooks_feedback(payload: AlertPayload) -> dict[str, str]:
    """Convenience endpoint — forces ``module`` to ``"feedback"``."""
    payload.module = "feedback"
    return await hooks_alert(payload)


@app.get("/tasks/{task_id}")
async def get_task(task_id: str) -> dict[str, Any]:
    """Poll for the status / result of a previously dispatched task."""
    router: HookRouter = app.state.router
    task = router.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task.to_dict()


@app.get("/modules")
async def list_modules() -> dict[str, Any]:
    """List all registered module agents and their descriptions."""
    router: HookRouter = app.state.router
    return {
        "modules": router.registered_modules,
        "count": len(router.registered_modules),
    }

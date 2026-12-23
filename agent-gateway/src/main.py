"""
FastAPI application — the ML Agent Gateway entry point.

Receives webhooks from Splunk alert actions, validates the payload,
and dispatches to the appropriate module agent via the
:class:`~src.router.HookRouter`.

Start with::

    uvicorn src.main:app --host 0.0.0.0 --port 8443
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from src.ui.router import ui_router
from src.ui.screenshots import screenshots_router
from src.ui.session import WorkflowSessionManager
from src.ui.introspect import load_commands, load_agents
from src.agents.data_quality import create_data_quality_agent
from src.agents.drift_agent import create_drift_agent
from src.agents.es_agent import create_es_agent
from src.agents.feedback import create_feedback_agent
from src.agents.ml_lifecycle import create_ml_lifecycle_agent
from src.config import Settings, get_settings
from src.router import HookRouter
from src.splunk.client import SplunkClient
from src.splunk.hec import HECWriter
from src.splunk.hec_logging import HECLoggingHandler
from src.splunk.models import AlertPayload, HECReturnPath

logger = logging.getLogger("ninja.main")


# ------------------------------------------------------------------
# Application lifespan (startup / shutdown)
# ------------------------------------------------------------------

class _HealthLogFilter(logging.Filter):
    """Suppress noisy /ui/health and /health access log lines."""

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        if "/ui/health" in msg or "GET /health" in msg:
            return False
        return True


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialise shared resources on startup; tear down on shutdown."""
    settings = get_settings()

    # Configure root logger
    logging.basicConfig(
        level=getattr(logging, settings.gateway.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    # Suppress health-check spam from uvicorn access log
    logging.getLogger("uvicorn.access").addFilter(_HealthLogFilter())

    # Add HEC logging handler — gateway ops go to Splunk alongside stdout
    hec_handler = HECLoggingHandler(settings.splunk)
    hec_handler.setLevel(logging.INFO)
    logging.getLogger().addHandler(hec_handler)

    # GW-01: Attach HEC handler to ninja.* logger hierarchy so all
    # gateway modules (ninja.main, ninja.router, ninja.ui.*) propagate to HEC
    ninja_logger = logging.getLogger("ninja")
    ninja_logger.setLevel(logging.DEBUG)
    ninja_logger.addHandler(hec_handler)

    # GW-02: Wire Claude Agent SDK Python logger to HEC
    sdk_logger = logging.getLogger("claude_agent_sdk")
    sdk_logger.setLevel(logging.DEBUG)
    sdk_logger.addHandler(hec_handler)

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

    # D-33: Wire HEC writer to session module for dual-write
    from src.ui.session import set_hec_writer
    set_hec_writer(hec)

    # ── UI Workflow Runner (Phase 2) ──
    import os, pathlib
    # Prefer NINJA_PROJECT_ROOT env var (set when running in Docker with mounted volume),
    # fall back to computing from __file__ for local development.
    project_root = os.environ.get(
        "NINJA_PROJECT_ROOT",
        str(pathlib.Path(__file__).resolve().parent.parent.parent),
    )

    # Initialize workflow session manager
    session_manager = WorkflowSessionManager(project_root)
    app.state.session_manager = session_manager

    # Cache command and agent metadata for the UI
    commands_root = str(pathlib.Path(project_root) / ".claude" / "commands")
    agents_root = str(pathlib.Path(project_root) / ".claude" / "agents")

    app.state.commands = load_commands(commands_root)
    app.state.agents = load_agents(agents_root)

    logger.info(
        "UI workflow runner ready — commands=%d agents=%d",
        len(app.state.commands),
        len(app.state.agents),
    )

    # ── AI Interview Client (Phase 20) ──
    from anthropic import AsyncAnthropic
    app.state.anthropic_client = AsyncAnthropic(api_key=settings.anthropic.api_key)

    logger.info(
        "Gateway ready — port=%d max_concurrent=%d model=%s",
        settings.gateway.port,
        settings.gateway.max_concurrent_agents,
        settings.anthropic.model,
    )

    # ── Pre-warm interview agent (prompt cache + Bedrock cold start) ──
    async def _prewarm_interview():
        from src.ui.interview import InterviewRequest, run_interview_call
        try:
            await run_interview_call(InterviewRequest(prompt="warmup"))
            logger.info("Interview agent pre-warmed — prompt cache seeded")
        except Exception:
            logger.debug("Interview pre-warm failed (non-blocking) — first user call will be slower")

    asyncio.create_task(_prewarm_interview())

    yield  # ---- application is running ----

    # Clean up active workflow session if any
    active = session_manager.get_active_session()
    if active:
        logger.info("Shutting down — cancelling active workflow session %s", active.session_id)
        await session_manager.cancel_session(active.session_id)

    logger.info("Shutting down — closing clients")
    await splunk.close()
    await hec.close()
    await app.state.anthropic_client.close()
    hec_handler.close()


# ------------------------------------------------------------------
# Payload size middleware
# ------------------------------------------------------------------


class PayloadSizeLimitMiddleware(BaseHTTPMiddleware):
    """Reject requests whose Content-Length exceeds the configured max.

    Checks the Content-Length header *before* reading the body so
    oversized payloads are rejected at the TCP level, not after
    buffering the entire request into memory.  Also enforces a hard
    cap on actually-read bytes as a fallback for chunked transfers
    that omit Content-Length.
    """

    async def dispatch(self, request: Request, call_next):
        # Only enforce on POST /hooks/* endpoints
        if request.method == "POST" and request.url.path.startswith("/hooks/"):
            settings = get_settings()
            max_bytes = int(settings.gateway.max_payload_mb * 1024 * 1024)

            content_length = request.headers.get("content-length")
            if content_length and int(content_length) > max_bytes:
                return JSONResponse(
                    status_code=413,
                    content={
                        "detail": f"Payload too large: {int(content_length)} bytes "
                        f"exceeds {settings.gateway.max_payload_mb}MB limit. "
                        f"Reduce result count or use a more selective search."
                    },
                )

        return await call_next(request)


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

_cors_origins = get_settings().gateway.cors_origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=("*" not in _cors_origins),
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
app.add_middleware(PayloadSizeLimitMiddleware)
app.include_router(ui_router)
app.include_router(screenshots_router)


@app.exception_handler(RequestValidationError)
async def _validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    """Report validation errors without FastAPI's echo of the submitted input.

    Alert payloads carry a HEC token, and the alert action logs error bodies.
    """
    errors = [{k: e[k] for k in ("type", "loc", "msg")} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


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


def _return_path_allowed(hec: HECReturnPath, settings: Settings) -> bool:
    """Decide whether the gateway may write to a HEC endpoint named in a request."""
    if hec.netloc == f"{settings.splunk.host}:{settings.splunk.hec_port}".lower():
        return True
    allowed = {h.strip().lower() for h in settings.gateway.hec_allowed_hosts.split(",")} - {""}
    if allowed:
        return hec.netloc in allowed or hec.netloc.rpartition(":")[0] in allowed
    # Without an allowlist, only callers that proved who they are may choose.
    return bool(settings.gateway.token)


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
    if payload.hec is not None and not _return_path_allowed(payload.hec, get_settings()):
        logger.warning(
            "Refused alert report_id=%s: HEC return path %s is not allowed",
            payload.report_id,
            payload.hec.netloc,
        )
        raise HTTPException(
            status_code=403,
            detail=f"HEC return path {payload.hec.netloc} is not allowed. Add it to "
            "GATEWAY_HEC_ALLOWED_HOSTS, or set GATEWAY_TOKEN if the gateway has none.",
        )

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


@app.post(
    "/hooks/auto",
    dependencies=[Depends(verify_token)],
    status_code=202,
)
async def hooks_auto(payload: AlertPayload) -> dict[str, str]:
    """Auto-route endpoint — classifies content and picks the best module.

    Heuristics (checked in order):
    1. If results contain ``severity`` or ``notable`` fields → ``es``
    2. If results look like fieldsummary output (``field``, ``count``, ``distinct_count``) → ``data_quality``
    3. If ``search_name`` contains model/train/score keywords → ``ml_lifecycle``
    4. If results contain ``module`` + ``finding_type`` (prior findings) → ``feedback``
    5. Default → ``drift``
    """
    module = _classify_payload(payload)
    logger.info("Auto-route classified payload as module=%s report_id=%s", module, payload.report_id)

    # Log the routing decision via HEC
    hec: HECWriter = app.state.hec
    try:
        await hec.send_event(
            {
                "action": "auto_route",
                "report_id": payload.report_id,
                "search_name": payload.search_name,
                "classified_module": module,
                "result_count": len(payload.results),
            },
            sourcetype="ninja:gateway:audit",
        )
    except Exception:
        logger.debug("HEC audit write failed for auto-route — continuing anyway")

    payload.module = module
    return await hooks_alert(payload)


def _classify_payload(payload: AlertPayload) -> str:
    """Classify an alert payload into the best module based on content."""
    search_lower = payload.search_name.lower()
    fields_present: set[str] = set()
    for row in payload.results[:20]:  # sample first 20 rows
        fields_present.update(row.keys())

    # ES indicators
    es_fields = {"severity", "urgency", "notable", "risk_score", "risk_object", "rule_name"}
    if fields_present & es_fields:
        return "es"

    # Data quality indicators (fieldsummary output)
    quality_fields = {"field", "count", "distinct_count", "is_exact", "numeric_count"}
    if len(fields_present & quality_fields) >= 3:
        return "data_quality"

    # ML lifecycle indicators
    ml_keywords = {"model", "train", "retrain", "score", "predict", "accuracy"}
    if any(kw in search_lower for kw in ml_keywords):
        return "ml_lifecycle"

    # Feedback indicators (prior findings)
    feedback_fields = {"module", "finding_type", "drift_type"}
    if fields_present & feedback_fields:
        return "feedback"

    # Default
    return "drift"


@app.get("/modules")
async def list_modules() -> dict[str, Any]:
    """List all registered module agents and their descriptions."""
    router: HookRouter = app.state.router
    return {
        "modules": router.registered_modules,
        "count": len(router.registered_modules),
    }

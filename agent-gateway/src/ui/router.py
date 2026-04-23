"""
UI APIRouter — gateway endpoints for the Splunk Ninja React UI.

Provides:
  GET  /ui/health                    — public liveness probe (no auth required — GW-11)
  GET  /ui/config                    — authenticated config with loaded command/agent counts
  GET  /ui/commands                  — authenticated command catalog from introspection cache
  GET  /ui/agents                    — authenticated agent metadata from introspection cache
  POST /ui/run                       — start a new workflow session
  GET  /ui/stream/{session_id}       — SSE stream of workflow events (heartbeat every 15s)
  POST /ui/answer/{session_id}       — resume a paused session with a tool_use answer
  POST /ui/cancel/{session_id}       — cancel a running session with SIGTERM
  POST /ui/deploy                    — deploy a dashboard JSON/XML to Splunk REST API
  POST /ui/sync                     — sync dashboards to Splunk_Ninja app
  POST /ui/projects                  — create a new project workspace (scaffold dashboards/, themes/, lookups/, plans/)
  GET  /ui/history                   — run history from Splunk KV Store

Auth: mirrors the verify_token pattern from main.py without importing from it
(avoids circular imports). When GATEWAY_TOKEN is unset, auth is disabled (dev mode).
"""

from __future__ import annotations

import asyncio
import json
import time

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel
from starlette.responses import StreamingResponse

from src.config import get_settings
from src.ui.interview import InterviewRequest, InterviewResponse, run_interview_call
from src.ui.session import WorkflowSessionManager, format_sse

# ── Router ──────────────────────────────────────────────────────────────────

ui_router = APIRouter(prefix="/ui", tags=["ui"])


# ── LIFE-04: /ui/run argument parsing helpers ────────────────────────────────

def _parse_run_arguments(arguments: str) -> dict[str, str]:
    """Parse a free-form CLI-ish arguments string into a flag dict (LIFE-04).

    Extracts --name, --theme, --project, and --layout flags. Keys missing from
    the arguments string are returned as empty strings. The leading free-text
    prompt (before any `--` flag) is stored under key `"prompt"`.

    This is intentionally permissive: users may quote values or not, and the
    frontend (CreateWizard.tsx:buildFinalArgs) produces an unquoted
    space-separated form. shlex handles both.

    Args:
        arguments: Raw arguments string from POST /ui/run body.

    Returns:
        Dict with keys: prompt, name, theme, project, layout. Missing → "".
    """
    import shlex
    try:
        tokens = shlex.split(arguments)
    except ValueError:
        # Unbalanced quotes — fall back to naive split so we never 500 here
        tokens = arguments.split()

    result = {"prompt": "", "name": "", "theme": "", "project": "", "layout": ""}
    prompt_tokens: list[str] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in ("--name", "--theme", "--project", "--layout") and i + 1 < len(tokens):
            result[tok[2:]] = tokens[i + 1]
            i += 2
            continue
        if tok == "--skip-planning":
            i += 1
            continue  # boolean flag, no value
        # Anything before the first `--flag` is prompt text
        if not any(r for r in result.values() if r):
            prompt_tokens.append(tok)
        i += 1
    result["prompt"] = " ".join(prompt_tokens)
    return result


def _derive_dashboard_name(prompt: str) -> str:
    """Derive a slug-like dashboard name from free-form prompt text.

    Mirrors .claude/commands/dash/studio/create.md Step 1 derivation:
    take first 3-4 meaningful words, lowercase, replace spaces/underscores
    with hyphens, strip non-alphanumeric/hyphen.

    If the result is empty (e.g., prompt is empty or all stopwords), return
    "dashboard" as a last-resort fallback so the hash is still computable.

    Args:
        prompt: Free-form dashboard description from the wizard.

    Returns:
        Slug string, e.g., "cpu-usage-dashboard". Never empty.
    """
    import re as _re
    stopwords = {"a", "an", "the", "for", "of", "to", "and", "or", "with",
                 "show", "showing", "display", "build", "create", "me"}
    words = [w for w in _re.split(r"[\s_]+", prompt.lower().strip())
             if w and w not in stopwords]
    meaningful = words[:4]
    slug = "-".join(_re.sub(r"[^a-z0-9-]", "", w) for w in meaningful)
    slug = _re.sub(r"-+", "-", slug).strip("-")
    return slug or "dashboard"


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


# ── Request / Response models ────────────────────────────────────────────────

class RunRequest(BaseModel):
    """Body for POST /ui/run — start a new workflow session."""

    command: str    # e.g. "dash:studio:create"
    arguments: str  # raw argument string typed by the user
    splunk_user: str = ""   # D-36: Splunk user identity for audit trail


class AnswerRequest(BaseModel):
    """Body for POST /ui/answer/{session_id} — resume after AskUserQuestion."""

    tool_use_id: str  # ID from the AskUserQuestion tool_use event
    answer: str       # user's answer string


class DeployRequest(BaseModel):
    """Body for POST /ui/deploy — deploy a dashboard to Splunk."""

    json_file: str       # path to dashboard JSON file, e.g. "projects/Splunk_Ninja/dashboards/foo.json"
    app: str             # Splunk app name, e.g. "Splunk_Ninja"
    dashboard_name: str  # view name for Splunk REST


class BuildRecord(BaseModel):
    """Body for POST /ui/builds — save a dashboard build record."""

    hash_id: str              # 8-char SHA256 prefix
    dashboard_name: str       # e.g., "splunk-usage-stats"
    version: str              # e.g., "1"
    theme: str = ""           # e.g., "ocean-glass"
    timestamp: str            # ISO 8601 string (legacy — sort key / last-build time; kept for back-compat)
    created_at: str = ""      # ISO 8601 — first-seen; preserved across rebuild upserts (LIFE-01)
    updated_at: str = ""      # ISO 8601 — last modified; bumped on every upsert (LIFE-02)
    project: str = ""         # workspace/project name
    prompt_summary: str = ""  # first 200 chars of user prompt
    final_prompt: str = ""    # full user prompt text (not truncated)
    file_path: str            # e.g., "projects/Splunk_Ninja/dashboards/my-dash--ocean-glass--v1--a3f8b2c1.json"
    splunk_app_target: str    # e.g., "Splunk_Ninja"
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None
    duration_ms: int | None = None
    model: str | None = None
    deleted_at: str = ""      # ISO 8601 — set by DELETE /ui/builds/{hash_id} (soft-delete);
                              # hides row from default get_builds list but preserves record for
                              # cost/usage aggregations. Rebuilding same identity clears the marker
                              # automatically (save_build POSTs a new record without deleted_at).


class SyncDashboard(BaseModel):
    """Single dashboard entry for sync."""

    json_file: str   # e.g., "projects/Splunk_Ninja/dashboards/my-dash--theme--v1.json"


class SyncRequest(BaseModel):
    """Body for POST /ui/sync — sync dashboards to Splunk."""

    dashboards: list[SyncDashboard]


class CreateProjectRequest(BaseModel):
    """Body for POST /ui/projects — create a new project workspace (PROJ-01).

    The ``name`` must be a lowercase-kebab slug, start with a letter, and be
    at most 100 chars total. Path traversal is rejected at the regex layer
    plus at a ``Path.resolve().is_relative_to()`` ancestry check in the handler
    (PITFALLS.md §Pitfall 8 defense in depth).

    Note: no ``@field_validator`` — Pydantic v2 validation errors return HTTP
    422 from FastAPI by default, and ROADMAP SC 4 requires HTTP 400. Name
    validation is therefore performed inside the handler with an explicit
    ``HTTPException(status_code=400, ...)``.
    """

    name: str


# ── Endpoints ────────────────────────────────────────────────────────────────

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
async def ui_config(request: Request) -> dict:
    """Return UI configuration summary (authenticated — GW-02).

    Reports how many commands and agents were loaded from the introspection
    cache at startup, and whether a session is currently active.
    """
    return {
        "commands_loaded": len(request.app.state.commands),
        "agents_loaded": len(request.app.state.agents),
        "active_session": request.app.state.session_manager.get_active_session() is not None,
    }


@ui_router.get("/commands", dependencies=[Depends(_verify_ui_token)])
async def list_commands(request: Request) -> list[dict]:
    """Return the cached command catalog (authenticated).

    The catalog is built from ``.claude/commands/**/*.md`` at gateway startup
    and filtered to ``dash/studio`` namespace per D-16 (dashboard commands only
    for v1). Each entry has: name, namespace, slug, description, file.
    """
    return request.app.state.commands


@ui_router.get("/agents", dependencies=[Depends(_verify_ui_token)])
async def list_agents(request: Request) -> list[dict]:
    """Return the cached agent metadata (authenticated).

    The metadata is built from ``.claude/agents/*.md`` YAML frontmatter at
    gateway startup. Each entry has: name, description, model, file.
    """
    return request.app.state.agents


@ui_router.get("/themes", dependencies=[Depends(_verify_ui_token)])
async def list_themes(request: Request) -> list[dict]:
    """Return all available themes from themes/ directory (authenticated).

    Reads all .json files from the project's themes/ directory, parses each,
    and returns an array of theme objects for the React theme carousel (TH-01).
    Skips files that fail to parse.
    """
    import pathlib

    manager: WorkflowSessionManager = request.app.state.session_manager
    themes_dir = pathlib.Path(manager._project_root) / "themes"
    result = []
    for f in sorted(themes_dir.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            result.append(data)
        except (json.JSONDecodeError, OSError):
            pass
    return result


@ui_router.get("/context", dependencies=[Depends(_verify_ui_token)])
async def get_context(request: Request) -> dict:
    """Return contextual data for command forms (authenticated).

    Scans the project's projects/ directory for Splunk app names and optionally
    reads instance/indexes.md for cached index names. Returns empty arrays
    when data is unavailable — the frontend omits dropdowns accordingly (DB-05).
    """
    import pathlib
    import re

    manager: WorkflowSessionManager = request.app.state.session_manager
    project_root = pathlib.Path(manager._project_root)

    # Discover project names from projects/ directory (subdirectories with dashboards/)
    projects: list[str] = []
    projects_dir = project_root / "projects"
    if projects_dir.is_dir():
        for child in sorted(projects_dir.iterdir()):
            if child.is_dir() and (child / "dashboards").is_dir():
                projects.append(child.name)

    # Discover index names from instance/indexes.md cache (gitignored, may not exist)
    indexes: list[str] = []
    indexes_file = project_root / "instance" / "indexes.md"
    if indexes_file.is_file():
        try:
            content = indexes_file.read_text(encoding="utf-8")
            # Parse markdown table rows like "| myindex | ..." — extract first column
            for line in content.splitlines():
                match = re.match(r"^\|\s*(\w[\w-]*)\s*\|", line)
                if match:
                    name = match.group(1).strip()
                    # Skip markdown header separators and header row keywords
                    if name and name not in ("Index", "index", "---"):
                        indexes.append(name)
        except OSError:
            pass

    # Discover dashboard JSON files from projects/*/dashboards/ directories
    dashboards: list[str] = []
    if projects_dir.is_dir():
        for proj_child in sorted(projects_dir.iterdir()):
            dash_dir = proj_child / "dashboards"
            if dash_dir.is_dir():
                for json_file in sorted(dash_dir.glob("*.json")):
                    dashboards.append(f"projects/{proj_child.name}/dashboards/{json_file.name}")

    return {"projects": projects, "indexes": indexes, "dashboards": dashboards}


@ui_router.post("/run", dependencies=[Depends(_verify_ui_token)])
async def run_workflow(body: RunRequest, request: Request) -> dict:
    """Start a new workflow session (authenticated).

    Validates that the command name exists in the cached command catalog
    (T-02-08: injection mitigation). Returns session_id + initial status.

    For `dash:studio:create`: server-computes the 8-char content-addressed
    hash from (name, theme, project) BEFORE handing off to the agent, and
    injects `--hash <hash8>` (plus `--name <name>` if missing) into the
    arguments string. This is the sole hash origin (LIFE-04 §SC-1 — hash is
    "derived server-side — never generated in the browser"; see
    PITFALLS.md Anti-Pattern 1).

    Raises:
        400: If command is not in the known command catalog.
        409: If a session is already active (D-08: max 1 concurrent session).
    """
    from src.ui.session import _generate_build_hash  # local import — same pkg

    # T-02-08: Validate command against cached command list; reject unknown commands
    known_commands = {cmd["name"] for cmd in request.app.state.commands}
    if body.command not in known_commands:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown command: {body.command!r}. "
                   f"Available: {sorted(known_commands)}",
        )

    # ── LIFE-04: server-side hash injection for dash:studio:create ──
    enriched_arguments = body.arguments
    if body.command == "dash:studio:create":
        parsed = _parse_run_arguments(body.arguments)
        name = parsed["name"] or _derive_dashboard_name(parsed["prompt"])
        theme = parsed["theme"] or "none"
        project = parsed["project"] or "default"
        hash8 = _generate_build_hash(name, theme, project)

        # Append --hash (always) and --name (only if absent — don't clobber wizard's pick)
        if "--hash " not in body.arguments and not body.arguments.endswith("--hash"):
            enriched_arguments = f"{body.arguments} --hash {hash8}"
        if not parsed["name"]:
            enriched_arguments = f"{enriched_arguments} --name {name}"

    manager: WorkflowSessionManager = request.app.state.session_manager
    session = await manager.create_session(
        body.command, enriched_arguments, splunk_user=body.splunk_user
    )
    return {"session_id": session.session_id, "status": session.status.value}


@ui_router.get("/stream/{session_id}")
async def stream_session(
    session_id: str,
    request: Request,
    token: str | None = Query(None),
    last_event_id: str | None = Header(None, alias="Last-Event-ID"),
) -> StreamingResponse:
    """Stream SSE events for a workflow session.

    Supports two auth modes (Pitfall 2 — native EventSource cannot send
    Authorization headers):
    - Standard ``Authorization: Bearer <token>`` header
    - ``?token=<token>`` query parameter (EventSource compatibility)

    Supports Last-Event-ID reconnect replay (GW-08): on reconnect, the client
    sends the Last-Event-ID header and all buffered events with id > last_id
    are replayed before streaming new ones.

    Sends a heartbeat SSE event every 15 seconds when no other events arrive
    (GW-05: prevents proxy timeout).
    """
    # ── Auth: support both header and query-param token ──────────────────────
    settings = get_settings()
    if settings.gateway.token:
        auth_header = request.headers.get("authorization")
        if auth_header and auth_header.startswith("Bearer "):
            # Standard header auth
            provided_token = auth_header.removeprefix("Bearer ")
            if provided_token != settings.gateway.token:
                raise HTTPException(status_code=403, detail="Invalid bearer token")
        elif token:
            # Query-param auth (EventSource fallback)
            if token != settings.gateway.token:
                raise HTTPException(status_code=403, detail="Invalid token")
        else:
            raise HTTPException(
                status_code=401,
                detail="Missing auth: provide Authorization header or ?token= query parameter",
            )

    # ── Session lookup ────────────────────────────────────────────────────────
    manager: WorkflowSessionManager = request.app.state.session_manager
    session = manager.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")

    async def event_generator():
        # SSE comment to force response flush and confirm stream is open
        yield ": stream-open\n\n"

        # Replay missed events if client reconnected with Last-Event-ID (GW-08)
        if last_event_id is not None:
            try:
                replay_from = int(last_event_id)
            except ValueError:
                replay_from = 0
            for buffered_event in manager.get_events_after(session, replay_from):
                yield format_sse(buffered_event)

        # Stream new events until client disconnects or session ends
        while True:
            try:
                event = await asyncio.wait_for(session.event_queue.get(), timeout=15.0)
                yield format_sse(event)
                # Stop streaming once the session reaches a terminal state
                if event.get("type") in ("complete", "error"):
                    break
            except asyncio.TimeoutError:
                # Send heartbeat to prevent proxy timeout (GW-05, D-12)
                heartbeat = {
                    "id": 0,
                    "type": "heartbeat",
                    "session_id": session_id,
                    "ts": time.time(),
                }
                yield format_sse(heartbeat)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@ui_router.post("/answer/{session_id}", dependencies=[Depends(_verify_ui_token)])
async def answer_question(
    session_id: str, body: AnswerRequest, request: Request
) -> dict:
    """Inject an answer into a paused workflow session (authenticated).

    Writes a tool_result JSON to the agent's stdin, which resumes the
    suspended readline loop in _run_agent_task (D-07).

    Raises:
        404: If session not found.
        409: If session is not paused (already answered or not waiting).
    """
    manager: WorkflowSessionManager = request.app.state.session_manager
    await manager.inject_answer(session_id, body.tool_use_id, body.answer)
    return {"status": "answered"}


@ui_router.post("/cancel/{session_id}", dependencies=[Depends(_verify_ui_token)])
async def cancel_workflow(session_id: str, request: Request) -> dict:
    """Cancel a running workflow session with SIGTERM (authenticated).

    Terminates the agent subprocess, transitions session to CANCELLED, and
    enqueues an SSE error event with ``message: "cancelled"`` (D-20).

    Raises:
        404: If session not found.
    """
    manager: WorkflowSessionManager = request.app.state.session_manager
    await manager.cancel_session(session_id)
    return {"status": "cancelled"}


@ui_router.post("/deploy", dependencies=[Depends(_verify_ui_token)])
async def deploy_dashboard(body: DeployRequest, request: Request) -> dict:
    """Deploy a dashboard to Splunk via REST API (authenticated).

    Reads the companion XML file (same path as json_file with .xml extension)
    and POSTs it to the Splunk REST API. Does NOT shell out to deploy-dashboard.sh
    to avoid env var name mismatch issues (Pitfall 7).

    Path traversal protection (T-02-09): validates json_file starts with
    "projects/" and ends with ".json" before resolving to an absolute path.

    Raises:
        400: If json_file path fails security validation.
        404: If XML companion file does not exist.
        500: If Splunk REST API call fails.
    """
    import pathlib

    # T-02-09: Validate path to prevent path traversal
    json_path = body.json_file
    if not json_path.startswith("projects/") or not json_path.endswith(".json"):
        raise HTTPException(
            status_code=400,
            detail="json_file must start with 'projects/' and end with '.json' "
                   "(path traversal rejected)",
        )

    # Resolve paths relative to project root
    manager: WorkflowSessionManager = request.app.state.session_manager
    project_root = pathlib.Path(manager._project_root)

    xml_path = project_root / json_path.replace(".json", ".xml")
    if not xml_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"XML companion file not found: {xml_path}",
        )

    try:
        xml_content = xml_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Could not read XML file: {exc}",
        ) from exc

    # Deploy via Splunk REST API — upsert pattern (update-first, create-on-404)
    settings = get_settings()
    base_url = (
        f"https://{settings.splunk.host}:{settings.splunk.rest_port}"
        f"/servicesNS/nobody/{body.app}/data/ui/views"
    )
    auth = (settings.splunk.username, settings.splunk.password)

    try:
        async with httpx.AsyncClient(verify=False) as client:
            # Try update first: POST to named resource
            update_url = f"{base_url}/{body.dashboard_name}"
            resp = await client.post(
                update_url,
                auth=auth,
                data={"eai:data": xml_content},
                timeout=30.0,
            )
            if resp.status_code in (200, 201):
                dashboard_url = f"/en-US/app/{body.app}/{body.dashboard_name}"
                return {"status": "deployed", "url": dashboard_url}

            # Fallback: create new view on 404
            if resp.status_code == 404:
                resp = await client.post(
                    base_url,
                    auth=auth,
                    data={
                        "name": body.dashboard_name,
                        "eai:data": xml_content,
                    },
                    timeout=30.0,
                )
                if resp.status_code in (200, 201):
                    dashboard_url = f"/en-US/app/{body.app}/{body.dashboard_name}"
                    return {"status": "deployed", "url": dashboard_url}

            raise HTTPException(
                status_code=500,
                detail=f"Splunk REST API returned {resp.status_code}: {resp.text[:500]}",
            )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Deploy failed: {exc}",
        ) from exc


@ui_router.post("/sync", dependencies=[Depends(_verify_ui_token)])
async def sync_dashboards(body: SyncRequest, request: Request) -> dict:
    """Sync multiple dashboards to Splunk_Ninja app (SYNC-01).

    For each dashboard in the request, reads the companion XML file and
    upserts it to Splunk_Ninja via REST API. Uses the same upsert pattern
    as deploy_dashboard (update-first, create-on-404).

    Path traversal protection: validates each json_file starts with
    "projects/" and ends with ".json".
    """
    import pathlib

    manager: WorkflowSessionManager = request.app.state.session_manager
    project_root = pathlib.Path(manager._project_root)
    settings = get_settings()
    base = f"https://{settings.splunk.host}:{settings.splunk.rest_port}"
    auth = (settings.splunk.username, settings.splunk.password)
    app = "Splunk_Ninja"

    synced: list[str] = []
    failed: list[dict] = []

    async with httpx.AsyncClient(verify=False) as client:
        for dash in body.dashboards:
            # Path traversal protection (T-35-01)
            if not dash.json_file.startswith("projects/") or not dash.json_file.endswith(".json"):
                failed.append({"file": dash.json_file, "reason": "invalid path"})
                continue

            xml_path = project_root / dash.json_file.replace(".json", ".xml")
            if not xml_path.exists():
                failed.append({"file": dash.json_file, "reason": "XML not found"})
                continue

            try:
                xml_content = xml_path.read_text(encoding="utf-8")
                view_name = xml_path.stem

                # Upsert: update first, create on 404
                update_url = f"{base}/servicesNS/nobody/{app}/data/ui/views/{view_name}"
                resp = await client.post(
                    update_url, auth=auth,
                    data={"eai:data": xml_content}, timeout=30.0,
                )
                if resp.status_code in (200, 201):
                    synced.append(view_name)
                    continue

                if resp.status_code == 404:
                    create_url = f"{base}/servicesNS/nobody/{app}/data/ui/views"
                    resp = await client.post(
                        create_url, auth=auth,
                        data={"name": view_name, "eai:data": xml_content},
                        timeout=30.0,
                    )
                    if resp.status_code in (200, 201):
                        synced.append(view_name)
                        continue

                failed.append({"file": dash.json_file, "reason": f"HTTP {resp.status_code}"})
            except Exception as exc:
                failed.append({"file": dash.json_file, "reason": str(exc)})

    return {"synced": synced, "failed": failed}


@ui_router.get("/history", dependencies=[Depends(_verify_ui_token)])
async def get_history(request: Request) -> list[dict]:
    """Return run history from Splunk KV Store (authenticated).

    Queries the ``ninja_workflow_runs`` KV Store collection and returns up to
    50 most-recent entries sorted by ``started_at`` descending (D-17).
    Returns ``[]`` on error so the UI degrades gracefully.
    """
    settings = get_settings()
    kv_url = (
        f"https://{settings.splunk.host}:{settings.splunk.rest_port}"
        f"/servicesNS/nobody/Splunk_Ninja/storage/collections/data/ninja_workflow_runs"
    )
    try:
        async with httpx.AsyncClient(verify=False) as client:
            resp = await client.get(
                kv_url,
                auth=(settings.splunk.username, settings.splunk.password),
                params={
                    "output_mode": "json",
                    "sort": "started_at",
                    "sort_dir": "desc",
                    "count": "50",
                },
                timeout=10.0,
            )
            if resp.status_code != 200:
                return []
            data = resp.json()
            # KV Store returns array directly (not wrapped in entry/content)
            if isinstance(data, list):
                return data
            # Handle wrapped response format
            if isinstance(data, dict) and "entry" in data:
                return [e.get("content", {}) for e in data["entry"]]
            return []
    except Exception:
        return []


@ui_router.get("/builds", dependencies=[Depends(_verify_ui_token)])
async def get_builds(request: Request, include_deleted: bool = False) -> list[dict]:
    """Return all dashboards reachable on disk + in KV + in the Splunk view registry.

    **LIFE-08 source-of-truth inversion:** KV Store + filesystem (ninja-owned) are
    the PRIMARY sources; the Splunk view registry is a READ-ONLY merge fallback for
    legacy views deployed via `sudo cp`, `/dash:studio:deploy`, or hand-authored XML.

    **LIFE-03 per-row source tagging:** every response row carries a `source` field
    with value in `{"kv", "filesystem", "registry"}` so the UI filter toggle in
    Plan 49-02 can hide/show registry-only rows client-side.

    **PITFALLS.md §Pitfall 2:** NEVER server-side drop — every view currently
    reachable on disk remains in the response regardless of whether it has a KV
    record. Only the `_BUILTIN` set (genuine Splunk infra views) is filtered from
    the registry block.

    **PITFALLS.md §Pitfall 4:** Splunk's view `updated` timestamp is the last
    `_reload` mtime, NOT a creation date. Registry-only rows (no KV record) MUST
    render `created_at: None`; the UI displays `—` for nulls.

    **Phase 47 guard:** the in-memory backfill of `created_at`/`updated_at` from
    `timestamp` for legacy KV records is preserved verbatim so the UI shows stable
    first-seen dates immediately (persistence happens on next `save_build` POST).

    Returns [] on error so the UI degrades gracefully.
    """
    import pathlib
    import re

    settings = get_settings()
    base = f"https://{settings.splunk.host}:{settings.splunk.rest_port}"
    auth = (settings.splunk.username, settings.splunk.password)

    kv_records_raw: list[dict] = []   # raw KV Store records as fetched
    registry_views: list[dict] = []   # raw registry entries as fetched (post _BUILTIN filter)

    async with httpx.AsyncClient(verify=False) as client:
        # ── Fetch KV Store records (primary ninja-owned source) ──────────────
        try:
            kv_url = f"{base}/servicesNS/nobody/Splunk_Ninja/storage/collections/data/ninja_dashboard_builds"
            resp = await client.get(
                kv_url, auth=auth,
                params={"output_mode": "json", "count": "500"},
                timeout=10.0,
            )
            if resp.status_code == 200:
                data = resp.json()
                records = data if isinstance(data, list) else []
                for r in records:
                    # ── Soft-delete filter ──
                    # Rows with a `deleted_at` marker are hidden from the default
                    # response so the UI builds list reflects only active dashboards.
                    # The record survives in KV so cost/usage aggregations still see
                    # historical builds. Pass `?include_deleted=true` to surface them
                    # (e.g. for stats endpoints).
                    if not include_deleted and r.get("deleted_at"):
                        continue

                    # ── In-memory backfill (Pitfall 3 recovery strategy) ──
                    # Legacy records may have `timestamp` but no `created_at`.
                    # Populate `created_at` from `timestamp` so the UI renders a stable
                    # first-seen date immediately. Non-destructive — no write to KV here;
                    # the next POST through save_build carries the value forward.
                    if not r.get("created_at"):
                        r["created_at"] = r.get("timestamp", "")
                    if not r.get("updated_at"):
                        r["updated_at"] = r.get("timestamp", "")
                    kv_records_raw.append(r)
        except Exception:
            pass

        # ── Fetch Splunk view registry (read-only merge fallback) ────────────
        try:
            resp = await client.get(
                f"{base}/servicesNS/nobody/Splunk_Ninja/data/ui/views",
                auth=auth,
                params={
                    "output_mode": "json",
                    "count": "200",
                    "search": "isDashboard=1 AND isVisible=1",
                },
                timeout=10.0,
            )
            if resp.status_code == 200:
                data = resp.json()
                # Built-in views to exclude (Splunk infrastructure, not user dashboards).
                # NOTE: `control_plane` is INTENTIONALLY NOT in this set — it is a real
                # user dashboard (ROADMAP SC 1 regression guard for legacy-view visibility).
                _BUILTIN = {
                    "_admin", "alert", "alerts", "analysis_workspace",
                    "analytics_workspace", "charting", "configuration",
                    "dashboard", "dashboards",
                    "data_model_editor", "data_model_explorer",
                    "data_model_manager", "data_models", "dataset",
                    "datasets", "dm-home", "field_extractor",
                    "flashtimeline", "inputs", "job_management",
                    "job_manager", "mod_setup", "pivot", "report",
                    "report_builder_define_data", "report_builder_display",
                    "report_builder_format_report", "report_builder_print",
                    "reports", "search", "show_source", "status",
                    "splunk_archiver_dashboard", "tab_apm_dashboard",
                    "tab_app_inspect_monitor", "tab_home", "tab_main_flow",
                    "tab_modular_alert", "table", "triggered_alerts",
                    "scheduled_export_dashboard",
                }
                for entry in data.get("entry", []):
                    name = entry.get("name", "")
                    content = entry.get("content", {})
                    updated = entry.get("updated", "")
                    root_node = content.get("rootNode", "")
                    if root_node != "dashboard" or name in _BUILTIN:
                        continue
                    registry_views.append({
                        "name": name,
                        "updated": updated,
                        "label": content.get("label", name),
                    })
        except Exception:
            pass

    # ── LIFE-03 / LIFE-08 source determination: kv > filesystem > registry ──
    # Build the view_name keyspace across all three sources, resolving priority
    # kv > filesystem > registry. Every row is tagged with a `source` value so
    # the UI can filter client-side (Plan 49-02). PITFALLS.md §Pitfall 2:
    # registry rows are NEVER server-side-dropped — the client toggles visibility.

    manager: WorkflowSessionManager = request.app.state.session_manager
    project_root = pathlib.Path(manager._project_root)
    projects_dir = project_root / "projects"

    splunk_view_names = {v["name"] for v in registry_views}

    seen_view_names: set[str] = set()
    results: list[dict] = []

    # ── Step A: KV Store as primary (source="kv") ──────────────────────────────
    # Every KV record is a ninja-built dashboard. Its view_name is derived from
    # the file_path stem — matches frontend lib/splunk.ts:parseDashboardPath.
    # Deduplicate by view_name; when two KV records alias the same view_name,
    # keep the one with the latest timestamp so the newest identity wins.
    kv_by_view: dict[str, dict] = {}
    for kv_record in kv_records_raw:
        fp = kv_record.get("file_path", "") or ""
        view_name = pathlib.Path(fp).stem if fp else (kv_record.get("hash_id", "") or "")
        if not view_name:
            continue
        prior = kv_by_view.get(view_name)
        if not prior or kv_record.get("timestamp", "") > prior.get("timestamp", ""):
            kv_by_view[view_name] = kv_record

    for view_name, kv in kv_by_view.items():
        if view_name in seen_view_names:
            continue
        seen_view_names.add(view_name)

        parts = view_name.split("--")
        fallback_theme = parts[1] if len(parts) >= 2 else ""
        fallback_version = "1"
        if len(parts) >= 3:
            v_match = re.match(r"v(\d+)", parts[2])
            if v_match:
                fallback_version = v_match.group(1)

        fallback_project = ""
        fp = kv.get("file_path", "") or ""
        fp_parts = fp.split("/") if fp else []
        if "projects" in fp_parts:
            idx = fp_parts.index("projects")
            if idx + 1 < len(fp_parts):
                fallback_project = fp_parts[idx + 1]

        results.append({
            "dashboard_name": parts[0] if parts else view_name,
            "view_name": view_name,
            "version": kv.get("version", fallback_version),
            "theme": kv.get("theme", fallback_theme),
            "timestamp": kv.get("timestamp", ""),
            # LIFE-01 / LIFE-02: distinct created_at and updated_at fields.
            # KV rows: populated (with in-memory backfill from `timestamp` when legacy).
            "created_at": kv.get("created_at") or None,
            "updated_at": kv.get("updated_at") or None,
            "project": kv.get("project") or fallback_project,
            "prompt_summary": kv.get("prompt_summary", ""),
            "final_prompt": kv.get("final_prompt", ""),
            "file_path": fp,
            "splunk_app_target": kv.get("splunk_app_target", "Splunk_Ninja"),
            "splunk_url": f"/en-US/app/Splunk_Ninja/{view_name}",
            "input_tokens": kv.get("input_tokens"),
            "output_tokens": kv.get("output_tokens"),
            "cost_usd": kv.get("cost_usd"),
            "duration_ms": kv.get("duration_ms"),
            "model": kv.get("model"),
            "hash_id": kv.get("hash_id", ""),
            "needs_deploy": view_name not in splunk_view_names,
            "source": "kv",   # ← LIFE-03
        })

    # ── Step B: Filesystem as secondary (source="filesystem") ──────────────────
    # Catches ninja-built dashboards whose JSON file exists under projects/*/dashboards/
    # but whose POST to save_build failed (network error, KV down, etc.). created_at
    # is null — on next successful save_build the row is promoted to source="kv".
    if projects_dir.is_dir():
        for proj_child in sorted(projects_dir.iterdir()):
            dash_dir = proj_child / "dashboards"
            if not dash_dir.is_dir():
                continue
            for json_file in sorted(dash_dir.glob("*.json")):
                stem = json_file.stem
                if stem in seen_view_names:
                    continue
                seen_view_names.add(stem)

                parts = stem.split("--")
                fs_theme = parts[1] if len(parts) >= 2 else ""
                fs_version = "1"
                if len(parts) >= 3:
                    v_match = re.match(r"v(\d+)", parts[2])
                    if v_match:
                        fs_version = v_match.group(1)

                results.append({
                    "dashboard_name": parts[0] if parts else stem,
                    "view_name": stem,
                    "version": fs_version,
                    "theme": fs_theme,
                    "timestamp": "",
                    # LIFE-03 + Pitfall 4: no KV record → created_at/updated_at are null.
                    # Do NOT fall back to file mtime or view.updated — UI renders "—".
                    "created_at": None,
                    "updated_at": None,
                    "project": proj_child.name,
                    "prompt_summary": "",
                    "final_prompt": "",
                    "file_path": f"projects/{proj_child.name}/dashboards/{json_file.name}",
                    "splunk_app_target": "Splunk_Ninja",
                    "splunk_url": f"/en-US/app/Splunk_Ninja/{stem}",
                    "input_tokens": None,
                    "output_tokens": None,
                    "cost_usd": None,
                    "duration_ms": None,
                    "model": None,
                    "hash_id": "",
                    "needs_deploy": stem not in splunk_view_names,
                    "source": "filesystem",   # ← LIFE-03
                })

    # ── Step C: Splunk view registry as read-only fallback (source="registry") ──
    # Legacy views deployed via sudo cp, /dash:studio:deploy, or manually-authored XML.
    # PITFALLS.md §Pitfall 2: these MUST remain visible in the response. UI client-side
    # filter hides them by default (Plan 49-02). The ONLY valid skip in this loop is
    # the seen_view_names dedup (higher-priority source already emitted the row).
    for view in registry_views:
        name = view["name"]
        if name in seen_view_names:
            continue
        seen_view_names.add(name)

        parts = name.split("--")
        reg_theme = parts[1] if len(parts) >= 2 else ""
        reg_version = "1"
        if len(parts) >= 3:
            v_match = re.match(r"v(\d+)", parts[2])
            if v_match:
                reg_version = v_match.group(1)

        results.append({
            "dashboard_name": parts[0] if parts else name,
            "view_name": name,
            "version": reg_version,
            "theme": reg_theme,
            # Do NOT use view.get("updated") — that's Splunk's _reload mtime (Pitfall 4)
            "timestamp": "",
            # LIFE-03 + Pitfall 4: registry-only row has no KV record. created_at MUST
            # be null. The UI renders "—" for null (Plan 49-02). NEVER substitute
            # view.updated as a creation date.
            "created_at": None,
            "updated_at": None,
            "project": "",
            "prompt_summary": "",
            "final_prompt": "",
            "file_path": "",
            "splunk_app_target": "Splunk_Ninja",
            "splunk_url": f"/en-US/app/Splunk_Ninja/{name}",
            "input_tokens": None,
            "output_tokens": None,
            "cost_usd": None,
            "duration_ms": None,
            "model": None,
            "hash_id": "",
            "needs_deploy": False,
            "source": "registry",   # ← LIFE-03
        })

    # Sort by created_at (LIFE-01) with timestamp as fallback for legacy rows; registry
    # rows (created_at=None, timestamp="") sort to the end deterministically.
    results.sort(
        key=lambda r: (r.get("created_at") or r.get("timestamp") or ""),
        reverse=True,
    )
    return results


@ui_router.post("/builds", dependencies=[Depends(_verify_ui_token)])
async def save_build(body: BuildRecord, request: Request) -> dict:
    """Save a dashboard build record to KV Store with read-modify-write guard (LIFE-01, LIFE-02).

    Uses hash_id as the _key for idempotent upserts. On every write:
      - Pre-write GET by _key to discover an existing record.
      - created_at is PRESERVED from the existing record on UPDATE path
        (Pitfall 3 mitigation — KV upsert is full-replace; without this guard
        the frontend's fresh ISO timestamp would overwrite the first-seen date).
      - updated_at is BUMPED on every write (INSERT and UPDATE paths).
      - Legacy records lacking created_at are backfilled from existing timestamp
        (non-destructive in-band migration — matches the one-shot on-read backfill
        in get_builds so UI shows stable dates immediately).

    Returns the saved record on success with a `path` hint ("insert" or "update"),
    500 on KV Store error.
    """
    from datetime import datetime, timezone
    import logging

    logger = logging.getLogger("ninja.ui.router")

    settings = get_settings()
    collection_url = (
        f"https://{settings.splunk.host}:{settings.splunk.rest_port}"
        f"/servicesNS/nobody/Splunk_Ninja/storage/collections/data/ninja_dashboard_builds"
    )
    record_url = f"{collection_url}/{body.hash_id}"
    auth = (settings.splunk.username, settings.splunk.password)

    now_iso = datetime.now(timezone.utc).isoformat()

    try:
        async with httpx.AsyncClient(verify=False) as client:
            # ── Step 1: pre-write GET to discover existing record (Pitfall 3 guard) ──
            existing: dict = {}
            path_hint = "insert"
            try:
                get_resp = await client.get(
                    record_url,
                    auth=auth,
                    params={"output_mode": "json"},
                    timeout=10.0,
                )
                if get_resp.status_code == 200:
                    parsed = get_resp.json()
                    # KV Store returns a single record dict on per-_key GET
                    existing = parsed if isinstance(parsed, dict) else {}
                    path_hint = "update"
                elif get_resp.status_code == 404:
                    # Record does not exist — INSERT path
                    existing = {}
                    path_hint = "insert"
                else:
                    # Unexpected status — fail closed (preserve body values, log warn)
                    logger.warning(
                        "save_build pre-write GET returned %s for hash_id=%s; "
                        "proceeding with body values (created_at preservation best-effort)",
                        get_resp.status_code, body.hash_id,
                    )
                    existing = {}
            except Exception as get_exc:
                # Network error on GET — fail closed (log, do not raise; preserve body)
                logger.warning(
                    "save_build pre-write GET failed for hash_id=%s: %s; "
                    "proceeding with body values (created_at preservation best-effort)",
                    body.hash_id, get_exc,
                )
                existing = {}

            # ── Step 1b: LIFE-05 identity-collision check ──
            # hash_id is content-addressed (sha256(name|theme|project)[0:8] in session.py
            # _generate_build_hash). Same hash_id MUST mean same identity triple. If
            # the existing record's (dashboard_name, theme, project) differs from the
            # incoming body, this is an 8-char SHA256 collision — birthday-bound ~65k
            # (PITFALLS.md §Pitfall 1). Reject with 409 rather than silently overwrite
            # the earlier record's history.
            #
            # Coerce empty project → "default" on both sides so legacy records without
            # a project field compare cleanly (matches _generate_build_hash coercion).
            if path_hint == "update" and existing:
                existing_triple = (
                    (existing.get("dashboard_name") or "").strip(),
                    (existing.get("theme") or "").strip(),
                    (existing.get("project") or "default").strip(),
                )
                incoming_triple = (
                    body.dashboard_name.strip(),
                    body.theme.strip(),
                    (body.project or "default").strip(),
                )
                if existing_triple != incoming_triple:
                    logger.warning(
                        "save_build identity-collision REJECTED (LIFE-05): hash_id=%s "
                        "existing=(%s, %s, %s) incoming=(%s, %s, %s) — this is an "
                        "8-char SHA256 collision (PITFALLS.md §Pitfall 1); rename the "
                        "incoming dashboard or widen hash to 12 chars.",
                        body.hash_id,
                        existing_triple[0], existing_triple[1], existing_triple[2],
                        incoming_triple[0], incoming_triple[1], incoming_triple[2],
                    )
                    raise HTTPException(
                        status_code=409,
                        detail={
                            "error": "hash_id_identity_mismatch",
                            "message": (
                                f"Hash {body.hash_id!r} already exists in KV Store "
                                f"bound to a different dashboard identity. This is an "
                                f"8-char SHA256 collision; rename the new dashboard."
                            ),
                            "hash_id": body.hash_id,
                            "existing": {
                                "dashboard_name": existing_triple[0],
                                "theme": existing_triple[1],
                                "project": existing_triple[2],
                            },
                            "incoming": {
                                "dashboard_name": incoming_triple[0],
                                "theme": incoming_triple[1],
                                "project": incoming_triple[2],
                            },
                        },
                    )

            # ── Step 2: compute created_at (preserve earliest known value) ──
            # Priority: existing.created_at > existing.timestamp (legacy migration)
            #        > body.created_at > body.timestamp > server clock
            existing_created = existing.get("created_at") or existing.get("timestamp") or ""
            body_created = body.created_at or body.timestamp or ""
            resolved_created_at = existing_created or body_created or now_iso

            # ── Step 3: compute updated_at (always bumped) ──
            resolved_updated_at = body.updated_at or body.timestamp or now_iso

            # ── Step 4: build merged record and POST (upsert) ──
            # Splunk KV Store upsert semantics: POST /<collection> is INSERT-only
            # (409 if _key exists); POST /<collection>/<_key> is UPDATE. Route
            # based on path_hint so rebuilds land on the UPDATE path.
            merged = {
                "_key": body.hash_id,
                **body.model_dump(),
                "created_at": resolved_created_at,
                "updated_at": resolved_updated_at,
            }

            write_url = record_url if path_hint == "update" else collection_url
            post_resp = await client.post(
                write_url,
                auth=auth,
                json=merged,
                headers={"Content-Type": "application/json"},
                timeout=10.0,
            )
            if post_resp.status_code not in (200, 201):
                raise HTTPException(
                    status_code=500,
                    detail=f"KV Store write failed: {post_resp.status_code} {post_resp.text[:200]}",
                )
            return {
                "status": "saved",
                "hash_id": body.hash_id,
                "path": path_hint,
                "created_at": resolved_created_at,
                "updated_at": resolved_updated_at,
            }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"KV Store write failed: {exc}",
        ) from exc



@ui_router.delete("/builds/{hash_id}", dependencies=[Depends(_verify_ui_token)])
async def delete_build(hash_id: str, request: Request) -> dict:
    """Soft-delete a dashboard build (LIFE-09).

    Removes the deployed Splunk view + both source files from
    ``projects/<project>/dashboards/`` and marks the KV Store record with a
    ``deleted_at`` timestamp. The KV record itself is preserved so historical
    cost/usage/duration data remains available for stats aggregations
    (pass ``?include_deleted=true`` to ``GET /ui/builds`` to see them).

    Rebuilding the same ``(dashboard_name, theme, project)`` identity produces
    the same content-addressed ``hash_id`` (Phase 48), and ``save_build``
    POSTs a new record without the ``deleted_at`` field — so rebuilds
    automatically undelete.

    **Removes:**
      - Splunk view via ``DELETE /data/ui/views/<view_name>`` + ``_reload``
      - ``projects/<project>/dashboards/<view_name>.json`` (if present)
      - ``projects/<project>/dashboards/<view_name>.xml`` (if present)

    **Preserves:**
      - KV Store record (adds ``deleted_at`` marker, leaves all other fields)
      - Project directory itself (only the two source files are removed)
      - Any other builds in the same project

    Returns ``200`` with a breakdown of what was removed, even if some
    artifacts were already missing (idempotent). Returns ``404`` if the
    ``hash_id`` has no KV record. Returns ``500`` on KV write failure.
    """
    from datetime import datetime, timezone
    import logging
    import pathlib

    logger = logging.getLogger("ninja.ui.router")

    settings = get_settings()
    collection_url = (
        f"https://{settings.splunk.host}:{settings.splunk.rest_port}"
        f"/servicesNS/nobody/Splunk_Ninja/storage/collections/data/ninja_dashboard_builds"
    )
    record_url = f"{collection_url}/{hash_id}"
    views_base = (
        f"https://{settings.splunk.host}:{settings.splunk.rest_port}"
        f"/servicesNS/nobody/Splunk_Ninja/data/ui/views"
    )
    auth = (settings.splunk.username, settings.splunk.password)
    now_iso = datetime.now(timezone.utc).isoformat()

    removed = {"splunk_view": False, "json": False, "xml": False, "already_deleted": False}

    try:
        async with httpx.AsyncClient(verify=False) as client:
            # ── Step 1: load the KV record ──
            try:
                get_resp = await client.get(
                    record_url, auth=auth,
                    params={"output_mode": "json"}, timeout=10.0,
                )
            except Exception as exc:
                raise HTTPException(
                    status_code=500,
                    detail=f"KV Store read failed: {exc}",
                ) from exc

            if get_resp.status_code == 404:
                raise HTTPException(
                    status_code=404,
                    detail={"error": "build_not_found", "hash_id": hash_id},
                )
            if get_resp.status_code != 200:
                raise HTTPException(
                    status_code=500,
                    detail=(
                        f"KV Store read returned {get_resp.status_code}: "
                        f"{get_resp.text[:200]}"
                    ),
                )

            existing = get_resp.json() if isinstance(get_resp.json(), dict) else {}
            if existing.get("deleted_at"):
                # Already soft-deleted — idempotent no-op
                removed["already_deleted"] = True
                return {
                    "status": "deleted",
                    "hash_id": hash_id,
                    "deleted_at": existing["deleted_at"],
                    "removed": removed,
                    "note": "already soft-deleted; no side effects re-applied",
                }

            file_path = existing.get("file_path", "") or ""
            view_name = pathlib.Path(file_path).stem if file_path else ""

            # ── Step 2: delete Splunk view (best-effort, never blocks) ──
            if view_name:
                try:
                    del_resp = await client.delete(
                        f"{views_base}/{view_name}",
                        auth=auth, timeout=10.0,
                    )
                    removed["splunk_view"] = del_resp.status_code in (200, 201)
                    # Trigger reload so Splunk registry drops the entry immediately
                    try:
                        await client.post(f"{views_base}/_reload", auth=auth, timeout=10.0)
                    except Exception:
                        pass
                except Exception as exc:
                    logger.warning(
                        "delete_build: Splunk view DELETE failed for %s: %s",
                        view_name, exc,
                    )

            # ── Step 3: remove filesystem files (best-effort) ──
            manager = request.app.state.session_manager
            project_root = pathlib.Path(manager._project_root).resolve()

            if file_path:
                # Resolve JSON path and assert it stays inside projects/ for safety
                json_path = (project_root / file_path).resolve()
                projects_root = (project_root / "projects").resolve()
                if (
                    json_path.is_relative_to(projects_root)
                    and json_path.suffix == ".json"
                    and json_path.exists()
                ):
                    try:
                        json_path.unlink()
                        removed["json"] = True
                    except Exception as exc:
                        logger.warning(
                            "delete_build: JSON unlink failed for %s: %s",
                            json_path, exc,
                        )
                # XML sibling (same stem)
                xml_path = json_path.with_suffix(".xml")
                if (
                    xml_path.is_relative_to(projects_root)
                    and xml_path.exists()
                ):
                    try:
                        xml_path.unlink()
                        removed["xml"] = True
                    except Exception as exc:
                        logger.warning(
                            "delete_build: XML unlink failed for %s: %s",
                            xml_path, exc,
                        )

            # ── Step 4: mark KV record as soft-deleted (UPDATE path) ──
            merged = {**existing, "deleted_at": now_iso}
            # _key is required on POST to collection; keep it explicit.
            merged.setdefault("_key", hash_id)
            write_resp = await client.post(
                record_url,
                auth=auth,
                json=merged,
                headers={"Content-Type": "application/json"},
                timeout=10.0,
            )
            if write_resp.status_code not in (200, 201):
                raise HTTPException(
                    status_code=500,
                    detail=(
                        f"KV Store write failed: {write_resp.status_code} "
                        f"{write_resp.text[:200]}"
                    ),
                )

            return {
                "status": "deleted",
                "hash_id": hash_id,
                "deleted_at": now_iso,
                "removed": removed,
            }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"delete_build failed: {exc}",
        ) from exc



@ui_router.post("/projects", dependencies=[Depends(_verify_ui_token)])
async def create_project(body: CreateProjectRequest, request: Request) -> dict:
    """Create a new project workspace on the gateway host (PROJ-01).

    Scaffolds the four canonical subdirectories under
    ``<project_root>/projects/<name>/``::

        dashboards/   themes/   lookups/   plans/

    All four directories exist on disk **before** this function returns 200.

    **Name validation (PITFALLS.md §Pitfall 8)**: rejects any input that does
    not match the regex ``^[a-z][a-z0-9-]{0,99}$`` with HTTP 400 — kebab-case
    only, starts with a letter, max 100 chars. NEVER 500, NEVER silent mkdir
    outside the projects root. Adversarial inputs enumerated by ROADMAP SC 4
    (``../foo``, ``/etc/passwd``, ``foo/../bar``, ``""``, ``"a" * 1000``,
    ``foo$bar``, ``foo bar``, ``Foo``) all return HTTP 400.

    **Path-traversal defense in depth**: after the regex gate, the resolved
    target path is checked with
    ``Path.resolve().is_relative_to(<projects_root>.resolve())`` before any
    mkdir call, so even if a regex bypass is discovered, the file system escape
    is still blocked (belt-and-suspenders per PITFALLS.md §Pitfall 8 —
    ``startswith`` on strings is defeatable by symlinks and shared prefixes;
    ``Path.resolve().is_relative_to()`` canonicalizes first, then checks true
    ancestry).

    **409 collision**: if ``projects/<name>/`` already exists AND is non-empty,
    returns 409 to avoid quietly merging into an existing workspace. An empty
    leftover directory from a prior failed attempt is safe to reuse (200).

    **mode=0o775**: the default umask (often 0o022) gives 0755, which blocks
    the group write that subsequent builds may need. Explicit mode makes the
    behavior deterministic.

    Raises:
        400: name fails regex validation or resolves outside projects root.
        409: target directory already exists with at least one child.
        500: filesystem mkdir or post-mkdir verification failed.
    """
    import pathlib
    import re

    # ── Step 1: strict name regex (belt) ──
    # ^[a-z][a-z0-9-]{0,99}$ — start with lowercase letter, allow lowercase
    # letters/digits/hyphens, total length 1-100. Rejects: `..`, `/etc/passwd`,
    # `foo/../bar`, ``, `"a" * 1000`, `foo$bar`, `foo bar`, `Foo` (uppercase).
    if not re.fullmatch(r"^[a-z][a-z0-9-]{0,99}$", body.name):
        raise HTTPException(
            status_code=400,
            detail={
                "error": "invalid_project_name",
                "message": (
                    f"Project name must match ^[a-z][a-z0-9-]{{0,99}}$ "
                    f"(lowercase-kebab, starts with a letter, max 100 chars). "
                    f"Received: {body.name!r}"
                ),
            },
        )

    # ── Step 2: resolve target and verify ancestry (suspenders) ──
    # Even if the regex is ever bypassed, `.resolve().is_relative_to()` stops
    # the mkdir from landing outside the projects root.
    manager: WorkflowSessionManager = request.app.state.session_manager
    project_root = pathlib.Path(manager._project_root).resolve()
    projects_root = (project_root / "projects").resolve()
    target = (projects_root / body.name).resolve()

    if not target.is_relative_to(projects_root):
        raise HTTPException(
            status_code=400,
            detail={
                "error": "path_escape",
                "message": f"Resolved target escapes projects root: {target!s}",
            },
        )

    # ── Step 3: 409 on existing non-empty directory ──
    if target.exists():
        try:
            has_children = any(target.iterdir())
        except OSError:
            has_children = True  # fail closed — treat unreadable dir as occupied
        if has_children:
            raise HTTPException(
                status_code=409,
                detail={
                    "error": "project_exists",
                    "message": (
                        f"Project {body.name!r} already exists with content at "
                        f"{target!s}; refusing to merge into an existing workspace."
                    ),
                    "name": body.name,
                },
            )

    # ── Step 4: create the four canonical subdirs ──
    # mkdir(parents=True, exist_ok=True) is safe here: we've already gated on
    # ancestry + 409. mode=0o775 so the gateway user can write and group-read.
    subdirs = ("dashboards", "themes", "lookups", "plans")
    try:
        for sub in subdirs:
            (target / sub).mkdir(parents=True, exist_ok=True, mode=0o775)
    except OSError as exc:
        # Genuine filesystem failure — 500 is correct here (not validation).
        raise HTTPException(
            status_code=500,
            detail=f"mkdir failed for {target!s}: {exc}",
        ) from exc

    # ── Step 5: verify all four exist before returning 200 ──
    missing = [s for s in subdirs if not (target / s).is_dir()]
    if missing:
        raise HTTPException(
            status_code=500,
            detail=f"post-mkdir verification failed; missing subdirs: {missing}",
        )

    return {
        "status": "created",
        "name": body.name,
        "path": str(target),
        "subdirs": list(subdirs),
    }


@ui_router.post("/interview", dependencies=[Depends(_verify_ui_token)])
async def interview(body: InterviewRequest) -> InterviewResponse:
    """Run a single-turn AI interview to refine a dashboard prompt (INT-01).

    Runs through the Claude Agent SDK (subscription auth, same as the build
    pipeline) — no ANTHROPIC_API_KEY required. System prompt enforces a hard
    cap of 4 questions (INT-03).
    """
    return await run_interview_call(body)

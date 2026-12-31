"""
UI APIRouter — gateway endpoints for the Splunk Ninja React UI.

Runs (start, stream, answer, cancel, resume, save) follow the contract in
agent-gateway/EVENTS.md. The rest serves the forms: commands, agents, themes,
context, projects, the interview, and writing imported dashboards to disk.

Auth: mirrors the verify_token pattern from main.py without importing from it
(avoids circular imports). When GATEWAY_TOKEN is unset, auth is disabled (dev mode).
"""

from __future__ import annotations

import hmac
import json
import time

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel
from starlette.responses import StreamingResponse

from src.config import get_settings
from src.pipeline.events import format_sse
from src.ui.interview import InterviewRequest, InterviewResponse, run_interview_call
from src.ui.session import manager_of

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
    if not hmac.compare_digest(token.encode(), settings.gateway.token.encode()):
        raise HTTPException(status_code=403, detail="Invalid bearer token")


# ── Request / Response models ────────────────────────────────────────────────

class RunRequest(BaseModel):
    """Body for POST /ui/run — start a new workflow session."""

    command: str    # e.g. "dash:studio:create"
    arguments: str  # raw argument string typed by the user
    splunk_user: str = ""   # D-36: Splunk user identity for audit trail


class AnswerRequest(BaseModel):
    """Body for POST /ui/answer/{run_id}. ``answers`` maps each question's text to its answer."""

    question_id: str
    answers: dict[str, str]


class SaveClaim(BaseModel):
    """Body for POST /ui/runs/{run_id}/save-claim."""

    client_id: str


class SaveResult(BaseModel):
    """Body for POST /ui/runs/{run_id}/save-result: what the browser confirmed in Splunk."""

    client_id: str
    ok: bool
    view_saved: bool
    record_saved: bool
    url: str | None = None
    error: str | None = None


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


class MaterializeRequest(BaseModel):
    """Body for POST /ui/builds/materialize — write JSON/XML to disk."""

    project: str       # ninja project under projects/
    view_stem: str     # filename stem, e.g. "my-dash--imported--b1--abc12345"
    json: str = ""     # JSON definition (pretty or compact); written as <stem>.json
    xml: str = ""      # full XML envelope; written as <stem>.xml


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


@ui_router.get("/ready", dependencies=[Depends(_verify_ui_token)])
async def ui_ready(request: Request) -> dict:
    """Report whether builds can run: KV Store, Splunk, log delivery, Claude sign-in."""
    return await request.app.state.readiness.report()


@ui_router.get("/config", dependencies=[Depends(_verify_ui_token)])
async def ui_config(request: Request) -> dict:
    """Return UI configuration summary (authenticated — GW-02).

    Reports how many commands and agents were loaded from the introspection
    cache at startup, and whether a session is currently active.
    """
    return {
        "commands_loaded": len(request.app.state.commands),
        "agents_loaded": len(request.app.state.agents),
        "active_session": manager_of(request).building() is not None,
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

    themes_dir = pathlib.Path(manager_of(request).project_root) / "themes"
    result = []
    for f in sorted(themes_dir.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            result.append({**data, "id": f.stem})  # what commands take as --theme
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

    project_root = pathlib.Path(manager_of(request).project_root)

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
    """Start a run. 400 for an unknown command, 409 while one is going, 503 when not ready."""
    known = {cmd["name"] for cmd in request.app.state.commands}
    if body.command not in known:
        raise HTTPException(400, f"Unknown command: {body.command!r}. Available: {sorted(known)}")
    await _require_ready(request)
    return _started(await manager_of(request).start(body.command, body.arguments, body.splunk_user))


async def _require_ready(request: Request) -> None:
    report = await request.app.state.readiness.report()
    if not report["ready"]:
        raise HTTPException(503, {"error": "not_ready", "checks": report["checks"]})


def _started(log) -> dict:
    # session_id is the older name of run_id, kept for existing clients.
    return {"run_id": log.run_id, "session_id": log.run_id, "status": "running"}


@ui_router.get("/stream/{run_id}")
async def stream_run(
    run_id: str,
    request: Request,
    after: int = Query(0, ge=0),
    token: str | None = Query(None),
    authorization: str | None = Header(None),
    last_event_id: str | None = Header(None, alias="Last-Event-ID"),
) -> StreamingResponse:
    """Replay a run's events and follow it live.

    A browser's EventSource cannot send headers, so the token may come as ``?token=``.
    On a reconnect it sends ``Last-Event-ID`` by itself, which wins over ``after``.
    """
    await _verify_ui_token(authorization or (f"Bearer {token}" if token else None))
    log = manager_of(request).log(run_id)
    position = int(last_event_id) if last_event_id and last_event_id.isdigit() else after

    async def frames():
        yield ": stream-open\n\n"
        async for event in log.follow(position):
            yield format_sse(event)

    return StreamingResponse(
        frames(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


@ui_router.get("/runs", dependencies=[Depends(_verify_ui_token)])
async def list_runs(request: Request, limit: int = Query(20, ge=1, le=100)) -> dict:
    return {"runs": manager_of(request).recent(limit)}


@ui_router.get("/runs/active", dependencies=[Depends(_verify_ui_token)])
async def active_run(request: Request) -> dict:
    log = manager_of(request).active()
    return {"run": log.summary() if log else None}


@ui_router.get("/runs/{run_id}", dependencies=[Depends(_verify_ui_token)])
async def get_run(run_id: str, request: Request) -> dict:
    return manager_of(request).log(run_id).summary()


@ui_router.post("/runs/{run_id}/resume", dependencies=[Depends(_verify_ui_token)])
async def resume_run(run_id: str, request: Request) -> dict:
    await _require_ready(request)
    return _started(await manager_of(request).resume(run_id))


@ui_router.get("/runs/{run_id}/artifact", dependencies=[Depends(_verify_ui_token)])
async def get_artifact(run_id: str, request: Request) -> dict:
    return manager_of(request).artifact(run_id)


@ui_router.post("/runs/{run_id}/save-claim", dependencies=[Depends(_verify_ui_token)])
async def claim_save(run_id: str, body: SaveClaim, request: Request) -> dict:
    return {"granted": manager_of(request).claim_save(run_id, body.client_id)}


@ui_router.post("/runs/{run_id}/save-result", dependencies=[Depends(_verify_ui_token)])
async def save_result(run_id: str, body: SaveResult, request: Request) -> dict:
    result = body.model_dump(exclude={"client_id"})
    # A save counts only when both the view and its record were read back.
    result["ok"] = body.ok and body.view_saved and body.record_saved
    return {"status": manager_of(request).save_result(run_id, result)}


@ui_router.post("/answer/{run_id}", dependencies=[Depends(_verify_ui_token)])
async def answer_question(run_id: str, body: AnswerRequest, request: Request) -> dict:
    manager_of(request).answer(run_id, body.question_id, body.answers)
    return {"status": "answered"}


@ui_router.post("/cancel/{run_id}", dependencies=[Depends(_verify_ui_token)])
async def cancel_run(run_id: str, request: Request) -> dict:
    """Stop a run; answers once Claude has stopped."""
    summary = await manager_of(request).cancel(run_id)
    return {"status": summary["outcome"] or summary["status"]}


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
    project_root = pathlib.Path(manager_of(request).project_root).resolve()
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
async def interview(body: InterviewRequest, request: Request) -> InterviewResponse:
    """Run a single-turn AI interview to refine a dashboard prompt (INT-01).

    Runs through the Claude Agent SDK (subscription auth, same as the build
    pipeline) — no ANTHROPIC_API_KEY required. System prompt enforces a hard
    cap of 4 questions (INT-03).
    """
    return await run_interview_call(body, request.app.state.splunk)


@ui_router.post("/builds/materialize", dependencies=[Depends(_verify_ui_token)])
async def materialize_build(body: MaterializeRequest, request: Request) -> dict:
    """Write a build's JSON and/or XML to ``projects/<project>/dashboards/``.

    Used by client-side flows that create a deployed Splunk view but don't
    have a way to persist the source files on the gateway disk (fork,
    raw import). Path-traversal-safe: project name is regex-validated and
    the resolved target must live under <project_root>/projects/.
    """
    import pathlib
    import re as _re

    if not _re.fullmatch(r"^[a-z][a-z0-9-]{0,99}$", body.project):
        raise HTTPException(status_code=400, detail=f"invalid project name: {body.project!r}")
    if not _re.fullmatch(r"^[a-zA-Z0-9_.-]{1,200}$", body.view_stem):
        raise HTTPException(status_code=400, detail=f"invalid view_stem: {body.view_stem!r}")
    if not body.json and not body.xml:
        raise HTTPException(status_code=400, detail="provide at least one of json or xml")

    project_root = pathlib.Path(manager_of(request).project_root).resolve()
    projects_root = (project_root / "projects").resolve()
    target_dir = (projects_root / body.project / "dashboards").resolve()

    if not target_dir.is_relative_to(projects_root):
        raise HTTPException(status_code=400, detail="path escapes projects root")

    target_dir.mkdir(parents=True, exist_ok=True, mode=0o775)

    written: list[str] = []
    if body.json:
        json_path = target_dir / f"{body.view_stem}.json"
        json_path.write_text(body.json, encoding="utf-8")
        written.append(str(json_path.relative_to(project_root)))
    if body.xml:
        xml_path = target_dir / f"{body.view_stem}.xml"
        xml_path.write_text(body.xml, encoding="utf-8")
        written.append(str(xml_path.relative_to(project_root)))

    return {"status": "ok", "written": written}

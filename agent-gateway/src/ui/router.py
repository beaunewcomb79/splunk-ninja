"""
UI APIRouter — gateway endpoints for the Splunk Ninja React UI.

Provides:
  GET  /ui/health                    — public liveness probe (no auth required — GW-11)
  GET  /ui/config                    — authenticated config with loaded command/agent counts
  GET  /ui/commands                  — authenticated command catalog from introspection cache
  GET  /ui/agents                    — authenticated agent metadata from introspection cache
  GET  /ui/themes                    — authenticated theme catalog
  GET  /ui/context                   — authenticated contextual data for command forms
  POST /ui/run                       — start a new workflow session
  GET  /ui/stream/{session_id}       — SSE stream of workflow events (heartbeat every 15s)
  POST /ui/answer/{session_id}       — resume a paused session with a tool_use answer
  POST /ui/cancel/{session_id}       — cancel a running session with SIGTERM
  POST /ui/projects                  — create a new project workspace (scaffold dashboards/, themes/, lookups/, plans/)
  POST /ui/interview                 — run single-turn AI interview to refine dashboard prompt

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

    manager: WorkflowSessionManager = request.app.state.session_manager
    project_root = pathlib.Path(manager._project_root).resolve()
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

"""Unit tests for POST /ui/projects (PROJ-01, PITFALLS.md §Pitfall 8).

Covers the adversarial-name enumeration from ROADMAP Phase 51 Success
Criterion 4, the 409 collision path, the auth-rejection path, and the
success path including on-disk directory assertions.

Runs offline: uses a tmp_path fixture as the project_root so no real
``/opt/projects/...`` directory is touched. Stubs ``claude_agent_sdk`` with
MagicMock before importing ``src.ui.router`` — same pattern as
test_router_builds_source.py.
"""

from __future__ import annotations

import sys
from unittest.mock import MagicMock

import pytest

# ── Stub claude_agent_sdk so src.ui.session (pulled in by src.ui.router) loads ──
# This MUST happen before ``from src.ui import router``. Runtime uses the real SDK.
sys.modules.setdefault("claude_agent_sdk", MagicMock())

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from src.ui import router as ui_router_mod  # noqa: E402


# ── Fixture: FastAPI app wired with a tmp project_root ─────────────────────


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Build a FastAPI app with ui_router mounted and a tmp project_root.

    ``tmp_path`` is the synthetic project root. A ``projects/`` subdir is
    pre-created so the handler's ``projects_root`` resolves cleanly.
    Auth is disabled by stubbing ``get_settings`` to return a token of None.
    """
    (tmp_path / "projects").mkdir(parents=True, exist_ok=True)

    # Stub the session_manager so ``manager._project_root`` returns tmp_path
    session_manager = MagicMock()
    session_manager._project_root = str(tmp_path)

    app = FastAPI()
    app.state.session_manager = session_manager
    app.state.commands = []
    app.state.agents = []
    app.include_router(ui_router_mod.ui_router)

    # Disable auth by making gateway.token None (dev mode)
    stub_settings = MagicMock()
    stub_settings.gateway = MagicMock()
    stub_settings.gateway.token = None
    monkeypatch.setattr(ui_router_mod, "get_settings", lambda: stub_settings)

    return TestClient(app), tmp_path


# ── Success path ────────────────────────────────────────────────────────────


def test_post_ui_projects_creates_all_four_subdirs(client):
    """Valid name → 200, all four subdirs on disk before response."""
    tc, tmp_path = client
    resp = tc.post("/ui/projects", json={"name": "my-project"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "created"
    assert body["name"] == "my-project"
    assert set(body["subdirs"]) == {"dashboards", "themes", "lookups", "plans"}

    # On-disk assertion: all four subdirs MUST exist before the response resolved
    proj = tmp_path / "projects" / "my-project"
    for sub in ("dashboards", "themes", "lookups", "plans"):
        assert (proj / sub).is_dir(), f"{sub} not created"

    # Response path matches resolved on-disk path
    assert body["path"] == str(proj.resolve())


# ── Adversarial-name rejection (ROADMAP SC 4) ──────────────────────────────


@pytest.mark.parametrize(
    "bad_name",
    [
        "../foo",        # parent-dir escape
        "/etc/passwd",   # absolute path
        "foo/../bar",    # mid-string traversal
        "",              # empty string
        "a" * 1000,      # too long (> 100 chars)
        "foo$bar",       # special char
        "foo bar",       # space
        "Foo",           # uppercase
    ],
)
def test_post_ui_projects_rejects_adversarial_names(client, bad_name):
    """All 8 ROADMAP SC 4 adversarial names → HTTP 400 (never 500, never 422)."""
    tc, _ = client
    resp = tc.post("/ui/projects", json={"name": bad_name})
    assert resp.status_code == 400, (
        f"Expected 400 for {bad_name!r}, got {resp.status_code}: {resp.text}"
    )
    detail = resp.json()["detail"]
    # Both regex failure and ancestry failure are acceptable 400 paths —
    # belt-and-suspenders, either one MUST 400 (not 500, not 422).
    assert detail["error"] in {"invalid_project_name", "path_escape"}, detail


def test_post_ui_projects_rejects_all_adversarial_with_no_sideeffect(client):
    """After an adversarial rejection, no stray directories on disk."""
    tc, tmp_path = client
    resp = tc.post("/ui/projects", json={"name": "../evil"})
    assert resp.status_code == 400

    # projects/ dir pre-existed but MUST NOT contain anything named "evil" or "../evil"
    # anywhere within or outside the projects root.
    projects_root = tmp_path / "projects"
    assert list(projects_root.iterdir()) == [], "projects/ should still be empty"
    # And tmp_path's parent should not have a new "evil" directory either
    assert not (tmp_path.parent / "evil").exists()


# ── 409 collision path ────────────────────────────────────────────────────


def test_post_ui_projects_409_on_existing_nonempty_dir(client):
    """Existing non-empty project dir → HTTP 409, body never merged."""
    tc, tmp_path = client
    proj = tmp_path / "projects" / "already-here"
    (proj / "dashboards").mkdir(parents=True)
    # Non-empty: a sentinel file inside the target
    (proj / "dashboards" / "existing.json").write_text("{}")

    resp = tc.post("/ui/projects", json={"name": "already-here"})
    assert resp.status_code == 409, resp.text
    detail = resp.json()["detail"]
    assert detail["error"] == "project_exists"
    assert detail["name"] == "already-here"

    # Sentinel file MUST still be intact after the rejected request
    assert (proj / "dashboards" / "existing.json").read_text() == "{}"


def test_post_ui_projects_idempotent_on_empty_existing_dir(client):
    """Empty dir left over from a prior failed attempt is safe to reuse (200)."""
    tc, tmp_path = client
    proj = tmp_path / "projects" / "leftover"
    proj.mkdir(parents=True)  # empty

    resp = tc.post("/ui/projects", json={"name": "leftover"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "created"
    # All four subdirs should now exist inside the leftover dir
    for sub in ("dashboards", "themes", "lookups", "plans"):
        assert (proj / sub).is_dir(), f"{sub} not created in leftover dir"


# ── Auth rejection ────────────────────────────────────────────────────────


def test_post_ui_projects_rejects_unauthenticated(tmp_path, monkeypatch):
    """When GATEWAY_TOKEN is configured, requests without the header are 401.

    Also verifies wrong token → 403 and correct token → 200.
    Proves ``_verify_ui_token`` is wired in via ``Depends(...)``.
    """
    (tmp_path / "projects").mkdir(parents=True, exist_ok=True)
    session_manager = MagicMock()
    session_manager._project_root = str(tmp_path)

    app = FastAPI()
    app.state.session_manager = session_manager
    app.state.commands = []
    app.state.agents = []
    app.include_router(ui_router_mod.ui_router)

    stub_settings = MagicMock()
    stub_settings.gateway = MagicMock()
    stub_settings.gateway.token = "secret-token-xyz"  # auth enabled
    monkeypatch.setattr(ui_router_mod, "get_settings", lambda: stub_settings)

    tc = TestClient(app)

    # No Authorization header → 401
    resp = tc.post("/ui/projects", json={"name": "my-project-auth-test"})
    assert resp.status_code == 401, resp.text

    # Wrong token → 403
    resp = tc.post(
        "/ui/projects",
        json={"name": "my-project-auth-test"},
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert resp.status_code == 403, resp.text

    # Correct token → 200
    resp = tc.post(
        "/ui/projects",
        json={"name": "my-project-auth-test"},
        headers={"Authorization": "Bearer secret-token-xyz"},
    )
    assert resp.status_code == 200, resp.text


# ── Path-traversal defense-in-depth ───────────────────────────────────────


def test_post_ui_projects_path_escape_defense_in_depth(client, monkeypatch):
    """If the regex is ever bypassed, is_relative_to() MUST still catch the escape.

    Monkeypatches ``re.fullmatch`` globally to unconditionally return a truthy
    match, then sends a traversal name. The handler's second gate
    (``Path.resolve().is_relative_to(projects_root)``) must still reject with
    HTTP 400 and ``detail.error == "path_escape"``.

    Proves PITFALLS.md §Pitfall 8 belt-and-suspenders layering: the
    ``.resolve().is_relative_to()`` ancestry check is the authoritative guard,
    not just cosmetic validation on the regex.
    """
    import re as re_module

    tc, _ = client
    # Patch re.fullmatch in the actual re module — the handler does a lazy
    # ``import re`` which will get this patched copy from sys.modules.
    monkeypatch.setattr(
        re_module,
        "fullmatch",
        lambda pattern, string, flags=0: MagicMock(spec=re_module.Match, group=lambda *a: string),
    )

    # Name that WILL fail is_relative_to after resolve() — has `..` and `/`
    resp = tc.post("/ui/projects", json={"name": "../../etc/tmp"})
    assert resp.status_code == 400, resp.text
    detail = resp.json()["detail"]
    assert detail["error"] == "path_escape", detail

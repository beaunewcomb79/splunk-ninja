"""
Phase 50 / Plan 01 regression tests.

Locks in the push-only deploy contract (LIFE-07):

- Test 1: No POSTs to /data/ui/views from gateway cold-boot startup path.
- Test 2: Lookup-CSV deploy still runs from startup (via sudo cp subprocess calls).
- Test 3: No views /data/ui/views/_reload from startup; lookup-table-files /_reload DOES fire.
- Test 4: Static grep + AST scoping — session.py byte-for-byte unchanged (grep counts
          match HEAD baseline), and the startup helper's function body does NOT contain
          "/data/ui/views" (AST-scoped check).

Against HEAD (pre-Task-2), Tests 1, 3, 4 FAIL; Test 2 PASSES.
After Task 2 refactor, all four MUST pass (GREEN).

See:
  - .planning/phases/50-push-only-deploy/50-01-PLAN.md
  - .planning/phases/50-push-only-deploy/50-CONTEXT.md  (KEEP/REMOVE contract)
"""

from __future__ import annotations

import ast
import asyncio
import os
import pathlib
import sys
from dataclasses import dataclass, field
from types import ModuleType
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Env vars required by src.config.SplunkConfig — must be set BEFORE importing
# any module under src/ that pulls config at import time (src.main's
# module-level `_cors_origins = get_settings().gateway.cors_origins` is eager).
# ---------------------------------------------------------------------------

os.environ.setdefault("SPLUNK_PASSWORD", "test-password")
os.environ.setdefault("SPLUNK_HEC_TOKEN", "test-hec-token")
os.environ.setdefault("ANTHROPIC_API_KEY", "test-anthropic-key")


# ---------------------------------------------------------------------------
# Mock claude_agent_sdk BEFORE any src.ui.session / src.main import
# (src.main -> src.ui.router -> src.ui.interview -> claude_agent_sdk)
# ---------------------------------------------------------------------------

_sdk_mock = sys.modules.get("claude_agent_sdk")
if _sdk_mock is None:
    _sdk_mock = ModuleType("claude_agent_sdk")
    sys.modules["claude_agent_sdk"] = _sdk_mock

# All the names the session module + interview module import from claude_agent_sdk.
# Missing names -> ImportError at collection; we stub with MagicMock unless a real
# class is needed for isinstance() elsewhere.
_SDK_NAMES = [
    "ClaudeAgentOptions", "ClaudeSDKClient",
    "AssistantMessage", "UserMessage", "ResultMessage",
    "SystemMessage", "StreamEvent",
    "TextBlock", "ToolUseBlock", "ThinkingBlock", "ToolResultBlock",
    "TaskStartedMessage", "TaskProgressMessage", "TaskNotificationMessage",
    "RateLimitEvent", "RateLimitInfo",
    "HookMatcher", "PermissionResultAllow", "PermissionResultDeny",
    "ToolPermissionContext", "query",
]
for _name in _SDK_NAMES:
    if not hasattr(_sdk_mock, _name):
        setattr(_sdk_mock, _name, MagicMock)


# ---------------------------------------------------------------------------
# Async httpx.AsyncClient fake that records every .post() call
# ---------------------------------------------------------------------------

# Module-global list — each test fixture clears it before a run.
_POST_CALLS: list[dict] = []


class _FakeResponse:
    def __init__(self, status_code: int = 200) -> None:
        self.status_code = status_code
        self.text = ""


class _FakeAsyncClient:
    """Stand-in for httpx.AsyncClient that records every POST url + data."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:  # noqa: D401
        self._kwargs = kwargs

    async def __aenter__(self) -> "_FakeAsyncClient":
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None

    async def post(self, url: str, **kwargs: Any) -> _FakeResponse:
        _POST_CALLS.append({"url": url, "kwargs": kwargs})
        return _FakeResponse(status_code=200)


# ---------------------------------------------------------------------------
# subprocess.run fake that records argv
# ---------------------------------------------------------------------------

_SUBPROCESS_CALLS: list[list[str]] = []


def _fake_subprocess_run(argv: list[str], *args: Any, **kwargs: Any) -> MagicMock:
    _SUBPROCESS_CALLS.append(list(argv))
    result = MagicMock()
    result.returncode = 0
    result.stdout = b""
    result.stderr = b""
    return result


# ---------------------------------------------------------------------------
# Fixture: build an isolated tmp project_root, spin the lifespan, and record
# every HTTP POST + subprocess.run call while the background sync task runs.
# ---------------------------------------------------------------------------

@pytest.fixture
def tmp_project_root(tmp_path: pathlib.Path) -> pathlib.Path:
    """Build a temp project root with one fake project containing BOTH
    a lookup CSV and a dashboard XML. The XML makes the pre-refactor
    code path genuinely attempt `/data/ui/views` POSTs (RED condition
    for Test 1)."""
    proj = tmp_path / "projects" / "TestProj"
    (proj / "lookups").mkdir(parents=True, exist_ok=True)
    (proj / "dashboards").mkdir(parents=True, exist_ok=True)
    (proj / "lookups" / "fake.csv").write_text("col1,col2\na,b\n", encoding="utf-8")
    (proj / "dashboards" / "test-dash--default--v1.xml").write_text(
        "<dashboard version=\"2\"><label>Test</label></dashboard>\n",
        encoding="utf-8",
    )
    return tmp_path


@pytest.fixture
async def startup_effects(tmp_project_root: pathlib.Path, monkeypatch: pytest.MonkeyPatch):
    """Invoke the real lifespan with all dependencies mocked.

    Yields a dict:
      - post_calls: list of {"url", "kwargs"} for every httpx POST issued
      - subprocess_calls: list of argv lists for every subprocess.run call
      - tmp_root:   pathlib.Path to the temp project root
    """
    # Clear module-global recorders
    _POST_CALLS.clear()
    _SUBPROCESS_CALLS.clear()

    # Pin __file__ so that project_root computation in lifespan points at tmp_root.
    # lifespan does: project_root = str(pathlib.Path(__file__).resolve().parent.parent.parent)
    fake_file = tmp_project_root / "agent-gateway" / "src" / "main.py"
    fake_file.parent.mkdir(parents=True, exist_ok=True)
    fake_file.write_text("", encoding="utf-8")

    import src.main as main_module

    monkeypatch.setattr(main_module, "__file__", str(fake_file))

    # Mock all lifespan dependencies
    mock_settings = MagicMock()
    mock_settings.gateway.log_level = "INFO"
    mock_settings.gateway.port = 8443
    mock_settings.gateway.max_concurrent_agents = 3
    mock_settings.splunk.host = "splunk-test"
    mock_settings.splunk.rest_port = 8089
    mock_settings.splunk.username = "admin"
    mock_settings.splunk.password = "secret"
    mock_settings.anthropic.api_key = "test-key"
    mock_settings.anthropic.model = "claude-test"

    mock_splunk = AsyncMock()
    mock_splunk.close = AsyncMock()
    mock_hec = AsyncMock()
    mock_hec.close = AsyncMock()

    mock_router = MagicMock()

    mock_session_manager = MagicMock()
    mock_session_manager.get_active_session = MagicMock(return_value=None)
    mock_session_manager.cancel_session = AsyncMock()

    mock_anthropic_client = AsyncMock()
    mock_anthropic_client.close = AsyncMock()

    # A fake agent with a .name attribute (HookRouter.register reads that)
    def _fake_agent_factory(*args, **kwargs):
        agent = MagicMock()
        agent.name = "mock_agent"
        agent.set_router = MagicMock()
        return agent

    patches = [
        patch.object(main_module, "get_settings", return_value=mock_settings),
        patch.object(main_module, "HECLoggingHandler", return_value=MagicMock(level=20)),
        patch.object(main_module, "SplunkClient", return_value=mock_splunk),
        patch.object(main_module, "HECWriter", return_value=mock_hec),
        patch.object(main_module, "HookRouter", return_value=mock_router),
        patch.object(main_module, "create_drift_agent", side_effect=_fake_agent_factory),
        patch.object(main_module, "create_data_quality_agent", side_effect=_fake_agent_factory),
        patch.object(main_module, "create_ml_lifecycle_agent", side_effect=_fake_agent_factory),
        patch.object(main_module, "create_es_agent", side_effect=_fake_agent_factory),
        patch.object(main_module, "create_feedback_agent", side_effect=_fake_agent_factory),
        patch.object(main_module, "WorkflowSessionManager", return_value=mock_session_manager),
        patch.object(main_module, "load_commands", return_value=[]),
        patch.object(main_module, "load_agents", return_value=[]),
        # AsyncAnthropic is imported INSIDE the lifespan — patch at source
        patch("anthropic.AsyncAnthropic", return_value=mock_anthropic_client),
        # set_hec_writer is also imported INSIDE the lifespan — patch in session module
        patch("src.ui.session.set_hec_writer"),
        # httpx.AsyncClient is imported INSIDE _startup_sync — patch globally
        patch("httpx.AsyncClient", _FakeAsyncClient),
        # subprocess.run is imported INSIDE _startup_sync — patch globally
        patch("subprocess.run", side_effect=_fake_subprocess_run),
    ]
    for p in patches:
        p.start()

    try:
        fake_app = MagicMock()
        # app.state is where lifespan stashes things — give it a real attr bag
        fake_app.state = MagicMock()

        async with main_module.lifespan(fake_app):
            # Let the background `_startup_sync` / `_startup_deploy_lookups` task run
            await asyncio.sleep(0.25)
            yield {
                "post_calls": list(_POST_CALLS),
                "subprocess_calls": list(_SUBPROCESS_CALLS),
                "tmp_root": tmp_project_root,
            }
    finally:
        for p in patches:
            p.stop()


# ---------------------------------------------------------------------------
# Test 1: No XML POSTs to /data/ui/views from the startup path
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_startup_no_xml_posts_to_data_ui_views(startup_effects):
    """Gateway cold-boot must NOT POST any XML content to /data/ui/views endpoints.

    FAILS at HEAD because the XML loop in _startup_sync posts both to
    `views_url/<name>` (update) and `views_url` (create) plus `views_url/_reload`.
    PASSES after Task 2 once the XML arm is deleted.

    NB: The views `_reload` POST is still forbidden from the STARTUP path; it
    is allowed (and tested in test_push_only_e2e.py) from the PER-BUILD path.
    """
    post_calls = startup_effects["post_calls"]
    # Any POST whose URL contains `/data/ui/views` is a violation of the push-only contract
    # (this includes the update-path `…/views/<name>`, create-path `…/views`, AND reload
    # `…/views/_reload`).  Per-build `/data/ui/views` POSTs live in session.py and are
    # covered by the e2e test; they do NOT originate from the lifespan / startup task.
    views_posts = [c for c in post_calls if "/data/ui/views" in c["url"]]
    assert views_posts == [], (
        f"Startup path POSTed to /data/ui/views endpoints ({len(views_posts)} calls) — "
        f"push-only contract violated. URLs: {[c['url'] for c in views_posts]}"
    )


# ---------------------------------------------------------------------------
# Test 2: Lookup-CSV deploy still runs from startup (KEEP guard)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_startup_lookup_deploy_still_runs(startup_effects):
    """Lookup CSV deploy (`sudo cp …/lookups/*.csv /opt/splunk/etc/apps/Splunk_Ninja/lookups/`)
    MUST still run at startup — dropdown population searches depend on it
    (ARCHITECTURE.md Anti-Pattern 2 / PITFALLS.md §Pitfall 5 KEEP row)."""
    subprocess_calls = startup_effects["subprocess_calls"]

    splunk_lookups_dir = "/opt/splunk/etc/apps/Splunk_Ninja/lookups"

    # Assert at least one `sudo cp <src> /opt/splunk/etc/apps/Splunk_Ninja/lookups/fake.csv` call
    cp_calls = [
        argv for argv in subprocess_calls
        if len(argv) >= 4
        and argv[0] == "sudo"
        and argv[1] == "cp"
        and argv[-1].startswith(splunk_lookups_dir)
        and argv[-1].endswith("fake.csv")
    ]
    assert cp_calls, (
        f"Expected at least one `sudo cp <src> {splunk_lookups_dir}/fake.csv` "
        f"invocation during startup sync; none found. All subprocess calls: "
        f"{subprocess_calls}"
    )

    # Assert at least one `sudo chown root:splunk <…>/fake.csv` call for that same file
    chown_calls = [
        argv for argv in subprocess_calls
        if len(argv) >= 4
        and argv[0] == "sudo"
        and argv[1] == "chown"
        and argv[2] == "root:splunk"
        and argv[-1].endswith("fake.csv")
    ]
    assert chown_calls, (
        f"Expected at least one `sudo chown root:splunk <…>/fake.csv` "
        f"invocation during startup sync; none found. All subprocess calls: "
        f"{subprocess_calls}"
    )


# ---------------------------------------------------------------------------
# Test 3: No views/_reload from startup; lookup-table-files/_reload DOES fire
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_startup_no_views_reload_call(startup_effects):
    """Startup path must NOT POST to `/data/ui/views/_reload` (the per-build
    path in session.py::_auto_deploy_to_splunk fires that reload instead).

    It MUST still POST to `/servicesNS/admin/Splunk_Ninja/data/lookup-table-files/_reload`
    — required for the CSV deploy to register with splunkd's EAI cache.

    FAILS at HEAD because L219 of main.py posts to `{views_url}/_reload`.
    """
    post_calls = startup_effects["post_calls"]

    # Views reload forbidden from startup
    views_reload_calls = [c for c in post_calls if c["url"].endswith("/data/ui/views/_reload")]
    assert views_reload_calls == [], (
        f"Startup path POSTed to /data/ui/views/_reload "
        f"({len(views_reload_calls)} calls) — push-only contract violated. "
        f"The per-build session.py::_auto_deploy_to_splunk is the sole views/_reload caller."
    )

    # Lookup-table-files reload REQUIRED (KEEP guard)
    lookup_reload_calls = [
        c for c in post_calls if "lookup-table-files/_reload" in c["url"]
    ]
    assert lookup_reload_calls, (
        f"Expected at least one POST to /servicesNS/admin/Splunk_Ninja/data/lookup-table-files/_reload "
        f"during startup; none found. All POST urls: {[c['url'] for c in post_calls]}"
    )


# ---------------------------------------------------------------------------
# Test 4: Static grep + AST scoping — session.py unchanged; startup helper
#         body free of /data/ui/views
# ---------------------------------------------------------------------------

def _find_async_func(tree: ast.AST, name: str) -> ast.AsyncFunctionDef | None:
    """Recursively locate an AsyncFunctionDef node with the given name."""
    for node in ast.walk(tree):
        if isinstance(node, ast.AsyncFunctionDef) and node.name == name:
            return node
    return None


def test_session_py_sole_xml_writer_contract() -> None:
    """Assert Phase 43 SYNC contract regression guards on session.py AND
    assert Phase 50 refactor applied to main.py (_startup_deploy_lookups
    present, XML push-at-boot gone).
    """
    repo_root = pathlib.Path(__file__).resolve().parent.parent.parent
    session_path = repo_root / "agent-gateway" / "src" / "ui" / "session.py"
    main_path = repo_root / "agent-gateway" / "src" / "main.py"

    session_content = session_path.read_text(encoding="utf-8")

    # Phase 43 SYNC-01 regression guards — baseline counts at HEAD, 2026-04-23
    assert session_content.count("_auto_deploy_to_splunk") == 3, (
        f"session.py must contain exactly 3 occurrences of '_auto_deploy_to_splunk' "
        f"(def + 2 call sites in _route_sdk_message); got "
        f"{session_content.count('_auto_deploy_to_splunk')}"
    )
    assert session_content.count("root:splunk") == 1, (
        f"session.py must contain exactly 1 occurrence of 'root:splunk' "
        f"(per-build chown in _auto_deploy_to_splunk); got "
        f"{session_content.count('root:splunk')}"
    )
    assert session_content.count("_reload") == 2, (
        f"session.py must contain exactly 2 occurrences of '_reload' "
        f"(per-build views _reload POST + function body reference in docstring); got "
        f"{session_content.count('_reload')}"
    )
    assert "async def _auto_deploy_to_splunk(" in session_content, (
        "session.py must still define async _auto_deploy_to_splunk"
    )

    # Phase 50 refactor guards — main.py
    main_content = main_path.read_text(encoding="utf-8")
    assert "_startup_deploy_lookups" in main_content, (
        "main.py must contain '_startup_deploy_lookups' — the new startup helper name "
        "after Phase 50 refactor (FAILS at HEAD; GREEN after Task 2)."
    )

    # AST-scoped check: find the startup helper (either new or old name), unparse its
    # body, and assert '/data/ui/views' is NOT present in the unparsed source. This
    # guarantees the XML-deploy code path is structurally removed from the startup
    # path, not just commented out or hidden behind a feature flag.
    tree = ast.parse(main_content)
    helper = _find_async_func(tree, "_startup_deploy_lookups")
    if helper is None:
        # Pre-refactor: the function is still named `_startup_sync`. The test
        # should fail for this reason AND because that body contains /data/ui/views.
        helper = _find_async_func(tree, "_startup_sync")
        assert helper is None, (
            "main.py still defines '_startup_sync' — expected the Phase 50 rename to "
            "'_startup_deploy_lookups' (Task 2)."
        )

    assert helper is not None, (
        "main.py must define an async '_startup_deploy_lookups' function "
        "(Phase 50 / LIFE-07)."
    )

    body_source = ast.unparse(helper)
    assert "/data/ui/views" not in body_source, (
        "The startup helper's function body must NOT contain '/data/ui/views' — "
        "the XML push-at-boot is deleted in Phase 50. Push-only deploy means the "
        "ONLY writer of XML views is session.py::_auto_deploy_to_splunk, which "
        "fires on build completion."
    )

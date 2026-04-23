"""Unit tests for the Phase 49 get_builds source-tagging contract (LIFE-03, LIFE-08).

Covers:
  - source="kv" when a KV record exists (Phase 47 backfill preserved)
  - source="filesystem" when only a JSON file exists under projects/*/dashboards/
  - source="registry" when only visible in the Splunk view registry
  - NEVER server-side drop registry views (PITFALLS.md §Pitfall 2 + ROADMAP SC 1)
  - Priority: kv > filesystem > registry (dedup by view_name)
  - Source field enum is constrained to {"kv","filesystem","registry"}
  - Phase 47 in-memory backfill for KV rows without created_at

Runs offline: mocks httpx.AsyncClient at module level so no live Splunk/KV needed,
and uses tmp_path for the filesystem scan. Does NOT import src.ui.session directly
(that path pulls in claude_agent_sdk which is absent in this test env — per Phase 48
SUMMARY line 282). Instead, claude_agent_sdk is stubbed with MagicMock before
importing src.ui.router.
"""

from __future__ import annotations

import sys
from unittest.mock import AsyncMock, MagicMock

import pytest

# ── Stub claude_agent_sdk so src.ui.session (pulled in by src.ui.router) loads ──
# This MUST happen before any `from src.ui.router import ...`. Environment-compat
# only — runtime uses the real SDK. Same pattern used to keep test_router.py green.
sys.modules.setdefault("claude_agent_sdk", MagicMock())

from src.ui import router as ui_router_mod  # noqa: E402


# ---------------------------------------------------------------------------
# Mock helpers
# ---------------------------------------------------------------------------


def _make_kv_response(records: list[dict]) -> MagicMock:
    """Build a mock httpx Response for the KV Store fetch."""
    resp = MagicMock()
    resp.status_code = 200
    resp.json = MagicMock(return_value=records)
    return resp


def _make_registry_response(views: list[dict]) -> MagicMock:
    """Build a mock httpx Response for the Splunk view registry fetch.

    `views` is a list of dicts each shaped like
      {"name": "<view>", "content": {"rootNode": "dashboard", "label": "..."}, "updated": "..."}
    """
    resp = MagicMock()
    resp.status_code = 200
    # The handler walks `data.get("entry", [])`
    resp.json = MagicMock(return_value={"entry": [
        {
            "name": v["name"],
            "content": v.get("content", {"rootNode": "dashboard", "label": v["name"]}),
            "updated": v.get("updated", ""),
        }
        for v in views
    ]})
    return resp


class _FakeAsyncClient:
    """Minimal async-context-manager replacement for httpx.AsyncClient.

    Routes GET calls to the KV Store URL and the view registry URL to the two
    supplied responses. Any other URL returns a 404-shaped response so the
    handler's `except Exception: pass` degrades gracefully if ever hit.
    """

    def __init__(self, kv_resp: MagicMock, registry_resp: MagicMock):
        self._kv_resp = kv_resp
        self._registry_resp = registry_resp

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def get(self, url: str, **_kwargs):
        # Registry URL contains /data/ui/views; KV URL contains /collections/data/
        if "/data/ui/views" in url:
            return self._registry_resp
        if "/collections/data/ninja_dashboard_builds" in url:
            return self._kv_resp
        fallback = MagicMock()
        fallback.status_code = 404
        fallback.json = MagicMock(return_value={})
        return fallback


def _make_request(project_root: str) -> MagicMock:
    """Build a mock FastAPI Request whose app.state.session_manager._project_root
    points at the given temp dir (for the filesystem scan in Step B).
    """
    session_manager = MagicMock()
    session_manager._project_root = project_root

    request = MagicMock()
    request.app.state.session_manager = session_manager
    return request


async def _call_get_builds(
    monkeypatch,
    tmp_path,
    kv_records: list[dict],
    registry_views: list[dict],
    extra_fs_files: list[tuple[str, str]] | None = None,
) -> list[dict]:
    """Invoke get_builds with mocked KV + registry responses and an optional
    set of filesystem JSON files (list of (project_name, filename) tuples).
    Returns the list of result rows.
    """
    # Build filesystem layout under tmp_path/projects/<proj>/dashboards/<name>.json
    for proj_name, filename in extra_fs_files or []:
        dash_dir = tmp_path / "projects" / proj_name / "dashboards"
        dash_dir.mkdir(parents=True, exist_ok=True)
        (dash_dir / filename).write_text("{}")

    kv_resp = _make_kv_response(kv_records)
    registry_resp = _make_registry_response(registry_views)

    def _fake_async_client(*_args, **_kwargs):
        return _FakeAsyncClient(kv_resp, registry_resp)

    # Patch httpx.AsyncClient where the handler looks it up
    monkeypatch.setattr(ui_router_mod.httpx, "AsyncClient", _fake_async_client)

    # Also stub out the settings so we don't require env vars
    fake_settings = MagicMock()
    fake_settings.splunk.host = "test-host"
    fake_settings.splunk.rest_port = 8089
    fake_settings.splunk.username = "admin"
    fake_settings.splunk.password = "pw"
    monkeypatch.setattr(ui_router_mod, "get_settings", lambda: fake_settings)

    request = _make_request(str(tmp_path))
    return await ui_router_mod.get_builds(request)


# ---------------------------------------------------------------------------
# Test cases (LIFE-03, LIFE-08)
# ---------------------------------------------------------------------------


class TestSourceTagging:
    """LIFE-03: every row carries a `source` value in {"kv","filesystem","registry"}.

    LIFE-08: KV + filesystem are primary; registry is a read-only merge fallback.
    """

    @pytest.mark.asyncio
    async def test_source_kv_when_kv_record_exists(self, monkeypatch, tmp_path):
        """A KV record with a JSON file on disk + a registry entry yields ONE row
        tagged source="kv" (highest priority) with created_at from the KV record.
        """
        kv_records = [{
            "hash_id": "abc12345",
            "dashboard_name": "dash-a",
            "version": "1",
            "theme": "ocean",
            "timestamp": "2026-03-01T00:00:00Z",
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-02-01T00:00:00Z",
            "project": "TestProj",
            "file_path": "projects/TestProj/dashboards/dash-a--ocean--v1--abc12345.json",
            "splunk_app_target": "Splunk_Ninja",
        }]
        view_name = "dash-a--ocean--v1--abc12345"
        registry_views = [{"name": view_name}]
        fs_files = [("TestProj", f"{view_name}.json")]

        results = await _call_get_builds(
            monkeypatch, tmp_path, kv_records, registry_views, fs_files
        )

        assert len(results) == 1
        row = results[0]
        assert row["source"] == "kv"
        assert row["view_name"] == view_name
        assert row["created_at"] == "2026-01-01T00:00:00Z"
        assert row["updated_at"] == "2026-02-01T00:00:00Z"
        # needs_deploy=False because the view IS in the registry
        assert row["needs_deploy"] is False

    @pytest.mark.asyncio
    async def test_source_filesystem_when_only_fs_file(self, monkeypatch, tmp_path):
        """A JSON file with no KV record + no registry entry yields ONE row
        tagged source="filesystem" with created_at=None (Pitfall 4 guard).
        """
        kv_records: list[dict] = []
        registry_views: list[dict] = []
        fs_files = [("TestProj", "orphan-ninja-build--none--v1.json")]

        results = await _call_get_builds(
            monkeypatch, tmp_path, kv_records, registry_views, fs_files
        )

        assert len(results) == 1
        row = results[0]
        assert row["source"] == "filesystem"
        assert row["view_name"] == "orphan-ninja-build--none--v1"
        # Pitfall 4: no KV record = no creation date; NEVER fall back to file mtime.
        # For source="filesystem" rows, created_at is None and updated_at is None.
        assert row["created_at"] is None
        assert row["updated_at"] is None
        assert row["project"] == "TestProj"
        assert row["needs_deploy"] is True  # not in registry

    @pytest.mark.asyncio
    async def test_source_registry_when_only_in_splunk(self, monkeypatch, tmp_path):
        """A view visible ONLY in the Splunk registry (no KV + no fs file) yields
        ONE row tagged source="registry" with created_at=None — NEVER view.updated.

        This is the critical Pitfall 4 regression guard: Splunk's `updated` is the
        view's _reload mtime, NOT a creation date.
        """
        kv_records: list[dict] = []
        registry_views = [{
            "name": "legacy_manual_dash",
            "updated": "2026-04-22T18:19:00Z",  # MUST NOT leak into created_at
        }]

        results = await _call_get_builds(
            monkeypatch, tmp_path, kv_records, registry_views
        )

        assert len(results) == 1
        row = results[0]
        assert row["source"] == "registry"
        assert row["view_name"] == "legacy_manual_dash"
        # Pitfall 4: view.updated MUST NOT leak into created_at.
        # For source="registry" rows, created_at is None and updated_at is None.
        assert row["created_at"] is None
        assert row["updated_at"] is None


class TestNeverDropRegistry:
    """PITFALLS.md §Pitfall 2 + ROADMAP SC 1 — every on-disk view reachable."""

    @pytest.mark.asyncio
    async def test_registry_views_never_dropped_even_without_kv(self, monkeypatch, tmp_path):
        """With zero KV records and zero filesystem files, five registry views
        all appear in the response tagged source="registry" — NONE filtered out
        by _BUILTIN (control_plane is specifically restored per ROADMAP SC 1).

        This is the primary regression guard for the LIFE-08 inversion:
        inverting priority MUST NOT drop legacy views.
        """
        kv_records: list[dict] = []
        registry_views = [
            {"name": "splunk_health_command_center"},
            {"name": "control_plane"},  # previously filtered by _BUILTIN — now SHOULD surface
            {"name": "foobar-foobar--splunk-classic--v1"},
            {"name": "kri-dashboard"},
            {"name": "dashboard-builder--modern-slate--v1"},
        ]

        results = await _call_get_builds(
            monkeypatch, tmp_path, kv_records, registry_views
        )

        assert len(results) == 5
        names = {r["view_name"] for r in results}
        assert names == {
            "splunk_health_command_center",
            "control_plane",
            "foobar-foobar--splunk-classic--v1",
            "kri-dashboard",
            "dashboard-builder--modern-slate--v1",
        }
        # Every one tagged source="registry"
        assert all(r["source"] == "registry" for r in results)
        # Every one has created_at=None (no KV record → no creation date; Pitfall 4)
        assert all(r["created_at"] is None for r in results)


class TestSourcePriority:
    """LIFE-08: kv > filesystem > registry — dedup by view_name keeps one row."""

    @pytest.mark.asyncio
    async def test_priority_kv_over_filesystem_over_registry(self, monkeypatch, tmp_path):
        """When the same view_name appears in all three sources, dedup keeps the
        single KV-sourced row (highest priority). No row duplication.
        """
        view_name = "shared--ocean--v1--abc12345"
        kv_records = [{
            "hash_id": "abc12345",
            "dashboard_name": "shared",
            "version": "1",
            "theme": "ocean",
            "timestamp": "2026-03-01T00:00:00Z",
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-02-01T00:00:00Z",
            "project": "TestProj",
            "file_path": f"projects/TestProj/dashboards/{view_name}.json",
            "splunk_app_target": "Splunk_Ninja",
        }]
        registry_views = [{"name": view_name}]
        fs_files = [("TestProj", f"{view_name}.json")]

        results = await _call_get_builds(
            monkeypatch, tmp_path, kv_records, registry_views, fs_files
        )

        # Exactly one row — dedup held
        assert len(results) == 1
        assert results[0]["source"] == "kv"
        assert results[0]["created_at"] == "2026-01-01T00:00:00Z"


class TestSourceEnum:
    """LIFE-03: source values are constrained to a closed enum.

    Catches typos or accidental injection of new source values.
    """

    @pytest.mark.asyncio
    async def test_source_field_enum_values_only(self, monkeypatch, tmp_path):
        """A mixed response (2 KV + 1 fs + 2 registry) yields 5 rows, each with
        source ∈ {"kv","filesystem","registry"} exactly.
        """
        kv_records = [
            {
                "hash_id": "aaaa1111",
                "dashboard_name": "kv-one",
                "version": "1",
                "theme": "ocean",
                "timestamp": "2026-03-01T00:00:00Z",
                "created_at": "2026-01-01T00:00:00Z",
                "updated_at": "2026-02-01T00:00:00Z",
                "project": "ProjA",
                "file_path": "projects/ProjA/dashboards/kv-one--ocean--v1--aaaa1111.json",
                "splunk_app_target": "Splunk_Ninja",
            },
            {
                "hash_id": "bbbb2222",
                "dashboard_name": "kv-two",
                "version": "1",
                "theme": "slate",
                "timestamp": "2026-03-02T00:00:00Z",
                "created_at": "2026-01-02T00:00:00Z",
                "updated_at": "2026-02-02T00:00:00Z",
                "project": "ProjB",
                "file_path": "projects/ProjB/dashboards/kv-two--slate--v1--bbbb2222.json",
                "splunk_app_target": "Splunk_Ninja",
            },
        ]
        fs_files = [("ProjC", "fs-only--none--v1.json")]
        registry_views = [
            {"name": "registry-one"},
            {"name": "registry-two"},
        ]

        results = await _call_get_builds(
            monkeypatch, tmp_path, kv_records, registry_views, fs_files
        )

        assert len(results) == 5
        observed_sources = {r["source"] for r in results}
        # Closed enum — LIFE-03 contract
        assert observed_sources <= {"kv", "filesystem", "registry"}
        # All three represented in this mixed case
        assert observed_sources == {"kv", "filesystem", "registry"}


class TestPhase47BackfillPreserved:
    """Phase 47 guard: in-memory created_at/updated_at backfill from timestamp."""

    @pytest.mark.asyncio
    async def test_phase_47_backfill_preserves_timestamp_fallback(
        self, monkeypatch, tmp_path
    ):
        """A KV record with `timestamp` but no `created_at`/`updated_at` yields a
        source="kv" row whose created_at and updated_at are backfilled from the
        timestamp value — matching the Phase 47 in-memory backfill (router.py
        L790-793 equivalent).
        """
        kv_records = [{
            "hash_id": "cccc3333",
            "dashboard_name": "legacy",
            "version": "1",
            "theme": "ocean",
            "timestamp": "2026-01-01T00:00:00Z",
            # created_at / updated_at intentionally omitted (legacy record)
            "project": "LegacyProj",
            "file_path": "projects/LegacyProj/dashboards/legacy--ocean--v1--cccc3333.json",
            "splunk_app_target": "Splunk_Ninja",
        }]

        results = await _call_get_builds(
            monkeypatch, tmp_path, kv_records, registry_views=[]
        )

        assert len(results) == 1
        row = results[0]
        assert row["source"] == "kv"
        # Phase 47 backfill: created_at and updated_at come from timestamp
        assert row["created_at"] == "2026-01-01T00:00:00Z"
        assert row["updated_at"] == "2026-01-01T00:00:00Z"

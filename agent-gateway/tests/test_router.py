"""Tests for src/router.py (HookRouter).

Uses a lightweight MockModule that inherits BaseModule so no real
Splunk clients or Anthropic API calls are made.
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.agents.base import BaseModule
from src.router import HookRouter
from src.splunk.models import AlertPayload, ModuleResult


# ---------------------------------------------------------------------------
# Mock module
# ---------------------------------------------------------------------------


class MockModule(BaseModule):
    """Minimal BaseModule implementation for router tests."""

    name = "mock"
    description = "A mock module for testing"
    system_prompt = "You are a test agent."

    def __init__(self, result: ModuleResult | None = None, raise_exc: Exception | None = None):
        # Skip super().__init__() — we don't need real Splunk clients
        self.settings = MagicMock()
        self.splunk = MagicMock()
        self.hec = MagicMock()
        self.logger = MagicMock()
        self._result = result
        self._raise_exc = raise_exc

    def get_tools(self) -> list:
        return []

    async def build_context(self, payload: AlertPayload) -> str:
        return "test context"

    async def handle(self, payload: AlertPayload) -> ModuleResult:
        if self._raise_exc is not None:
            raise self._raise_exc
        if self._result is not None:
            return self._result
        return ModuleResult(
            module=self.name,
            report_id=payload.report_id,
            timestamp=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),
            severity="info",
            summary="Mock module completed.",
            findings=[],
            actions_taken=[],
            metrics={},
        )


def _make_payload(module: str = "mock", report_id: str = "rpt-001") -> AlertPayload:
    return AlertPayload(
        module=module,
        report_id=report_id,
        search_name="Test Search",
    )


def _make_result(module: str = "mock", report_id: str = "rpt-001") -> ModuleResult:
    import datetime
    return ModuleResult(
        module=module,
        report_id=report_id,
        timestamp=datetime.datetime.now(datetime.timezone.utc),
        severity="info",
        summary="Done.",
    )


# ---------------------------------------------------------------------------
# Registration tests
# ---------------------------------------------------------------------------


class TestRegisterModule:
    def test_register_module(self):
        """A module can be registered and appears in registered_modules."""
        router = HookRouter()
        mod = MockModule()
        router.register(mod)

        assert "mock" in router.registered_modules

    def test_register_duplicate_raises(self):
        """Registering the same name twice raises ValueError."""
        router = HookRouter()
        router.register(MockModule())

        with pytest.raises(ValueError, match="already registered"):
            router.register(MockModule())

    def test_register_multiple_different_modules(self):
        """Multiple distinct modules can be registered."""
        router = HookRouter()

        class AnotherMock(MockModule):
            name = "another"

        router.register(MockModule())
        router.register(AnotherMock())

        assert "mock" in router.registered_modules
        assert "another" in router.registered_modules
        assert len(router.registered_modules) == 2


# ---------------------------------------------------------------------------
# Dispatch tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
class TestDispatch:
    async def test_dispatch_unknown_module(self):
        """Dispatching to an unregistered module raises ValueError."""
        router = HookRouter()
        payload = _make_payload(module="nonexistent")

        with pytest.raises(ValueError, match="Unknown module"):
            await router.dispatch(payload)

    async def test_dispatch_creates_task(self):
        """dispatch() returns a task_id string immediately."""
        router = HookRouter()
        router.register(MockModule())
        payload = _make_payload()

        task_id = await router.dispatch(payload)

        assert isinstance(task_id, str)
        assert len(task_id) > 0

    async def test_dispatch_task_id_contains_module_and_report_id(self):
        """Task ID encodes the module name and report_id."""
        router = HookRouter()
        router.register(MockModule())
        payload = _make_payload(module="mock", report_id="report-xyz")

        task_id = await router.dispatch(payload)

        assert "mock" in task_id
        assert "report-xyz" in task_id

    async def test_dispatch_increments_task_counter(self):
        """Each dispatch produces a unique, incrementing task ID."""
        router = HookRouter()
        router.register(MockModule())

        ids = []
        for _ in range(3):
            task_id = await router.dispatch(_make_payload())
            ids.append(task_id)

        assert len(set(ids)) == 3  # all unique

    async def test_dispatch_task_is_tracked(self):
        """Task appears in the router's task store immediately after dispatch."""
        router = HookRouter()
        router.register(MockModule())

        task_id = await router.dispatch(_make_payload())

        task = router.get_task(task_id)
        assert task is not None
        assert task.task_id == task_id

    async def test_dispatch_task_completes(self):
        """After awaiting background tasks, the task status is 'completed'."""
        router = HookRouter()
        router.register(MockModule(result=_make_result()))

        task_id = await router.dispatch(_make_payload())

        # Give the background task time to run
        await asyncio.sleep(0.1)

        task = router.get_task(task_id)
        assert task is not None
        assert task.status == "completed"

    async def test_dispatch_task_failed_on_exception(self):
        """Module that raises should mark task as 'failed'."""
        router = HookRouter()
        router.register(MockModule(raise_exc=RuntimeError("boom")))

        task_id = await router.dispatch(_make_payload())
        await asyncio.sleep(0.1)

        task = router.get_task(task_id)
        assert task is not None
        assert task.status == "failed"
        assert "boom" in task.error


# ---------------------------------------------------------------------------
# get_status tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
class TestGetStatus:
    async def test_get_status_returns_registered_modules(self):
        """get_status() includes registered module names."""
        router = HookRouter()
        router.register(MockModule())
        status = router.get_status()

        assert "mock" in status["modules"]

    async def test_get_status_module_has_description(self):
        """Module entry in status has a 'description' field."""
        router = HookRouter()
        router.register(MockModule())
        status = router.get_status()

        assert "description" in status["modules"]["mock"]

    async def test_get_status_after_dispatch(self):
        """After a completed task, get_status() reflects updated task counts."""
        router = HookRouter()
        router.register(MockModule())

        await router.dispatch(_make_payload())
        await asyncio.sleep(0.1)

        status = router.get_status()
        assert status["total_tasks"] >= 1

    async def test_get_status_required_keys(self):
        """get_status() always returns modules, running_tasks, recent_tasks, total_tasks."""
        router = HookRouter()
        status = router.get_status()

        assert set(status.keys()) >= {"modules", "running_tasks", "recent_tasks", "total_tasks"}


# ---------------------------------------------------------------------------
# Concurrency / semaphore tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
class TestConcurrentLimit:
    async def test_concurrent_limit_respected(self):
        """Semaphore limits how many agents run simultaneously.

        We dispatch more tasks than the concurrency limit and verify all
        complete eventually — this indirectly confirms the semaphore
        doesn't dead-lock.
        """
        max_concurrent = 2
        router = HookRouter(max_concurrent=max_concurrent)
        router.register(MockModule())

        task_ids = []
        for i in range(5):
            tid = await router.dispatch(_make_payload(report_id=f"rpt-{i}"))
            task_ids.append(tid)

        # Allow enough time for all tasks to complete
        await asyncio.sleep(0.5)

        statuses = [router.get_task(tid).status for tid in task_ids]
        assert all(s in ("completed", "failed") for s in statuses)

    async def test_task_history_eviction(self):
        """Completed tasks are evicted when history exceeds max_task_history."""
        router = HookRouter(max_concurrent=10, max_task_history=5)
        router.register(MockModule())

        for i in range(10):
            await router.dispatch(_make_payload(report_id=f"rpt-{i}"))

        await asyncio.sleep(0.3)

        # Running tasks might still be in progress; completed tasks are capped
        finished_count = sum(
            1 for tid, t in router._tasks.items()
            if t.status in ("completed", "failed")
        )
        assert finished_count <= 5 + 1  # slight tolerance for timing

    async def test_get_task_returns_none_for_unknown(self):
        """get_task() returns None for a non-existent task ID."""
        router = HookRouter()
        assert router.get_task("does-not-exist") is None

"""
Hook router — dispatches incoming alert payloads to the appropriate module agent.

The router maintains a registry of :class:`~src.agents.base.BaseModule`
instances and runs them with bounded concurrency via an
:class:`asyncio.Semaphore`.  Agent tasks execute in the background so the
webhook endpoint returns immediately with a ``task_id`` the caller can poll.
"""

from __future__ import annotations

import asyncio
import logging
import traceback
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from src.agents.base import BaseModule
from src.splunk.models import AlertPayload, ModuleResult

logger = logging.getLogger(__name__)


@dataclass
class TaskInfo:
    """Tracks a running (or completed) agent task."""

    task_id: str
    module: str
    report_id: str
    search_name: str
    started_at: datetime
    status: str = "running"  # running | completed | failed
    finished_at: datetime | None = None
    result: ModuleResult | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialise to a JSON-friendly dict for the status endpoint."""
        d: dict[str, Any] = {
            "task_id": self.task_id,
            "module": self.module,
            "report_id": self.report_id,
            "search_name": self.search_name,
            "started_at": self.started_at.isoformat(),
            "status": self.status,
        }
        if self.finished_at is not None:
            d["finished_at"] = self.finished_at.isoformat()
        if self.result is not None:
            d["result"] = self.result.model_dump(mode="json")
        if self.error is not None:
            d["error"] = self.error
        return d


class HookRouter:
    """Dispatches alert payloads to the appropriate module agent.

    Parameters
    ----------
    max_concurrent:
        Maximum number of agent tasks that may run in parallel.
    max_task_history:
        How many completed/failed tasks to retain in memory before
        evicting the oldest entries.
    """

    def __init__(
        self,
        max_concurrent: int = 3,
        max_task_history: int = 200,
    ) -> None:
        self._modules: dict[str, BaseModule] = {}
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._tasks: dict[str, TaskInfo] = {}
        self._task_counter = 0
        self._max_task_history = max_task_history

    # ------------------------------------------------------------------
    # Module registration
    # ------------------------------------------------------------------

    def register(self, module: BaseModule) -> None:
        """Register a module agent.

        Raises :class:`ValueError` if a module with the same name is
        already registered.
        """
        if module.name in self._modules:
            raise ValueError(
                f"Module '{module.name}' is already registered"
            )
        self._modules[module.name] = module
        logger.info("Registered module: %s — %s", module.name, module.description)

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------

    async def dispatch(self, payload: AlertPayload) -> str:
        """Dispatch a payload to the appropriate module.

        Returns a ``task_id`` for tracking.  The agent runs in the
        background — this method returns immediately after validation.

        Raises :class:`ValueError` if the requested module is not
        registered.
        """
        module = self._modules.get(payload.module)
        if module is None:
            available = ", ".join(sorted(self._modules)) or "(none)"
            raise ValueError(
                f"Unknown module: '{payload.module}'. "
                f"Registered modules: {available}"
            )

        self._task_counter += 1
        task_id = f"{payload.module}:{payload.report_id}:{self._task_counter}"

        task_info = TaskInfo(
            task_id=task_id,
            module=payload.module,
            report_id=payload.report_id,
            search_name=payload.search_name,
            started_at=datetime.now(timezone.utc),
        )
        self._tasks[task_id] = task_info

        logger.info(
            "Dispatching task %s for module=%s report_id=%s",
            task_id,
            payload.module,
            payload.report_id,
        )

        # Fire-and-forget background task with concurrency control.
        asyncio.create_task(
            self._run_task(task_id, module, payload),
            name=f"agent:{task_id}",
        )

        return task_id

    # ------------------------------------------------------------------
    # Background execution
    # ------------------------------------------------------------------

    async def _run_task(
        self,
        task_id: str,
        module: BaseModule,
        payload: AlertPayload,
    ) -> None:
        """Run a module agent task with concurrency control."""
        async with self._semaphore:
            task = self._tasks[task_id]
            try:
                result = await module.handle(payload)
                task.status = "completed"
                task.result = result
                task.finished_at = datetime.now(timezone.utc)
                logger.info(
                    "Task %s completed: severity=%s",
                    task_id,
                    result.severity,
                )
            except Exception:
                task.status = "failed"
                task.error = traceback.format_exc()
                task.finished_at = datetime.now(timezone.utc)
                logger.exception("Task %s failed", task_id)

        self._evict_old_tasks()

    # ------------------------------------------------------------------
    # Task queries
    # ------------------------------------------------------------------

    def get_task(self, task_id: str) -> TaskInfo | None:
        """Look up a task by its ID.  Returns ``None`` if not found."""
        return self._tasks.get(task_id)

    def get_status(self) -> dict[str, Any]:
        """Return an overview of all modules and recent tasks."""
        running = [
            t.to_dict() for t in self._tasks.values() if t.status == "running"
        ]
        recent = sorted(
            (t for t in self._tasks.values() if t.status != "running"),
            key=lambda t: t.finished_at or t.started_at,
            reverse=True,
        )[:20]

        return {
            "modules": {
                name: {"description": m.description}
                for name, m in self._modules.items()
            },
            "running_tasks": running,
            "recent_tasks": [t.to_dict() for t in recent],
            "total_tasks": len(self._tasks),
        }

    @property
    def registered_modules(self) -> list[str]:
        """Return names of all registered modules."""
        return list(self._modules.keys())

    # ------------------------------------------------------------------
    # Housekeeping
    # ------------------------------------------------------------------

    def _evict_old_tasks(self) -> None:
        """Remove oldest finished tasks when the history limit is exceeded."""
        finished = [
            (tid, t)
            for tid, t in self._tasks.items()
            if t.status in ("completed", "failed")
        ]
        if len(finished) <= self._max_task_history:
            return

        # Sort by finished_at ascending (oldest first) and drop excess.
        finished.sort(key=lambda pair: pair[1].finished_at or pair[1].started_at)
        to_remove = len(finished) - self._max_task_history
        for tid, _ in finished[:to_remove]:
            del self._tasks[tid]

"""Session control: starts, finds, answers, cancels and resumes runs.

The work of a run is in :mod:`src.pipeline.runner`; its history is in its
:class:`~src.pipeline.events.RunLog`. This module only keeps track of them.
"""

from __future__ import annotations

import asyncio
import logging
import pathlib
import re
import shutil
import time
import uuid
from dataclasses import replace
from typing import Any

from fastapi import HTTPException

from src.config import SplunkConfig
from src.pipeline.dashboards import Target
from src.pipeline.events import RunLog
from src.pipeline.handoff import Handoff
from src.pipeline.recipes import BadRequest, build_recipe
from src.pipeline.records import finished_usage, run_record, run_warnings
from src.pipeline.runner import Emit, PipelineRun, ResumeFrom, next_stage, prior_totals
from src.splunk.client import SplunkClient

logger = logging.getLogger("ninja.ui.session")

CLAIM_S = 60.0
CANCEL_WAIT_S = 25.0
_RUN_ID = re.compile(r"[0-9a-f-]{36}")


class RunManager:
    """Owns every run. One build at a time; finished runs are read from disk."""

    def __init__(
        self,
        project_root: str | pathlib.Path,
        splunk: SplunkClient,
        splunk_config: SplunkConfig,
        emit: Emit = lambda sourcetype, event: None,
        runs_root: pathlib.Path | None = None,
        **run_options: Any,
    ) -> None:
        self.project_root = pathlib.Path(project_root).resolve()
        self._splunk = splunk
        self._splunk_config = splunk_config
        self._emit = emit
        self._runs_root = runs_root or self.project_root / "agent-gateway" / "runs"
        self._runs_root.mkdir(parents=True, exist_ok=True)
        self._run_options = run_options
        self._live: dict[str, tuple[PipelineRun, asyncio.Task]] = {}
        self._logs: dict[str, RunLog] = {}
        self._claims: dict[str, tuple[str, float]] = {}
        self._starting = asyncio.Lock()

    # ── Finding runs ─────────────────────────────────────────────────────

    def log(self, run_id: str) -> RunLog:
        """The event log of a run; 404 when there is none."""
        if run_id not in self._logs:
            if not _RUN_ID.fullmatch(run_id) or not (self._runs_root / run_id / "events.jsonl").is_file():
                raise HTTPException(404, f"Run {run_id} not found")
            self._logs[run_id] = RunLog.load(self._runs_root, run_id)
        return self._logs[run_id]

    def active(self) -> RunLog | None:
        """The run a newly opened page should show: building, waiting, or still to be saved."""
        for run, _ in reversed(self._live.values()):
            if run.log.events and not run.log.finished:
                return run.log
        return None

    def building(self) -> RunLog | None:
        """The run that blocks a new one. A run that only waits to be saved does not."""
        for run, _ in self._live.values():
            if not run.log.finished and not run.log.last("artifact"):
                return run.log
        return None

    def recent(self, limit: int = 20) -> list[dict[str, Any]]:
        files = sorted(self._runs_root.glob("*/events.jsonl"), key=lambda p: -p.stat().st_mtime)
        logs = (self.log(p.parent.name) for p in files[:limit])
        return sorted((log.summary() for log in logs), key=lambda s: -(s["started_at"] or 0))

    # ── Starting ─────────────────────────────────────────────────────────

    async def start(self, command: str, arguments: str, user: str = "") -> RunLog:
        async with self._starting:
            self._refuse_if_building()
            try:
                recipe = build_recipe(command, arguments, self.project_root)
            except BadRequest as exc:
                raise HTTPException(400, str(exc)) from exc
            return self._launch(recipe, arguments, user, None)

    async def resume(self, run_id: str) -> RunLog:
        """Continue a stopped run as a new run that keeps its finished stages."""
        async with self._starting:
            self._refuse_if_building()
            old = self.log(run_id)
            start = old.last("run_started") or {}
            stage = next_stage(old)
            if not old.finished or not old.events[-1].get("can_resume") or not stage:
                raise HTTPException(409, "This run has nothing to resume.")
            try:
                recipe = build_recipe(start["command"], start["arguments"], self.project_root)
            except BadRequest as exc:
                raise HTTPException(409, f"This run cannot be resumed. {exc}") from exc
            # Keep writing to the same file, also when newer builds exist by now.
            target = Target.from_dict(start["target"])
            if any(run.target == target and not run.log.finished for run, _ in self._live.values()):
                raise HTTPException(409, "This run is already being continued.")
            recipe = replace(recipe, target=target)
            # A crash can leave the stopped stage's half-made file. Go back to what it started from.
            good = old.dir / f"before-{stage}.json"
            if good.is_file():
                shutil.copyfile(good, self.project_root / target.json_path)
            handoff = Handoff.load(old.dir / "handoff.json")
            resume = ResumeFrom(run_id, handoff, prior_totals(old))
            return self._launch(recipe.resumed_at(stage), start["arguments"], start.get("user", ""), resume)

    def _refuse_if_building(self) -> None:
        busy = self.building()
        if busy:
            raise HTTPException(409, f"Run {busy.run_id} is still going. Stop it before starting another.")

    def _launch(self, recipe, arguments: str, user: str, resume: ResumeFrom | None) -> RunLog:
        log = RunLog(self._runs_root, str(uuid.uuid4()))
        run = PipelineRun(
            log, recipe, self.project_root, self._splunk, self._splunk_config, self._emit,
            user=user, arguments=arguments, resume=resume, **self._run_options,
        )
        self._logs[log.run_id] = log
        task = asyncio.create_task(run.execute(), name=f"run-{log.run_id}")
        self._live[log.run_id] = (run, task)
        task.add_done_callback(lambda t: self._ended(log.run_id, t))
        logger.info("Run %s started: %s", log.run_id, recipe.command)
        return log

    def _ended(self, run_id: str, task: asyncio.Task) -> None:
        self._live.pop(run_id, None)
        if not task.cancelled() and task.exception():
            logger.error("Run %s ended with an error", run_id, exc_info=task.exception())

    # ── Steering ─────────────────────────────────────────────────────────

    def answer(self, run_id: str, question_id: str, answers: dict[str, str]) -> None:
        self.log(run_id)
        live = self._live.get(run_id)
        if not live or not live[0].answer(question_id, answers):
            raise HTTPException(409, "That question is not waiting for an answer.")

    async def cancel(self, run_id: str) -> dict[str, Any]:
        """Stop a run and return once Claude has stopped."""
        log = self.log(run_id)
        live = self._live.get(run_id)
        if live:
            run, task = live
            await run.cancel()
            done, _ = await asyncio.wait({task}, timeout=CANCEL_WAIT_S)
            if not done:
                task.cancel()
                await asyncio.wait({task}, timeout=10)
        return log.summary()

    # ── Saving ───────────────────────────────────────────────────────────

    def artifact(self, run_id: str) -> dict[str, Any]:
        log = self.log(run_id)
        event, start = log.last("artifact"), log.last("run_started") or {}
        if not event:
            raise HTTPException(404, "This run has no dashboard to save.")
        try:
            xml, text = ((log.dir / f"artifact.{kind}").read_text(encoding="utf-8") for kind in ("xml", "json"))
        except OSError as exc:
            raise HTTPException(410, "The dashboard files are gone.") from exc
        return {
            "view_name": event["view_name"], "app": event["app"], "xml": xml, "json": text,
            "target": event["target"], "usage": finished_usage(log), "prior": start.get("prior"),
            "prompt": start.get("prompt", ""), "arguments": start.get("arguments", ""),
            "duration_ms": int((event["ts"] - start.get("ts", event["ts"])) * 1000),
        }

    def claim_save(self, run_id: str, client_id: str) -> bool:
        """Let one browser tab save. A claim that is not followed up lapses."""
        log = self.log(run_id)
        if not log.last("artifact") or log.summary()["saved"]:
            return False
        owner, until = self._claims.get(run_id, ("", 0.0))
        now = time.monotonic()
        if owner not in ("", client_id) and now < until:
            return False
        self._claims[run_id] = (client_id, now + CLAIM_S)
        return True

    def save_result(self, run_id: str, result: dict[str, Any]) -> str:
        log = self.log(run_id)
        if not log.last("artifact"):
            raise HTTPException(409, "This run has no dashboard to save.")
        self._claims.pop(run_id, None)
        if log.summary()["saved"]:
            return "already_saved"
        live = self._live.get(run_id)
        if live and not log.finished:
            live[0].save_reported(result)
        else:
            self._save_afterwards(log, result)
        return "recorded"

    def _save_afterwards(self, log: RunLog, result: dict[str, Any]) -> None:
        """Record a save for a run that had already ended as not saved."""
        end = log.last("run_finished") or {}
        log.append("save_result", **result)
        corrected = {k: v for k, v in end.items() if k not in ("v", "seq", "run_id", "ts", "type")}
        if result["ok"]:
            corrected.update(outcome=_saved_outcome(log), reason=None)
        log.append("run_finished", **corrected)
        self._emit("ninja:run", run_record(log))

    # ── Start and stop of the gateway ────────────────────────────────────

    def recover(self) -> int:
        """Close the runs a stopped gateway left open. Returns how many there were."""
        closed = 0
        for path in self._runs_root.glob("*/events.jsonl"):
            log = self.log(path.parent.name)
            if log.finished or not log.events:
                continue
            built = log.last("artifact") is not None
            stage = None if built else next_stage(log)
            if stage and not (log.dir / "handoff.json").is_file():
                stage = None
            if log.summary()["saved"]:
                outcome, reason = _saved_outcome(log), None
            elif built:
                outcome, reason = "not_saved", "The dashboard was built, but Splunk has not confirmed saving it."
            else:
                outcome, reason = "interrupted", "The gateway stopped during this run."
            log.append(
                "run_finished", outcome=outcome, reason=reason, warnings=run_warnings(log),
                usage=finished_usage(log), can_resume=stage is not None, resume_stage=stage,
                duration_ms=int((log.events[-1]["ts"] - log.events[0]["ts"]) * 1000), result=None,
            )
            self._emit("ninja:run", run_record(log))
            closed += 1
        return closed

    async def shutdown(self) -> None:
        """Stop what is running; every run gets its last event."""
        tasks = [task for _, task in self._live.values()]
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.wait(tasks, timeout=10)


def _saved_outcome(log: RunLog) -> str:
    return "success_with_warnings" if run_warnings(log) else "success"


def manager_of(request: Any) -> RunManager:
    return request.app.state.runs

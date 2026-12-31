"""Runs one build: the fixed list of stages, their checks, retries and fallbacks.

Python decides what happens next. An agent only ever does the work of its own
stage, and every claim shown to the user is something Python observed.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import pathlib
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from claude_agent_sdk import AgentDefinition, ClaudeSDKClient

from src.config import SplunkConfig
from src.pipeline import dashboards, discovery, prompts
from src.pipeline.activity import SEARCH_TOOL, describe_tool, tool_detail
from src.pipeline.agent import AgentSession, SessionEvents
from src.pipeline.dashboards import Target, Validation
from src.pipeline.events import RunLog
from src.pipeline.guard import READ_TOOLS, WRITE_TOOLS, command_guard, pipeline_guard
from src.pipeline.handoff import REPORT_SCHEMA, Handoff
from src.pipeline.models import StageLimits, sdk_env
from src.pipeline.recipes import Recipe, Stage
from src.pipeline.records import add_usage, run_record
from src.pipeline.tools import SEARCH_TOOLS, UPDATE_TOOL, splunk_server
from src.pipeline.usage import Usage
from src.readiness import versions
from src.splunk.client import SplunkClient
from src.splunk.redact import redact

logger = logging.getLogger("ninja.pipeline.runner")

MAX_FIXES = 2
SAVE_WAIT_S = 600.0

Emit = Callable[[str, dict[str, Any]], None]


class Cancelled(Exception):
    """The user stopped the run."""


class StageFailed(Exception):
    """A stage without which the run cannot go on."""


@dataclass(frozen=True)
class ResumeFrom:
    run_id: str
    handoff: Handoff
    prior: dict[str, Any]


@dataclass
class _StageState:
    """What happened in the stage that is running now."""

    stage: Stage
    started: float = field(default_factory=time.monotonic)
    attempt: int = 1
    usage: list[Usage] = field(default_factory=list)
    searches_ok: int = 0
    errors_seen: list[str] = field(default_factory=list)
    terminal_reason: str | None = None


@dataclass
class _Inspection:
    """Python's own check of a stage's result."""

    validation: Validation
    empty_panels: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.validation.ok


class PipelineRun(SessionEvents):
    def __init__(
        self,
        log: RunLog,
        recipe: Recipe,
        root: pathlib.Path,
        splunk: SplunkClient,
        splunk_config: SplunkConfig,
        emit: Emit,
        *,
        user: str = "",
        arguments: str = "",
        resume: ResumeFrom | None = None,
        make_client: Callable[..., Any] = ClaudeSDKClient,
    ) -> None:
        self.log = log
        self.recipe = recipe
        self.target = recipe.target
        self.cancelled = False
        self._root = root
        self._splunk = splunk
        self._splunk_config = splunk_config
        self._emit = emit
        self._user = user
        self._arguments = arguments
        self._resume = resume
        self._make_client = make_client
        self._session: AgentSession | None = None
        self._state: _StageState | None = None
        self._warnings: list[str] = []
        self._usage: list[Usage] = []
        self._started = time.monotonic()
        self._started_at = time.time()
        self._tools: dict[str, tuple[float, str, dict[str, Any]]] = {}
        self._texts = 0
        self._questions: dict[str, asyncio.Future] = {}
        self._save_over = asyncio.Event()
        self._save_ok = False
        self._checked_sources: dict[str, Any] | None = None
        self._result_text = ""
        project = recipe.target.project if recipe.target else recipe.args.project
        self._whole_command = any(s.key == "command" for s in recipe.stages)
        self._guard = command_guard(root) if self._whole_command else pipeline_guard(root, project)
        self.handoff = resume.handoff.model_copy(update={"run_id": log.run_id}) if resume else Handoff(
            run_id=log.run_id,
            request=recipe.args.text,
            layout="absolute" if recipe.args.flags.get("layout") == "absolute" else "grid",
            target=recipe.target.to_dict() if recipe.target else {},
            theme_file=recipe.theme_file,
        )

    # ── The run ──────────────────────────────────────────────────────────

    async def execute(self) -> None:
        """Run every stage and always end with ``run_finished``."""
        v = versions()
        self.log.append(
            "run_started",
            command=self.recipe.command, title=self.recipe.title, prompt=self.recipe.args.text,
            arguments=self._arguments, user=self._user,
            stages=[s.info() for s in self.recipe.stages],
            target=self.target.to_dict() if self.target else None,
            resumed_from=self._resume.run_id if self._resume else None,
            prior=self._resume.prior if self._resume else None,
            app_version=v["app"], sdk_version=v["sdk"], claude_code_version=v["claude_code"],
        )
        try:
            await self._stages()
            if not self.recipe.saves:
                self._finish("success_with_warnings" if self._warnings else "success")
        except Cancelled:
            self._finish("cancelled", "You stopped the build.")
        except StageFailed as exc:
            self._finish("failed", str(exc))
        except asyncio.CancelledError:
            self._finish("cancelled" if self.cancelled else "interrupted",
                         "You stopped the build." if self.cancelled else "The gateway stopped during this run.")
            raise
        except Exception as exc:
            logger.exception("Run %s failed", self.log.run_id)
            self._finish("failed", f"The gateway hit an internal error: {type(exc).__name__}: {exc}")
        finally:
            await self._close_session()

    async def _stages(self) -> None:
        todo = [s for s in self.recipe.stages if not s.skip_reason and not s.carried]
        for stage in todo:
            self._check_cancelled()
            if stage.key == "save":
                await self._save(stage)
            elif stage.key == "validate":
                await self._validate_only(stage)
            elif stage.key == "command":
                await self._command(stage)
            else:
                await self._agent_stage(stage)

    async def _agent_stage(self, stage: Stage) -> None:
        self._begin(stage)
        path = self._path()
        if stage.key == "builder":
            facts, line = await discovery.discover(self._splunk, self.recipe.args.text)
            self.handoff.data = facts
            if line:
                self._milestone("data", "Found the data", detail=line)
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o775)
            # A leftover from an earlier build of the same name must not pass for this one's result.
            path.unlink(missing_ok=True)
            path.with_suffix(".xml").unlink(missing_ok=True)
            task = prompts.build_task(self._root, self.recipe, self.handoff)
        else:
            if not path.exists():
                self._take_source(path)
            if stage.key == "optimizer":
                task = prompts.optimize_task(self._root, self.recipe, self.handoff)
            elif stage.key == "tuner":
                same = self._session is not None and self._session.usable
                task = prompts.tune_task(self._root, self.recipe, self.handoff, same_session=same)
            else:
                task = prompts.theme_task(self._root, self.recipe, self.handoff)
        await self._work(stage, task)
        # The tuner continues in the optimizer's session; every other stage gets its own.
        if stage.key != "optimizer":
            await self._close_session()

    def _take_source(self, path: pathlib.Path) -> None:
        """Start from the source dashboard, which itself is never written to."""
        if not self.recipe.source:
            raise StageFailed("The dashboard file from the earlier stages is gone.")
        dashboards.save(path, dashboards.load(self._root / self.recipe.source))

    async def _work(self, stage: Stage, task: str) -> None:
        """Ask, check, let the agent fix what the check found, and keep the last valid version."""
        path = self._path()
        first = stage.key in ("builder", "command")
        before = None if first else dashboards.load(path)
        if before is not None:
            dashboards.save(self.log.dir / f"before-{stage.key}.json", before)
        state = self._state
        problem = ""
        asked_about_empty = False
        inspection: _Inspection | None = None

        for attempt in range(1, MAX_FIXES + 2):
            state.attempt = attempt
            reply = await (await self._open_session(stage)).ask(task)
            state.usage.append(reply.usage)
            state.terminal_reason = reply.terminal_reason
            self._check_cancelled()
            if reply.report:
                self._report = reply.report
            self._result_text = reply.text
            inspection = await self._inspect(stage, before)
            self._check_cancelled()
            if reply.error:
                # A stage that ran out of time may still have left a good result.
                problem = reply.error
                changed = path.exists() and (before is None or dashboards.load(path) != before)
                if inspection.ok and changed:
                    self._warnings.append(f"{stage.label}: {reply.error}. Its result passed every check and was kept.")
                    self._complete(stage, before, inspection)
                    return
                break
            if inspection.ok and (asked_about_empty or not inspection.empty_panels or not first):
                self._complete(stage, before, inspection)
                return
            problem = "; ".join(inspection.validation.errors[:3])
            state.errors_seen += inspection.validation.errors
            notes = list(inspection.validation.errors)
            if inspection.empty_panels:
                asked_about_empty = True
                notes += [f"{p} shows no data. Correct its search, unless that really is the right answer."
                          for p in inspection.empty_panels]
            if attempt <= MAX_FIXES:
                task = prompts.fix_task(notes)
            elif inspection.ok:
                self._complete(stage, before, inspection)
                return

        if before is None:
            self._end(stage, "failed", problem, inspection)
            raise StageFailed(f"{stage.label} did not produce a working dashboard: {problem}")
        dashboards.save(path, before)
        self._checked_sources = None
        self._warnings.append(f"{stage.label} did not succeed ({problem}). The dashboard from the stage before it was kept.")
        self._end(stage, "failed", problem, inspection, kept_previous=True)
        await self._close_session()

    _report: dict[str, Any] | None = None

    def _complete(self, stage: Stage, before: dict[str, Any] | None, inspection: _Inspection) -> None:
        after = dashboards.load(self._path())
        if stage.key == "builder" and self._skips("theme"):
            after = dashboards.drop_placeholders(after)
            dashboards.save(self._path(), after)
        self._describe_change(stage, before, after)
        self.handoff.add_report(stage.key, self._report or {})
        self._report = None
        self.handoff.validation = inspection.validation.to_dict()
        self._save_handoff()
        self._end(stage, "complete", None, inspection)

    def _describe_change(self, stage: Stage, before: dict | None, after: dict) -> None:
        now = dashboards.describe(after)
        if stage.key == "optimizer" and before:
            was = dashboards.describe(before)
            if was["searches"] != now["searches"]:
                self._milestone("merged", f"Merged {was['searches']} searches into {now['searches']}")
            else:
                self._milestone("merged", f"Searches were already merged ({now['searches']})")
        elif stage.key in ("tuner", "theme") and before:
            changed = sum(
                1 for k, v in after["visualizations"].items()
                if v.get("dataSources") and v != before["visualizations"].get(k)
            )
            verb = "Tuned" if stage.key == "tuner" else "Colored"
            self._milestone("panels", f"{verb} {changed} of {now['panels']} panels")

    # ── Checks ───────────────────────────────────────────────────────────

    async def _inspect(self, stage: Stage, before: dict[str, Any] | None) -> _Inspection:
        """Validate the file, run its searches, and check what the stage promised."""
        path = self._path()
        found = dashboards.validate(path)
        inspection = _Inspection(found)
        if found.ok:
            dashboard = dashboards.load(path)
            if stage.key == "theme":
                left = dashboards.placeholders(dashboard)
                if left and not self._theme_uses_placeholder():
                    found.errors.append(f"{left} colours are still the {dashboards.PLACEHOLDER} placeholder")
                else:
                    self._milestone("placeholders", "No placeholder colors left")
            await self._check_searches(dashboard, inspection)
        if found.ok:
            self._milestone("validation", "Validation passed",
                            detail=f"{len(found.warnings)} warnings" if found.warnings else None)
        else:
            n = len(found.errors)
            self._milestone("validation", f"Validation found {n} {'problem' if n == 1 else 'problems'}",
                            "warn", "; ".join(found.errors[:3]))
        return inspection

    async def _check_searches(self, dashboard: dict[str, Any], inspection: _Inspection) -> None:
        # Tuning and colors do not touch the searches; do not run the same ones again.
        relevant = {k: dashboard.get(k) for k in ("dataSources", "defaults", "inputs")}
        if relevant == self._checked_sources:
            return
        earlier = {p: s["rows"] for s in self.handoff.searches for p in s["panels"]}
        checks = await dashboards.check_searches(self._splunk, dashboard)
        for check in checks:
            if check.error:
                inspection.validation.errors.append(f"Search {check.source} fails: {check.error}")
            elif not check.rows:
                if any(earlier.get(p) for p in check.panels):
                    inspection.validation.errors.append(
                        f"Search {check.source} returned data before this stage and returns none now")
                else:
                    inspection.empty_panels += check.panels
        if inspection.ok:
            self._checked_sources = relevant
            self.handoff.searches = [c.to_dict() for c in checks]
        good = sum(1 for c in checks if c.rows and not c.error)
        self._milestone(
            "data_check",
            f"All {good} searches return data" if good == len(checks) else f"{good} of {len(checks)} searches return data",
            "ok" if good == len(checks) else "warn",
            f"slowest {max((c.run_ms for c in checks), default=0) / 1000:.1f} s",
        )

    def _theme_uses_placeholder(self) -> bool:
        return dashboards.PLACEHOLDER in (self._root / self.recipe.theme_file).read_text(encoding="utf-8")

    async def _validate_only(self, stage: Stage) -> None:
        self._begin(stage)
        path = self._root / self.recipe.source
        found = dashboards.validate(path)
        inspection = _Inspection(found)
        if found.ok:
            await self._check_searches(dashboards.load(path), inspection)
        n = len(found.errors)
        self._milestone("validation", "Validation passed" if found.ok else f"Validation found {n} problems",
                        "ok" if found.ok else "error")
        lines = [f"Error: {e}" for e in found.errors] + [f"Warning: {w}" for w in found.warnings]
        lines += [f"No data: {p}" for p in inspection.empty_panels]
        self._result_text = "\n".join(lines) or "No problems found."
        self._end(stage, "complete" if found.ok else "failed", None if found.ok else f"{n} problems", inspection)

    # ── Whole commands ───────────────────────────────────────────────────

    async def _command(self, stage: Stage) -> None:
        self._begin(stage)
        task = prompts.command_task(self._root, self.recipe)
        if self.target:
            await self._work(stage, task)
            await self._close_session()
            return
        reply = await (await self._open_session(stage)).ask(task)
        self._state.usage.append(reply.usage)
        self._state.terminal_reason = reply.terminal_reason
        await self._close_session()
        self._check_cancelled()
        self._result_text = reply.text
        if reply.error:
            self._end(stage, "failed", reply.error)
            raise StageFailed(f"{stage.label} failed: {reply.error}")
        if self.recipe.saves:
            self.target = self._newest_output()
            if self.target is None:
                self._end(stage, "failed", "No dashboard file was written")
                raise StageFailed(f"{stage.label} wrote no dashboard file.")
        self._end(stage, "complete")

    def _newest_output(self) -> Target | None:
        files = [p for p in self._root.glob("projects/*/dashboards/*.json") if p.stat().st_mtime >= self._started_at]
        for path in sorted(files, key=lambda p: -p.stat().st_mtime):
            target = Target.from_file(path.relative_to(self._root).as_posix())
            if target:
                return target
        return None

    # ── Saving ───────────────────────────────────────────────────────────

    async def _save(self, stage: Stage) -> None:
        """Offer the dashboard to the browser and wait until Splunk has confirmed it."""
        path = self._path()
        xml = dashboards.write_xml(path)
        self._write_plan()
        counts = dashboards.describe(dashboards.load(path))
        self.log.append(
            "artifact", view_name=self.target.view_name, app="Splunk_Ninja",
            json_path=path.relative_to(self._root).as_posix(), xml_path=xml.relative_to(self._root).as_posix(),
            panels=counts["panels"], data_sources=counts["data_sources"], target=self.target.to_dict(),
        )
        self._begin(stage)
        try:
            await asyncio.wait_for(self._save_over.wait(), timeout=SAVE_WAIT_S)
        except asyncio.TimeoutError:
            pass
        except asyncio.CancelledError:
            self._not_saved(stage)
            raise
        if not self._save_ok:
            self._not_saved(stage)
            return
        self._milestone("saved", "Splunk has the dashboard and its build record")
        self._end(stage, "complete")
        self._finish("success_with_warnings" if self._warnings else "success")

    def _not_saved(self, stage: Stage) -> None:
        self._end(stage, "failed", "No save was confirmed")
        self._finish("not_saved", "The dashboard was built, but Splunk has not confirmed saving it.")

    def save_reported(self, result: dict[str, Any]) -> None:
        self.log.append("save_result", **result)
        if result["ok"]:
            self._save_ok = True
            self._save_over.set()
        else:
            self._milestone("saved", "Saving failed", "error", result.get("error"))

    def _write_plan(self) -> None:
        """Keep the request next to the dashboard; a later update reads it."""
        if self.recipe.command != "dash:studio:create":
            return
        t = self.target
        panels = "\n".join(f"- {k}: {v}" for k, v in self.handoff.panels.items())
        text = (f"# {t.dashboard_name}\n\n{self.recipe.args.text}\n\n**App:** {t.project}\n"
                f"**Layout:** {self.handoff.layout}\n**Theme:** {t.theme or 'none'}\n\n## Panels\n\n{panels}\n")
        plan = self._root / "projects" / t.project / "plans" / f"{t.view_name}.md"
        plan.parent.mkdir(parents=True, exist_ok=True)
        plan.write_text(text, encoding="utf-8")

    # ── Sessions ─────────────────────────────────────────────────────────

    async def _open_session(self, stage: Stage) -> AgentSession:
        if self._session and self._session.usable:
            return self._session
        await self._close_session()
        session = AgentSession(stage.limits, self, self._make_client, **self._options(stage, stage.limits))
        await session.__aenter__()
        self._session = session
        return session

    async def _close_session(self) -> None:
        session, self._session = self._session, None
        if session:
            await session.__aexit__(None, None, None)

    def _options(self, stage: Stage, limits: StageLimits) -> dict[str, Any]:
        common = {"cwd": str(self._root), "setting_sources": [], "env": sdk_env()}
        if stage.key == "command":
            cfg = self._splunk_config
            return {
                **common,
                "system_prompt": {"type": "preset", "preset": "claude_code"},
                "permission_mode": "bypassPermissions",
                "mcp_servers": {"splunk": splunk_server(self._splunk)},
                "agents": _helper_agents(self._root),
                # The project's own scripts read their sign-in from the environment.
                "env": {**sdk_env(), "SPLUNK_HOST": cfg.host,
                        "SPLUNK_USERNAME": cfg.username, "SPLUNK_PASSWORD": cfg.password,
                        "SPLUNK_USER": cfg.username, "SPLUNK_PASS": cfg.password},
            }
        built_in = sorted(READ_TOOLS | {"Write", "Edit"})
        builder = stage.key == "builder"
        server = splunk_server(self._splunk, None if builder else self._path)
        return {
            **common,
            "system_prompt": prompts.system_prompt(self._root, stage.key),
            "permission_mode": "default",
            "tools": [*built_in, *(["AskUserQuestion"] if builder else [])],
            "allowed_tools": [*built_in, *SEARCH_TOOLS, *([] if builder else [UPDATE_TOOL])],
            "mcp_servers": {"splunk": server},
            "output_format": {"type": "json_schema", "schema": REPORT_SCHEMA},
        }

    # ── What the session tells us ────────────────────────────────────────

    def text(self, text: str) -> None:
        self._texts += 1
        self._activity(f"text-{self._texts}", "text", "ok", message=text[:500])

    def refusal(self, tool: str, tool_input: dict[str, Any]) -> str | None:
        return self._guard.refusal(tool, tool_input)

    def tool_started(self, tool_id: str, tool: str, tool_input: dict[str, Any]) -> None:
        self._tools[tool_id] = (time.monotonic(), tool, tool_input)
        self._activity(tool_id, "tool", "running", tool=tool, message=describe_tool(tool, tool_input),
                       detail=redact(tool_detail(tool, tool_input)))

    def tool_denied(self, tool_id: str, tool: str, tool_input: dict[str, Any], reason: str) -> None:
        self._activity(tool_id, "tool", "denied", tool=tool, message=describe_tool(tool, tool_input), detail=reason)
        self._tool_record(tool_id, tool, tool_input, "denied", 0, None, None, reason)

    def tool_ended(self, tool_id: str, tool: str, ok: bool, response: Any, duration_ms: int | None) -> None:
        started, _, tool_input = self._tools.pop(tool_id, (time.monotonic(), tool, {}))
        took = duration_ms if duration_ms is not None else int((time.monotonic() - started) * 1000)
        text = _response_text(response)
        # A tool that ran but reports an error still "succeeds" for the SDK.
        ok = ok and not text.startswith("ERROR:")
        rows = run_ms = None
        if tool == SEARCH_TOOL and (m := re.match(r"rows=(\d+) run_ms=(\d+)", text)):
            rows, run_ms = int(m[1]), int(m[2])
        error = None if ok else redact(text[:500])
        self._activity(tool_id, "tool", "ok" if ok else "error", tool=tool,
                       message=describe_tool(tool, tool_input),
                       detail=error or redact(tool_detail(tool, tool_input)), duration_ms=took, rows=rows)
        self._tool_record(tool_id, tool, tool_input, "ok" if ok else "error", took, rows, run_ms, error)
        if not ok or not self._state:
            return
        if rows is not None:
            self._state.searches_ok += 1
            if rows and self._state.stage.key == "builder":
                self._milestone_once("data", "Found the data")
            n = self._state.searches_ok
            self._milestone("searches", f"Tested {n} {'search' if n == 1 else 'searches'}")
        elif tool in WRITE_TOOLS and self.target and str(tool_input.get("file_path", "")).endswith(
            pathlib.PurePath(self.target.json_path).name
        ):
            with contextlib.suppress(OSError, ValueError):
                counts = dashboards.describe(dashboards.load(self._path()))
                self._milestone("written", "Dashboard written",
                                detail=f"{counts['panels']} panels, {counts['data_sources']} data sources")

    async def ask_user(self, question_id: str, questions: list[dict[str, Any]]) -> dict[str, str] | None:
        if self.cancelled:
            return None
        waiting = self._questions[question_id] = asyncio.get_running_loop().create_future()
        self.log.append("question", stage=self._stage_key(), question_id=question_id, questions=questions)
        try:
            answers = await waiting
        finally:
            self._questions.pop(question_id, None)
        if answers is not None:
            self.log.append("question_answered", stage=self._stage_key(), question_id=question_id, answers=answers)
        return answers

    def answer(self, question_id: str, answers: dict[str, str]) -> bool:
        """Deliver the user's answers. False when that question is not waiting."""
        waiting = self._questions.get(question_id)
        if waiting is None or waiting.done():
            return False
        waiting.set_result(answers)
        return True

    async def cancel(self) -> None:
        self.cancelled = True
        self._save_over.set()  # a finished dashboard stays; only the waiting ends
        for waiting in self._questions.values():
            if not waiting.done():
                waiting.set_result(None)
        if self._session:
            await self._session.interrupt()

    # ── Writing the log ──────────────────────────────────────────────────

    def _begin(self, stage: Stage) -> None:
        self._state = _StageState(stage)
        info = stage.info()
        self.log.append("stage_started", stage=stage.key, model=info["model"], effort=info["effort"], attempt=1)

    def _end(self, stage: Stage, status: str, reason: str | None = None,
             inspection: _Inspection | None = None, *, kept_previous: bool = False) -> None:
        state, self._state = self._state, None
        usage = Usage.total(state.usage)
        self._usage.append(usage)
        took = int((time.monotonic() - state.started) * 1000)
        found = inspection.validation if inspection else None
        note = self.handoff.stages[-1] if self.handoff.stages else None
        summary = note.summary if note and note.stage == stage.key and status == "complete" else ""
        spent = usage.to_dict() if state.usage else None
        self.log.append(
            "stage_finished", stage=stage.key, status=status, reason=reason, kept_previous=kept_previous,
            summary=summary, duration_ms=took, usage=spent, validation=found.to_dict() if found else None,
        )
        numbers = {k: v for k, v in (spent or {}).items() if k != "models"}
        self._emit("ninja:stage", {
            "run_id": self.log.run_id, "stage": stage.key, "label": stage.label, "status": status,
            "reason": reason, "attempt": state.attempt, "effort": stage.limits.effort if stage.limits else None,
            "duration_ms": took, "api_ms": usage.api_ms, **numbers, "retries": state.attempt - 1,
            "validator_errors": len(state.errors_seen), "validator_warnings": len(found.warnings) if found else 0,
            "validator_rules": sorted({dashboards.rule_name(e) for e in state.errors_seen}),
            "kept_previous": kept_previous, "terminal_reason": state.terminal_reason,
        })

    def _finish(self, outcome: str, reason: str | None = None) -> None:
        if self.log.finished:
            return
        if self._state:
            self._end(self._state.stage, "cancelled" if outcome in ("cancelled", "interrupted") else "failed", reason)
        for lesson in self.handoff.lessons:
            logger.info("Proposed lesson from run %s: %s", self.log.run_id, lesson)
        self._save_handoff()
        resume = self.next_stage() if outcome in ("failed", "cancelled", "interrupted") else None
        self.log.append(
            "run_finished", outcome=outcome, reason=reason, warnings=self._warnings,
            duration_ms=int((time.monotonic() - self._started) * 1000),
            usage=Usage.total(self._usage).to_dict(), can_resume=resume is not None, resume_stage=resume,
            result=self._result_text if not self.recipe.saves else None,
        )
        self._emit("ninja:run", run_record(self.log))

    def next_stage(self) -> str | None:
        return next_stage(self.log)

    def _milestone(self, key: str, label: str, state: str = "ok", detail: str | None = None) -> None:
        self.log.append("milestone", stage=self._stage_key(), key=key, label=label, state=state, detail=detail)

    def _milestone_once(self, key: str, label: str) -> None:
        stage = self._stage_key()
        if not any(e["type"] == "milestone" and e["stage"] == stage and e["key"] == key for e in self.log.events):
            self._milestone(key, label)

    def _activity(self, activity_id: str, kind: str, status: str, *, message: str, tool: str | None = None,
                  detail: str | None = None, duration_ms: int | None = None, rows: int | None = None) -> None:
        self.log.append("activity", stage=self._stage_key(), activity_id=activity_id, kind=kind, status=status,
                        tool=tool, message=message, detail=detail, duration_ms=duration_ms, rows=rows)

    def _tool_record(self, tool_id: str, tool: str, tool_input: dict[str, Any], status: str,
                     took: int, rows: int | None, run_ms: int | None, error: str | None) -> None:
        self._emit("ninja:tool", {
            "run_id": self.log.run_id, "stage": self._stage_key(), "tool": tool, "activity_id": tool_id,
            "ok": status == "ok", "status": status, "duration_ms": took, "message": describe_tool(tool, tool_input),
            "search": tool_input.get("query") if tool == SEARCH_TOOL else None,
            "search_run_ms": run_ms, "rows": rows, "error": error,
        })

    def _save_handoff(self) -> None:
        self.handoff.save(self.log.dir / "handoff.json")

    # ── Small helpers ────────────────────────────────────────────────────

    def _path(self) -> pathlib.Path:
        return self._root / self.target.json_path

    def _stage_key(self) -> str:
        return self._state.stage.key if self._state else self.recipe.stages[-1].key

    def _skips(self, key: str) -> bool:
        return any(s.key == key and s.skip_reason for s in self.recipe.stages)

    def _check_cancelled(self) -> None:
        if self.cancelled:
            raise Cancelled


def next_stage(log: RunLog) -> str | None:
    """The first stage without a usable result; ``None`` when nothing is left to resume."""
    start = log.last("run_started")
    if not start or not start.get("target"):
        return None
    done = log.finished_stages()
    for stage in start["stages"]:
        if stage["state"] != "skipped" and stage["key"] not in done:
            return stage["key"]
    return None


def _response_text(response: Any) -> str:
    """Tool responses arrive as text, as content blocks, or as a tool's own dict."""
    if isinstance(response, list):
        return "\n".join(b.get("text", "") for b in response if isinstance(b, dict))
    return response if isinstance(response, str) else ""


def _helper_agents(root: pathlib.Path) -> dict[str, AgentDefinition]:
    """The project's agents, for commands that start them, with the Splunk tools added."""
    agents: dict[str, AgentDefinition] = {}
    for path in (root / ".claude" / "agents").glob("*.md"):
        m = re.match(r"\A---\n(.*?)\n---\n(.*)", path.read_text(encoding="utf-8"), re.S)
        if not m:
            continue
        head = dict(re.findall(r"^(name|model|description):\s*(.+)$", m[1], re.M))
        tools = re.findall(r"^\s+-\s+(\S+)$", m[1], re.M)
        if head.get("name"):
            agents[head["name"]] = AgentDefinition(
                description=head.get("description", head["name"]), prompt=m[2],
                tools=[*tools, *SEARCH_TOOLS] if tools else None, model=head.get("model"),
            )
    return agents


def prior_totals(log: RunLog) -> dict[str, Any]:
    """What a run and the runs it resumed have cost so far."""
    start, end = log.last("run_started") or {}, log.last("run_finished") or {}
    earlier = start.get("prior") or {}
    return {
        "usage": add_usage(earlier.get("usage"), end.get("usage")),
        "duration_ms": (earlier.get("duration_ms") or 0) + (end.get("duration_ms") or 0),
    }


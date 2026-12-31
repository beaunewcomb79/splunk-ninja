"""The pipeline: stage order, hand-offs, retries, fallbacks, questions, cancel, save, resume."""

from __future__ import annotations

import asyncio
import json

import pytest
from fastapi import HTTPException

from src.pipeline import agent as agent_mod
from src.pipeline.events import RunLog
from src.pipeline.recipes import build_recipe
from src.splunk.client import SearchError
from src.splunk.redact import register_secret
from tests.pipeline_fakes import (
    ARGS, SAVED, FakeSplunk, dashboard, make_manager, nothing, project, target, until, writes,
)


@pytest.fixture
def root(tmp_path):
    return project(tmp_path)


def of(log, type_, **match):
    return [e for e in log.events if e["type"] == type_ and all(e.get(k) == v for k, v in match.items())]


def good_script(root):
    """Builder, optimizer, tuner and theme, each doing its job at the first try."""
    return [
        writes(root, dashboard()),
        nothing,
        writes(root, dashboard(majorFontSize=48)),
        writes(root, dashboard(colour="#112233", majorFontSize=48)),
    ]


async def build(root, script, splunk=None, args=ARGS, save=SAVED):
    """Run a build to its end, saving it like the browser does."""
    manager, claude, emitted = make_manager(root, script, splunk)
    log = await manager.start("dash:studio:create", args, "beau")
    await until(lambda: log.finished or (of(log, "artifact") and of(log, "stage_started", stage="save")))
    if save and not log.finished:
        manager.save_result(log.run_id, save)
        await until(lambda: log.finished or not save["ok"])
    return manager, claude, emitted, log


# ── Order and hand-offs ──────────────────────────────────────────────────


async def test_stages_run_in_the_announced_order(root):
    _, claude, _, log = await build(root, good_script(root))
    announced = [s["key"] for s in log.events[0]["stages"]]
    assert announced == ["builder", "optimizer", "tuner", "theme", "save"]
    assert [e["stage"] for e in of(log, "stage_started")] == announced
    assert [e["status"] for e in of(log, "stage_finished")] == ["complete"] * 5
    assert log.events[-1]["type"] == "run_finished" and log.events[-1]["outcome"] == "success"


async def test_event_numbers_have_no_gaps_and_the_file_matches(root):
    _, _, _, log = await build(root, good_script(root))
    assert [e["seq"] for e in log.events] == list(range(1, len(log.events) + 1))
    assert RunLog.load(log.dir.parent, log.run_id).events == log.events


async def test_optimizer_and_tuner_share_a_session_and_the_others_do_not(root):
    _, claude, _, _ = await build(root, good_script(root))
    assert [s.asked for s in claude.sessions] == [1, 2, 1]
    assert all(s.closed for s in claude.sessions)


async def test_later_stages_get_what_earlier_ones_learned(root):
    async def builder(session):
        await writes(root, dashboard())(session)
        return {"structured_output": {
            "summary": "Built it.", "data_found": ["rt is in seconds"], "decisions": ["Errors are status 400 and up"],
            "panels": [{"id": "viz_total", "purpose": "All requests; high is good"}],
            "open_issues": [], "lessons": ["Option x does not exist"]}}

    _, claude, _, log = await build(root, [builder, *good_script(root)[1:]])
    optimizer, _tuner, theme = claude.prompts[1:]
    for text in ("rt is in seconds", "Errors are status 400 and up", "All requests; high is good"):
        assert text in optimizer and text in theme
    assert "ds_total: 1 rows" in optimizer  # Python's own search check
    saved = json.loads((log.dir / "handoff.json").read_text())
    assert saved["lessons"] == ["Option x does not exist"]


async def test_stages_do_not_load_project_settings_and_have_no_shell(root):
    _, claude, _, _ = await build(root, good_script(root))
    for session in claude.sessions:
        options = session.options
        assert options.setting_sources == [] and options.verbatim_prompts and options.strict_mcp_config
        assert "Bash" not in options.tools and "Agent" not in options.tools
        assert options.max_turns and options.max_budget_usd and options.fallback_model


async def test_quick_test_only_builds(root):
    script = [writes(root, dashboard(), theme="")]
    _, claude, _, log = await build(root, script, args=ARGS.replace("--theme test-theme", "") + " --quick")
    states = {s["key"]: s["state"] for s in log.events[0]["stages"]}
    assert states == {"builder": "pending", "optimizer": "skipped", "tuner": "skipped", "theme": "skipped", "save": "pending"}
    assert len(claude.prompts) == 1
    # Without a theme stage nothing would replace the black placeholders.
    assert "#000000" not in target(root, theme="").read_text()


# ── Retry and fallback ───────────────────────────────────────────────────


async def test_validation_errors_go_back_to_the_same_session(root):
    broken = dashboard()
    broken["visualizations"]["viz_total"]["type"] = "splunk.nope"
    script = [writes(root, broken), *good_script(root)]
    _, claude, emitted, log = await build(root, script)
    assert claude.sessions[0].asked == 2
    assert "splunk.nope" in claude.prompts[1]
    assert log.events[-1]["outcome"] == "success"
    [stage] = [e for st, e in emitted if st == "ninja:stage" and e["stage"] == "builder"]
    assert stage["retries"] == 1 and stage["validator_errors"] == 1
    assert stage["validator_rules"] == ["visualization-has-unknown-type"]


async def test_a_failing_search_counts_as_an_error(root):
    splunk = FakeSplunk()
    splunk.errors["index=bad"] = "Unknown index"
    script = [writes(root, dashboard(query="index=bad | stats count")), *good_script(root)]
    _, claude, _, log = await build(root, script, splunk)
    assert "Unknown index" in claude.prompts[1]
    assert log.events[-1]["outcome"] == "success"


async def test_an_empty_panel_is_questioned_once_and_then_accepted(root):
    splunk = FakeSplunk()
    splunk.rows["index=web | stats"] = 0
    script = [writes(root, dashboard()), nothing, *good_script(root)[1:]]
    _, claude, _, log = await build(root, script, splunk)
    assert "Total shows no data" in claude.prompts[1]
    assert log.events[-1]["outcome"] == "success"
    assert of(log, "milestone", key="data_check")[-1]["state"] == "warn"


async def test_the_build_fails_after_two_fixes(root):
    manager, claude, _, log = await build(root, [nothing, nothing, nothing])
    end = log.events[-1]
    assert len(claude.prompts) == 3
    assert end["outcome"] == "failed" and "was not written" in end["reason"]
    assert end["can_resume"] and end["resume_stage"] == "builder"
    assert not of(log, "artifact")


async def test_building_the_same_dashboard_again_leaves_the_earlier_build_alone(root):
    path = target(root)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(dashboard()))
    _, _, _, log = await build(root, [nothing, nothing, nothing])
    assert log.events[-1]["outcome"] == "failed"
    assert log.events[0]["target"]["build_seq"] == 2
    assert json.loads(path.read_text()) == dashboard()


async def test_a_failed_later_stage_keeps_the_last_valid_version(root):
    broken = writes(root, {"not": "a dashboard"})
    script = [writes(root, dashboard()), broken, broken, broken, nothing, writes(root, dashboard(colour="#112233"))]
    _, claude, _, log = await build(root, script)
    [optimizer] = of(log, "stage_finished", stage="optimizer")
    assert optimizer["status"] == "failed" and optimizer["kept_previous"]
    end = log.events[-1]
    assert end["outcome"] == "success_with_warnings" and "Optimize did not succeed" in end["warnings"][0]
    assert json.loads(target(root).read_text()) == dashboard(colour="#112233")
    # The tuner cannot continue in the broken session, so it starts its own with the dashboard in the prompt.
    assert [s.asked for s in claude.sessions] == [1, 3, 1, 1]
    assert '"viz_total"' in claude.prompts[4]


async def test_leftover_placeholder_colours_fail_the_theme_stage(root):
    script = [*good_script(root)[:3], nothing, nothing, nothing]
    _, claude, _, log = await build(root, script)
    assert "placeholder" in claude.prompts[4]
    assert of(log, "stage_finished", stage="theme")[0]["kept_previous"]
    assert log.events[-1]["outcome"] == "success_with_warnings"


async def test_a_search_that_lost_its_data_is_an_error(root):
    splunk = FakeSplunk()
    splunk.rows["index=other"] = 0
    lost = writes(root, dashboard(query="index=other | stats count"))
    _, claude, _, log = await build(root, [writes(root, dashboard()), lost, lost, lost, *good_script(root)[2:]], splunk)
    assert "showed data before this stage" in claude.prompts[2]
    assert of(log, "stage_finished", stage="optimizer")[0]["kept_previous"]


async def test_a_stuck_stage_is_stopped_and_a_good_result_kept(root, monkeypatch):
    from src.pipeline import recipes
    from dataclasses import replace
    monkeypatch.setattr(recipes, "BUILD", replace(recipes.BUILD, limits=replace(recipes.BUILD.limits, timeout_s=0)))

    async def stuck(session):
        await writes(root, dashboard())(session)
        await session.interrupted.wait()
        return {"subtype": "error_during_execution", "is_error": True, "terminal_reason": "aborted_tools",
                "structured_output": None}

    _, _, _, log = await build(root, [stuck, *good_script(root)[1:]])
    end = log.events[-1]
    assert end["outcome"] == "success_with_warnings"
    assert "was stopped" in end["warnings"][0]


# ── Files and searches agents may touch ──────────────────────────────────


async def test_writes_outside_the_project_are_refused(root):
    refusals = {}

    async def nosy(session):
        for path in ("/etc/hosts", str(root / "CLAUDE.md"), str(root / "projects" / "other" / "x.json"),
                     str(root / "projects" / "demo" / ".." / "other" / "x.json")):
            refusals[path] = await session.tool("Write", {"file_path": path})
        refusals["env"] = await session.tool("Read", {"file_path": str(root / "agent-gateway" / ".env")})
        refusals["grep"] = await session.tool("Grep", {"pattern": "x"})
        refusals["splunk"] = await session.tool("Grep", {"pattern": "x", "path": "/opt/splunk"})
        await writes(root, dashboard())(session)

    _, _, emitted, log = await build(root, [nosy, *good_script(root)[1:]])
    assert all(refusals.values()), refusals
    assert len(of(log, "activity", status="denied")) == len(refusals)
    assert sum(1 for st, e in emitted if st == "ninja:tool" and e["status"] == "denied") == len(refusals)


async def test_hooks_fail_closed(root):
    _, claude, _, _ = await build(root, good_script(root))
    assert claude.sessions[0].options.hooks["PreToolUse"][0].on_failure == "block"


# ── Questions ────────────────────────────────────────────────────────────

QUESTION = {"question": "Which color?", "header": "Color", "multiSelect": False, "options": [{"label": "Blue"}]}


async def test_the_answer_reaches_claude(root):
    received = []

    async def asks(session):
        received.append(await session.ask([QUESTION]))
        await writes(root, dashboard())(session)

    manager, _, _ = make_manager(root, [asks, *good_script(root)[1:]])
    log = await manager.start("dash:studio:create", ARGS)
    await until(lambda: of(log, "question"))
    assert log.summary()["status"] == "paused"
    with pytest.raises(HTTPException) as wrong:
        manager.answer(log.run_id, "other", {"Which color?": "Blue"})
    assert wrong.value.status_code == 409
    manager.answer(log.run_id, "q-1", {"Which color?": "Blue"})
    await until(lambda: received)
    assert received[0].updated_input == {"questions": [QUESTION], "answers": {"Which color?": "Blue"}}
    assert of(log, "question_answered")[0]["answers"] == {"Which color?": "Blue"}
    await manager.cancel(log.run_id)


async def test_waiting_for_an_answer_does_not_use_up_the_time_limit(root, monkeypatch):
    from dataclasses import replace
    from src.pipeline import recipes
    monkeypatch.setattr(recipes, "BUILD", replace(recipes.BUILD, limits=replace(recipes.BUILD.limits, timeout_s=1)))

    async def asks(session):
        await session.ask([QUESTION])
        await writes(root, dashboard())(session)

    manager, claude, _ = make_manager(root, [asks, *good_script(root)[1:]])
    log = await manager.start("dash:studio:create", ARGS)
    await until(lambda: of(log, "question"))
    await asyncio.sleep(2.2)
    assert not claude.sessions[0].interrupted.is_set() and log.summary()["status"] == "paused"
    manager.answer(log.run_id, "q-1", {"Which color?": "Blue"})
    await until(lambda: of(log, "stage_finished", stage="builder"))
    [stage] = of(log, "stage_finished", stage="builder")
    assert stage["status"] == "complete" and not stage["reason"]
    await manager.cancel(log.run_id)


# ── Cancel ───────────────────────────────────────────────────────────────


async def test_cancel_interrupts_claude_and_waits_for_it(root):
    async def slow(session):
        await session.interrupted.wait()
        return {"subtype": "error_during_execution", "terminal_reason": "aborted_streaming"}

    manager, claude, emitted = make_manager(root, [slow])
    log = await manager.start("dash:studio:create", ARGS)
    await until(lambda: claude.prompts)
    summary = await manager.cancel(log.run_id)
    assert claude.sessions[0].interrupted.is_set() and claude.sessions[0].closed
    assert summary["outcome"] == "cancelled"
    assert of(log, "stage_finished")[0]["status"] == "cancelled"
    # What the stopped stage used is still counted.
    [run] = [e for st, e in emitted if st == "ninja:run"]
    assert run["cost_usd"] == pytest.approx(0.01)


async def test_cancel_while_a_question_waits(root):
    async def asks(session):
        verdict = await session.ask([QUESTION])
        assert verdict.interrupt
        return {"subtype": "error_during_execution", "terminal_reason": "aborted_tools"}

    manager, _, _ = make_manager(root, [asks])
    log = await manager.start("dash:studio:create", ARGS)
    await until(lambda: of(log, "question"))
    assert (await manager.cancel(log.run_id))["outcome"] == "cancelled"
    assert log.summary()["status"] == "finished"


async def test_only_one_build_at_a_time(root):
    async def slow(session):
        await session.interrupted.wait()

    manager, _, _ = make_manager(root, [slow])
    first = await manager.start("dash:studio:create", ARGS)
    with pytest.raises(HTTPException) as busy:
        await manager.start("dash:studio:create", ARGS)
    assert busy.value.status_code == 409
    await manager.cancel(first.run_id)


# ── Saving ───────────────────────────────────────────────────────────────


async def test_a_run_is_not_a_success_until_the_save_is_confirmed(root):
    manager, _, _, log = await build(root, good_script(root), save=None)
    assert log.summary()["status"] == "saving"
    manager.save_result(log.run_id, {**SAVED, "ok": False, "record_saved": False, "error": "KV Store is down"})
    assert log.summary()["status"] == "saving" and not log.finished
    manager.save_result(log.run_id, SAVED)
    await until(lambda: log.finished)
    assert log.events[-1]["outcome"] == "success"
    assert manager.save_result(log.run_id, SAVED) == "already_saved"


async def test_one_tab_saves_at_a_time(root):
    manager, _, _, log = await build(root, good_script(root), save=None)
    assert manager.claim_save(log.run_id, "a") and manager.claim_save(log.run_id, "a")
    assert not manager.claim_save(log.run_id, "b")
    manager.save_result(log.run_id, {**SAVED, "ok": False, "error": "x"})
    assert manager.claim_save(log.run_id, "b")
    await manager.cancel(log.run_id)


async def test_an_unsaved_run_can_be_saved_later(root, monkeypatch):
    from src.pipeline import runner
    monkeypatch.setattr(runner, "SAVE_WAIT_S", 0.05)
    manager, _, emitted, log = await build(root, good_script(root), save=None)
    await until(lambda: log.finished)
    assert log.events[-1]["outcome"] == "not_saved"
    assert manager.artifact(log.run_id)["xml"].startswith("<dashboard")
    manager.save_result(log.run_id, SAVED)
    assert log.events[-1]["type"] == "run_finished" and log.events[-1]["outcome"] == "success"
    assert [e["outcome"] for st, e in emitted if st == "ninja:run"] == ["not_saved", "success"]


async def test_a_new_build_may_start_while_another_waits_to_be_saved(root):
    manager, claude, _, first = await build(root, good_script(root), save=None)
    claude.script = [nothing] * 3
    second = await manager.start("dash:studio:create", ARGS.replace("web-traffic", "second"))
    await until(lambda: second.finished)
    assert first.summary()["status"] == "saving"
    await manager.cancel(first.run_id)


# ── Accounting ───────────────────────────────────────────────────────────


async def test_cost_and_tokens_agree_everywhere(root):
    manager, _, emitted, log = await build(root, good_script(root))
    stages = [e for st, e in emitted if st == "ninja:stage"]
    [run] = [e for st, e in emitted if st == "ninja:run"]
    end = log.events[-1]["usage"]
    for key in ("input_tokens", "cache_read_tokens", "output_tokens", "total_input_tokens", "cost_usd"):
        total = sum(s.get(key) or 0 for s in stages)
        assert run[key] == pytest.approx(total) == pytest.approx(end[key])
    assert run["cost_usd"] == pytest.approx(0.04)  # four prompts; the shared session is not counted twice
    assert run["total_input_tokens"] == 1600
    assert manager.artifact(log.run_id)["usage"]["cost_usd"] == pytest.approx(run["cost_usd"])
    assert run["saved"] is True and run["user"] == "beau"


# ── Reconnect, restart, resume ───────────────────────────────────────────


async def collect(log, after=0):
    return [e async for e in log.follow(after) if e]


async def test_viewers_see_the_same_history_without_gaps_or_duplicates(root):
    manager, _, _ = make_manager(root, good_script(root))
    log = await manager.start("dash:studio:create", ARGS)
    early = asyncio.create_task(collect(log))
    await until(lambda: of(log, "artifact"))
    cut = len(log.events) // 2
    reconnected = asyncio.create_task(collect(log, cut))
    await until(lambda: of(log, "stage_started", stage="save"))
    manager.save_result(log.run_id, SAVED)
    assert await early == log.events
    assert await reconnected == log.events[cut:]
    assert await collect(log) == log.events


async def test_a_run_cut_off_by_a_restart_can_be_resumed(root):
    async def slow(session):
        await session.interrupted.wait()

    manager, claude, _ = make_manager(root, [*good_script(root)[:3], slow])
    log = await manager.start("dash:studio:create", ARGS)
    await until(lambda: len(claude.prompts) == 4)
    # The gateway dies: no last event is written.
    for _, task in list(manager._live.values()):
        task.get_loop().call_soon(lambda: None)
    crashed = log.path.read_bytes()
    await manager.cancel(log.run_id)
    log.path.write_bytes(crashed + b'{"half a li')

    manager, claude, emitted = make_manager(root, [writes(root, dashboard(colour="#112233"))])
    assert manager.recover() == 1
    old = manager.log(log.run_id)
    end = old.events[-1]
    assert end["outcome"] == "interrupted" and end["resume_stage"] == "theme" and end["can_resume"]
    assert end["usage"]["cost_usd"] == pytest.approx(0.03)
    assert emitted[0][0] == "ninja:run"

    new = await manager.resume(log.run_id)
    await until(lambda: of(new, "stage_started", stage="save"))
    manager.save_result(new.run_id, SAVED)
    await until(lambda: new.finished)
    start = new.events[0]
    assert start["resumed_from"] == log.run_id and start["prior"]["usage"]["cost_usd"] == pytest.approx(0.03)
    assert [s["state"] for s in start["stages"]] == ["carried"] * 3 + ["pending"] * 2
    assert len(claude.prompts) == 1 and "Apply the theme" in claude.prompts[0]
    assert new.events[-1]["outcome"] == "success"
    assert start["target"] == old.events[0]["target"]


async def test_shutdown_closes_the_run(root):
    async def slow(session):
        await session.interrupted.wait()

    manager, claude, _ = make_manager(root, [slow])
    log = await manager.start("dash:studio:create", ARGS)
    await until(lambda: claude.prompts)
    await manager.shutdown()
    assert log.events[-1]["outcome"] == "interrupted"
    assert len(of(log, "run_finished")) == 1


# ── Damage control ───────────────────────────────────────────────────────


def corrupts(root, **outcome):
    async def step(session):
        target(root).write_text('{"half": ')
        return outcome or None
    return step


TURNS = {"subtype": "error_max_turns", "terminal_reason": "max_turns", "is_error": True}


async def test_a_stage_that_dies_leaving_half_a_file_falls_back(root):
    script = [writes(root, dashboard()), corrupts(root, **TURNS), nothing, writes(root, dashboard(colour="#112233"))]
    _, _, _, log = await build(root, script)
    assert log.events[-1]["outcome"] == "success_with_warnings"
    assert "more steps than allowed" in log.events[-1]["warnings"][0]
    assert json.loads(target(root).read_text()) == dashboard(colour="#112233")


async def test_cancelling_in_mid_write_leaves_the_last_valid_version(root):
    async def half(session):
        target(root).write_text('{"half": ')
        await session.interrupted.wait()

    manager, claude, _ = make_manager(root, [*good_script(root)[:3], half])
    log = await manager.start("dash:studio:create", ARGS)
    await until(lambda: len(claude.prompts) == 4)
    await manager.cancel(log.run_id)
    assert json.loads(target(root).read_text()) == dashboard(majorFontSize=48)


async def test_a_crash_in_mid_write_resumes_from_the_last_valid_version(root):
    async def half(session):
        target(root).write_text('{"half": ')
        await session.interrupted.wait()

    manager, claude, _ = make_manager(root, [*good_script(root)[:3], half])
    log = await manager.start("dash:studio:create", ARGS)
    await until(lambda: len(claude.prompts) == 4)
    crashed = log.path.read_bytes()
    await manager.cancel(log.run_id)
    log.path.write_bytes(crashed)
    target(root).write_text('{"half": ')

    manager, _, _ = make_manager(root, [nothing, nothing, nothing])
    manager.recover()
    new = await manager.resume(log.run_id)
    await until(lambda: of(new, "artifact"))
    assert of(new, "stage_finished", stage="theme")[0]["kept_previous"]
    assert json.loads(manager.artifact(new.run_id)["json"]) == dashboard(majorFontSize=48)
    with pytest.raises(HTTPException):
        await manager.resume(log.run_id)  # already being continued
    await manager.cancel(new.run_id)


async def test_warnings_survive_a_resume_and_a_restart(root):
    broken = writes(root, {"not": "a dashboard"})

    async def slow(session):
        await session.interrupted.wait()

    manager, claude, _ = make_manager(root, [writes(root, dashboard()), broken, broken, broken, slow])
    log = await manager.start("dash:studio:create", ARGS)
    await until(lambda: len(claude.prompts) == 5)
    await manager.cancel(log.run_id)
    claude.script = [nothing, writes(root, dashboard(colour="#112233"))]
    new = await manager.resume(log.run_id)
    await until(lambda: of(new, "stage_started", stage="save"))
    # The gateway restarts while the dashboard waits to be saved.
    waiting = new.path.read_bytes()
    await manager.shutdown()
    new.path.write_bytes(waiting)
    manager, _, _ = make_manager(root, [])
    manager.recover()
    manager.save_result(new.run_id, SAVED)
    end = manager.log(new.run_id).events[-1]
    assert end["outcome"] == "success_with_warnings" and "Optimize did not succeed" in end["warnings"][0]


async def test_a_save_confirmed_just_before_a_crash_counts(root):
    _, _, _, log = await build(root, good_script(root))
    lines = log.path.read_text().splitlines(keepends=True)
    cut = next(i for i, line in enumerate(lines) if '"save_result"' in line) + 1
    log.path.write_text("".join(lines[:cut]))
    manager, _, _ = make_manager(root, [])
    manager.recover()
    assert manager.log(log.run_id).events[-1]["outcome"] == "success"


async def test_a_waiting_build_keeps_its_own_copy(root):
    manager, claude, _, first = await build(root, good_script(root), save=None)
    before = manager.artifact(first.run_id)
    target(root).write_text("{}")
    target(root).with_suffix(".xml").unlink()
    assert manager.artifact(first.run_id) == before
    await manager.cancel(first.run_id)


async def test_cancel_before_claude_starts(root):
    splunk, gate = FakeSplunk(), asyncio.Event()
    original = splunk.search

    async def slow_search(*args, **kwargs):
        await gate.wait()
        return await original(*args, **kwargs)

    splunk.search = slow_search
    manager, claude, _ = make_manager(root, [nothing], splunk)
    log = await manager.start("dash:studio:create", ARGS)
    await until(lambda: of(log, "stage_started"))
    stopping = asyncio.create_task(manager.cancel(log.run_id))
    await asyncio.sleep(0.05)
    gate.set()
    assert (await stopping)["outcome"] == "cancelled"
    assert not claude.prompts


async def test_a_splunk_hiccup_during_the_check_does_not_end_the_run(root):
    splunk = FakeSplunk()
    calls = 0
    original = splunk.parse_commands

    async def flaky(query):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise SearchError("Splunk is not reachable (ReadTimeout)")
        return await original(query)

    splunk.parse_commands = flaky
    _, claude, _, log = await build(root, [writes(root, dashboard()), *good_script(root)], splunk)
    assert "not reachable" in claude.prompts[1] and log.events[-1]["outcome"] == "success"


async def test_two_panels_with_one_title_are_told_apart(root):
    both = dashboard()
    both["dataSources"]["ds_none"] = {"type": "ds.search", "name": "None", "options": {"query": "index=none | stats count"}}
    both["visualizations"]["viz_none"] = {**both["visualizations"]["viz_total"], "dataSources": {"primary": "ds_none"}}
    both["layout"]["layoutDefinitions"]["layout_1"]["structure"].append(
        {"item": "viz_none", "type": "block", "position": {"x": 0, "y": 200, "w": 300, "h": 200}})
    painted = json.loads(json.dumps(both).replace("#000000", "#112233"))
    splunk = FakeSplunk()
    splunk.rows["index=none"] = 0
    tuned = json.loads(json.dumps(both))
    tuned["defaults"]["extra"] = 1  # makes the check run its searches again
    _, _, _, log = await build(root, [writes(root, both), nothing, writes(root, both), writes(root, tuned), writes(root, painted)], splunk)
    assert log.events[-1]["outcome"] == "success", log.events[-1]


async def test_secrets_never_reach_the_event_log(root):
    register_secret("hunter2-canary")

    async def leaks(session):
        await session.tool("Grep", {"pattern": "hunter2-canary", "path": "themes"})
        return {"result": "it is hunter2-canary", "structured_output": None}

    manager, _, _ = make_manager(root, [leaks])
    log = await manager.start("dash:studio:review", "the look of it")
    await until(lambda: log.finished)
    assert "hunter2" not in log.path.read_text()


# ── Other commands ───────────────────────────────────────────────────────


def source_file(root, content=None, name=None):
    path = target(root) if name is None else target(root).parent / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content or dashboard(colour="#112233")))
    return path, path.relative_to(root).as_posix()


async def run_to_save(manager, command, args):
    log = await manager.start(command, args)
    await until(lambda: log.finished or of(log, "stage_started", stage="save"))
    return log


@pytest.mark.parametrize("name", [None, "kri-dashboard-v3.json"])
async def test_update_writes_a_new_build_and_leaves_the_source_alone(root, name):
    source, rel = source_file(root, name=name)

    async def update(session):
        assert "Do the update" in session.owner.prompts[0] and "make it blue" in session.owner.prompts[0]
        assert "Bash" not in session.options.tools
        new = max(source.parent.glob("*--b*.json"), key=lambda p: p.stat().st_mtime_ns)
        assert new != source
        new.write_text(json.dumps(dashboard(colour="#0000FF")))

    manager, _, _ = make_manager(root, [update])
    log = await run_to_save(manager, "dash:studio:update", f"{rel} --build-seq 1 make it blue")
    assert not log.finished, log.events[-1]
    assert json.loads(source.read_text()) == dashboard(colour="#112233")
    assert json.loads(manager.artifact(log.run_id)["json"]) == dashboard(colour="#0000FF")
    await manager.cancel(log.run_id)


async def test_an_update_that_changes_nothing_fails(root):
    _, rel = source_file(root)
    manager, claude, _ = make_manager(root, [nothing, nothing, nothing])
    log = await run_to_save(manager, "dash:studio:update", f"{rel} make it blue")
    assert log.events[-1]["outcome"] == "failed" and "unchanged" in log.events[-1]["reason"]


async def test_optimize_notices_a_search_it_broke(root):
    _, rel = source_file(root)
    splunk = FakeSplunk()
    splunk.rows["index=other"] = 0
    folder = target(root).parent

    async def breaks(session):
        (folder / target(root).name.replace("--b1--", "--b2--")).write_text(json.dumps(dashboard("index=other | stats count")))

    manager, _, _ = make_manager(root, [breaks] * 3 + [nothing], splunk)
    log = await run_to_save(manager, "dash:studio:optimize", rel)
    assert of(log, "stage_finished", stage="optimizer")[0]["kept_previous"]
    await manager.cancel(log.run_id)


async def test_validate_tells_a_bad_dashboard_from_a_good_one(root):
    _, good = source_file(root)
    _, bad = source_file(root, {"title": "x"}, "bad.json")
    manager, claude, _ = make_manager(root, [])
    log = await run_to_save(manager, "dash:studio:validate", good)
    assert log.events[-1]["outcome"] == "success"
    log = await run_to_save(manager, "dash:studio:validate", bad)
    end = log.events[-1]
    assert end["outcome"] == "failed" and "problem" in end["reason"] and "Missing required" in end["result"]
    assert not claude.prompts


async def test_pull_copies_from_splunk_without_an_agent(root):
    from src.pipeline.dashboards import _script
    splunk = FakeSplunk()
    xml = _script("studio_xml").wrap(dashboard(colour="#112233"))
    splunk.views["splunk_usage"] = [{"app": "search", "xml": xml}, {"app": "classic", "xml": "<form/>"}]
    manager, claude, _ = make_manager(root, [], splunk)
    log = await run_to_save(manager, "dash:studio:pull", "splunk_usage --project demo")
    assert json.loads(manager.artifact(log.run_id)["json"]) == dashboard(colour="#112233")
    assert not claude.prompts
    await manager.cancel(log.run_id)
    log = await run_to_save(manager, "dash:studio:pull", "nothing_here --project demo")
    assert log.events[-1]["outcome"] == "failed"


async def test_commands_with_a_shell_run_in_a_sandbox(root):
    async def review(session):
        return {"result": "Fine.", "structured_output": None}

    manager, claude, _ = make_manager(root, [review])
    log = await manager.start("dash:studio:review", "the look of it")
    await until(lambda: log.finished)
    sandbox = claude.sessions[0].options.sandbox
    assert sandbox["enabled"] and not sandbox["allowUnsandboxedCommands"]
    assert str(root.resolve() / "agent-gateway") in sandbox["filesystem"]["denyRead"]


async def test_a_command_without_a_dashboard_reports_its_text(root):
    async def review(session):
        return {"result": "Looks fine.", "structured_output": None}

    manager, _, _ = make_manager(root, [review])
    log = await manager.start("dash:studio:review", "the look of it")
    await until(lambda: log.finished)
    assert log.events[-1]["outcome"] == "success" and log.events[-1]["result"] == "Looks fine."
    assert not of(log, "artifact")


@pytest.mark.parametrize("given", ["--theme test-theme", "--theme Test Theme Dark", '--theme "Test Theme Dark"'])
async def test_a_theme_may_be_given_by_its_display_name(root, given):
    theme = root / "themes" / "test-theme.json"
    theme.write_text(json.dumps({"name": "Test Theme Dark", "seriesColors": ["#112233"]}))
    recipe = build_recipe("dash:studio:create", f"Traffic by day {given} --project demo", root)
    assert recipe.theme_file == "themes/test-theme.json" and recipe.args.text == "Traffic by day"


async def test_bad_requests_are_refused_before_anything_starts(root):
    manager, claude, _ = make_manager(root, [])
    for args in ("--name x", "Traffic --theme no-such-theme", "projects/demo/dashboards/gone.json"):
        with pytest.raises(HTTPException) as bad:
            await manager.start("dash:studio:create", args)
        assert bad.value.status_code == 400
    assert not claude.prompts and manager.active() is None


def test_error_texts_are_plain():
    assert agent_mod._plain_error("error_max_turns", None, None, None) == "Needed more steps than allowed"

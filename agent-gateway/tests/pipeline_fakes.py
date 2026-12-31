"""A project folder, a Splunk and a Claude that tests can script."""

from __future__ import annotations

import asyncio
import json
import pathlib
import re
from types import SimpleNamespace

from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock

from src.config import SplunkConfig
from src.pipeline import discovery
from src.pipeline.handoff import REPORT_SCHEMA
from src.pipeline.spl import READ_COMMANDS
from src.splunk.client import SearchError, SearchResult
from src.ui.session import RunManager

REPO = pathlib.Path(__file__).resolve().parents[2]
QUERY = "index=web | stats count"
ARGS = "Web traffic from index=web --name web-traffic --project demo --theme test-theme --layout absolute"


def dashboard(query: str = QUERY, colour: str = "#000000", **options) -> dict:
    """A small dashboard that passes the real validator."""
    return {
        "dataSources": {"ds_total": {"type": "ds.search", "name": "Total", "options": {"query": query}}},
        "visualizations": {"viz_total": {
            "type": "splunk.singlevalue", "title": "Total", "dataSources": {"primary": "ds_total"},
            "options": {"majorColor": colour, **options},
        }},
        "inputs": {"input_time": {"type": "input.timerange", "title": "Time",
                                  "options": {"token": "global_time", "defaultValue": "-24h@h,now"}}},
        "defaults": {"dataSources": {"ds.search": {"options": {"queryParameters": {
            "earliest": "$global_time.earliest$", "latest": "$global_time.latest$"}}}}},
        "layout": {
            "globalInputs": ["input_time"],
            "tabs": {"items": [{"layoutId": "layout_1", "label": "Overview"}]},
            "layoutDefinitions": {"layout_1": {
                "type": "absolute", "options": {"width": 1200, "height": 600},
                "structure": [{"item": "viz_total", "type": "block",
                               "position": {"x": 0, "y": 0, "w": 300, "h": 200}}],
            }},
        },
        "title": "Web traffic", "description": "",
    }


def project(tmp_path: pathlib.Path) -> pathlib.Path:
    """A project root with just what the pipeline reads."""
    agents = tmp_path / ".claude" / "agents"
    agents.mkdir(parents=True)
    for name in ("dashboard-builder", "dashboard-optimizer", "theme-builder"):
        (agents / f"{name}.md").write_text(f"---\nname: {name}\nmodel: haiku\n---\n\nInstructions of {name}.\n")
    commands = tmp_path / ".claude" / "commands" / "dash" / "studio"
    commands.mkdir(parents=True)
    for name in ("update", "review"):
        (commands / f"{name}.md").write_text(f"Do the {name}: $ARGUMENTS\n")
    (tmp_path / "templates").mkdir()
    for name in ("06-skeleton-grid.json", "07-skeleton-absolute.json"):
        (tmp_path / "templates" / name).write_text("{}")
    (tmp_path / "themes").mkdir()
    (tmp_path / "themes" / "test-theme.json").write_text(json.dumps({"name": "test-theme", "seriesColors": ["#112233"]}))
    return tmp_path


class FakeSplunk:
    """Answers every search with one row, except the ones told otherwise."""

    def __init__(self) -> None:
        self.rows: dict[str, int] = {}
        self.errors: dict[str, str] = {}
        self.ran: list[str] = []
        self.views: dict[str, list[dict]] = {}

    async def search(self, query, earliest="-24h", latest="now", max_rows=100, timeout_s=60):
        self.ran.append(query)
        for part, text in self.errors.items():
            if part in query:
                raise SearchError(text)
        if query.startswith("| tstats count min(_time)"):
            return SearchResult([{"count": "42", "first": "a", "last": "b"}], 1)
        if "fieldsummary" in query:
            return SearchResult([], 1)
        if query.startswith("| tstats count where (index"):
            return SearchResult([{"index": "web", "sourcetype": "access", "count": "42"}], 1)
        n = next((n for part, n in self.rows.items() if part in query), 1)
        return SearchResult([{"count": str(i)} for i in range(n)], 5)

    async def parse_commands(self, query):
        # Like Splunk: the top-level commands, each with its arguments.
        parts = re.split(r"\|(?=(?:[^\"]*\"[^\"]*\")*[^\"]*$)(?![^\[]*\])", query)
        words = [p.strip().partition(" ") for p in parts if p.strip()]
        known = [(c.lower(), a) if c.lower() in READ_COMMANDS or i else ("search", f"{c} {a}") for i, (c, _, a) in enumerate(words)]
        return [{"command": c, "rawargs": a} for c, a in known]

    async def get_views(self, name):
        return self.views.get(name, [])


REPORT = dict.fromkeys(REPORT_SCHEMA["required"], []) | {"summary": "Done."}


class FakeClaude:
    """Stands in for ClaudeSDKClient. ``script`` holds one coroutine per prompt, in order.

    Usage adds up over a session, as the real SDK reports it: 100 input, 10 output
    and $0.01 per prompt.
    """

    def __init__(self, script: list) -> None:
        self.script = script
        self.prompts: list[str] = []
        self.sessions: list[_Session] = []

    def __call__(self, options):
        session = _Session(self, options)
        self.sessions.append(session)
        return session


class _Session:
    def __init__(self, owner: FakeClaude, options) -> None:
        self.owner, self.options = owner, options
        self.asked = 0
        self.interrupted = asyncio.Event()
        self.closed = False
        self._tool_ids = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        self.closed = True

    async def query(self, prompt):
        self.owner.prompts.append(prompt)

    async def interrupt(self):
        self.interrupted.set()

    async def receive_response(self):
        self.asked += 1
        step = self.owner.script.pop(0) if self.owner.script else None
        yield AssistantMessage(content=[TextBlock("Working on it")], model="claude-haiku-5-5")
        outcome = await step(self) if step else None
        yield self.result(**(outcome or {}))

    def result(self, **changes):
        n = self.asked
        fields = {
            "subtype": "success", "duration_ms": 5, "duration_api_ms": 4, "is_error": False, "num_turns": 2,
            "session_id": "s", "terminal_reason": "completed", "result": "", "structured_output": REPORT,
            "model_usage": {f"claude-{self.options.model}-x": {
                "inputTokens": 100 * n, "outputTokens": 10 * n, "cacheReadInputTokens": 300 * n,
                "cacheCreationInputTokens": 0, "costUSD": 0.01 * n}},
        }
        return ResultMessage(**{**fields, **changes})

    # What a script can do ------------------------------------------------

    async def tool(self, name: str, tool_input: dict, response="ok", ok: bool = True) -> str | None:
        """Call a tool through the session's hooks. Returns the refusal, if any."""
        self._tool_ids += 1
        tool_id = f"tool-{len(self.owner.sessions)}-{self._tool_ids}"
        [before] = self.options.hooks["PreToolUse"]
        verdict = await before.hooks[0]({"tool_name": name, "tool_input": tool_input}, tool_id, None)
        if verdict:
            return verdict["hookSpecificOutput"]["permissionDecisionReason"]
        event = "PostToolUse" if ok else "PostToolUseFailure"
        data = {"tool_name": name, "tool_response": response, "error": response, "duration_ms": 7}
        await self.options.hooks[event][0].hooks[0](data, tool_id, None)
        return None

    async def ask(self, questions: list[dict]):
        return await self.options.can_use_tool(
            "AskUserQuestion", {"questions": questions}, SimpleNamespace(tool_use_id="q-1"))


def target(root: pathlib.Path, name: str = "web-traffic", theme: str = "test-theme") -> pathlib.Path:
    from src.pipeline.dashboards import Target

    return root / Target.new(name, theme, "demo").json_path


def writes(root: pathlib.Path, content: dict | None = None, **kwargs):
    """A script step that writes the dashboard with the Write tool."""
    async def step(session):
        path = target(root, **kwargs)
        if content is not None:
            path.write_text(json.dumps(content))
        await session.tool("Write", {"file_path": str(path)})
    return step


async def nothing(session):
    return None


async def until(condition, timeout: float = 5.0):
    """Wait for something the run does in the background."""
    async def poll():
        while not condition():
            await asyncio.sleep(0.01)
    await asyncio.wait_for(poll(), timeout)


def make_manager(root: pathlib.Path, script: list, splunk: FakeSplunk | None = None):
    """A RunManager over the fakes, plus the Claude and the emitted events."""
    discovery._inventory = None
    claude, emitted = FakeClaude(script), []
    manager = RunManager(root, splunk or FakeSplunk(), SplunkConfig(host="splunk.test"),
                         lambda st, ev: emitted.append((st, ev)), root / "runs", make_client=claude)
    return manager, claude, emitted


SAVED = {"ok": True, "view_saved": True, "record_saved": True, "url": "/x", "error": None}

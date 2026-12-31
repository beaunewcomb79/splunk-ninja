"""What each stage is told.

The agent files in ``.claude/agents`` stay the single source of dashboard
knowledge. They were written for a terminal session with a shell, so each stage
gets a short addendum with the rules that differ here.
"""

from __future__ import annotations

import json
import pathlib
import re
from functools import lru_cache

from src.pipeline.handoff import Handoff
from src.pipeline.recipes import Recipe

_AGENT_FILES = {
    "builder": "dashboard-builder.md",
    "optimizer": "dashboard-optimizer.md",
    "tuner": "dashboard-optimizer.md",
    "theme": "theme-builder.md",
    "command": "dashboard-builder.md",
}

_COMMON = """
---

# How this session differs from the instructions above

You are one stage of an automatic pipeline. These rules win over anything above.

- There is no shell. Skip every step that runs a script, copies files, deploys, reloads Splunk or shows colours in a terminal. The pipeline does those itself.
- Write only the JSON file named in the task. The pipeline writes the XML file, runs the validator, and runs every search in the dashboard after you finish. If it finds a problem it tells you.
- Never edit instructions, CLAUDE.md, references or templates. If your instructions misled you, say so in `lessons`.
- Everything the earlier stages learned is in the task. Do not look it up again.
- Work in as few steps as you can, and make independent tool calls together.
- End by returning the structured report. Keep it short.
"""

_BUILDER = """
- Use `mcp__splunk__splunk_run_query` for searches. Searches are read-only. Test each new base search once, with several searches in one step; do not test chains that only pick fields.
- The time range input uses the token `global_time`.
- Only the listed panels are wanted. Follow any "never show" rule in the request in every search and panel.
- Ask with AskUserQuestion only when the request contradicts itself or asks you to ask. Otherwise decide, and note the decision.
- Write the complete JSON once with the Write tool. Do not read templates: the empty dashboard in the task shows the required shape.
"""

_REFINE = """
- The current JSON is in the task. Send all changes in ONE `mcp__splunk__update_dashboard` call where you can; its answer includes the validator's findings.
- Leave colours alone, including #000000 placeholders.
- Do not write lookup files and do not benchmark.
"""

_CHANGE = """
- You change an existing dashboard. Its JSON is in the task, and a copy of it is already at the output path. Send all changes in ONE `mcp__splunk__update_dashboard` call where you can; its answer includes the validator's findings.
- Change only what was asked for. Keep the rest, colours and positions included.
- Test new or changed searches with `mcp__splunk__splunk_run_query`, several in one step.
- Ask with AskUserQuestion only when you cannot tell what is wanted. Never ask to confirm a plan.
"""

_THEME = """
- The current JSON and the theme are in the task. Send all changes in ONE `mcp__splunk__update_dashboard` call where you can; its answer includes the validator's findings.
- Every #000000 is a placeholder. None may remain unless the theme itself uses that colour.
- Change only colours and styling. Keep the searches, thresholds, sizes and positions.
"""


@lru_cache
def _read(path: pathlib.Path, _mtime: float) -> str:
    return path.read_text(encoding="utf-8")


def agent_body(root: pathlib.Path, stage: str) -> str:
    """An agent file without its frontmatter."""
    path = root / ".claude" / "agents" / _AGENT_FILES[stage]
    text = _read(path, path.stat().st_mtime)
    return re.sub(r"\A---\n.*?\n---\n", "", text, count=1, flags=re.S)


def system_prompt(root: pathlib.Path, stage: str) -> str:
    extra = {"builder": _BUILDER, "theme": _THEME, "command": _CHANGE}.get(stage, _REFINE)
    return agent_body(root, stage) + _COMMON + extra


def build_task(root: pathlib.Path, recipe: Recipe, handoff: Handoff) -> str:
    skeleton = "07-skeleton-absolute.json" if handoff.layout == "absolute" else "06-skeleton-grid.json"
    template = (root / "templates" / skeleton).read_text(encoding="utf-8")
    colours = (
        f"Use {json.dumps('#000000')} for every colour. The Theme stage replaces them with the "
        "chosen theme, so do not read the theme file."
        if recipe.theme_file and not any(s.key == "theme" and s.skip_reason for s in recipe.stages)
        else "No theme was chosen. Set no colour options at all, so Splunk's own colours apply."
    )
    return f"""Build the dashboard described below.

{handoff.brief()}

## Task
- Layout: {handoff.layout}
- Colours: {colours}
- Write the finished JSON to: {recipe.target.json_path}

An empty dashboard of the right shape:
```json
{template}
```"""


def _current(root: pathlib.Path, recipe: Recipe) -> str:
    text = (root / recipe.target.json_path).read_text(encoding="utf-8")
    # Compact JSON: the same content for about half the tokens.
    return json.dumps(json.loads(text), ensure_ascii=False, separators=(",", ":"))


def optimize_task(root: pathlib.Path, recipe: Recipe, handoff: Handoff) -> str:
    return f"""Do Phase A (search architecture) for the dashboard below. Phase B comes next, in this same session.

{handoff.brief()}

## Task
- Merge searches that read the same events into shared base searches with chains, where the results stay the same.
- Remove data sources nothing uses. Give unclear ids a clear name with `rename`.
- If the searches are already as few as they can be, change nothing and say so.

## The dashboard ({recipe.target.json_path})
```json
{_current(root, recipe)}
```"""


def tune_task(root: pathlib.Path, recipe: Recipe, handoff: Handoff, *, same_session: bool) -> str:
    dashboard = (
        "The dashboard is as you left it after Phase A."
        if same_session
        else f"{handoff.brief()}\n\n## The dashboard ({recipe.target.json_path})\n```json\n{_current(root, recipe)}\n```"
    )
    return f"""Now do Phase B (visualization options) for the same dashboard: go through every panel and set the options that suit its purpose.

{dashboard}

Use only option names that appear in your instructions. Do not change data sources."""


def theme_task(root: pathlib.Path, recipe: Recipe, handoff: Handoff) -> str:
    theme = json.loads((root / recipe.theme_file).read_text(encoding="utf-8"))
    theme.pop("generation", None)
    return f"""Apply the theme below to the dashboard below, panel by panel, by meaning.

{handoff.brief()}

## The theme ({recipe.theme_file})
```json
{json.dumps(theme, ensure_ascii=False, separators=(",", ":"))}
```

## The dashboard ({recipe.target.json_path})
```json
{_current(root, recipe)}
```"""


def fix_task(problems: list[str]) -> str:
    return (
        "The pipeline checked your result and found these problems. Fix them now, change nothing "
        "else, and return the report again.\n" + "\n".join(f"- {p}" for p in problems)
    )


def _command_file(root: pathlib.Path, recipe: Recipe) -> str:
    """A command file with its arguments filled in."""
    path = root / ".claude" / "commands" / (recipe.command.replace(":", "/") + ".md")
    body = re.sub(r"\A---\n.*?\n---\n", "", path.read_text(encoding="utf-8"), count=1, flags=re.S)
    args = recipe.args
    given = " ".join(filter(None, [
        args.dashboard,
        *(f"--{k} {v}" for k, v in args.flags.items()),
        *(f"--{s}" for s in sorted(args.switches)),
        args.text,
    ]))
    return body.replace("$ARGUMENTS", given)


def change_task(root: pathlib.Path, recipe: Recipe, handoff: Handoff) -> str:
    """Update and fix: the command's own guidance, with the dashboard at hand."""
    return f"""{_command_file(root, recipe)}

---

# This run

The build number and file name are settled, and the dashboard is loaded. Skip the steps for that, for planning, for helper agents and for deploying. Do the change itself.

{handoff.brief()}

## The dashboard ({recipe.target.json_path})
```json
{_current(root, recipe)}
```"""


def command_task(root: pathlib.Path, recipe: Recipe) -> str:
    """Any other command, run whole from its own file."""
    return f"""{_command_file(root, recipe)}

---

# Rules for this run (they win over anything above)

You run unattended behind a web page, in a sandbox.
- You may write only under projects/ and themes/, and reach only this machine over the network.
- Never edit instructions, CLAUDE.md, references or templates. Name anything worth fixing in your final message under "Lessons".
- Use AskUserQuestion when you truly need an answer. The user sees it in the page. Do not ask for confirmation of a plan.
- Splunk searches go through the `mcp__splunk__` tools and are read-only."""

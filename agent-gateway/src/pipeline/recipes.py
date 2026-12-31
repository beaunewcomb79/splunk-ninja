"""Which stages each command runs. The list is fixed before anything starts."""

from __future__ import annotations

import json
import pathlib
import re
from dataclasses import dataclass, replace
from typing import Any

from src.pipeline import dashboards
from src.pipeline.args import RunArgs, parse
from src.pipeline.dashboards import Target
from src.pipeline.models import BUILDER, COMMAND, REFINER, THEME, StageLimits


@dataclass(frozen=True)
class Stage:
    key: str
    label: str
    description: str
    limits: StageLimits | None = None  # None: Python does it, no AI
    skip_reason: str | None = None
    carried: bool = False

    def info(self) -> dict[str, Any]:
        """The ``StageInfo`` of EVENTS.md."""
        return {
            "key": self.key,
            "label": self.label,
            "description": self.description,
            "model": self.limits.model if self.limits else None,
            "effort": self.limits.effort if self.limits else None,
            "state": "carried" if self.carried else "skipped" if self.skip_reason else "pending",
            "skip_reason": self.skip_reason,
        }


BUILD = Stage("builder", "Build", "Writes the searches, panels and layout.", BUILDER)
OPTIMIZE = Stage("optimizer", "Optimize", "Merges searches so the dashboard loads faster.", REFINER)
TUNE = Stage("tuner", "Tune panels", "Sets the options that suit each panel's purpose.", REFINER)
PAINT = Stage("theme", "Theme", "Applies the chosen colors by meaning.", THEME)
VALIDATE = Stage("validate", "Validate", "Checks the structure and runs every search.")
SAVE = Stage("save", "Save", "Saves the dashboard and its build record in Splunk.")

_COMMAND_LABELS = {
    "dash:studio:update": ("Update", "Applies your changes to a new build."),
    "dash:studio:fix": ("Fix", "Finds and repairs the problem in a new build."),
    "dash:studio:review": ("Review", "Reviews the dashboard's design."),
    "dash:studio:pull": ("Pull", "Copies a dashboard from Splunk into the project."),
    "dash:studio:theme": ("Theme", "Works on a color theme."),
    "dash:studio:theme:create": ("Create theme", "Designs a new color theme."),
}


@dataclass(frozen=True)
class Recipe:
    command: str
    args: RunArgs
    title: str
    stages: tuple[Stage, ...]
    target: Target | None = None
    source: str | None = None  # the dashboard this run starts from, never written to

    @property
    def saves(self) -> bool:
        return any(s.key == "save" for s in self.stages)

    @property
    def needs_shell(self) -> bool:
        """Whole commands whose instructions rely on scripts. Changing a dashboard does not."""
        return self.target is None and any(s.key == "command" for s in self.stages)

    @property
    def theme_file(self) -> str | None:
        return f"themes/{self.target.theme}.json" if self.target and self.target.theme else None

    def resumed_at(self, stage_key: str) -> Recipe:
        """The same recipe with everything before ``stage_key`` marked as done."""
        keys = [s.key for s in self.stages]
        first = keys.index(stage_key)
        return replace(self, stages=tuple(
            replace(s, carried=True) if i < first and not s.skip_reason else s
            for i, s in enumerate(self.stages)
        ))


class BadRequest(ValueError):
    """The command cannot run as asked. The message is for the user."""


def build_recipe(command: str, arguments: str, root: pathlib.Path) -> Recipe:
    args = parse(_with_theme_ids(arguments, root))
    source = None
    if args.dashboard:
        if not (root / args.dashboard).is_file():
            raise BadRequest(f"There is no dashboard file at {args.dashboard}.")
        source = Target.adopt(args.dashboard)

    if command == "dash:studio:create":
        return _create(command, args, root)

    if command == "dash:studio:validate" and args.dashboard:
        return Recipe(command, args, _title(args.dashboard), (VALIDATE,), source=args.dashboard)

    if source and command == "dash:studio:optimize":
        target = source.next_build(root, args.build_seq)
        return Recipe(command, args, source.dashboard_name, (OPTIMIZE, TUNE, SAVE), target, args.dashboard)

    if source and command == "dash:studio:theme" and args.theme:
        _require_theme(args.theme, root)
        target = source.next_build(root, args.build_seq, theme=args.theme)
        return Recipe(command, args, source.dashboard_name, (PAINT, SAVE), target, args.dashboard)

    label, description = _COMMAND_LABELS.get(command, (command.rsplit(":", 1)[-1].capitalize(), "Runs the command."))
    stage = Stage("command", label, description, COMMAND)
    title = _title(args.dashboard) if args.dashboard else (args.text[:60] or label)
    if command in ("dash:studio:update", "dash:studio:fix"):
        if not source:
            raise BadRequest("Choose the dashboard to change.")
        target = source.next_build(root, args.build_seq)
        return Recipe(command, args, title, (stage, SAVE), target, args.dashboard)
    if command == "dash:studio:pull":
        view = args.text.split()[-1] if args.text else ""
        if not re.fullmatch(r"[\w.-]+", view):
            raise BadRequest("Name the dashboard to pull.")
        target = Target.adopt(f"projects/{args.project}/dashboards/{view}.json").next_build(root)
        return Recipe(command, args, view, (replace(stage, limits=None), SAVE), target)
    return Recipe(command, args, title, (stage,), source=args.dashboard)


def _with_theme_ids(arguments: str, root: pathlib.Path) -> str:
    """Themes are named by file ("ocean-glass"), but people may write "Ocean Glass Dark"."""
    if "--theme" not in arguments:
        return arguments
    for path in (root / "themes").glob("*.json"):
        try:
            name = json.loads(path.read_text(encoding="utf-8")).get("name") or path.stem
        except (OSError, ValueError):
            continue
        pattern = rf'(--theme[ =]+)"?{re.escape(name)}"?(?=\s*$|\s+--)'
        arguments = re.sub(pattern, lambda m, stem=path.stem: m[1] + stem, arguments, flags=re.I)
    return arguments


def _title(path: str) -> str:
    target = Target.from_file(path)
    return target.dashboard_name if target else pathlib.PurePosixPath(path).stem


def _require_theme(theme: str, root: pathlib.Path) -> None:
    if not (root / "themes" / f"{theme}.json").is_file():
        raise BadRequest(f"There is no theme named {theme}.")


def _create(command: str, args: RunArgs, root: pathlib.Path) -> Recipe:
    if not args.text:
        raise BadRequest("Describe the dashboard you want.")
    if args.theme:
        _require_theme(args.theme, root)
    name = dashboards.slug(args.flags.get("name", "")) or dashboards.name_from_prompt(args.text)
    # Building the same dashboard again gives its next build and leaves the earlier ones alone.
    target = Target.new(name, args.theme, args.project).next_build(root)

    optimize, tune, paint = OPTIMIZE, TUNE, PAINT
    if "quick" in args.switches:
        reason = "Quick Test only builds and validates"
        optimize, tune, paint = (replace(s, skip_reason=reason) for s in (optimize, tune, paint))
    elif not args.theme:
        paint = replace(paint, skip_reason="No theme was chosen")
    return Recipe(command, args, name, (BUILD, optimize, tune, paint, SAVE), target)

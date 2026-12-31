"""Read the argument string the app sends with a command."""

from __future__ import annotations

import re
from dataclasses import dataclass

_VALUE_FLAGS = "name|theme|project|layout|hash|build-seq|parent-seq|target-label"
_SWITCHES = "skip-planning|quick|in-place|dark|light"
# The form sends --name unquoted and it may hold spaces, so a name runs to the next flag.
_VALUE = re.compile(rf"(?:^|\s)--({_VALUE_FLAGS})[ =]+(\"[^\"]*\"|(?<=--name )[^\"]+?(?=\s--\w|\s*$)|\S+)")
_SWITCH = re.compile(rf"(?:^|\s)--({_SWITCHES})(?=\s|$)")
_DASHBOARD = re.compile(r"(?:^|\s)(projects/[^\s/]+/dashboards/[^\s/]+\.json)(?=\s|$)")


@dataclass(frozen=True)
class RunArgs:
    text: str  # what is left after flags and the dashboard path: the user's own words
    flags: dict[str, str]
    switches: frozenset[str]
    dashboard: str | None

    @property
    def theme(self) -> str:
        """The chosen theme; "" for none."""
        theme = self.flags.get("theme", "").removesuffix(".json").rsplit("/", 1)[-1]
        return "" if theme in ("", "none", "default") or not re.fullmatch(r"[\w-]+", theme) else theme

    @property
    def project(self) -> str:
        project = self.flags.get("project", "")
        if not project and self.dashboard:
            project = self.dashboard.split("/")[1]
        return project if re.fullmatch(r"[A-Za-z0-9][\w-]{0,99}", project) else "default"

    @property
    def build_seq(self) -> int | None:
        seq = self.flags.get("build-seq", "")
        return int(seq) if seq.isdigit() and int(seq) > 0 else None


def parse(arguments: str) -> RunArgs:
    flags = {name: value.strip('"') for name, value in _VALUE.findall(arguments)}
    rest = _VALUE.sub(" ", arguments)
    switches = frozenset(_SWITCH.findall(rest))
    rest = _SWITCH.sub(" ", rest)
    path = _DASHBOARD.search(rest)
    if path:
        rest = _DASHBOARD.sub(" ", rest, count=1)
    return RunArgs(re.sub(r"[ \t]+", " ", rest).strip(), flags, switches, path[1] if path else None)

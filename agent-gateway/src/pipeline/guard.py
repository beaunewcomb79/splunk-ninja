"""Which files an agent may read and write."""

from __future__ import annotations

import pathlib
from dataclasses import dataclass
from typing import Any

WRITE_TOOLS = frozenset({"Write", "Edit", "MultiEdit", "NotebookEdit"})
READ_TOOLS = frozenset({"Read", "Grep", "Glob"})


@dataclass(frozen=True)
class FileGuard:
    """Checks file tools against allowed folders. Paths are resolved first, so
    ``..`` and symlinks cannot leave a folder."""

    root: pathlib.Path
    write_dirs: tuple[pathlib.Path, ...]
    read_dirs: tuple[pathlib.Path, ...]

    def refusal(self, tool: str, tool_input: dict[str, Any]) -> str | None:
        """Why this call may not run, or ``None`` when it may."""
        if tool not in WRITE_TOOLS and tool not in READ_TOOLS:
            return None
        writing = tool in WRITE_TOOLS
        allowed = self.write_dirs if writing else self.read_dirs
        raw = tool_input.get("file_path") or tool_input.get("notebook_path") or tool_input.get("path")
        if not raw:
            if not writing and self.root in allowed:
                return None
            return f"Give a path. Allowed: {self._names(allowed)}."
        path = (self.root / pathlib.Path(raw).expanduser()).resolve()
        if any(part.lower().startswith(".env") for part in path.parts):
            return "Settings files hold secrets and may not be opened."
        # Glob patterns may themselves climb out of the folder they start in.
        if tool == "Glob" and (".." in tool_input.get("pattern", "") or tool_input.get("pattern", "").startswith("/")):
            return "Glob patterns must be relative and may not contain '..'."
        if not any(path == d or path.is_relative_to(d) for d in allowed):
            verb = "written" if writing else "read"
            return f"{raw} may not be {verb}. Allowed: {self._names(allowed)}."
        return None

    def _names(self, dirs: tuple[pathlib.Path, ...]) -> str:
        return ", ".join(
            "the project folder" if d == self.root else f"{d.relative_to(self.root)}/" for d in dirs
        ) or "nothing"


def pipeline_guard(root: pathlib.Path, project: str) -> FileGuard:
    """Build, optimize and theme stages: write only to their own project."""
    root = root.resolve()
    project_dir = root / "projects" / project
    shared = tuple(root / name for name in ("themes", "templates", "references", "instance"))
    return FileGuard(root, (project_dir,), (project_dir, *shared))


def command_guard(root: pathlib.Path) -> FileGuard:
    """Whole commands: dashboards and themes may change, instructions and code may not."""
    root = root.resolve()
    return FileGuard(root, (root / "projects", root / "themes"), (root,))

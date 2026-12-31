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
        path = _true_path(self.root / pathlib.Path(raw).expanduser())
        if any(part.lower().startswith((".env", ".mcp.json", ".git")) for part in path.parts):
            return "Settings files hold secrets and may not be opened."
        if path.is_relative_to(self.root / "agent-gateway"):
            return "The gateway's own files may not be opened."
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


def _true_path(path: pathlib.Path) -> pathlib.Path:
    """Resolve links and ``..``, and spell existing folders the way the disk does.

    macOS ignores case, so ``Agent-Gateway`` opens ``agent-gateway``.
    """
    path = path.resolve()
    known = pathlib.Path(path.anchor)
    for part in path.parts[1:]:
        try:
            names = {p.name.lower(): p.name for p in known.iterdir()} if known.is_dir() else {}
        except OSError:
            names = {}
        known /= names.get(part.lower(), part) if (known / part).exists() else part
    return known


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


def shell_sandbox(root: pathlib.Path) -> dict[str, Any]:
    """The same limits for shell commands, enforced by the operating system."""
    root = root.resolve()
    home = pathlib.Path.home()
    secrets = (".ssh", ".aws", ".gnupg", ".claude", ".claude.json", ".config", ".pm2", ".lpass", "Library/Keychains")
    return {
        "enabled": True,
        "autoAllowBashIfSandboxed": True,
        "allowUnsandboxedCommands": False,
        "filesystem": {
            "denyRead": [str(root / "agent-gateway"), str(root / ".mcp.json"), *(str(home / s) for s in secrets)],
            "allowWrite": [str(root / "projects"), str(root / "themes")],
        },
        "network": {"allowedDomains": ["localhost", "127.0.0.1"], "strictAllowlist": True},
    }

"""
Agent and command introspection for the Splunk Ninja UI gateway.

Provides:
  load_commands() — parse .claude/commands/**/*.md files into structured metadata
  load_agents()   — parse .claude/agents/*.md YAML frontmatter into structured metadata

Both functions are called at gateway startup and their results cached in app.state.
"""

from __future__ import annotations

import logging
import pathlib
import re

logger = logging.getLogger("ninja.ui.introspect")


def load_commands(
    commands_root: str, namespace_filter: str = "dash/studio"
) -> list[dict]:
    """Parse command markdown files and return structured metadata.

    Walks ``commands_root`` recursively for ``*.md`` files, filtering to paths
    that contain ``namespace_filter`` (default: ``dash/studio`` per D-16 — only
    dashboard commands exposed in v1).

    For each matching file:
      - Derives namespace from directory path (e.g. ``dash/studio`` → ``dash:studio``)
      - Derives slug from filename (e.g. ``create.md`` → ``create``)
      - Derives full command name (e.g. ``dash:studio:create``)
      - Reads first non-blank line as description, stripping ``$ARGUMENTS`` suffix

    Args:
        commands_root:    Path to the ``.claude/commands`` directory.
        namespace_filter: Only include commands whose relative path contains
                          this string. Default: ``"dash/studio"`` (D-16).

    Returns:
        List of dicts sorted by ``name``, each with keys:
          name, namespace, slug, description, file
    """
    root = pathlib.Path(commands_root)
    results: list[dict] = []

    for md_file in root.glob("**/*.md"):
        # Only process paths containing the namespace filter
        rel_parts = md_file.relative_to(root).parts
        rel_path_str = "/".join(rel_parts)
        if namespace_filter not in rel_path_str:
            continue

        # Derive namespace from directory path: e.g. ["dash", "studio", "create.md"]
        # → namespace = "dash:studio", slug = "create"
        dir_parts = list(rel_parts[:-1])  # exclude filename
        namespace = ":".join(dir_parts)
        slug = md_file.stem
        full_name = f"{namespace}:{slug}" if namespace else slug

        # Read first non-blank line as description
        description = ""
        try:
            content = md_file.read_text(encoding="utf-8")
            for line in content.splitlines():
                stripped = line.strip()
                if stripped:
                    # Strip "$ARGUMENTS" suffix (and preceding colon/space)
                    description = re.sub(r":\s*\$ARGUMENTS.*$", "", stripped).strip()
                    break
        except OSError as exc:
            logger.warning("Could not read command file %s: %s", md_file, exc)
            continue

        results.append(
            {
                "name": full_name,
                "namespace": namespace,
                "slug": slug,
                "description": description,
                "file": str(md_file),
            }
        )

    results.sort(key=lambda c: c["name"])
    logger.info("Loaded %d commands from %s", len(results), commands_root)
    return results


def load_agent_body(agents_root: str, agent_name: str) -> str:
    """Extract the markdown body (after frontmatter) from an agent definition file.

    Reads ``{agents_root}/{agent_name}.md``, strips the YAML frontmatter block
    (between leading ``---`` markers), and returns the body text.  This body
    becomes the ``system_prompt`` string passed to the Agent SDK.

    Preserves the self-learning loop: when ``/fix-studio-dashboard`` updates an
    agent markdown file, the next ``load_agent_body()`` call picks up the change
    automatically because it reads fresh from disk each time.

    Args:
        agents_root: Path to the ``.claude/agents`` directory.
        agent_name:  Stem of the agent file (e.g. ``"dashboard-builder"``
                     for ``dashboard-builder.md``).

    Returns:
        Markdown body string (after frontmatter).  Falls back to the full file
        content when no frontmatter delimiters are found.

    Raises:
        FileNotFoundError: If the agent file does not exist.
    """
    path = pathlib.Path(agents_root) / f"{agent_name}.md"
    content = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n?(.*)", content, re.DOTALL)
    if match:
        return match.group(2).strip()
    return content


def load_agent_frontmatter(agents_root: str, agent_name: str) -> dict:
    """Extract and parse the YAML frontmatter from an agent definition file.

    Reads ``{agents_root}/{agent_name}.md`` and parses the YAML frontmatter
    block between the leading ``---`` markers into a flat key/value dict.
    Uses the same simple ``str.partition(":")`` parser as ``load_agents()``
    (no nested YAML support needed).

    Useful for extracting the ``tools:`` list and ``model:`` field when
    building ``AgentDefinition`` objects for the Agent SDK ``agents=`` dict.

    Args:
        agents_root: Path to the ``.claude/agents`` directory.
        agent_name:  Stem of the agent file (e.g. ``"dashboard-builder"``).

    Returns:
        Dict of parsed frontmatter key/value strings.  Empty dict if the file
        has no frontmatter block.

    Raises:
        FileNotFoundError: If the agent file does not exist.
    """
    path = pathlib.Path(agents_root) / f"{agent_name}.md"
    content = path.read_text(encoding="utf-8")
    fm_match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
    if not fm_match:
        return {}
    frontmatter_text = fm_match.group(1)
    parsed: dict[str, str] = {}
    for line in frontmatter_text.splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            key = key.strip()
            value = value.strip()
            if key and value:
                parsed[key] = value
    return parsed


def load_agents(agents_root: str) -> list[dict]:
    """Parse agent markdown YAML frontmatter and return structured metadata.

    Walks ``agents_root`` for ``*.md`` files and extracts YAML frontmatter
    (between leading ``---`` markers). Parses simple key: value pairs using
    ``str.partition(":")`` — no nested YAML support needed for this use case.

    Skips files without a frontmatter block (no ``---`` delimiters found).

    Args:
        agents_root: Path to the ``.claude/agents`` directory.

    Returns:
        List of dicts sorted by ``name``, each with keys:
          name, description, model, file
    """
    root = pathlib.Path(agents_root)
    results: list[dict] = []

    for md_file in root.glob("*.md"):
        try:
            content = md_file.read_text(encoding="utf-8")
        except OSError as exc:
            logger.warning("Could not read agent file %s: %s", md_file, exc)
            continue

        # Extract YAML frontmatter between opening and closing ---
        fm_match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
        if not fm_match:
            logger.debug("No frontmatter in %s — skipping", md_file.name)
            continue

        frontmatter_text = fm_match.group(1)

        # Parse simple key: value pairs (no nested YAML needed)
        parsed: dict[str, str] = {}
        for line in frontmatter_text.splitlines():
            if ":" in line:
                key, _, value = line.partition(":")
                key = key.strip()
                value = value.strip()
                if key and value:
                    parsed[key] = value

        name = parsed.get("name") or md_file.stem
        description = parsed.get("description", "")
        model = parsed.get("model", "")

        results.append(
            {
                "name": name,
                "description": description,
                "model": model,
                "file": str(md_file),
            }
        )

    results.sort(key=lambda a: a["name"])
    logger.info("Loaded %d agents from %s", len(results), agents_root)
    return results

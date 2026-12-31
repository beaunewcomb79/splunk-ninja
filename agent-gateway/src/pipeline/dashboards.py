"""Dashboard files: names, the XML envelope, validation, search checks and edits.

Everything mechanical about a dashboard happens here, in Python, so no agent
spends time or judgement on it.
"""

from __future__ import annotations

import asyncio
import copy
import hashlib
import importlib.util
import json
import pathlib
import re
import sys
from dataclasses import asdict, dataclass
from functools import lru_cache
from types import ModuleType
from typing import Any

from src.pipeline.spl import NotAllowed, check_read_only
from src.splunk.client import SearchError, SplunkClient

PLACEHOLDER = "#000000"
_SCRIPTS = pathlib.Path(__file__).resolve().parents[3] / "scripts"
_FILE_NAME = re.compile(
    r"^(?P<name>.+?)--(?P<theme>.+?)--(?P<kind>[bv])(?P<seq>\d+)(?:--(?P<hash>[0-9a-f]{8}))?$"
)


@lru_cache
def _script(name: str) -> ModuleType:
    """Load one of the command-line scripts, so the gateway and the terminal share it."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.append(str(_SCRIPTS))
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), _SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ── Names ────────────────────────────────────────────────────────────────


def slug(text: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9-]", "-", text.lower())).strip("-")


def name_from_prompt(prompt: str) -> str:
    """The first four meaningful words, as a slug. Never empty."""
    skip = {"a", "an", "the", "for", "of", "to", "and", "or", "with",
            "show", "showing", "display", "build", "create", "me"}
    words = [w for w in re.split(r"[\s_]+", prompt.lower().strip()) if w and w not in skip]
    return slug("-".join(re.sub(r"[^a-z0-9-]", "", w) for w in words[:4])) or "dashboard"


def identity_hash(dashboard_name: str, theme: str, project: str) -> str:
    """8 characters that stay the same when the same dashboard is built again.

    "|" cannot occur in a slug, so two different triples never read the same.
    """
    raw = f"{dashboard_name}|{theme}|{project or 'default'}"
    return hashlib.sha256(raw.encode()).hexdigest()[:8]


@dataclass(frozen=True)
class Target:
    """Where a build is written. ``<name>--<theme>--b<seq>--<hash>``."""

    project: str
    dashboard_name: str
    theme: str  # "" when no theme was chosen
    build_seq: int
    hash: str

    @property
    def view_name(self) -> str:
        return f"{self.dashboard_name}--{self.theme or 'default'}--b{self.build_seq}--{self.hash}"

    @property
    def json_path(self) -> str:
        return f"projects/{self.project}/dashboards/{self.view_name}.json"

    @property
    def xml_path(self) -> str:
        return self.json_path.removesuffix(".json") + ".xml"

    def to_dict(self) -> dict[str, Any]:
        return {
            "project": self.project, "dashboard_name": self.dashboard_name, "theme": self.theme,
            "build_seq": self.build_seq, "hash": self.hash, "view_name": self.view_name,
            "json_path": self.json_path, "xml_path": self.xml_path,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Target:
        return cls(d["project"], d["dashboard_name"], d["theme"], d["build_seq"], d["hash"])

    @classmethod
    def new(cls, name: str, theme: str, project: str) -> Target:
        """A first build. "none" stands for no theme in the hash, as it always has."""
        return cls(project, name, theme, 1, identity_hash(name, theme or "none", project))

    @classmethod
    def from_file(cls, path: str) -> Target | None:
        """Read a target back from ``projects/<project>/dashboards/<file>``."""
        p = pathlib.PurePosixPath(path)
        m = _FILE_NAME.match(p.stem)
        if not m or len(p.parts) != 4 or p.parts[0] != "projects" or p.parts[2] != "dashboards":
            return None
        theme = "" if m["theme"] == "default" else m["theme"]
        return cls(p.parts[1], m["name"], theme, int(m["seq"]),
                   m["hash"] or identity_hash(m["name"], theme or "none", p.parts[1]))

    @classmethod
    def adopt(cls, path: str) -> Target:
        """A target for any dashboard file; one without a standard name gets one."""
        p = pathlib.PurePosixPath(path)
        return cls.from_file(path) or cls.new(slug(p.stem) or "dashboard", "", p.parts[1])

    def next_build(self, root: pathlib.Path, seq: int | None = None, theme: str | None = None) -> Target:
        """The next free build of this dashboard, so no existing file is ever written to.

        ``seq`` is used only when it is free: the app counts saved builds, and there
        may be files of builds that were never saved.
        """
        base = self
        if theme is not None and theme != self.theme:
            base = Target.new(self.dashboard_name, theme, self.project)
        folder = root / "projects" / self.project / "dashboards"
        newest = max((
            t.build_seq for f in folder.glob("*.json")
            if (t := Target.from_file(f"projects/{self.project}/dashboards/{f.name}"))
            and t.hash == base.hash
        ), default=0)
        return Target(base.project, base.dashboard_name, base.theme, max(seq or 0, newest + 1), base.hash)


# ── Files ────────────────────────────────────────────────────────────────


def load(path: pathlib.Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: pathlib.Path, dashboard: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o775)
    path.write_text(json.dumps(dashboard, indent=4, ensure_ascii=False), encoding="utf-8")


def write_xml(json_path: pathlib.Path) -> pathlib.Path:
    return pathlib.Path(_script("studio_xml").write_xml(json_path))


def unwrap(xml: str) -> dict[str, Any] | None:
    """The definition inside an XML envelope; ``None`` for a classic dashboard."""
    m = re.search(r"<definition>\s*<!\[CDATA\[(.*?)\]\]>\s*</definition>", xml, re.S)
    return json.loads(m[1]) if m else None


def describe(dashboard: dict[str, Any]) -> dict[str, int]:
    vizs = dashboard.get("visualizations", {}).values()
    sources = dashboard.get("dataSources", {}).values()
    return {
        "panels": sum(1 for v in vizs if v.get("dataSources")),
        "searches": sum(1 for d in sources if d.get("type") == "ds.search"),
        "chains": sum(1 for d in sources if d.get("type") == "ds.chain"),
        "data_sources": len(sources),
        "inputs": len(dashboard.get("inputs", {})),
    }


def placeholders(dashboard: Any) -> int:
    """How many colours are still the #000000 placeholder."""
    return json.dumps(dashboard).count(f'"{PLACEHOLDER}"')


def drop_placeholders(dashboard: dict[str, Any]) -> dict[str, Any]:
    """Remove placeholder colour options, so Splunk's own defaults apply when there is no theme."""
    out = copy.deepcopy(dashboard)
    holders = [*out.get("visualizations", {}).values(), *out.get("layout", {}).get("layoutDefinitions", {}).values()]
    for holder in holders:
        options = holder.get("options") or {}
        for name in [n for n, v in options.items() if v == PLACEHOLDER]:
            del options[name]
        colours = options.get("seriesColors")
        if isinstance(colours, list) and set(colours) == {PLACEHOLDER}:
            del options["seriesColors"]
    return out


# ── Validation ───────────────────────────────────────────────────────────


@dataclass
class Validation:
    errors: list[str]
    warnings: list[str]

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, Any]:
        return {"ok": self.ok, "errors": self.errors, "warnings": self.warnings}


def validate(path: pathlib.Path) -> Validation:
    if not path.exists():
        return Validation([f"The dashboard file was not written: {path.name}"], [])
    try:
        errors, warnings = _script("validate-dashboard").validate_dashboard(str(path))
    except Exception as exc:  # the validator assumes a rough shape; report what broke it
        return Validation([f"The dashboard's structure is broken: {type(exc).__name__}: {exc}"], [])
    return Validation(list(errors), list(warnings))


def rule_name(error: str) -> str:
    """A short, stable name for a validator message, for counting: values are removed."""
    text = re.sub(r"'[^']*'|\"[^\"]*\"|\([^)]*\)|\d+", " ", error)
    return "-".join(re.findall(r"[a-z]+", text.lower())[:7])


# ── Search checks ────────────────────────────────────────────────────────


@dataclass
class SearchCheck:
    source: str
    query: str
    rows: int = 0
    run_ms: int = 0
    error: str | None = None
    skipped: str | None = None  # why it could not be run; then rows means nothing
    panels: tuple[str, ...] = ()  # titles, for people
    users: tuple[str, ...] = ()  # ids of the panels and inputs

    @property
    def has_data(self) -> bool:
        return bool(self.rows) and not self.error and not self.skipped

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "panels": list(self.panels), "users": list(self.users)}


def _token_defaults(dashboard: dict[str, Any]) -> dict[str, str]:
    tokens: dict[str, str] = {}
    declared = dashboard.get("defaults", {}).get("tokens", {}).get("default", {})
    for name, spec in declared.items():
        if isinstance(spec, dict) and spec.get("value") is not None:
            tokens[name] = str(spec["value"])
    for item in dashboard.get("inputs", {}).values():
        options = item.get("options", {})
        token, value = options.get("token"), options.get("defaultValue")
        if not token or value is None:
            continue
        if item.get("type") == "input.timerange":
            earliest, _, latest = str(value).partition(",")
            tokens[f"{token}.earliest"], tokens[f"{token}.latest"] = earliest, latest or "now"
        else:
            tokens[token] = ",".join(map(str, value)) if isinstance(value, list) else str(value)
    return tokens


_TOKEN = re.compile(r"\$([A-Za-z_][\w.:-]*(?:\|\w)?)\$")


def _fill(text: str, tokens: dict[str, str]) -> str:
    def value(m: re.Match) -> str:
        name, _, filter_ = m.group(1).partition("|")
        if name not in tokens:
            return m.group(0)
        return json.dumps(tokens[name], ensure_ascii=False) if filter_ == "s" else tokens[name]

    return _TOKEN.sub(value, text)


def _full_query(sources: dict[str, Any], source_id: str) -> tuple[str, dict[str, Any]] | None:
    """Join a chain with its parents. ``None`` when it does not start from a search."""
    parts: list[str] = []
    current, seen = source_id, set()
    while current in sources and current not in seen:
        seen.add(current)
        source = sources[current]
        options = source.get("options", {})
        parts.insert(0, str(options.get("query", "")).strip())
        if source.get("type") == "ds.search":
            head, *rest = parts
            return " ".join([head, *(p if p.startswith("|") else f"| {p}" for p in rest)]), options
        if source.get("type") != "ds.chain":
            return None
        current = options.get("extend")
    return None


async def check_searches(splunk: SplunkClient, dashboard: dict[str, Any]) -> list[SearchCheck]:
    """Run every search a panel or input uses, with the dashboard's default inputs.

    A search that waits for a click or a choice, and a saved search, cannot be run
    here. It is returned as skipped, never as good or bad.
    """
    sources = dashboard.get("dataSources", {})
    titles: dict[str, list[str]] = {}
    ids: dict[str, list[str]] = {}
    for section in ("visualizations", "inputs"):
        for item_id, item in dashboard.get(section, {}).items():
            for source_id in (item.get("dataSources") or {}).values():
                titles.setdefault(source_id, []).append(item.get("title") or item_id)
                ids.setdefault(source_id, []).append(item_id)

    tokens = _token_defaults(dashboard)
    shared = (dashboard.get("defaults", {}).get("dataSources", {}).get("ds.search", {})
              .get("options", {}).get("queryParameters", {}))
    gate = asyncio.Semaphore(4)

    async def check(source_id: str) -> SearchCheck:
        result = SearchCheck(source_id, "", panels=tuple(titles[source_id]), users=tuple(ids[source_id]))
        joined = _full_query(sources, source_id)
        if joined is None:
            result.skipped = "it uses a saved search"
            return result
        query, options = joined
        window = {**shared, **options.get("queryParameters", {})}
        result.query = query = _fill(query, tokens)
        earliest = _fill(str(window.get("earliest", "-24h")), tokens)
        latest = _fill(str(window.get("latest", "now")), tokens)
        waiting = _TOKEN.search(f"{query} {earliest} {latest}")
        if waiting:
            result.skipped = f"it waits for a value of ${waiting[1].partition('|')[0]}$"
            return result
        async with gate:
            try:
                await check_read_only(splunk, query)
                found = await splunk.search(query, earliest=earliest, latest=latest, max_rows=1000)
                result.rows, result.run_ms = len(found.rows), found.run_ms
            except (SearchError, NotAllowed) as exc:
                result.error = str(exc)
        return result

    return list(await asyncio.gather(*(check(s) for s in titles)))


# ── Edits ────────────────────────────────────────────────────────────────


class EditError(Exception):
    """An edit could not be applied. Nothing was changed."""


def _segments(path: str) -> list[str]:
    if not path.startswith("/"):
        raise EditError(f"Path must start with /: {path}")
    return [p.replace("~1", "/").replace("~0", "~") for p in path[1:].split("/")]


def apply_changes(dashboard: dict[str, Any], changes: list[dict[str, Any]]) -> dict[str, Any]:
    """Apply ``set``, ``remove`` and ``rename`` changes to a copy of the dashboard."""
    doc = copy.deepcopy(dashboard)
    for i, change in enumerate(changes, 1):
        op, path = change.get("op", "set"), change.get("path", "")
        try:
            if op == "rename":
                doc = _rename(doc, _segments(path), change["to"])
                continue
            *parents, last = _segments(path)
            node: Any = doc
            for part in parents:
                if isinstance(node, list):
                    node = node[int(part)]
                else:
                    if part not in node and op == "set":
                        node[part] = {}
                    node = node[part]
            if op == "set":
                if isinstance(node, list):
                    node.append(change["value"]) if last == "-" else node.__setitem__(int(last), change["value"])
                else:
                    node[last] = change["value"]
            elif op == "remove":
                del node[int(last) if isinstance(node, list) else last]
            else:
                raise EditError(f"unknown op {op!r}")
        except (KeyError, IndexError, ValueError, TypeError) as exc:
            raise EditError(f"Change {i} ({op} {path}) does not fit the dashboard: {exc!r}") from exc
        except EditError as exc:
            raise EditError(f"Change {i}: {exc}") from exc
    return doc


def _rename(doc: dict[str, Any], segments: list[str], new_id: str) -> dict[str, Any]:
    """Rename a data source, visualization or input, and every reference to it."""
    sections = ("dataSources", "visualizations", "inputs")
    if len(segments) != 2 or segments[0] not in sections or segments[1] not in doc.get(segments[0], {}):
        raise EditError(f"rename needs an existing /dataSources, /visualizations or /inputs id: /{'/'.join(segments)}")
    section, old_id = segments
    if any(new_id in doc.get(s, {}) for s in sections):
        raise EditError(f"id {new_id!r} is already used")
    doc[section] = {new_id if k == old_id else k: v for k, v in doc[section].items()}

    # The only places where Dashboard Studio refers to an id.
    if section == "dataSources":
        for source in doc["dataSources"].values():
            if source.get("options", {}).get("extend") == old_id:
                source["options"]["extend"] = new_id
        for users in ("visualizations", "inputs"):
            for item in doc.get(users, {}).values():
                for role, source_id in (item.get("dataSources") or {}).items():
                    if source_id == old_id:
                        item["dataSources"][role] = new_id
    else:
        layout = doc.get("layout", {})
        for definition in layout.get("layoutDefinitions", {}).values():
            for placed in definition.get("structure", []):
                if placed.get("item") == old_id:
                    placed["item"] = new_id
        layout["globalInputs"] = [new_id if g == old_id else g for g in layout.get("globalInputs", [])]
    return doc

"""Only read-only searches may run on behalf of an agent."""

from __future__ import annotations

import re

from src.splunk.client import SplunkClient

# Commands that write, send, run code, or start other searches we have not seen.
WRITING_COMMANDS = frozenset({
    "delete", "outputlookup", "outputcsv", "outputtext", "collect", "mcollect", "meventcollect",
    "tscollect", "summaryindex", "sendemail", "sendalert", "script", "run", "runshellscript",
    "dump", "map", "savedsearch", "dbxquery", "dbxoutput", "redistribute",
})

_QUOTED = re.compile(r'"(?:\\.|[^"\\])*"')
_COMMAND = re.compile(r"(?:^|[|\[])\s*([A-Za-z_]\w*)")


class NotAllowed(Exception):
    """The search is refused. The message tells the agent why."""


def commands_in(spl: str) -> set[str]:
    """Every command name in a search, including inside subsearches."""
    return {name.lower() for name in _COMMAND.findall(_QUOTED.sub('""', spl))}


def check_text(spl: str) -> None:
    writing = commands_in(spl) & WRITING_COMMANDS
    if writing:
        raise NotAllowed(
            f"Searches are read-only here. Not allowed: {', '.join(sorted(writing))}."
        )
    if re.search(r"storage/passwords", spl, re.I):
        raise NotAllowed("Stored credentials may not be read.")


async def check_read_only(splunk: SplunkClient, spl: str) -> None:
    """Refuse a search that writes, also when a macro hides the command.

    Splunk's parser expands the macros, so its result is checked too. It also
    reports invalid SPL, as ``SearchError``.
    """
    check_text(spl)
    parsed = await splunk.parse_commands(spl)
    check_text(" | ".join(f"{c.get('command', '')} {c.get('rawargs', '')}" for c in parsed))

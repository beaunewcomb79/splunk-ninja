"""Only read-only searches may run on behalf of an agent.

Agents read text that others wrote (requests, log data), so a search is checked
as if it were hostile. Three independent checks have to pass:

1. No forbidden command name directly after a pipe or bracket, wherever it
   stands, even inside quotes. This does not depend on getting SPL's quoting right.
2. Every top-level command, as Splunk's own parser reports it with macros
   expanded, is on the list of read-only commands.
3. The same for every command inside a subsearch.
"""

from __future__ import annotations

import re
from urllib.parse import unquote

from src.splunk.client import SplunkClient

READ_COMMANDS = frozenset("""
    abstract accum addcoltotals addinfo addtotals analyzefields anomalies anomalousvalue
    anomalydetection append appendcols appendpipe arules associate autoregress bin bucket chart
    cluster cofilter concurrency contingency convert correlate datamodel dbinspect dedup delta diff
    erex eval eventcount eventstats extract fieldformat fields fieldsummary filldown fillnull
    findtypes folderize foreach format from fromjson gauge gentimes geom geomfilter geostats head
    highlight iconify inputcsv inputlookup iplocation join kmeans kv kvform litsearch loadjob
    localize localop lookup makecontinuous makemv makeresults mcatalog metadata metasearch mpreview
    mstats multikv multisearch mvcombine mvexpand nomv noop outlier pivot predict rangemap rare regex
    relevancy reltime rename replace rest reverse rex search selfjoin set setfields sort spath stats
    strcat streamstats table tags tail timechart timewrap tojson top transaction transpose trendline
    tstats typeahead typer union untable walklex where x11 xmlkv xmlunescape xpath xyseries
""".split())

# Commands that write, send, run code, or start searches we cannot see. Not on the
# list above either; named here for check 1 and for a clear message.
FORBIDDEN = (
    "delete|outputlookup|outputcsv|outputtext|collect|mcollect|meventcollect|tscollect|summaryindex|"
    "sendemail|sendalert|script|run|runshellscript|dump|map|savedsearch|dbxquery|dbxoutput|dbxlookup|"
    "redistribute|crawl|input|sichart|sirare|sistats|sitimechart|sitop"
)
_FORBIDDEN = re.compile(rf"[|\[]\s*({FORBIDDEN})\b", re.I)
_COMMENT = re.compile(r"```.*?```", re.S)

# What `| rest` may read. Everything else can hold passwords or tokens.
_REST = re.compile(
    r"/(services|servicesNS/[\w.*-]+/[\w.*-]+)/"
    r"(saved/searches|data/indexes|data/indexes-extended|data/ui/views|data/ui/panels|data/lookup-table-files|"
    r"data/transforms/lookups|data/props/extractions|data/models|datamodel/model|apps/local|server/info|"
    r"server/status(/[\w/-]+)?|server/health/[\w/-]+|kvstore/status|licenser/(usage|pools|stacks)|"
    r"search/distributed/peers|messages)/?"
)


class NotAllowed(Exception):
    """The search is refused. The message tells the agent why."""


def _refuse(names: set[str]) -> None:
    raise NotAllowed(f"Searches are read-only here. Not allowed: {', '.join(sorted(names))}.")


def commands_in(spl: str) -> set[str]:
    """Names of the commands that follow a pipe or an opening bracket outside quotes."""
    names: set[str] = set()
    expect = False
    i = 0
    while i < len(spl):
        c = spl[i]
        if c == "\\":
            i += 2  # an escaped character, also an escaped quote outside a string
            expect = False
        elif c == '"':
            i += 1
            while i < len(spl) and spl[i] != '"':
                i += 2 if spl[i] == "\\" else 1
            if i >= len(spl):
                raise NotAllowed("The search has an unclosed quote.")
            i += 1
            expect = False
        elif c in "|[":
            expect = True
            i += 1
        elif c.isspace():
            i += 1
        elif expect:
            word = re.match(r"\w+", spl[i:])
            names.add(word[0].lower() if word else c)
            i += len(word[0]) if word else 1
            expect = False
        else:
            i += 1
    return names


def _check_raw(text: str) -> None:
    for version in (text, _COMMENT.sub(" ", text)):
        found = {m.lower() for m in _FORBIDDEN.findall(version)}
        if found:
            _refuse(found)


def _check_args(command: str, args: str) -> None:
    nested = commands_in(_COMMENT.sub(" ", args)) - READ_COMMANDS
    if nested:
        _refuse(nested)
    if command == "rest" or re.search(r"[|\[]\s*rest\b", args, re.I):
        # Inside a subsearch the arguments cannot be told apart reliably, so rest must be top-level.
        uri = next((w.strip('"') for w in args.split() if "=" not in w), "")
        path = re.sub(r"/+", "/", unquote(uri))
        if command != "rest" or path != uri or re.search(r"[\[`$]", args) or not _REST.fullmatch(path):
            raise NotAllowed("| rest may only read saved searches, indexes, views, lookups and server status.")
    if command == "from" and "savedsearch" in args.lower():
        raise NotAllowed("Saved searches cannot be run here. Search their data directly.")


async def check_read_only(splunk: SplunkClient, spl: str) -> None:
    """Raise :class:`NotAllowed` for a search that is not read-only, and
    ``SearchError`` for one that Splunk cannot parse."""
    _check_raw(spl)
    parsed = await splunk.parse_commands(spl)
    if not parsed:
        raise NotAllowed("The search could not be checked.")
    for item in parsed:
        command, args = str(item.get("command", "")).lower(), str(item.get("rawargs") or "")
        if command not in READ_COMMANDS:
            _refuse({command})
        _check_raw(f"| {command} {args}")
        _check_args(command, args)

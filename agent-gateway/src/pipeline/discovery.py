"""Find out what data exists, before any agent starts."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time

from src.splunk.client import SearchError, SplunkClient

logger = logging.getLogger("ninja.pipeline.discovery")

_CACHE_S = 600.0
_inventory: tuple[float, list[dict[str, str]]] | None = None

# Present on every event and never useful in a panel.
_BORING = re.compile(r"^(date_|time(start|end)pos|punct|linecount|splunk_server|tag|eventtype|index$|sourcetype$)")
# Fields whose values identify people. Their names are shared, their values never are.
_PERSONAL = re.compile(r"(^|_)(ip|clientip|src|user|username|email|mail|name|phone|session|cookie|token|ua|useragent|referr?er|query)($|_)", re.I)


async def inventory(splunk: SplunkClient) -> list[dict[str, str]]:
    """Indexes and sourcetypes with events in the last 7 days, busiest first."""
    global _inventory
    if _inventory and time.monotonic() - _inventory[0] < _CACHE_S:
        return _inventory[1]
    found = await splunk.search(
        "| tstats count where (index=* OR index=_internal OR index=_audit) by index sourcetype | sort 0 - count",
        earliest="-7d", max_rows=80,
    )
    _inventory = (time.monotonic(), found.rows)
    return found.rows


def inventory_text(rows: list[dict[str, str]]) -> str:
    return "\n".join(f"- index={r['index']} sourcetype={r['sourcetype']}: {int(r['count']):,} events" for r in rows)


def named_sources(request: str) -> list[tuple[str, str | None]]:
    """The ``index=… sourcetype=…`` pairs a request spells out."""
    pairs = re.findall(r'\bindex\s*=\s*"?([\w*-]+)"?(?:\s+(?:AND\s+)?sourcetype\s*=\s*"?([\w:.*-]+)"?)?', request)
    return list(dict.fromkeys((i, s.rstrip(".:") or None) for i, s in pairs))[:3]


async def profile(splunk: SplunkClient, index: str, sourcetype: str | None) -> tuple[int, str]:
    """Describe one source: (events in the last 7 days, text for the hand-off)."""
    where = f"index={index}" + (f' sourcetype="{sourcetype}"' if sourcetype else "")
    counted, fields = await asyncio.gather(
        splunk.search(f"| tstats count min(_time) as first max(_time) as last where {where}"
                      ' | eval first=strftime(first,"%F %H:%M"), last=strftime(last,"%F %H:%M")',
                      earliest="-7d"),
        splunk.search(f"search {where} | head 5000 | fieldsummary maxvals=8", earliest="-7d", max_rows=200),
    )
    total = int(counted.rows[0]["count"]) if counted.rows else 0
    if not total:
        return 0, f"{where}: no events in the last 7 days"
    head = counted.rows[0]
    lines = [f"{where}: {total:,} events in the last 7 days ({head.get('first')} to {head.get('last')}). Fields:"]
    for row in fields.rows:
        name = row["field"]
        if _BORING.match(name) or int(row["count"]) == 0:
            continue
        share = round(100 * int(row["count"]) / min(total, 5000))
        note = f"{name} (in {min(share, 100)}%, {row['distinct_count']}{'+' if row.get('is_exact') == '0' else ''} values"
        if int(row.get("numeric_count") or 0) >= int(row["count"]) * 0.95 and row.get("max"):
            note += f", number {row.get('min')} to {row.get('max')}"
        elif not _PERSONAL.search(name):
            values = [str(v["value"])[:40] for v in json.loads(row.get("values") or "[]") if v["value"]]
            some = values[:4] if row.get("is_exact") == "0" else values
            note += f": {', '.join(some)}" if some else ""
        lines.append(f"  - {note})")
    return total, "\n".join(lines)


async def discover(splunk: SplunkClient, request: str) -> tuple[list[str], int, str]:
    """Facts about the data a request names, how many events it has, and one line for the user.

    Never fails the build: without facts the Builder searches for itself.
    """
    sources = named_sources(request)
    try:
        if not sources:
            rows = await inventory(splunk)
            return ["Available data (last 7 days):\n" + inventory_text(rows)], len(rows), f"{len(rows)} kinds of data to choose from"
        profiles = await asyncio.gather(*(profile(splunk, i, s) for i, s in sources))
    except (SearchError, ValueError, KeyError) as exc:
        logger.warning("Data discovery failed: %s", exc)
        return [], 0, ""
    named = ", ".join(s or i for i, s in sources)
    events = sum(n for n, _ in profiles)
    return [text for _, text in profiles], events, f"{events:,} events in {named}"

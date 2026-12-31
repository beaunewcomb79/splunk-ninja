"""The event log of one run. Contract: agent-gateway/EVENTS.md.

Events are appended to ``runs/<run_id>/events.jsonl`` and kept in memory, and
every viewer reads the same list. The run's summary is always derived from the
events, so a log loaded from disk after a restart gives the same answer.
"""

from __future__ import annotations

import asyncio
import json
import logging
import pathlib
import time
from collections.abc import AsyncIterator
from typing import Any

from src.splunk.redact import redact

logger = logging.getLogger("ninja.pipeline.events")

HEARTBEAT_S = 15.0


class RunLog:
    def __init__(self, runs_root: pathlib.Path, run_id: str) -> None:
        self.run_id = run_id
        self.dir = runs_root / run_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "events.jsonl"
        self.events: list[dict[str, Any]] = []
        self._waiters: set[asyncio.Event] = set()

    @classmethod
    def load(cls, runs_root: pathlib.Path, run_id: str) -> RunLog:
        log = cls(runs_root, run_id)
        if log.path.exists():
            kept = 0
            with log.path.open("rb") as f:
                for line in f:
                    try:
                        event = json.loads(line)
                    except ValueError:
                        # A crash can cut the last line short. Drop it, or the next
                        # append would continue a broken line.
                        logger.warning("Run %s: dropped a damaged event line", run_id)
                        break
                    log.events.append(event)
                    kept += len(line)
            if kept != log.path.stat().st_size:
                with log.path.open("r+b") as f:
                    f.truncate(kept)
        return log

    # ── Writing ──────────────────────────────────────────────────────────

    def append(self, type_: str, **fields: Any) -> dict[str, Any]:
        event = {
            "v": 1,
            "seq": len(self.events) + 1,
            "run_id": self.run_id,
            "ts": round(time.time(), 3),
            "type": type_,
            # Agents repeat what they read, so everything is cleaned here, once.
            **redact(fields),
        }
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
        self.events.append(event)
        for waiter in self._waiters:
            waiter.set()
        return event

    # ── Reading ──────────────────────────────────────────────────────────

    @property
    def finished(self) -> bool:
        return bool(self.events) and self.events[-1]["type"] == "run_finished"

    async def follow(self, after: int = 0) -> AsyncIterator[dict[str, Any] | None]:
        """Yield events with ``seq > after``, then new ones as they come.

        Yields ``None`` when nothing happened for a while, so the caller can send a
        heartbeat. Ends after the run has finished and everything was delivered.
        """
        index = max(after, 0)
        waiter = asyncio.Event()
        self._waiters.add(waiter)
        try:
            while True:
                waiter.clear()
                while index < len(self.events):
                    yield self.events[index]
                    index += 1
                if self.finished:
                    return
                try:
                    await asyncio.wait_for(waiter.wait(), timeout=HEARTBEAT_S)
                except asyncio.TimeoutError:
                    yield None
        finally:
            self._waiters.discard(waiter)

    def last(self, type_: str) -> dict[str, Any] | None:
        return next((e for e in reversed(self.events) if e["type"] == type_), None)

    def finished_stages(self) -> set[str]:
        """Stages with a usable result: completed, or failed with the last valid version kept."""
        done: set[str] = set()
        started = self.last("run_started")
        for stage in (started or {}).get("stages", []):
            if stage["state"] == "carried":
                done.add(stage["key"])
        for event in self.events:
            if event["type"] == "stage_finished":
                if event["status"] == "complete" or event.get("kept_previous"):
                    done.add(event["stage"])
                else:
                    done.discard(event["stage"])
        return done

    def summary(self) -> dict[str, Any]:
        """The ``RunSummary`` of EVENTS.md."""
        start = self.last("run_started") or {}
        end = self.events[-1] if self.finished else None
        status, stage = "running", None
        waiting: set[str] = set()
        for event in self.events:
            kind = event["type"]
            if kind == "stage_started":
                stage = event["stage"]
            elif kind == "stage_finished":
                waiting.clear()
                stage = None if stage == event["stage"] else stage
            elif kind == "question":
                waiting.add(event["question_id"])
            elif kind == "question_answered":
                waiting.discard(event["question_id"])
        if end:
            status, stage = "finished", None
        elif self.last("artifact"):
            status = "saving"
        elif waiting:
            status = "paused"
        saved = self.last("save_result")
        return {
            "run_id": self.run_id,
            "command": start.get("command", ""),
            "title": start.get("title", ""),
            "user": start.get("user", ""),
            "status": status,
            "outcome": end["outcome"] if end else None,
            "reason": end.get("reason") if end else None,
            "started_at": start.get("ts"),
            "finished_at": end["ts"] if end else None,
            "current_stage": stage,
            "last_seq": len(self.events),
            "can_resume": bool(end and end.get("can_resume")),
            "resume_stage": end.get("resume_stage") if end else None,
            "target": start.get("target"),
            "usage": end.get("usage") if end else None,
            "saved": bool(saved and saved["ok"]),
        }


def format_sse(event: dict[str, Any] | None) -> str:
    """One SSE frame. A heartbeat has no ``id:``, so it never moves Last-Event-ID."""
    if event is None:
        return f"event: heartbeat\ndata: {json.dumps({'type': 'heartbeat', 'ts': time.time()})}\n\n"
    return f"id: {event['seq']}\nevent: {event['type']}\ndata: {json.dumps(event)}\n\n"

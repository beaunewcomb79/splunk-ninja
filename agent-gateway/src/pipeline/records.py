"""Facts about a run, derived from its event log."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from src.pipeline.events import RunLog

_SUMMED = ("input_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens",
           "total_input_tokens", "cost_usd", "turns")


def add_usage(a: dict[str, Any] | None, b: dict[str, Any] | None) -> dict[str, Any] | None:
    """Add two ``Usage`` dicts. The model that did most of the work stays first."""
    if not a or not b:
        return a or b
    main = max(a, b, key=lambda u: u["cost_usd"])
    out = {**main, **{k: a[k] + b[k] for k in _SUMMED}}
    out["models"] = list(dict.fromkeys([*main["models"], *a["models"], *b["models"]]))
    total = out["total_input_tokens"]
    out["cache_hit_rate"] = round(out["cache_read_tokens"] / total, 4) if total else 0
    out["cost_usd"] = round(out["cost_usd"], 6)
    return out


def run_warnings(log: RunLog) -> list[str]:
    """What the user must know about stages that did not go as planned.

    Derived from the log, so it survives a restart and a resume.
    """
    start = log.last("run_started") or {}
    labels = {s["key"]: s["label"] for s in start.get("stages", [])}
    out = list((start.get("prior") or {}).get("warnings", []))
    for event in log.events:
        if event["type"] != "stage_finished" or not event.get("reason"):
            continue
        label = labels.get(event["stage"], event["stage"])
        if event.get("kept_previous"):
            out.append(f"{label} did not succeed ({event['reason']}). The dashboard from the stage before it was kept.")
        elif event["status"] == "complete":
            out.append(f"{label}: {event['reason']}")
    return out


def finished_usage(log: RunLog) -> dict[str, Any] | None:
    """Usage added up from the finished stages, for a run that has no end of its own."""
    total = None
    for event in log.events:
        if event["type"] == "stage_finished":
            total = add_usage(total, event.get("usage"))
    return total


def run_record(log: RunLog) -> dict[str, Any]:
    """The ``ninja:run`` event of a finished run."""
    start, end = log.last("run_started") or {}, log.last("run_finished") or {}
    saved = log.last("save_result")
    target = start.get("target") or {}
    artifact = log.last("artifact") or {}
    return {
        "run_id": log.run_id,
        "user": start.get("user"),
        "command": start.get("command"),
        "title": start.get("title"),
        "project": target.get("project"),
        "view_name": artifact.get("view_name") or target.get("view_name"),
        "outcome": end.get("outcome"),
        "reason": end.get("reason"),
        "resumed_from": start.get("resumed_from"),
        "saved": bool(saved and saved["ok"]),
        "duration_ms": end.get("duration_ms"),
        **(end.get("usage") or {}),
        "stages_failed": [e["stage"] for e in log.events
                          if e["type"] == "stage_finished" and e["status"] == "failed"],
        "warnings": end.get("warnings", []),
        "app_version": start.get("app_version"),
        "sdk_version": start.get("sdk_version"),
        "claude_code_version": start.get("claude_code_version"),
        "started_at": datetime.fromtimestamp(start.get("ts", 0), timezone.utc).isoformat(),
    }

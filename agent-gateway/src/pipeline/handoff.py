"""The hand-off file: everything a later stage needs, so nothing is found out twice.

Python fills in what it can observe (searches, row counts, validation). Agents
add what only they know, through the typed :data:`REPORT_SCHEMA`.
"""

from __future__ import annotations

import json
import pathlib
from typing import Any

from pydantic import BaseModel, Field

_STRINGS = {"type": "array", "items": {"type": "string"}}

# What every stage returns through the SDK's structured output.
REPORT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "summary": {"type": "string", "description": "One or two plain sentences on what you did."},
        "data_found": {**_STRINGS, "description": "Facts about the data a later stage needs."},
        "panels": {
            "type": "array",
            "description": "Every data panel, when you created or renamed panels. Otherwise empty.",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "purpose": {"type": "string", "description": "What the reader learns; is high good or bad?"},
                },
                "required": ["id", "purpose"],
            },
        },
        "decisions": {**_STRINGS, "description": "Choices a later stage must not undo."},
        "open_issues": {**_STRINGS, "description": "Problems you could not solve."},
        "lessons": {**_STRINGS, "description": "Mistakes in your instructions worth fixing for next time. Usually empty."},
    },
    "required": ["summary", "data_found", "panels", "decisions", "open_issues", "lessons"],
}


class StageNote(BaseModel):
    stage: str
    summary: str = ""
    decisions: list[str] = Field(default_factory=list)


class Handoff(BaseModel):
    run_id: str
    request: str
    layout: str = "grid"
    target: dict[str, Any]
    theme_file: str | None = None
    data: list[str] = Field(default_factory=list)
    searches: list[dict[str, Any]] = Field(default_factory=list)
    panels: dict[str, str] = Field(default_factory=dict)
    stages: list[StageNote] = Field(default_factory=list)
    open_issues: list[str] = Field(default_factory=list)
    lessons: list[str] = Field(default_factory=list)
    validation: dict[str, Any] | None = None

    def add_report(self, stage: str, report: dict[str, Any]) -> None:
        self.stages.append(StageNote(
            stage=stage, summary=report.get("summary", ""), decisions=report.get("decisions", [])
        ))
        self.data += [d for d in report.get("data_found", []) if d not in self.data]
        self.panels.update({p["id"]: p["purpose"] for p in report.get("panels", [])})
        self.open_issues = report.get("open_issues", [])
        self.lessons += report.get("lessons", [])

    def brief(self) -> str:
        """The hand-off as a prompt section for the next stage."""
        parts = [f"## Request\n{self.request}"]
        if self.data:
            parts.append("## Data found\n" + "\n".join(f"- {d}" for d in self.data))
        if self.panels:
            parts.append("## Panel purposes\n" + "\n".join(f"- {k}: {v}" for k, v in self.panels.items()))
        if self.searches:
            rows = [f"- {s['source']}: {s['rows']} rows in {s['run_ms']} ms"
                    + (f", ERROR {s['error']}" if s.get("error") else "") for s in self.searches]
            parts.append("## Searches in the dashboard, all run just now\n" + "\n".join(rows))
        notes = [f"- {n.stage}: {n.summary}" + "".join(f"\n  - keep: {d}" for d in n.decisions)
                 for n in self.stages]
        if notes:
            parts.append("## Earlier stages\n" + "\n".join(notes))
        if self.open_issues:
            parts.append("## Open issues\n" + "\n".join(f"- {i}" for i in self.open_issues))
        return "\n\n".join(parts)

    def save(self, path: pathlib.Path) -> None:
        path.write_text(json.dumps(self.model_dump(), indent=2, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, path: pathlib.Path) -> Handoff:
        return cls.model_validate_json(path.read_text(encoding="utf-8"))

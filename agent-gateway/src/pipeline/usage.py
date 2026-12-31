"""Token and cost accounting.

``ResultMessage.usage`` covers only the last prompt's top-level loop. The SDK's
``model_usage`` covers everything, sub-agents included, but adds up over the
whole session, so each stage is the difference between two readings.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

_KEYS = {
    "input_tokens": "inputTokens",
    "cache_read_tokens": "cacheReadInputTokens",
    "cache_write_tokens": "cacheCreationInputTokens",
    "output_tokens": "outputTokens",
    "cost_usd": "costUSD",
}


@dataclass
class Usage:
    per_model: dict[str, dict[str, float]] = field(default_factory=dict)
    turns: int = 0
    api_ms: int = 0

    @classmethod
    def from_sdk(cls, model_usage: dict | None) -> Usage:
        return cls({
            model: {ours: values.get(theirs) or 0 for ours, theirs in _KEYS.items()}
            for model, values in (model_usage or {}).items()
        })

    def since(self, earlier: Usage) -> Usage:
        out: dict[str, dict[str, float]] = {}
        for model, values in self.per_model.items():
            before = earlier.per_model.get(model, {})
            diff = {k: max(0, v - before.get(k, 0)) for k, v in values.items()}
            if any(diff.values()):
                out[model] = diff
        return Usage(out)

    @staticmethod
    def total(parts: Iterable[Usage]) -> Usage:
        out = Usage()
        for part in parts:
            out.turns += part.turns
            out.api_ms += part.api_ms
            for model, values in part.per_model.items():
                into = out.per_model.setdefault(model, dict.fromkeys(_KEYS, 0))
                for k, v in values.items():
                    into[k] += v
        return out

    @property
    def cost_usd(self) -> float:
        return sum(v["cost_usd"] for v in self.per_model.values())

    def to_dict(self) -> dict:
        """The ``Usage`` shape of EVENTS.md."""
        models = sorted(self.per_model, key=lambda m: -self.per_model[m]["cost_usd"])
        totals = {k: sum(v[k] for v in self.per_model.values()) for k in _KEYS}
        tokens = {k: int(v) for k, v in totals.items() if k != "cost_usd"}
        total_input = (
            tokens["input_tokens"] + tokens["cache_read_tokens"] + tokens["cache_write_tokens"]
        )
        return {
            "model": models[0] if models else "",
            "models": models,
            **tokens,
            "total_input_tokens": total_input,
            "cache_hit_rate": round(tokens["cache_read_tokens"] / total_input, 4) if total_input else 0,
            "cost_usd": round(totals["cost_usd"], 6),
            "turns": self.turns,
        }

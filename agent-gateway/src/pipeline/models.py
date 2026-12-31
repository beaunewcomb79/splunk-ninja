"""Which model runs each stage, and its limits.

Models are named by alias (``opus``, ``haiku``) so each stage follows new
releases of its tier. The exact model that ran is reported by the SDK and
recorded with every stage, so an alias never hides what happened.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from src.config import get_settings

Effort = Literal["low", "medium", "high", "xhigh", "max"]


@dataclass(frozen=True)
class StageLimits:
    """Model choice and hard limits for one SDK session."""

    model: str
    effort: Effort
    fallback_model: str
    max_turns: int
    max_budget_usd: float
    timeout_s: int  # our own wall-clock limit per prompt; the SDK has none


INTERVIEW = StageLimits("haiku", "low", "sonnet", max_turns=3, max_budget_usd=0.10, timeout_s=90)
BUILDER = StageLimits("opus", "medium", "sonnet", max_turns=60, max_budget_usd=3.00, timeout_s=600)
# Sonnet, not Haiku: on the same dashboard it merged four base searches into three and
# checked that the numbers stayed the same. Haiku saw nothing to merge. Both took 30 s.
REFINER = StageLimits("sonnet", "medium", "opus", max_turns=60, max_budget_usd=1.00, timeout_s=300)
THEME = StageLimits("haiku", "low", "sonnet", max_turns=40, max_budget_usd=0.75, timeout_s=240)
# Commands that still run whole from their own instruction file (update, fix, review, ...).
COMMAND = StageLimits("opus", "medium", "sonnet", max_turns=150, max_budget_usd=5.00, timeout_s=1500)


def sdk_env() -> dict[str, str]:
    """Environment overrides for the Claude process.

    An inherited ``ANTHROPIC_API_KEY`` would silently win over the Claude
    sign-in, so it is blanked unless the gateway was configured with a key.
    """
    return {"ANTHROPIC_API_KEY": get_settings().anthropic.api_key}

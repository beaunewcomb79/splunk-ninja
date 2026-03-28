"""Log template mining using the Drain algorithm.

Extracts structured templates from free-text log messages and detects
template-level drift between time windows.

Requires: drain3 (optional).  Install with: pip install drain3
"""

from __future__ import annotations

from collections import Counter

try:
    from drain3 import TemplateMiner
    from drain3.template_miner_config import TemplateMinerConfig

    AVAILABLE = True
except ImportError:
    AVAILABLE = False

_INSTALL_HINT = (
    "This function requires drain3. Install with: pip install drain3"
)


# ---------------------------------------------------------------------------
# Mine templates
# ---------------------------------------------------------------------------

def mine_templates(
    messages: list[str],
    depth: int = 4,
    sim_threshold: float = 0.4,
) -> dict:
    """Extract log templates from a list of messages using Drain.

    Args:
        messages: List of raw log message strings.
        depth: Drain tree depth parameter.  Higher values produce more
            specific templates.
        sim_threshold: Similarity threshold for template merging (0-1).

    Returns:
        {
            "templates": [
                {"pattern": str, "count": int, "example": str},
                ...
            ],
            "n_templates": int,
        }

    Raises:
        ImportError: If drain3 is not installed.
    """
    if not AVAILABLE:
        raise ImportError(_INSTALL_HINT)

    if not messages:
        return {"templates": [], "n_templates": 0}

    config = TemplateMinerConfig()
    config.drain_depth = depth
    config.drain_sim_th = sim_threshold
    # Disable persistence for in-memory usage
    config.profiling_enabled = False

    miner = TemplateMiner(config=config)

    # Map each message to its cluster id so we can pick examples
    cluster_examples: dict[int, str] = {}
    for msg in messages:
        result = miner.add_log_message(msg)
        cid = result.get("cluster_id") if isinstance(result, dict) else getattr(result, "cluster_id", None)
        if cid is not None and cid not in cluster_examples:
            cluster_examples[cid] = msg

    templates = []
    for cluster in miner.drain.clusters:
        cid = cluster.cluster_id
        templates.append({
            "pattern": cluster.get_template(),
            "count": cluster.size,
            "example": cluster_examples.get(cid, ""),
        })

    # Sort by frequency descending
    templates.sort(key=lambda t: t["count"], reverse=True)

    return {
        "templates": templates,
        "n_templates": len(templates),
    }


# ---------------------------------------------------------------------------
# Template drift
# ---------------------------------------------------------------------------

def template_drift(
    baseline_templates: list[dict],
    current_templates: list[dict],
) -> dict:
    """Compare template sets from two time windows.

    Args:
        baseline_templates: Output of :func:`mine_templates`["templates"]
            from the baseline window.
        current_templates: Same structure from the current window.

    Returns:
        {
            "new_templates": list[str],      # patterns in current but not baseline
            "missing_templates": list[str],  # patterns in baseline but not current
            "frequency_changes": [
                {"pattern": str, "baseline_count": int, "current_count": int, "pct_change": float},
                ...
            ],
            "drift_detected": bool,
        }
    """
    # This function uses only stdlib -- no optional deps required.
    if not baseline_templates and not current_templates:
        return {
            "new_templates": [],
            "missing_templates": [],
            "frequency_changes": [],
            "drift_detected": False,
        }

    baseline_map: dict[str, int] = {
        t["pattern"]: t.get("count", 0) for t in baseline_templates
    }
    current_map: dict[str, int] = {
        t["pattern"]: t.get("count", 0) for t in current_templates
    }

    b_patterns = set(baseline_map.keys())
    c_patterns = set(current_map.keys())

    new_templates = sorted(c_patterns - b_patterns)
    missing_templates = sorted(b_patterns - c_patterns)

    # Frequency changes for shared patterns
    frequency_changes = []
    shared = b_patterns & c_patterns
    for pattern in sorted(shared):
        b_count = baseline_map[pattern]
        c_count = current_map[pattern]
        if b_count > 0:
            pct = ((c_count - b_count) / b_count) * 100.0
        else:
            pct = float("inf") if c_count > 0 else 0.0
        frequency_changes.append({
            "pattern": pattern,
            "baseline_count": b_count,
            "current_count": c_count,
            "pct_change": float(pct),
        })

    # Drift if there are new/missing templates or large frequency changes
    large_changes = any(abs(fc["pct_change"]) > 50.0 for fc in frequency_changes)
    drift_detected = bool(new_templates or missing_templates or large_changes)

    return {
        "new_templates": new_templates,
        "missing_templates": missing_templates,
        "frequency_changes": frequency_changes,
        "drift_detected": drift_detected,
    }

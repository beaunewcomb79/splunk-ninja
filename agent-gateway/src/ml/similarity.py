"""Semantic distance between event sets.

Provides Jaccard similarity, cosine similarity, and multi-field event
set comparison.  No optional dependencies -- uses only numpy and scipy
(core deps).
"""

from __future__ import annotations

import numpy as np
from scipy import stats as sp_stats


# ---------------------------------------------------------------------------
# Jaccard similarity
# ---------------------------------------------------------------------------

def jaccard_similarity(set1: set, set2: set) -> float:
    """Compute Jaccard similarity between two sets.

    Args:
        set1: First set of elements.
        set2: Second set of elements.

    Returns:
        Jaccard index in [0.0, 1.0].  Returns 1.0 if both sets are empty.
    """
    if not set1 and not set2:
        return 1.0
    intersection = len(set1 & set2)
    union = len(set1 | set2)
    return intersection / union if union > 0 else 0.0


# ---------------------------------------------------------------------------
# Cosine similarity
# ---------------------------------------------------------------------------

def cosine_similarity_vectors(v1: np.ndarray, v2: np.ndarray) -> float:
    """Compute cosine similarity between two vectors.

    Args:
        v1: First vector (1-D).
        v2: Second vector (1-D).

    Returns:
        Cosine similarity in [-1.0, 1.0].  Returns 0.0 if either
        vector has zero norm.
    """
    v1 = np.asarray(v1, dtype=float).flatten()
    v2 = np.asarray(v2, dtype=float).flatten()

    if v1.size == 0 or v2.size == 0:
        return 0.0

    norm1 = np.linalg.norm(v1)
    norm2 = np.linalg.norm(v2)

    if norm1 == 0 or norm2 == 0:
        return 0.0

    return float(np.dot(v1, v2) / (norm1 * norm2))


# ---------------------------------------------------------------------------
# Event set distance
# ---------------------------------------------------------------------------

def event_set_distance(
    events1: list[dict],
    events2: list[dict],
    fields: list[str] | None = None,
) -> dict:
    """Compare two sets of events across their fields.

    For each field, the comparison method depends on the data type:
    - Categorical (str): Jaccard similarity on unique values.
    - Numeric (int/float): KS statistic (1 - statistic gives similarity).

    Args:
        events1: First list of event dictionaries.
        events2: Second list of event dictionaries.
        fields: Fields to compare.  If None, uses the union of all
            fields present in both event sets.

    Returns:
        {
            "overall_similarity": float,     # mean of per-field similarities
            "field_similarities": {
                "<field>": {
                    "similarity": float,
                    "method": "jaccard" | "ks",
                    "detail": dict,
                },
                ...
            },
        }
    """
    if not events1 or not events2:
        return {"overall_similarity": 0.0, "field_similarities": {}}

    # Determine fields
    if fields is None:
        all_fields_1 = set()
        all_fields_2 = set()
        for e in events1:
            all_fields_1.update(e.keys())
        for e in events2:
            all_fields_2.update(e.keys())
        fields = sorted(all_fields_1 & all_fields_2)

    if not fields:
        return {"overall_similarity": 0.0, "field_similarities": {}}

    field_sims: dict[str, dict] = {}

    for field in fields:
        vals1 = [e[field] for e in events1 if field in e]
        vals2 = [e[field] for e in events2 if field in e]

        if not vals1 or not vals2:
            field_sims[field] = {
                "similarity": 0.0,
                "method": "missing",
                "detail": {"reason": "field absent in one event set"},
            }
            continue

        # Determine if numeric
        if _is_numeric(vals1) and _is_numeric(vals2):
            arr1 = np.array(vals1, dtype=float)
            arr2 = np.array(vals2, dtype=float)
            # Remove NaN
            arr1 = arr1[~np.isnan(arr1)]
            arr2 = arr2[~np.isnan(arr2)]
            if arr1.size == 0 or arr2.size == 0:
                field_sims[field] = {
                    "similarity": 0.0,
                    "method": "ks",
                    "detail": {"reason": "all values NaN"},
                }
                continue
            stat, p_value = sp_stats.ks_2samp(arr1, arr2)
            similarity = 1.0 - float(stat)
            field_sims[field] = {
                "similarity": float(round(similarity, 6)),
                "method": "ks",
                "detail": {
                    "ks_statistic": float(stat),
                    "p_value": float(p_value),
                },
            }
        else:
            # Categorical: Jaccard on unique values
            s1 = set(str(v) for v in vals1)
            s2 = set(str(v) for v in vals2)
            sim = jaccard_similarity(s1, s2)
            field_sims[field] = {
                "similarity": float(round(sim, 6)),
                "method": "jaccard",
                "detail": {
                    "unique_in_set1": len(s1 - s2),
                    "unique_in_set2": len(s2 - s1),
                    "shared": len(s1 & s2),
                },
            }

    # Overall similarity: mean of per-field similarities
    sims = [fs["similarity"] for fs in field_sims.values()]
    overall = float(np.mean(sims)) if sims else 0.0

    return {
        "overall_similarity": float(round(overall, 6)),
        "field_similarities": field_sims,
    }


def _is_numeric(values: list) -> bool:
    """Check if a list of values is numeric."""
    for v in values:
        if isinstance(v, (int, float)):
            continue
        if isinstance(v, str):
            try:
                float(v)
            except (ValueError, TypeError):
                return False
        else:
            return False
    return True

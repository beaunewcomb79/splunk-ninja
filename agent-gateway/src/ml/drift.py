"""Drift detection algorithms.

Higher-level than statistics.py -- these implement drift-specific metrics
such as PSI, Jensen-Shannon divergence, Wasserstein distance, and
categorical/volume drift checks.
"""

from __future__ import annotations

import numpy as np
from scipy import stats as sp_stats
from scipy.spatial.distance import jensenshannon


# ---------------------------------------------------------------------------
# Population Stability Index
# ---------------------------------------------------------------------------

def population_stability_index(
    baseline: np.ndarray,
    current: np.ndarray,
    bins: int = 10,
) -> dict:
    """Compute Population Stability Index (PSI).

    PSI quantifies the shift between a baseline and current distribution by
    comparing binned proportions.

    Args:
        baseline: Reference distribution values.
        current: New distribution values.
        bins: Number of equal-width bins to use.

    Returns:
        {"psi": float, "drift_detected": bool, "bin_contributions": list[float]}
        Drift threshold: PSI > 0.2.
    """
    baseline = np.asarray(baseline, dtype=float)
    current = np.asarray(current, dtype=float)
    b_clean = baseline[~np.isnan(baseline)]
    c_clean = current[~np.isnan(current)]

    if b_clean.size == 0 or c_clean.size == 0:
        return {"psi": float("nan"), "drift_detected": False, "bin_contributions": []}

    # Build bin edges from the baseline range
    combined = np.concatenate([b_clean, c_clean])
    lo, hi = float(np.min(combined)), float(np.max(combined))

    if lo == hi:
        return {"psi": 0.0, "drift_detected": False, "bin_contributions": [0.0]}

    edges = np.linspace(lo, hi, bins + 1)
    # Ensure the right-most edge includes everything
    edges[-1] = hi + 1e-10

    b_counts, _ = np.histogram(b_clean, bins=edges)
    c_counts, _ = np.histogram(c_clean, bins=edges)

    # Convert to proportions with epsilon to avoid log(0)
    eps = 1e-8
    b_prop = b_counts / b_clean.size + eps
    c_prop = c_counts / c_clean.size + eps

    # Re-normalise after epsilon addition
    b_prop = b_prop / b_prop.sum()
    c_prop = c_prop / c_prop.sum()

    bin_contributions = ((c_prop - b_prop) * np.log(c_prop / b_prop)).tolist()
    psi = float(sum(bin_contributions))

    return {
        "psi": psi,
        "drift_detected": bool(psi > 0.2),
        "bin_contributions": bin_contributions,
    }


# ---------------------------------------------------------------------------
# Jensen-Shannon Divergence
# ---------------------------------------------------------------------------

def jensen_shannon_divergence(p: np.ndarray, q: np.ndarray) -> dict:
    """Compute the Jensen-Shannon Divergence between two distributions.

    Input arrays are treated as probability distributions (will be normalised).

    Args:
        p: First distribution (counts or probabilities).
        q: Second distribution (counts or probabilities).

    Returns:
        {"jsd": float, "drift_detected": bool}.  Threshold: JSD > 0.1.
    """
    p = np.asarray(p, dtype=float)
    q = np.asarray(q, dtype=float)

    if p.size == 0 or q.size == 0 or p.size != q.size:
        return {"jsd": float("nan"), "drift_detected": False}

    # Ensure non-negative
    p = np.clip(p, 0, None)
    q = np.clip(q, 0, None)

    p_sum = p.sum()
    q_sum = q.sum()
    if p_sum == 0 or q_sum == 0:
        return {"jsd": float("nan"), "drift_detected": False}

    p_norm = p / p_sum
    q_norm = q / q_sum

    # scipy jensenshannon returns the *distance* (sqrt of divergence)
    jsd_distance = jensenshannon(p_norm, q_norm)
    jsd = float(jsd_distance ** 2)  # convert to divergence

    return {
        "jsd": jsd,
        "drift_detected": bool(jsd > 0.1),
    }


# ---------------------------------------------------------------------------
# Wasserstein (Earth Mover's) Distance
# ---------------------------------------------------------------------------

def wasserstein_distance(baseline: np.ndarray, current: np.ndarray) -> dict:
    """Compute the Wasserstein-1 (earth mover's) distance between samples.

    Args:
        baseline: Reference distribution samples.
        current: New distribution samples.

    Returns:
        {"distance": float}.
    """
    baseline = np.asarray(baseline, dtype=float)
    current = np.asarray(current, dtype=float)
    b_clean = baseline[~np.isnan(baseline)]
    c_clean = current[~np.isnan(current)]

    if b_clean.size == 0 or c_clean.size == 0:
        return {"distance": float("nan")}

    dist = float(sp_stats.wasserstein_distance(b_clean, c_clean))
    return {"distance": dist}


# ---------------------------------------------------------------------------
# Categorical Drift
# ---------------------------------------------------------------------------

def categorical_drift(baseline_counts: dict, current_counts: dict) -> dict:
    """Detect drift in categorical field distributions.

    Args:
        baseline_counts: {value: count} from baseline period.
        current_counts:  {value: count} from current period.

    Returns:
        {
            "new_values": list[str],
            "missing_values": list[str],
            "frequency_drift": dict,  # per-value abs proportion change
            "chi2_result": dict,
        }
    """
    b_keys = set(baseline_counts.keys())
    c_keys = set(current_counts.keys())

    new_values = sorted(c_keys - b_keys)
    missing_values = sorted(b_keys - c_keys)

    # Build aligned proportion vectors for shared values
    all_keys = sorted(b_keys | c_keys)
    b_total = max(sum(baseline_counts.values()), 1)
    c_total = max(sum(current_counts.values()), 1)

    frequency_drift: dict[str, float] = {}
    b_props: list[float] = []
    c_props: list[float] = []

    for k in all_keys:
        bp = baseline_counts.get(k, 0) / b_total
        cp = current_counts.get(k, 0) / c_total
        frequency_drift[k] = round(abs(cp - bp), 6)
        b_props.append(bp)
        c_props.append(cp)

    # Chi-squared test on counts (use aligned arrays)
    b_arr = np.array([baseline_counts.get(k, 0) for k in all_keys], dtype=float)
    c_arr = np.array([current_counts.get(k, 0) for k in all_keys], dtype=float)

    # Scale baseline proportions to current total for chi2
    b_sum = b_arr.sum()
    c_sum = c_arr.sum()
    if b_sum > 0 and c_sum > 0:
        # Use baseline proportions to build expected counts matching current total
        b_proportions = b_arr / b_sum
        expected = b_proportions * c_sum
        # Keep only bins where both observed and expected are usable
        mask = expected > 0
        if mask.sum() >= 2:
            obs_masked = c_arr[mask]
            exp_masked = expected[mask]
            # Renormalise expected to exactly match observed sum (required by scipy)
            exp_masked = exp_masked * (obs_masked.sum() / exp_masked.sum())
            stat, p = sp_stats.chisquare(obs_masked, f_exp=exp_masked)
            chi2_result = {
                "statistic": float(stat),
                "p_value": float(p),
                "drift_detected": bool(p < 0.05),
            }
        else:
            chi2_result = {"statistic": float("nan"), "p_value": float("nan"), "drift_detected": False}
    else:
        chi2_result = {"statistic": float("nan"), "p_value": float("nan"), "drift_detected": False}

    return {
        "new_values": new_values,
        "missing_values": missing_values,
        "frequency_drift": frequency_drift,
        "chi2_result": chi2_result,
    }


# ---------------------------------------------------------------------------
# Volume Drift
# ---------------------------------------------------------------------------

def volume_drift(
    baseline_count: int,
    current_count: int,
    baseline_std: float,
) -> dict:
    """Z-score based volume change detection.

    Args:
        baseline_count: Expected event count (mean from baseline).
        current_count: Observed event count in current window.
        baseline_std: Standard deviation of counts from baseline.

    Returns:
        {"z_score": float, "pct_change": float, "drift_detected": bool}.
        Threshold: |z| > 3.
    """
    if baseline_std <= 0 or baseline_count <= 0:
        pct = 0.0 if baseline_count == 0 and current_count == 0 else float("inf")
        return {"z_score": float("nan"), "pct_change": pct, "drift_detected": False}

    z = (current_count - baseline_count) / baseline_std
    pct = ((current_count - baseline_count) / baseline_count) * 100.0

    return {
        "z_score": float(z),
        "pct_change": float(pct),
        "drift_detected": bool(abs(z) > 3),
    }


# ---------------------------------------------------------------------------
# Multi-field Drift Summary
# ---------------------------------------------------------------------------

def multi_field_drift_summary(results: list[dict]) -> dict:
    """Aggregate drift results across multiple fields.

    Each entry in *results* must contain at least a ``"field"`` key and a
    ``"drift_detected"`` boolean.

    Returns:
        {
            "overall_severity": str,   # "none", "low", "moderate", "high"
            "drifted_fields": list[str],
            "total_fields": int,
            "drift_pct": float,        # percentage of fields that drifted
        }
    """
    total = len(results)
    if total == 0:
        return {
            "overall_severity": "none",
            "drifted_fields": [],
            "total_fields": 0,
            "drift_pct": 0.0,
        }

    drifted = [r.get("field", f"field_{i}") for i, r in enumerate(results) if r.get("drift_detected")]
    pct = (len(drifted) / total) * 100.0

    if pct == 0:
        severity = "none"
    elif pct <= 10:
        severity = "low"
    elif pct <= 40:
        severity = "moderate"
    else:
        severity = "high"

    return {
        "overall_severity": severity,
        "drifted_fields": drifted,
        "total_fields": total,
        "drift_pct": round(pct, 2),
    }

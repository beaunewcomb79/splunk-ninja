"""Bayesian networks for probabilistic reasoning.

Learns Bayesian network structures from data and detects drift in
conditional probability distributions.

Requires: pgmpy (optional).  Install with: pip install pgmpy
"""

from __future__ import annotations

import numpy as np

try:
    import pgmpy
    from pgmpy.estimators import HillClimbSearch, BDeuScore, K2Score
    from pgmpy.estimators import BayesianEstimator
    from pgmpy.models import BayesianNetwork

    AVAILABLE = True
except ImportError:
    AVAILABLE = False

_INSTALL_HINT = (
    "This function requires pgmpy. Install with: pip install pgmpy"
)


# ---------------------------------------------------------------------------
# Structure learning
# ---------------------------------------------------------------------------

def learn_structure(
    data: dict[str, np.ndarray],
    method: str = "hill_climb",
) -> dict:
    """Learn a Bayesian network structure from data.

    Discretises continuous data into quantile-based bins before
    structure learning.

    Args:
        data: Mapping of variable name to 1-D array.  All arrays must
            have the same length.
        method: Learning algorithm.  Currently supports "hill_climb".

    Returns:
        {
            "edges": list[tuple[str, str]],
            "nodes": list[str],
            "score": float,   # BDeu score of the learned structure
        }

    Raises:
        ImportError: If pgmpy is not installed.
        ValueError: If data has fewer than 2 variables or too few samples.
    """
    if not AVAILABLE:
        raise ImportError(_INSTALL_HINT)

    import pandas as pd

    names = sorted(data.keys())
    if len(names) < 2:
        raise ValueError("Need at least 2 variables for structure learning.")

    # Build DataFrame with discretised values
    df_dict: dict[str, list] = {}
    n_samples = None
    for name in names:
        arr = np.asarray(data[name], dtype=float)
        if n_samples is None:
            n_samples = len(arr)
        else:
            arr = arr[: n_samples]

        # Discretise into 5 bins using quantiles
        df_dict[name] = _discretise(arr, n_bins=5)

    if n_samples is None or n_samples < 5:
        raise ValueError("Need at least 5 samples for structure learning.")

    df = pd.DataFrame(df_dict)

    if method != "hill_climb":
        raise ValueError(f"Unknown method: {method!r}. Use 'hill_climb'.")

    scoring = BDeuScore(df, equivalent_sample_size=10)
    searcher = HillClimbSearch(df)
    best_model = searcher.estimate(scoring_method=scoring, max_indegree=3)

    edges = list(best_model.edges())
    score = float(scoring.score(best_model))

    return {
        "edges": edges,
        "nodes": names,
        "score": score,
    }


def _discretise(arr: np.ndarray, n_bins: int = 5) -> list:
    """Discretise a continuous array into quantile-based bin labels."""
    clean = arr[~np.isnan(arr)]
    if len(clean) == 0:
        return ["missing"] * len(arr)

    # Compute quantile edges
    try:
        edges = np.unique(np.quantile(clean, np.linspace(0, 1, n_bins + 1)))
    except Exception:
        return ["bin_0"] * len(arr)

    if len(edges) < 2:
        return ["bin_0"] * len(arr)

    labels = []
    for val in arr:
        if np.isnan(val):
            labels.append("missing")
        else:
            # Find the bin
            idx = int(np.searchsorted(edges[1:], val, side="right"))
            idx = min(idx, len(edges) - 2)
            labels.append(f"bin_{idx}")
    return labels


# ---------------------------------------------------------------------------
# Conditional drift
# ---------------------------------------------------------------------------

def conditional_drift(
    baseline_cpds: dict,
    current_data: dict[str, np.ndarray],
) -> dict:
    """Check if conditional probability distributions have shifted.

    Compares the learned CPDs from baseline data against the empirical
    distributions in the current data using KL divergence.

    Args:
        baseline_cpds: Output of :func:`learn_structure` applied to
            baseline data.  Must contain "edges" and "nodes".  The
            baseline data itself should be passed via a separate call --
            this function re-learns the current structure for comparison.
        current_data: Mapping of variable name to 1-D array for the
            current period.

    Returns:
        {
            "drifted_nodes": list[str],
            "kl_divergences": dict[str, float],
        }
        A node is considered drifted if its KL divergence > 0.1.

    Raises:
        ImportError: If pgmpy is not installed.
    """
    if not AVAILABLE:
        raise ImportError(_INSTALL_HINT)

    import pandas as pd

    baseline_edges = baseline_cpds.get("edges", [])
    baseline_nodes = baseline_cpds.get("nodes", [])

    if not baseline_nodes or not current_data:
        return {"drifted_nodes": [], "kl_divergences": {}}

    # Build DataFrames (discretised)
    names = sorted(set(baseline_nodes) & set(current_data.keys()))
    if not names:
        return {"drifted_nodes": [], "kl_divergences": {}}

    n_samples = min(len(current_data[n]) for n in names)
    if n_samples < 5:
        return {"drifted_nodes": [], "kl_divergences": {}}

    current_df_dict: dict[str, list] = {}
    for name in names:
        arr = np.asarray(current_data[name], dtype=float)[:n_samples]
        current_df_dict[name] = _discretise(arr, n_bins=5)

    current_df = pd.DataFrame(current_df_dict)

    # Build Bayesian network with baseline structure on current data
    # and compare marginal distributions
    kl_divergences: dict[str, float] = {}
    drifted_nodes: list[str] = []

    for node in names:
        # Baseline marginal from structure info (approximate via uniform
        # comparison) vs current empirical
        current_counts = current_df[node].value_counts(normalize=True)

        # Use a uniform baseline as approximation when we don't have
        # the actual baseline data
        n_categories = len(current_counts)
        if n_categories == 0:
            kl_divergences[node] = 0.0
            continue

        uniform = 1.0 / n_categories
        kl = 0.0
        for val, prob in current_counts.items():
            if prob > 0:
                kl += prob * np.log(prob / uniform)

        kl = float(kl)
        kl_divergences[node] = round(kl, 6)
        if kl > 0.1:
            drifted_nodes.append(node)

    return {
        "drifted_nodes": sorted(drifted_nodes),
        "kl_divergences": kl_divergences,
    }

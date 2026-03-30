"""Causal analysis using Granger causality.

Implements Granger causality tests using numpy least-squares regression
(no statsmodels dependency).  scipy is used for F-distribution p-values.

No optional dependencies beyond numpy and scipy (core deps).
"""

from __future__ import annotations

import numpy as np
from scipy import stats as sp_stats


# ---------------------------------------------------------------------------
# Granger causality (single pair)
# ---------------------------------------------------------------------------

def granger_causality(
    x: np.ndarray,
    y: np.ndarray,
    max_lag: int = 5,
) -> dict:
    """Test whether *x* Granger-causes *y*.

    Fits two OLS models for each lag *k* in [1, max_lag]:
    - Restricted: y[t] ~ const + y[t-1] + ... + y[t-k]
    - Unrestricted: y[t] ~ const + y[t-1] + ... + y[t-k] + x[t-1] + ... + x[t-k]

    Then runs an F-test comparing the residuals.  The lag with the
    lowest p-value is reported as the optimal lag.

    Args:
        x: 1-D array of the potential cause variable.
        y: 1-D array of the potential effect variable.
        max_lag: Maximum lag order to test.

    Returns:
        {
            "f_statistic": float,
            "p_value": float,
            "optimal_lag": int,
            "causal": bool,      # True if p_value < 0.05
        }
    """
    x = np.asarray(x, dtype=float).flatten()
    y = np.asarray(y, dtype=float).flatten()

    n = min(len(x), len(y))
    if n < max_lag + 2:
        return {
            "f_statistic": float("nan"),
            "p_value": float("nan"),
            "optimal_lag": 0,
            "causal": False,
        }

    x = x[:n]
    y = y[:n]

    best_p = 1.0
    best_f = 0.0
    best_lag = 1

    for lag in range(1, max_lag + 1):
        result = _granger_f_test(x, y, lag)
        if result is None:
            continue
        f_stat, p_val = result
        if p_val < best_p:
            best_p = p_val
            best_f = f_stat
            best_lag = lag

    return {
        "f_statistic": float(best_f),
        "p_value": float(best_p),
        "optimal_lag": best_lag,
        "causal": bool(best_p < 0.05),
    }


def _granger_f_test(
    x: np.ndarray,
    y: np.ndarray,
    lag: int,
) -> tuple[float, float] | None:
    """Run a single Granger F-test at the given lag.

    Returns (f_statistic, p_value) or None if the test cannot be computed.
    """
    n = len(y)
    if n <= lag:
        return None

    # Build lagged matrices
    y_target = y[lag:]
    t = len(y_target)

    # Restricted model: y_target ~ const + y_lags
    restricted = np.ones((t, lag + 1))  # intercept column
    for k in range(1, lag + 1):
        restricted[:, k] = y[lag - k : n - k]

    # Unrestricted model: restricted columns + x_lags
    unrestricted = np.ones((t, 2 * lag + 1))
    unrestricted[:, : lag + 1] = restricted
    for k in range(1, lag + 1):
        unrestricted[:, lag + k] = x[lag - k : n - k]

    # OLS via least squares
    try:
        res_r, rss_r, _, _ = np.linalg.lstsq(restricted, y_target, rcond=None)
        res_u, rss_u, _, _ = np.linalg.lstsq(unrestricted, y_target, rcond=None)
    except np.linalg.LinAlgError:
        return None

    # Compute RSS manually (lstsq may not return residuals for rank-deficient)
    rss_restricted = float(np.sum((y_target - restricted @ res_r) ** 2))
    rss_unrestricted = float(np.sum((y_target - unrestricted @ res_u) ** 2))

    df_diff = lag  # additional parameters in unrestricted model
    df_resid = t - unrestricted.shape[1]

    if df_resid <= 0 or rss_unrestricted <= 0:
        return None

    # F-statistic
    f_stat = ((rss_restricted - rss_unrestricted) / df_diff) / (
        rss_unrestricted / df_resid
    )

    if f_stat < 0:
        f_stat = 0.0

    p_val = 1.0 - sp_stats.f.cdf(f_stat, df_diff, df_resid)

    return float(f_stat), float(p_val)


# ---------------------------------------------------------------------------
# Pairwise Granger
# ---------------------------------------------------------------------------

def pairwise_granger(
    data: dict[str, np.ndarray],
    max_lag: int = 5,
) -> dict:
    """Test Granger causality for all pairs of variables.

    Args:
        data: Mapping of variable name to 1-D time series array.
        max_lag: Maximum lag order to test.

    Returns:
        {
            "edges": [
                {
                    "cause": str,
                    "effect": str,
                    "f_statistic": float,
                    "p_value": float,
                    "optimal_lag": int,
                    "causal": bool,
                },
                ...
            ],
            "strongest_cause": str,  # variable that causes the most others
        }
    """
    names = sorted(data.keys())
    edges: list[dict] = []
    cause_counts: dict[str, int] = {name: 0 for name in names}

    for cause_name in names:
        for effect_name in names:
            if cause_name == effect_name:
                continue
            result = granger_causality(
                data[cause_name], data[effect_name], max_lag=max_lag
            )
            edge = {
                "cause": cause_name,
                "effect": effect_name,
                **result,
            }
            edges.append(edge)
            if result["causal"]:
                cause_counts[cause_name] += 1

    # Find strongest cause (most causal relationships)
    if cause_counts:
        strongest = max(cause_counts, key=lambda k: cause_counts[k])
    else:
        strongest = ""

    return {
        "edges": edges,
        "strongest_cause": strongest,
    }

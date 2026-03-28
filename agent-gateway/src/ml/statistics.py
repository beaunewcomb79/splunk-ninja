"""Core statistical functions for ML analytics.

All functions are stateless and operate on numpy arrays.
Uses scipy.stats for hypothesis tests and distribution fitting.
"""

from __future__ import annotations

import numpy as np
from scipy import stats


def descriptive_stats(data: np.ndarray) -> dict:
    """Compute descriptive statistics for a 1-D numeric array.

    Returns dict with: mean, median, std, min, max, p5, p25, p75, p95,
    skew, kurtosis, count.
    """
    data = np.asarray(data, dtype=float)
    clean = data[~np.isnan(data)]

    if clean.size == 0:
        return {
            "mean": float("nan"),
            "median": float("nan"),
            "std": float("nan"),
            "min": float("nan"),
            "max": float("nan"),
            "p5": float("nan"),
            "p25": float("nan"),
            "p75": float("nan"),
            "p95": float("nan"),
            "skew": float("nan"),
            "kurtosis": float("nan"),
            "count": 0,
        }

    if clean.size == 1:
        val = float(clean[0])
        return {
            "mean": val,
            "median": val,
            "std": 0.0,
            "min": val,
            "max": val,
            "p5": val,
            "p25": val,
            "p75": val,
            "p95": val,
            "skew": 0.0,
            "kurtosis": 0.0,
            "count": 1,
        }

    return {
        "mean": float(np.mean(clean)),
        "median": float(np.median(clean)),
        "std": float(np.std(clean, ddof=1)),
        "min": float(np.min(clean)),
        "max": float(np.max(clean)),
        "p5": float(np.percentile(clean, 5)),
        "p25": float(np.percentile(clean, 25)),
        "p75": float(np.percentile(clean, 75)),
        "p95": float(np.percentile(clean, 95)),
        "skew": float(stats.skew(clean, bias=False)),
        "kurtosis": float(stats.kurtosis(clean, bias=False)),
        "count": int(clean.size),
    }


def ks_test(sample1: np.ndarray, sample2: np.ndarray) -> dict:
    """Kolmogorov-Smirnov two-sample test.

    Returns {"statistic": float, "p_value": float, "drift_detected": bool}.
    drift_detected is True when p_value < 0.05.
    """
    sample1 = np.asarray(sample1, dtype=float)
    sample2 = np.asarray(sample2, dtype=float)
    s1 = sample1[~np.isnan(sample1)]
    s2 = sample2[~np.isnan(sample2)]

    if s1.size == 0 or s2.size == 0:
        return {"statistic": float("nan"), "p_value": float("nan"), "drift_detected": False}

    stat, p = stats.ks_2samp(s1, s2)
    return {
        "statistic": float(stat),
        "p_value": float(p),
        "drift_detected": bool(p < 0.05),
    }


def chi_squared_test(observed: np.ndarray, expected: np.ndarray) -> dict:
    """Chi-squared goodness of fit test.

    Returns {"statistic": float, "p_value": float, "drift_detected": bool}.
    drift_detected is True when p_value < 0.05.
    """
    observed = np.asarray(observed, dtype=float)
    expected = np.asarray(expected, dtype=float)

    if observed.size == 0 or expected.size == 0:
        return {"statistic": float("nan"), "p_value": float("nan"), "drift_detected": False}

    # Scale expected to match observed total
    obs_sum = observed.sum()
    exp_sum = expected.sum()
    if exp_sum <= 0 or obs_sum <= 0:
        return {"statistic": float("nan"), "p_value": float("nan"), "drift_detected": False}

    expected_scaled = expected * (obs_sum / exp_sum)

    # Filter out bins where expected is zero to avoid division by zero
    mask = expected_scaled > 0
    if mask.sum() < 2:
        return {"statistic": float("nan"), "p_value": float("nan"), "drift_detected": False}

    obs_m = observed[mask]
    exp_m = expected_scaled[mask]
    # Ensure exact sum match after masking (scipy requires relative tolerance < 1e-8)
    exp_m = exp_m * (obs_m.sum() / exp_m.sum())

    stat, p = stats.chisquare(obs_m, f_exp=exp_m)
    return {
        "statistic": float(stat),
        "p_value": float(p),
        "drift_detected": bool(p < 0.05),
    }


def t_test(sample1: np.ndarray, sample2: np.ndarray) -> dict:
    """Welch's t-test (unequal variance).

    Returns {"statistic": float, "p_value": float, "drift_detected": bool}.
    drift_detected is True when p_value < 0.05.
    """
    sample1 = np.asarray(sample1, dtype=float)
    sample2 = np.asarray(sample2, dtype=float)
    s1 = sample1[~np.isnan(sample1)]
    s2 = sample2[~np.isnan(sample2)]

    if s1.size < 2 or s2.size < 2:
        return {"statistic": float("nan"), "p_value": float("nan"), "drift_detected": False}

    stat, p = stats.ttest_ind(s1, s2, equal_var=False)
    return {
        "statistic": float(stat),
        "p_value": float(p),
        "drift_detected": bool(p < 0.05),
    }


def mann_whitney_test(sample1: np.ndarray, sample2: np.ndarray) -> dict:
    """Mann-Whitney U non-parametric test.

    Returns {"statistic": float, "p_value": float, "drift_detected": bool}.
    drift_detected is True when p_value < 0.05.
    """
    sample1 = np.asarray(sample1, dtype=float)
    sample2 = np.asarray(sample2, dtype=float)
    s1 = sample1[~np.isnan(sample1)]
    s2 = sample2[~np.isnan(sample2)]

    if s1.size == 0 or s2.size == 0:
        return {"statistic": float("nan"), "p_value": float("nan"), "drift_detected": False}

    # Mann-Whitney requires at least 1 observation in each sample,
    # but identical samples produce a degenerate case
    try:
        stat, p = stats.mannwhitneyu(s1, s2, alternative="two-sided")
    except ValueError:
        return {"statistic": float("nan"), "p_value": float("nan"), "drift_detected": False}

    return {
        "statistic": float(stat),
        "p_value": float(p),
        "drift_detected": bool(p < 0.05),
    }


def correlation(x: np.ndarray, y: np.ndarray, method: str = "pearson") -> dict:
    """Compute correlation between two arrays.

    Args:
        x: First array.
        y: Second array.
        method: "pearson" or "spearman".

    Returns {"coefficient": float, "p_value": float}.
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)

    # Remove paired NaNs
    mask = ~(np.isnan(x) | np.isnan(y))
    x_clean = x[mask]
    y_clean = y[mask]

    if x_clean.size < 3:
        return {"coefficient": float("nan"), "p_value": float("nan")}

    # Constant arrays have no meaningful correlation
    if np.std(x_clean) == 0 or np.std(y_clean) == 0:
        return {"coefficient": float("nan"), "p_value": float("nan")}

    if method == "spearman":
        coeff, p = stats.spearmanr(x_clean, y_clean)
    elif method == "pearson":
        coeff, p = stats.pearsonr(x_clean, y_clean)
    else:
        raise ValueError(f"Unknown correlation method: {method!r}. Use 'pearson' or 'spearman'.")

    return {"coefficient": float(coeff), "p_value": float(p)}


def fit_distribution(data: np.ndarray) -> dict:
    """Fit data against common distributions and return the best fit.

    Tries: normal, lognormal, exponential.

    Returns {"distribution": str, "params": tuple, "ks_statistic": float, "p_value": float}.
    """
    data = np.asarray(data, dtype=float)
    clean = data[~np.isnan(data)]

    if clean.size < 5:
        return {
            "distribution": "unknown",
            "params": (),
            "ks_statistic": float("nan"),
            "p_value": float("nan"),
        }

    candidates: list[tuple[str, stats.rv_continuous]] = [
        ("normal", stats.norm),
        ("exponential", stats.expon),
    ]

    # Lognormal requires strictly positive data
    if np.all(clean > 0):
        candidates.append(("lognormal", stats.lognorm))

    best: dict | None = None

    for name, dist in candidates:
        try:
            params = dist.fit(clean)
            ks_stat, p = stats.kstest(clean, dist.cdf, args=params)
            result = {
                "distribution": name,
                "params": params,
                "ks_statistic": float(ks_stat),
                "p_value": float(p),
            }
            if best is None or p > best["p_value"]:
                best = result
        except Exception:
            continue

    if best is None:
        return {
            "distribution": "unknown",
            "params": (),
            "ks_statistic": float("nan"),
            "p_value": float("nan"),
        }

    return best

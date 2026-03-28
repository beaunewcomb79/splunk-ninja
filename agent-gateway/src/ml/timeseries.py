"""Time series analysis functions.

STL decomposition, changepoint detection, seasonality detection, moving
average, and exponential smoothing.  Implemented using only numpy and scipy
(no statsmodels dependency).
"""

from __future__ import annotations

import numpy as np
from scipy.signal import convolve


# ---------------------------------------------------------------------------
# STL Decomposition (statsmodels-free)
# ---------------------------------------------------------------------------

def stl_decompose(
    values: np.ndarray,
    period: int | None = None,
) -> dict:
    """STL-like decomposition into trend, seasonal, and residual components.

    Uses moving average for trend extraction, then averages residuals per
    seasonal position.  If *period* is not given it is auto-detected via FFT.

    Args:
        values: 1-D time series.
        period: Seasonal period length.  Auto-detected if None.

    Returns:
        {
            "trend": np.ndarray,
            "seasonal": np.ndarray,
            "residual": np.ndarray,
            "period": int,
        }
    """
    values = np.asarray(values, dtype=float)
    n = values.size

    if n < 4:
        return {
            "trend": values.copy(),
            "seasonal": np.zeros(n),
            "residual": np.zeros(n),
            "period": 1,
        }

    # Auto-detect period via FFT if not provided
    if period is None:
        detected = detect_seasonality(values)
        period = detected["dominant_period"] or 1

    # Clamp period to something sensible
    period = max(1, min(period, n // 2))

    # --- Trend: centred moving average with window = period ---
    # Use odd window for symmetric averaging
    win = period if period % 2 == 1 else period + 1
    trend = _centred_moving_average(values, win)

    # --- Seasonal: average the detrended values per position ---
    detrended = values - trend
    seasonal = np.zeros(n)
    for i in range(period):
        positions = np.arange(i, n, period)
        seasonal[positions] = np.nanmean(detrended[positions])

    # Centre the seasonal component (subtract its mean)
    seasonal -= np.nanmean(seasonal)

    # --- Residual ---
    residual = values - trend - seasonal

    return {
        "trend": trend,
        "seasonal": seasonal,
        "residual": residual,
        "period": int(period),
    }


def _centred_moving_average(values: np.ndarray, window: int) -> np.ndarray:
    """Centred moving average with edge handling via shrinking window."""
    n = values.size
    if window >= n:
        window = n if n % 2 == 1 else n - 1
    if window < 1:
        return values.copy()

    half = window // 2
    result = np.empty(n)

    # Use convolution for the interior
    kernel = np.ones(window) / window
    conv = convolve(values, kernel, mode="same")

    # The interior from convolution is good
    result[:] = conv

    # Fix edges manually (use smaller symmetric windows)
    for i in range(half):
        w = 2 * i + 1
        result[i] = np.mean(values[:w])
    for i in range(n - half, n):
        w = 2 * (n - 1 - i) + 1
        result[i] = np.mean(values[n - w:])

    return result


# ---------------------------------------------------------------------------
# Changepoint Detection (binary segmentation)
# ---------------------------------------------------------------------------

def detect_changepoints(
    values: np.ndarray,
    min_segment_length: int = 5,
    penalty: float = 1.0,
) -> dict:
    """Detect changepoints using binary segmentation with a mean-shift cost model.

    The cost of a segment is the sum of squared deviations from the segment
    mean.  A split is accepted when the reduction in cost exceeds *penalty*
    times the log of the segment length.

    Args:
        values: 1-D time series.
        min_segment_length: Minimum points between changepoints.
        penalty: Multiplier for the BIC-like penalty term.

    Returns:
        {
            "changepoints": list[int],    # indices where change occurs
            "n_segments": int,
            "segment_means": list[float],
        }
    """
    values = np.asarray(values, dtype=float)
    n = values.size

    if n < 2 * min_segment_length:
        return {
            "changepoints": [],
            "n_segments": 1,
            "segment_means": [float(np.nanmean(values))] if n > 0 else [],
        }

    changepoints: list[int] = []
    _binary_segmentation(values, 0, n, min_segment_length, penalty, changepoints)
    changepoints.sort()

    # Compute segment means
    boundaries = [0] + changepoints + [n]
    segment_means = [
        float(np.nanmean(values[boundaries[i]:boundaries[i + 1]]))
        for i in range(len(boundaries) - 1)
    ]

    return {
        "changepoints": changepoints,
        "n_segments": len(segment_means),
        "segment_means": segment_means,
    }


def _segment_cost(values: np.ndarray) -> float:
    """Cost = sum of squared deviations from segment mean."""
    if values.size <= 1:
        return 0.0
    return float(np.nansum((values - np.nanmean(values)) ** 2))


def _binary_segmentation(
    values: np.ndarray,
    start: int,
    end: int,
    min_seg: int,
    penalty: float,
    changepoints: list[int],
) -> None:
    """Recursively find the best split in values[start:end]."""
    seg = values[start:end]
    n = seg.size

    if n < 2 * min_seg:
        return

    base_cost = _segment_cost(seg)
    best_gain = -np.inf
    best_idx = -1

    for t in range(min_seg, n - min_seg + 1):
        left_cost = _segment_cost(seg[:t])
        right_cost = _segment_cost(seg[t:])
        gain = base_cost - left_cost - right_cost
        if gain > best_gain:
            best_gain = gain
            best_idx = t

    # Accept split if gain exceeds penalty
    threshold = penalty * np.log(n)
    if best_gain > threshold and best_idx > 0:
        cp = start + best_idx
        changepoints.append(cp)
        _binary_segmentation(values, start, cp, min_seg, penalty, changepoints)
        _binary_segmentation(values, cp, end, min_seg, penalty, changepoints)


# ---------------------------------------------------------------------------
# Seasonality Detection (FFT)
# ---------------------------------------------------------------------------

def detect_seasonality(
    values: np.ndarray,
    max_period: int = 168,
) -> dict:
    """Detect dominant seasonality via FFT.

    Args:
        values: 1-D time series.
        max_period: Maximum period to consider.

    Returns:
        {
            "dominant_period": int | None,
            "strength": float,         # 0-1 scale
            "all_periods": list[dict],  # [{"period": int, "strength": float}, ...]
        }
    """
    values = np.asarray(values, dtype=float)
    n = values.size

    if n < 4:
        return {"dominant_period": None, "strength": 0.0, "all_periods": []}

    # Remove mean (detrend)
    centered = values - np.nanmean(values)
    # Replace NaNs with 0 for FFT
    centered = np.nan_to_num(centered, nan=0.0)

    fft_vals = np.fft.rfft(centered)
    magnitudes = np.abs(fft_vals)

    # Frequencies corresponding to each FFT bin
    freqs = np.fft.rfftfreq(n)

    # Skip DC component (index 0)
    if magnitudes.size <= 1:
        return {"dominant_period": None, "strength": 0.0, "all_periods": []}

    mag = magnitudes[1:]
    freq = freqs[1:]

    # Convert to periods, filter by max_period and min_period (2)
    periods = np.zeros_like(freq)
    nonzero = freq > 0
    periods[nonzero] = 1.0 / freq[nonzero]

    valid = (periods >= 2) & (periods <= max_period)
    if not valid.any():
        return {"dominant_period": None, "strength": 0.0, "all_periods": []}

    valid_mag = mag[valid]
    valid_periods = periods[valid]

    # Normalise magnitudes to 0-1 strength
    total_energy = float(np.sum(mag ** 2))
    if total_energy == 0:
        return {"dominant_period": None, "strength": 0.0, "all_periods": []}

    strengths = (valid_mag ** 2) / total_energy

    # Sort by strength descending
    order = np.argsort(-strengths)
    all_periods = [
        {"period": int(round(valid_periods[i])), "strength": float(round(strengths[i], 4))}
        for i in order[:10]  # top 10
    ]

    # Deduplicate by period (keep strongest)
    seen: set[int] = set()
    deduped: list[dict] = []
    for entry in all_periods:
        if entry["period"] not in seen:
            seen.add(entry["period"])
            deduped.append(entry)
    all_periods = deduped

    dominant = all_periods[0] if all_periods else None

    return {
        "dominant_period": dominant["period"] if dominant else None,
        "strength": dominant["strength"] if dominant else 0.0,
        "all_periods": all_periods,
    }


# ---------------------------------------------------------------------------
# Moving Average
# ---------------------------------------------------------------------------

def moving_average(values: np.ndarray, window: int = 7) -> np.ndarray:
    """Simple moving average with edge handling (smaller windows at edges).

    Args:
        values: 1-D time series.
        window: Window size.

    Returns:
        Smoothed array of same length as input.
    """
    values = np.asarray(values, dtype=float)
    n = values.size

    if n == 0:
        return np.array([], dtype=float)

    window = max(1, min(window, n))
    result = np.empty(n)
    half = window // 2

    # Use cumsum for O(n) computation of the interior
    cumsum = np.concatenate([[0], np.nancumsum(values)])

    for i in range(n):
        lo = max(0, i - half)
        hi = min(n, i + half + 1)
        # Adjust for even windows
        if hi - lo > window:
            lo += 1
        result[i] = (cumsum[hi] - cumsum[lo]) / (hi - lo)

    return result


# ---------------------------------------------------------------------------
# Exponential Smoothing
# ---------------------------------------------------------------------------

def exponential_smoothing(
    values: np.ndarray,
    alpha: float = 0.3,
) -> dict:
    """Simple (single) exponential smoothing.

    Args:
        values: 1-D time series.
        alpha: Smoothing factor in (0, 1].

    Returns:
        {"smoothed": np.ndarray, "forecast_next": float}.
    """
    values = np.asarray(values, dtype=float)
    n = values.size

    if n == 0:
        return {
            "smoothed": np.array([], dtype=float),
            "forecast_next": float("nan"),
        }

    alpha = max(0.01, min(alpha, 1.0))  # clamp

    smoothed = np.empty(n)
    smoothed[0] = values[0] if not np.isnan(values[0]) else 0.0

    for i in range(1, n):
        v = values[i] if not np.isnan(values[i]) else smoothed[i - 1]
        smoothed[i] = alpha * v + (1 - alpha) * smoothed[i - 1]

    # Forecast: next value = last smoothed value
    forecast = float(smoothed[-1])

    return {
        "smoothed": smoothed,
        "forecast_next": forecast,
    }

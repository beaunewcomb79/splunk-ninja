"""Anomaly detection algorithms.

Provides isolation forest, z-score, MAD, DBSCAN, and local outlier factor
detectors. All functions are stateless and return dicts with scores, labels,
and anomaly indices.
"""

from __future__ import annotations

import numpy as np
from sklearn.cluster import DBSCAN
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor


# ---------------------------------------------------------------------------
# Isolation Forest
# ---------------------------------------------------------------------------

def isolation_forest(
    data: np.ndarray,
    contamination: float = 0.1,
) -> dict:
    """Detect anomalies using Isolation Forest.

    Args:
        data: 1-D or 2-D array.  1-D arrays are reshaped to (n, 1).
        contamination: Expected proportion of anomalies (0, 0.5].

    Returns:
        {
            "scores": np.ndarray,        # anomaly scores (lower = more anomalous)
            "labels": np.ndarray,         # 1 = normal, -1 = anomaly
            "anomaly_indices": list[int],
        }
    """
    data = np.asarray(data, dtype=float)

    if data.ndim == 1:
        data = data.reshape(-1, 1)

    if data.shape[0] < 2:
        return {
            "scores": np.array([], dtype=float),
            "labels": np.array([], dtype=int),
            "anomaly_indices": [],
        }

    # Remove rows that are entirely NaN
    valid_mask = ~np.isnan(data).any(axis=1)
    clean = data[valid_mask]
    original_indices = np.where(valid_mask)[0]

    if clean.shape[0] < 2:
        return {
            "scores": np.array([], dtype=float),
            "labels": np.array([], dtype=int),
            "anomaly_indices": [],
        }

    clf = IsolationForest(contamination=contamination, random_state=42)
    labels = clf.fit_predict(clean)
    scores = clf.decision_function(clean)

    anomaly_indices = original_indices[labels == -1].tolist()

    return {
        "scores": scores,
        "labels": labels,
        "anomaly_indices": anomaly_indices,
    }


# ---------------------------------------------------------------------------
# Z-Score Detection
# ---------------------------------------------------------------------------

def z_score_detect(
    data: np.ndarray,
    threshold: float = 3.0,
) -> dict:
    """Detect anomalies via z-score.

    Args:
        data: 1-D numeric array.
        threshold: Z-score magnitude above which a point is anomalous.

    Returns:
        {
            "z_scores": np.ndarray,
            "anomaly_indices": list[int],
            "anomaly_values": list[float],
        }
    """
    data = np.asarray(data, dtype=float)

    if data.size == 0:
        return {
            "z_scores": np.array([], dtype=float),
            "anomaly_indices": [],
            "anomaly_values": [],
        }

    mean = np.nanmean(data)
    std = np.nanstd(data, ddof=1)

    if std == 0 or np.isnan(std):
        return {
            "z_scores": np.zeros_like(data),
            "anomaly_indices": [],
            "anomaly_values": [],
        }

    z_scores = (data - mean) / std
    anomaly_mask = np.abs(z_scores) > threshold
    anomaly_indices = np.where(anomaly_mask)[0].tolist()
    anomaly_values = data[anomaly_mask].tolist()

    return {
        "z_scores": z_scores,
        "anomaly_indices": anomaly_indices,
        "anomaly_values": anomaly_values,
    }


# ---------------------------------------------------------------------------
# Median Absolute Deviation
# ---------------------------------------------------------------------------

def mad_detect(
    data: np.ndarray,
    threshold: float = 3.5,
) -> dict:
    """Detect anomalies via Median Absolute Deviation (MAD).

    More robust to outliers than z-score.

    Args:
        data: 1-D numeric array.
        threshold: Modified z-score above which a point is anomalous.

    Returns:
        {
            "mad": float,
            "modified_z_scores": np.ndarray,
            "anomaly_indices": list[int],
        }
    """
    data = np.asarray(data, dtype=float)

    if data.size == 0:
        return {
            "mad": 0.0,
            "modified_z_scores": np.array([], dtype=float),
            "anomaly_indices": [],
        }

    median = np.nanmedian(data)
    abs_dev = np.abs(data - median)
    mad = float(np.nanmedian(abs_dev))

    if mad == 0:
        # Fall back to mean absolute deviation
        mad = float(np.nanmean(abs_dev))
        if mad == 0:
            return {
                "mad": 0.0,
                "modified_z_scores": np.zeros_like(data),
                "anomaly_indices": [],
            }

    # 0.6745 is the 0.75th quantile of the standard normal distribution
    modified_z = 0.6745 * (data - median) / mad
    anomaly_indices = np.where(np.abs(modified_z) > threshold)[0].tolist()

    return {
        "mad": mad,
        "modified_z_scores": modified_z,
        "anomaly_indices": anomaly_indices,
    }


# ---------------------------------------------------------------------------
# DBSCAN Clustering
# ---------------------------------------------------------------------------

def dbscan_cluster(
    data: np.ndarray,
    eps: float = 0.5,
    min_samples: int = 5,
) -> dict:
    """Cluster data using DBSCAN; noise points are anomalies.

    Args:
        data: 1-D or 2-D array.  1-D arrays are reshaped to (n, 1).
        eps: Maximum distance between two samples in the same neighbourhood.
        min_samples: Minimum samples in a neighbourhood for a core point.

    Returns:
        {
            "labels": np.ndarray,    # cluster labels; -1 = noise
            "n_clusters": int,
            "noise_indices": list[int],
        }
    """
    data = np.asarray(data, dtype=float)

    if data.ndim == 1:
        data = data.reshape(-1, 1)

    if data.shape[0] == 0:
        return {
            "labels": np.array([], dtype=int),
            "n_clusters": 0,
            "noise_indices": [],
        }

    # Remove NaN rows, track original indices
    valid_mask = ~np.isnan(data).any(axis=1)
    clean = data[valid_mask]
    original_indices = np.where(valid_mask)[0]

    if clean.shape[0] == 0:
        return {
            "labels": np.array([], dtype=int),
            "n_clusters": 0,
            "noise_indices": [],
        }

    db = DBSCAN(eps=eps, min_samples=min_samples)
    labels = db.fit_predict(clean)
    n_clusters = len(set(labels) - {-1})
    noise_indices = original_indices[labels == -1].tolist()

    return {
        "labels": labels,
        "n_clusters": n_clusters,
        "noise_indices": noise_indices,
    }


# ---------------------------------------------------------------------------
# Local Outlier Factor
# ---------------------------------------------------------------------------

def local_outlier_factor(
    data: np.ndarray,
    n_neighbors: int = 20,
    contamination: float = 0.1,
) -> dict:
    """Detect anomalies using Local Outlier Factor.

    Args:
        data: 1-D or 2-D array.  1-D arrays are reshaped to (n, 1).
        n_neighbors: Number of neighbours for LOF computation.
        contamination: Expected proportion of anomalies.

    Returns:
        {
            "scores": np.ndarray,        # negative outlier factor (lower = more anomalous)
            "labels": np.ndarray,         # 1 = normal, -1 = anomaly
            "anomaly_indices": list[int],
        }
    """
    data = np.asarray(data, dtype=float)

    if data.ndim == 1:
        data = data.reshape(-1, 1)

    if data.shape[0] < 2:
        return {
            "scores": np.array([], dtype=float),
            "labels": np.array([], dtype=int),
            "anomaly_indices": [],
        }

    valid_mask = ~np.isnan(data).any(axis=1)
    clean = data[valid_mask]
    original_indices = np.where(valid_mask)[0]

    if clean.shape[0] < 2:
        return {
            "scores": np.array([], dtype=float),
            "labels": np.array([], dtype=int),
            "anomaly_indices": [],
        }

    # Adjust n_neighbors if sample is too small
    effective_neighbors = min(n_neighbors, clean.shape[0] - 1)
    if effective_neighbors < 1:
        effective_neighbors = 1

    lof = LocalOutlierFactor(n_neighbors=effective_neighbors, contamination=contamination)
    labels = lof.fit_predict(clean)
    scores = lof.negative_outlier_factor_

    anomaly_indices = original_indices[labels == -1].tolist()

    return {
        "scores": scores,
        "labels": labels,
        "anomaly_indices": anomaly_indices,
    }

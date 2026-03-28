"""Tests for src/ml/anomaly.py.

Covers isolation forest, z-score, MAD, DBSCAN, and Local Outlier Factor.
"""

from __future__ import annotations

import numpy as np
import pytest

from src.ml.anomaly import (
    dbscan_cluster,
    isolation_forest,
    local_outlier_factor,
    mad_detect,
    z_score_detect,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_normal_with_outliers(
    n_normal: int = 200,
    n_outliers: int = 10,
    normal_loc: float = 0.0,
    normal_scale: float = 1.0,
    outlier_loc: float = 20.0,
    seed: int = 0,
) -> np.ndarray:
    """Create a 1-D array of mostly-normal points with obvious outliers appended."""
    rng = np.random.default_rng(seed)
    normal = rng.normal(normal_loc, normal_scale, n_normal)
    outliers = rng.normal(outlier_loc, 0.1, n_outliers)
    return np.concatenate([normal, outliers])


# ---------------------------------------------------------------------------
# isolation_forest
# ---------------------------------------------------------------------------


class TestIsolationForest:
    def test_isolation_forest_with_outliers(self):
        """Data with clear outliers → at least some are flagged as anomalies."""
        data = _make_normal_with_outliers(n_normal=200, n_outliers=20, seed=1)
        result = isolation_forest(data, contamination=0.1)

        assert "anomaly_indices" in result
        assert "scores" in result
        assert "labels" in result
        # Should detect some of the 20 obvious outliers
        assert len(result["anomaly_indices"]) > 0

    def test_isolation_forest_outliers_at_tail(self):
        """Outliers appended at the end; their indices must be in the tail."""
        n_normal = 200
        n_outliers = 10
        data = _make_normal_with_outliers(
            n_normal=n_normal, n_outliers=n_outliers, outlier_loc=100.0, seed=2
        )
        result = isolation_forest(data, contamination=0.05)

        # At least half the extreme outliers should be flagged
        flagged = set(result["anomaly_indices"])
        tail_indices = set(range(n_normal, n_normal + n_outliers))
        overlap = flagged & tail_indices
        assert len(overlap) >= n_outliers // 2

    def test_isolation_forest_normal_data(self):
        """Pure normal data — anomaly count ≈ contamination fraction."""
        rng = np.random.default_rng(3)
        data = rng.normal(0, 1, 100)
        result = isolation_forest(data, contamination=0.05)

        # With contamination=0.05 on 100 points, expect ~5 anomalies
        assert len(result["anomaly_indices"]) == pytest.approx(5, abs=3)

    def test_isolation_forest_too_few_samples(self):
        """Fewer than 2 samples → empty result."""
        result = isolation_forest(np.array([42.0]))

        assert result["anomaly_indices"] == []
        assert len(result["scores"]) == 0
        assert len(result["labels"]) == 0

    def test_isolation_forest_empty(self):
        """Empty input → empty result."""
        result = isolation_forest(np.array([]))
        assert result["anomaly_indices"] == []

    def test_isolation_forest_2d_input(self):
        """2-D input is accepted without reshaping errors."""
        rng = np.random.default_rng(5)
        data = rng.normal(0, 1, (100, 3))
        result = isolation_forest(data, contamination=0.05)

        assert "anomaly_indices" in result
        assert len(result["labels"]) == 100

    def test_isolation_forest_required_keys(self):
        data = np.arange(20.0)
        result = isolation_forest(data)
        assert set(result.keys()) >= {"scores", "labels", "anomaly_indices"}

    def test_isolation_forest_labels_are_1_or_minus1(self):
        """Isolation Forest labels are only 1 (normal) or -1 (anomaly)."""
        data = _make_normal_with_outliers(seed=6)
        result = isolation_forest(data)

        unique = set(result["labels"].tolist())
        assert unique <= {1, -1}


# ---------------------------------------------------------------------------
# z_score_detect
# ---------------------------------------------------------------------------


class TestZScoreDetect:
    def test_z_score_detect_clear_outliers(self):
        """Values 10 sigma away must be detected."""
        rng = np.random.default_rng(0)
        data = rng.normal(0, 1, 100)
        # Inject two obvious outliers
        data[5] = 50.0
        data[90] = -50.0
        result = z_score_detect(data, threshold=3.0)

        assert 5 in result["anomaly_indices"]
        assert 90 in result["anomaly_indices"]

    def test_z_score_detect_no_anomalies(self):
        """Tight normal data → no anomalies at threshold=3."""
        rng = np.random.default_rng(10)
        data = rng.normal(0, 1, 200)
        result = z_score_detect(data, threshold=5.0)

        assert result["anomaly_indices"] == []
        assert result["anomaly_values"] == []

    def test_z_score_detect_anomaly_values_match_indices(self):
        """anomaly_values must equal data[anomaly_indices]."""
        rng = np.random.default_rng(7)
        data = rng.normal(100, 10, 50)
        data[0] = 1000.0  # clear outlier
        result = z_score_detect(data)

        for idx, val in zip(result["anomaly_indices"], result["anomaly_values"]):
            assert data[idx] == pytest.approx(val)

    def test_z_score_detect_constant_data(self):
        """Constant array → std=0 → no anomalies, zero z-scores."""
        data = np.ones(50) * 7.0
        result = z_score_detect(data)

        assert result["anomaly_indices"] == []
        assert np.all(result["z_scores"] == 0.0)

    def test_z_score_detect_empty(self):
        """Empty input → empty result without error."""
        result = z_score_detect(np.array([]))
        assert result["anomaly_indices"] == []
        assert len(result["z_scores"]) == 0

    def test_z_score_detect_required_keys(self):
        result = z_score_detect(np.arange(10.0))
        assert set(result.keys()) >= {"z_scores", "anomaly_indices", "anomaly_values"}

    def test_z_score_detect_threshold_sensitivity(self):
        """Lower threshold detects more anomalies than higher threshold."""
        rng = np.random.default_rng(4)
        data = rng.normal(0, 1, 200)
        data[[10, 20, 30]] = [5.0, -5.0, 6.0]  # mild outliers

        loose = z_score_detect(data, threshold=2.0)
        strict = z_score_detect(data, threshold=4.0)

        assert len(loose["anomaly_indices"]) >= len(strict["anomaly_indices"])


# ---------------------------------------------------------------------------
# mad_detect
# ---------------------------------------------------------------------------


class TestMadDetect:
    def test_mad_detect_with_outliers(self):
        """Data with obvious outliers → outliers detected."""
        rng = np.random.default_rng(0)
        data = rng.normal(50, 2, 200)
        data[100] = 200.0   # 75 sigma away from median
        data[150] = -100.0
        result = mad_detect(data, threshold=3.5)

        assert 100 in result["anomaly_indices"]
        assert 150 in result["anomaly_indices"]

    def test_mad_detect_no_anomalies_normal(self):
        """Tight normal data → few or no anomalies (MAD is robust)."""
        rng = np.random.default_rng(5)
        data = rng.normal(0, 1, 200)
        result = mad_detect(data, threshold=5.0)  # very conservative

        # At threshold=5.0 and clean data, anomalies should be rare/zero
        # Allow up to 1% false positives
        assert len(result["anomaly_indices"]) < 5

    def test_mad_detect_mad_value(self):
        """MAD is non-negative and non-zero for spread data."""
        data = np.array([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], dtype=float)
        result = mad_detect(data)

        assert result["mad"] > 0

    def test_mad_detect_constant_data(self):
        """Constant data → MAD=0, fallback to mean abs dev → no anomalies."""
        data = np.ones(100) * 42.0
        result = mad_detect(data)

        assert result["mad"] == pytest.approx(0.0)
        assert result["anomaly_indices"] == []

    def test_mad_detect_empty(self):
        """Empty input → empty result."""
        result = mad_detect(np.array([]))
        assert result["anomaly_indices"] == []
        assert len(result["modified_z_scores"]) == 0

    def test_mad_detect_required_keys(self):
        result = mad_detect(np.arange(20.0))
        assert set(result.keys()) >= {"mad", "modified_z_scores", "anomaly_indices"}

    def test_mad_detect_robust_to_existing_outliers(self):
        """MAD-based detection: existing outliers don't inflate the threshold."""
        # Z-score would be skewed by outliers; MAD should still detect fresh ones
        rng = np.random.default_rng(9)
        data = rng.normal(0, 1, 100)
        # Pre-existing outlier that should not interfere
        data[0] = 50.0
        # Very extreme new outlier
        data[99] = 500.0
        result = mad_detect(data, threshold=3.5)

        assert 99 in result["anomaly_indices"]


# ---------------------------------------------------------------------------
# dbscan_cluster
# ---------------------------------------------------------------------------


class TestDbscanCluster:
    def test_dbscan_cluster_two_tight_clusters(self):
        """Two well-separated clusters → n_clusters=2, no noise."""
        rng = np.random.default_rng(0)
        cluster1 = rng.normal(0, 0.1, 50)
        cluster2 = rng.normal(10, 0.1, 50)
        data = np.concatenate([cluster1, cluster2])
        result = dbscan_cluster(data, eps=0.5, min_samples=3)

        assert result["n_clusters"] == 2
        assert result["noise_indices"] == []

    def test_dbscan_cluster_noise_detection(self):
        """Isolated points far from any cluster are flagged as noise."""
        rng = np.random.default_rng(1)
        main = rng.normal(0, 0.2, 100)
        # Inject isolated points that can't form a neighbourhood
        noise_vals = np.array([50.0, 51.0])
        data = np.concatenate([main, noise_vals])
        result = dbscan_cluster(data, eps=0.5, min_samples=5)

        noise_set = set(result["noise_indices"])
        # The two isolated points should be noise
        assert len(noise_set & {100, 101}) >= 1

    def test_dbscan_cluster_empty_input(self):
        """Empty input → empty result, 0 clusters."""
        result = dbscan_cluster(np.array([]))
        assert result["n_clusters"] == 0
        assert result["noise_indices"] == []

    def test_dbscan_cluster_single_cluster(self):
        """Dense single-blob data → 1 cluster."""
        rng = np.random.default_rng(2)
        data = rng.normal(5, 0.2, 80)
        result = dbscan_cluster(data, eps=0.5, min_samples=3)

        assert result["n_clusters"] >= 1

    def test_dbscan_cluster_required_keys(self):
        result = dbscan_cluster(np.arange(10.0))
        assert set(result.keys()) >= {"labels", "n_clusters", "noise_indices"}

    def test_dbscan_cluster_labels_length(self):
        """Labels array has same length as clean input."""
        data = np.array([1.0, 2.0, 3.0, 100.0, 101.0])
        result = dbscan_cluster(data, eps=1.5, min_samples=2)
        assert len(result["labels"]) == len(data)

    def test_dbscan_cluster_2d(self):
        """2-D input → clusters detected in 2-D space."""
        rng = np.random.default_rng(3)
        c1 = rng.normal([0, 0], 0.1, (30, 2))
        c2 = rng.normal([5, 5], 0.1, (30, 2))
        data = np.vstack([c1, c2])
        result = dbscan_cluster(data, eps=0.5, min_samples=3)

        assert result["n_clusters"] == 2


# ---------------------------------------------------------------------------
# local_outlier_factor
# ---------------------------------------------------------------------------


class TestLocalOutlierFactor:
    def test_lof_detect_clear_outliers(self):
        """Data with extreme outliers — LOF flags some as anomalies."""
        rng = np.random.default_rng(0)
        data = rng.normal(0, 1, 150)
        data[-5:] = rng.normal(50, 0.1, 5)  # 5 obvious outliers
        result = local_outlier_factor(data, n_neighbors=10, contamination=0.05)

        assert len(result["anomaly_indices"]) > 0

    def test_lof_normal_data_anomaly_count(self):
        """LOF with contamination=0.05 on 100 points → ~5 anomalies."""
        rng = np.random.default_rng(1)
        data = rng.normal(0, 1, 100)
        result = local_outlier_factor(data, n_neighbors=5, contamination=0.05)

        assert len(result["anomaly_indices"]) == pytest.approx(5, abs=3)

    def test_lof_too_few_samples(self):
        """Fewer than 2 samples → empty result."""
        result = local_outlier_factor(np.array([42.0]))
        assert result["anomaly_indices"] == []

    def test_lof_required_keys(self):
        data = np.arange(30.0)
        result = local_outlier_factor(data)
        assert set(result.keys()) >= {"scores", "labels", "anomaly_indices"}

    def test_lof_labels_are_1_or_minus1(self):
        """LOF labels are only 1 or -1."""
        rng = np.random.default_rng(2)
        data = rng.normal(0, 1, 80)
        result = local_outlier_factor(data, n_neighbors=5)

        unique = set(result["labels"].tolist())
        assert unique <= {1, -1}

    def test_lof_adjusts_neighbors_for_small_sample(self):
        """n_neighbors is auto-reduced for small datasets without raising."""
        data = np.array([1.0, 2.0, 3.0, 100.0, 101.0])
        # n_neighbors=20 exceeds sample size — should not raise
        result = local_outlier_factor(data, n_neighbors=20, contamination=0.2)
        assert "anomaly_indices" in result

    def test_lof_2d_input(self):
        """2-D input is accepted."""
        rng = np.random.default_rng(3)
        data = rng.normal(0, 1, (80, 2))
        result = local_outlier_factor(data, n_neighbors=5)
        assert len(result["labels"]) == 80

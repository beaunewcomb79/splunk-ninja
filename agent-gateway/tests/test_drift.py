"""Tests for src/ml/drift.py.

Covers PSI, JSD, categorical drift, volume drift, and the multi-field
summary aggregator.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from src.ml.drift import (
    categorical_drift,
    jensen_shannon_divergence,
    multi_field_drift_summary,
    population_stability_index,
    volume_drift,
)


# ---------------------------------------------------------------------------
# population_stability_index
# ---------------------------------------------------------------------------


class TestPopulationStabilityIndex:
    def test_psi_no_drift_same_data(self):
        """Same distribution → PSI close to 0, no drift detected."""
        rng = np.random.default_rng(0)
        data = rng.normal(50, 10, 1000)
        result = population_stability_index(data, data.copy())

        assert result["psi"] == pytest.approx(0.0, abs=0.05)
        assert result["drift_detected"] is False
        assert isinstance(result["bin_contributions"], list)

    def test_psi_no_drift_similar_distribution(self):
        """Two draws from the same distribution → PSI well below 0.2."""
        rng = np.random.default_rng(10)
        baseline = rng.normal(50, 10, 2000)
        current = rng.normal(50, 10, 2000)
        result = population_stability_index(baseline, current)

        assert result["psi"] < 0.2
        assert result["drift_detected"] is False

    def test_psi_with_drift(self):
        """Clearly different distributions → PSI > 0.2, drift detected."""
        rng = np.random.default_rng(42)
        baseline = rng.normal(0, 1, 1000)
        current = rng.normal(10, 1, 1000)  # completely non-overlapping
        result = population_stability_index(baseline, current)

        assert result["psi"] > 0.2
        assert result["drift_detected"] is True

    def test_psi_empty_input(self):
        """Empty array → NaN PSI, no drift detected."""
        result = population_stability_index(np.array([]), np.array([1.0, 2.0]))
        assert math.isnan(result["psi"])
        assert result["drift_detected"] is False

    def test_psi_constant_data(self):
        """All-equal data → PSI = 0 (single-bin edge case)."""
        data = np.ones(100)
        result = population_stability_index(data, data.copy())
        assert result["psi"] == pytest.approx(0.0, abs=1e-9)

    def test_psi_bin_contributions_length(self):
        """bin_contributions list has length equal to `bins` parameter."""
        rng = np.random.default_rng(1)
        a = rng.normal(0, 1, 200)
        b = rng.normal(1, 1, 200)
        result = population_stability_index(a, b, bins=10)
        assert len(result["bin_contributions"]) == 10

    def test_psi_required_keys(self):
        a = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        result = population_stability_index(a, a)
        assert set(result.keys()) >= {"psi", "drift_detected", "bin_contributions"}


# ---------------------------------------------------------------------------
# jensen_shannon_divergence
# ---------------------------------------------------------------------------


class TestJensenShannonDivergence:
    def test_jsd_no_drift_identical(self):
        """Identical distributions → JSD = 0."""
        p = np.array([0.25, 0.25, 0.25, 0.25])
        result = jensen_shannon_divergence(p, p.copy())

        assert result["jsd"] == pytest.approx(0.0, abs=1e-9)
        assert result["drift_detected"] is False

    def test_jsd_no_drift_similar(self):
        """Similar count distributions → JSD below 0.1 threshold."""
        p = np.array([100, 200, 150, 50], dtype=float)
        q = np.array([105, 195, 155, 45], dtype=float)
        result = jensen_shannon_divergence(p, q)

        assert result["jsd"] < 0.1
        assert result["drift_detected"] is False

    def test_jsd_with_drift(self):
        """Opposite-extreme distributions → maximum JSD, drift detected."""
        p = np.array([1.0, 0.0, 0.0, 0.0])
        q = np.array([0.0, 0.0, 0.0, 1.0])
        result = jensen_shannon_divergence(p, q)

        assert result["jsd"] > 0.1
        assert result["drift_detected"] is True

    def test_jsd_uniform_vs_skewed(self):
        """Uniform vs heavily skewed → JSD > 0.1."""
        p = np.array([1.0, 1.0, 1.0, 1.0])
        q = np.array([10.0, 0.1, 0.1, 0.1])
        result = jensen_shannon_divergence(p, q)

        assert result["jsd"] > 0.1
        assert result["drift_detected"] is True

    def test_jsd_mismatched_sizes(self):
        """Different-length arrays → NaN, no drift."""
        result = jensen_shannon_divergence(
            np.array([1.0, 2.0]),
            np.array([1.0, 2.0, 3.0]),
        )
        assert math.isnan(result["jsd"])
        assert result["drift_detected"] is False

    def test_jsd_empty(self):
        """Empty input → NaN."""
        result = jensen_shannon_divergence(np.array([]), np.array([]))
        assert math.isnan(result["jsd"])

    def test_jsd_required_keys(self):
        p = np.array([1.0, 2.0, 3.0])
        result = jensen_shannon_divergence(p, p)
        assert set(result.keys()) >= {"jsd", "drift_detected"}

    def test_jsd_bounded(self):
        """JSD should always be in [0, 1]."""
        rng = np.random.default_rng(99)
        for _ in range(10):
            p = rng.dirichlet(np.ones(8)) * 100
            q = rng.dirichlet(np.ones(8)) * 100
            result = jensen_shannon_divergence(p, q)
            if not math.isnan(result["jsd"]):
                assert 0.0 <= result["jsd"] <= 1.0 + 1e-9


# ---------------------------------------------------------------------------
# categorical_drift
# ---------------------------------------------------------------------------


class TestCategoricalDrift:
    def test_categorical_drift_no_change(self):
        """Identical distributions → no new/missing values, no chi2 drift."""
        baseline = {"200": 800, "404": 80, "500": 20}
        result = categorical_drift(baseline, baseline.copy())

        assert result["new_values"] == []
        assert result["missing_values"] == []
        # frequency drift for each key should be 0
        for v in result["frequency_drift"].values():
            assert v == pytest.approx(0.0, abs=1e-6)

    def test_categorical_drift_new_values(self):
        """New values in current not in baseline are reported."""
        baseline = {"200": 800, "404": 80}
        current = {"200": 700, "404": 90, "529": 150, "503": 20}
        result = categorical_drift(baseline, current)

        assert "529" in result["new_values"]
        assert "503" in result["new_values"]
        assert result["missing_values"] == []

    def test_categorical_drift_missing_values(self):
        """Values present in baseline but absent in current are flagged."""
        baseline = {"200": 800, "301": 50, "404": 80}
        current = {"200": 750, "404": 100}  # 301 disappeared
        result = categorical_drift(baseline, current)

        assert "301" in result["missing_values"]
        assert result["new_values"] == []

    def test_categorical_drift_frequency_changes(self):
        """Significant proportion changes are reported in frequency_drift."""
        baseline = {"A": 500, "B": 500}
        current = {"A": 950, "B": 50}
        result = categorical_drift(baseline, current)

        # Proportion change for A: |0.95 - 0.5| = 0.45
        assert result["frequency_drift"]["A"] == pytest.approx(0.45, abs=0.01)
        assert result["frequency_drift"]["B"] == pytest.approx(0.45, abs=0.01)

    def test_categorical_drift_chi2_detects_shift(self):
        """Large distributional shift triggers chi2 drift detection."""
        baseline = {"200": 1000, "404": 50, "500": 10}
        current = {"200": 200, "404": 600, "500": 200}
        result = categorical_drift(baseline, current)

        assert result["chi2_result"]["drift_detected"] is True
        assert result["chi2_result"]["p_value"] < 0.05

    def test_categorical_drift_chi2_no_drift(self):
        """Proportionally identical counts → no chi2 drift."""
        baseline = {"A": 100, "B": 200, "C": 300}
        current = {"A": 200, "B": 400, "C": 600}  # same proportions, doubled
        result = categorical_drift(baseline, current)

        assert result["chi2_result"]["drift_detected"] is False

    def test_categorical_drift_required_keys(self):
        result = categorical_drift({"x": 10}, {"x": 10})
        assert set(result.keys()) >= {
            "new_values",
            "missing_values",
            "frequency_drift",
            "chi2_result",
        }

    def test_categorical_drift_sorted_new_values(self):
        """new_values and missing_values are sorted for determinism."""
        baseline = {"A": 1, "B": 1, "C": 1}
        current = {"A": 1, "D": 1, "E": 1}
        result = categorical_drift(baseline, current)

        assert result["new_values"] == sorted(result["new_values"])
        assert result["missing_values"] == sorted(result["missing_values"])


# ---------------------------------------------------------------------------
# volume_drift
# ---------------------------------------------------------------------------


class TestVolumeDrift:
    def test_volume_drift_normal(self):
        """Count within 1 std of baseline → no drift."""
        result = volume_drift(
            baseline_count=1000,
            current_count=1050,  # +5%, z ≈ 0.5
            baseline_std=100.0,
        )
        assert result["drift_detected"] is False
        assert abs(result["z_score"]) < 3.0

    def test_volume_drift_spike(self):
        """Large volume spike → drift detected, z > 3."""
        result = volume_drift(
            baseline_count=1000,
            current_count=2000,  # +100%, z = 10
            baseline_std=100.0,
        )
        assert result["drift_detected"] is True
        assert result["z_score"] > 3.0
        assert result["pct_change"] == pytest.approx(100.0)

    def test_volume_drift_drop(self):
        """Large drop → drift detected, negative z-score."""
        result = volume_drift(
            baseline_count=1000,
            current_count=100,  # -90%
            baseline_std=50.0,
        )
        assert result["drift_detected"] is True
        assert result["z_score"] < -3.0
        assert result["pct_change"] < 0.0

    def test_volume_drift_zero_std(self):
        """Zero baseline_std → no drift detected (avoid division by zero)."""
        result = volume_drift(
            baseline_count=1000,
            current_count=9999,
            baseline_std=0.0,
        )
        assert result["drift_detected"] is False
        assert math.isnan(result["z_score"])

    def test_volume_drift_zero_baseline(self):
        """Zero baseline_count → no drift (undefined %)."""
        result = volume_drift(
            baseline_count=0,
            current_count=500,
            baseline_std=0.0,
        )
        assert result["drift_detected"] is False

    def test_volume_drift_pct_change_calculation(self):
        """Percentage change formula: (current - baseline) / baseline * 100."""
        result = volume_drift(
            baseline_count=200,
            current_count=300,
            baseline_std=1000.0,  # std large so z is tiny
        )
        assert result["pct_change"] == pytest.approx(50.0)

    def test_volume_drift_required_keys(self):
        result = volume_drift(100, 110, 20.0)
        assert set(result.keys()) >= {"z_score", "pct_change", "drift_detected"}


# ---------------------------------------------------------------------------
# multi_field_drift_summary
# ---------------------------------------------------------------------------


class TestMultiFieldDriftSummary:
    def test_multi_field_summary_no_drift(self):
        """All fields clean → severity=none, empty drifted list."""
        results = [
            {"field": "response_time", "drift_detected": False},
            {"field": "bytes", "drift_detected": False},
            {"field": "status", "drift_detected": False},
        ]
        summary = multi_field_drift_summary(results)

        assert summary["overall_severity"] == "none"
        assert summary["drifted_fields"] == []
        assert summary["drift_pct"] == 0.0
        assert summary["total_fields"] == 3

    def test_multi_field_summary_all_drift(self):
        """All fields drifted → severity=high."""
        results = [
            {"field": f"f{i}", "drift_detected": True}
            for i in range(6)
        ]
        summary = multi_field_drift_summary(results)

        assert summary["overall_severity"] == "high"
        assert summary["drift_pct"] == 100.0
        assert len(summary["drifted_fields"]) == 6

    def test_multi_field_summary_moderate(self):
        """~30% drifted → moderate severity (11-40% band)."""
        results = [
            {"field": f"f{i}", "drift_detected": i < 3}
            for i in range(10)
        ]
        summary = multi_field_drift_summary(results)

        assert summary["overall_severity"] == "moderate"
        assert summary["drift_pct"] == pytest.approx(30.0)

    def test_multi_field_summary_low(self):
        """1 out of 20 drifted → low severity (≤10% band)."""
        results = [{"field": f"f{i}", "drift_detected": i == 0} for i in range(20)]
        summary = multi_field_drift_summary(results)

        assert summary["overall_severity"] == "low"
        assert summary["drift_pct"] == pytest.approx(5.0)

    def test_multi_field_summary_empty(self):
        """Empty input → none severity, zero totals."""
        summary = multi_field_drift_summary([])

        assert summary["overall_severity"] == "none"
        assert summary["total_fields"] == 0
        assert summary["drift_pct"] == 0.0

    def test_multi_field_summary_drifted_fields_list(self):
        """drifted_fields contains the correct field names."""
        results = [
            {"field": "alpha", "drift_detected": True},
            {"field": "beta", "drift_detected": False},
            {"field": "gamma", "drift_detected": True},
        ]
        summary = multi_field_drift_summary(results)

        assert "alpha" in summary["drifted_fields"]
        assert "gamma" in summary["drifted_fields"]
        assert "beta" not in summary["drifted_fields"]

    def test_multi_field_summary_required_keys(self):
        results = [{"field": "x", "drift_detected": False}]
        summary = multi_field_drift_summary(results)
        assert set(summary.keys()) >= {
            "overall_severity",
            "drifted_fields",
            "total_fields",
            "drift_pct",
        }

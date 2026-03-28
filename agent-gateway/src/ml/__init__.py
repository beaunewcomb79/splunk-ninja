"""ML analytics library for Splunk Ninja agent gateway.

Pure computation modules -- no I/O, no Claude, no Splunk.
"""

from .anomaly import (
    dbscan_cluster,
    isolation_forest,
    local_outlier_factor,
    mad_detect,
    z_score_detect,
)
from .drift import (
    categorical_drift,
    jensen_shannon_divergence,
    multi_field_drift_summary,
    population_stability_index,
    volume_drift,
    wasserstein_distance,
)
from .features import (
    FieldProfile,
    compare_profiles,
    compute_field_hash,
    profile_fields,
)
from .statistics import (
    chi_squared_test,
    correlation,
    descriptive_stats,
    fit_distribution,
    ks_test,
    mann_whitney_test,
    t_test,
)
from .timeseries import (
    detect_changepoints,
    detect_seasonality,
    exponential_smoothing,
    moving_average,
    stl_decompose,
)

__all__ = [
    # statistics
    "descriptive_stats",
    "ks_test",
    "chi_squared_test",
    "t_test",
    "mann_whitney_test",
    "correlation",
    "fit_distribution",
    # drift
    "population_stability_index",
    "jensen_shannon_divergence",
    "wasserstein_distance",
    "categorical_drift",
    "volume_drift",
    "multi_field_drift_summary",
    # anomaly
    "isolation_forest",
    "z_score_detect",
    "mad_detect",
    "dbscan_cluster",
    "local_outlier_factor",
    # timeseries
    "stl_decompose",
    "detect_changepoints",
    "detect_seasonality",
    "moving_average",
    "exponential_smoothing",
    # features
    "FieldProfile",
    "profile_fields",
    "compute_field_hash",
    "compare_profiles",
]

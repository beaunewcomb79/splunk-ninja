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

# ---------------------------------------------------------------------------
# Extended modules -- always available (no optional deps)
# ---------------------------------------------------------------------------
from .text_analysis import (
    extract_entities,
    extract_patterns,
    tfidf_similarity,
    vocabulary_drift,
)
from .similarity import (
    cosine_similarity_vectors,
    event_set_distance,
    jaccard_similarity,
)
from .causality import (
    granger_causality,
    pairwise_granger,
)

# ---------------------------------------------------------------------------
# Extended modules -- optional dependencies (graceful degradation)
# ---------------------------------------------------------------------------

# Deep learning: torch
try:
    from .autoencoder import detect_with_autoencoder, train_autoencoder
except ImportError:
    pass

try:
    from .sequence import detect_sequence_drift, train_sequence_model
except ImportError:
    pass

# NLP: torch + sentence-transformers
try:
    from .embeddings import cluster_embeddings, compute_embeddings, embedding_drift
except ImportError:
    pass

# Log clustering: drain3
try:
    from .log_clustering import mine_templates, template_drift
except ImportError:
    pass

# Correlation graph: networkx
try:
    from .correlation_graph import build_correlation_graph, find_root_causes
except ImportError:
    pass

# Bayesian networks: pgmpy
try:
    from .bayesian import conditional_drift, learn_structure
except ImportError:
    pass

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
    # text analysis (always available)
    "extract_patterns",
    "extract_entities",
    "vocabulary_drift",
    "tfidf_similarity",
    # similarity (always available)
    "jaccard_similarity",
    "cosine_similarity_vectors",
    "event_set_distance",
    # causality (always available -- scipy only)
    "granger_causality",
    "pairwise_granger",
    # autoencoder (torch)
    "train_autoencoder",
    "detect_with_autoencoder",
    # sequence (torch)
    "train_sequence_model",
    "detect_sequence_drift",
    # embeddings (torch + sentence-transformers)
    "compute_embeddings",
    "embedding_drift",
    "cluster_embeddings",
    # log clustering (drain3)
    "mine_templates",
    "template_drift",
    # correlation graph (networkx)
    "build_correlation_graph",
    "find_root_causes",
    # bayesian (pgmpy)
    "learn_structure",
    "conditional_drift",
]

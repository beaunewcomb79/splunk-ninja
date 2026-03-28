"""Log message embeddings for similarity analysis.

Computes sentence embeddings, measures embedding drift between time
windows, and clusters messages by semantic similarity.

Requires: torch, sentence-transformers (optional).
Install with: pip install ninja-ml[deep] sentence-transformers
"""

from __future__ import annotations

import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

try:
    import torch
    from sentence_transformers import SentenceTransformer

    AVAILABLE = True
except ImportError:
    AVAILABLE = False

_INSTALL_HINT = (
    "This function requires PyTorch and sentence-transformers. "
    "Install with: pip install ninja-ml[deep] sentence-transformers"
)


# ---------------------------------------------------------------------------
# Compute embeddings
# ---------------------------------------------------------------------------

def compute_embeddings(
    messages: list[str],
    model_name: str = "all-MiniLM-L6-v2",
) -> np.ndarray:
    """Compute sentence embeddings for a list of log messages.

    Args:
        messages: List of text strings to embed.
        model_name: HuggingFace sentence-transformers model identifier.

    Returns:
        numpy array of shape (n_messages, embedding_dim).

    Raises:
        ImportError: If dependencies are not installed.
        ValueError: If messages list is empty.
    """
    if not AVAILABLE:
        raise ImportError(_INSTALL_HINT)

    if not messages:
        raise ValueError("messages must be a non-empty list of strings.")

    model = SentenceTransformer(model_name)
    embeddings = model.encode(messages, convert_to_numpy=True, show_progress_bar=False)
    return np.asarray(embeddings, dtype=np.float32)


# ---------------------------------------------------------------------------
# Embedding drift
# ---------------------------------------------------------------------------

def embedding_drift(
    baseline_embeddings: np.ndarray,
    current_embeddings: np.ndarray,
) -> dict:
    """Compare embedding distributions between baseline and current windows.

    Uses cosine distance between centroids and variance comparison to
    detect semantic drift in log messages.

    Args:
        baseline_embeddings: Array of shape (n_baseline, embedding_dim).
        current_embeddings: Array of shape (n_current, embedding_dim).

    Returns:
        {
            "centroid_distance": float,   # cosine distance between centroids
            "drift_detected": bool,       # True if centroid_distance > 0.3
            "cluster_comparison": {
                "baseline_variance": float,
                "current_variance": float,
                "variance_ratio": float,
            },
        }

    Raises:
        ImportError: If dependencies are not installed.
    """
    if not AVAILABLE:
        raise ImportError(_INSTALL_HINT)

    baseline_embeddings = np.asarray(baseline_embeddings, dtype=np.float32)
    current_embeddings = np.asarray(current_embeddings, dtype=np.float32)

    if baseline_embeddings.size == 0 or current_embeddings.size == 0:
        return {
            "centroid_distance": float("nan"),
            "drift_detected": False,
            "cluster_comparison": {
                "baseline_variance": float("nan"),
                "current_variance": float("nan"),
                "variance_ratio": float("nan"),
            },
        }

    # Ensure 2-D
    if baseline_embeddings.ndim == 1:
        baseline_embeddings = baseline_embeddings.reshape(1, -1)
    if current_embeddings.ndim == 1:
        current_embeddings = current_embeddings.reshape(1, -1)

    # Centroids
    b_centroid = baseline_embeddings.mean(axis=0)
    c_centroid = current_embeddings.mean(axis=0)

    # Cosine distance between centroids
    dot = np.dot(b_centroid, c_centroid)
    norm_b = np.linalg.norm(b_centroid)
    norm_c = np.linalg.norm(c_centroid)
    if norm_b == 0 or norm_c == 0:
        cosine_dist = 1.0
    else:
        cosine_sim = dot / (norm_b * norm_c)
        cosine_sim = float(np.clip(cosine_sim, -1.0, 1.0))
        cosine_dist = 1.0 - cosine_sim

    # Variance comparison
    b_var = float(np.mean(np.var(baseline_embeddings, axis=0)))
    c_var = float(np.mean(np.var(current_embeddings, axis=0)))
    var_ratio = c_var / b_var if b_var > 0 else float("inf")

    return {
        "centroid_distance": float(cosine_dist),
        "drift_detected": bool(cosine_dist > 0.3),
        "cluster_comparison": {
            "baseline_variance": b_var,
            "current_variance": c_var,
            "variance_ratio": float(var_ratio),
        },
    }


# ---------------------------------------------------------------------------
# Cluster embeddings
# ---------------------------------------------------------------------------

def cluster_embeddings(
    embeddings: np.ndarray,
    n_clusters: int | None = None,
) -> dict:
    """Cluster embeddings to find message groups.

    When *n_clusters* is None the optimal k is selected automatically
    by maximising the silhouette score over k in [2, min(10, n-1)].

    Args:
        embeddings: Array of shape (n_messages, embedding_dim).
        n_clusters: Fixed number of clusters, or None for auto-detection.

    Returns:
        {
            "labels": np.ndarray,       # cluster label per message
            "n_clusters": int,
            "silhouette_score": float,  # -1..1 (higher = better separation)
        }

    Raises:
        ImportError: If dependencies are not installed.
    """
    if not AVAILABLE:
        raise ImportError(_INSTALL_HINT)

    embeddings = np.asarray(embeddings, dtype=np.float32)
    if embeddings.ndim == 1:
        embeddings = embeddings.reshape(1, -1)

    n = embeddings.shape[0]
    if n < 2:
        return {
            "labels": np.zeros(n, dtype=int),
            "n_clusters": 1,
            "silhouette_score": 0.0,
        }

    if n_clusters is not None:
        k = max(2, min(n_clusters, n - 1)) if n > 2 else 1
        if k < 2:
            return {
                "labels": np.zeros(n, dtype=int),
                "n_clusters": 1,
                "silhouette_score": 0.0,
            }
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = km.fit_predict(embeddings)
        score = float(silhouette_score(embeddings, labels))
        return {
            "labels": labels,
            "n_clusters": k,
            "silhouette_score": score,
        }

    # Auto-detect optimal k
    max_k = min(10, n - 1)
    if max_k < 2:
        return {
            "labels": np.zeros(n, dtype=int),
            "n_clusters": 1,
            "silhouette_score": 0.0,
        }

    best_k = 2
    best_score = -1.0
    best_labels = None

    for k in range(2, max_k + 1):
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = km.fit_predict(embeddings)
        # Silhouette requires at least 2 distinct labels
        if len(set(labels)) < 2:
            continue
        score = float(silhouette_score(embeddings, labels))
        if score > best_score:
            best_score = score
            best_k = k
            best_labels = labels

    if best_labels is None:
        return {
            "labels": np.zeros(n, dtype=int),
            "n_clusters": 1,
            "silhouette_score": 0.0,
        }

    return {
        "labels": best_labels,
        "n_clusters": best_k,
        "silhouette_score": best_score,
    }

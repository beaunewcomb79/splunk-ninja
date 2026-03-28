"""Correlation graph for root cause analysis.

Builds a correlation graph between numeric fields and uses graph
algorithms to identify likely root causes of drift.

Requires: networkx (optional).  Install with: pip install networkx
"""

from __future__ import annotations

import numpy as np

try:
    import networkx as nx

    AVAILABLE = True
except ImportError:
    AVAILABLE = False

_INSTALL_HINT = (
    "This function requires networkx. Install with: pip install networkx"
)


# ---------------------------------------------------------------------------
# Build correlation graph
# ---------------------------------------------------------------------------

def build_correlation_graph(
    field_data: dict[str, np.ndarray],
    threshold: float = 0.5,
) -> dict:
    """Build a correlation graph between numeric fields.

    An edge is created between two fields when the absolute value of
    their Pearson correlation exceeds *threshold*.

    Args:
        field_data: Mapping of field name to 1-D numeric array.  All
            arrays should have the same length.
        threshold: Minimum |correlation| to create an edge.

    Returns:
        {
            "nodes": list[str],
            "edges": [
                {"source": str, "target": str, "weight": float},
                ...
            ],
            "communities": list[list[str]],  # connected components
        }

    Raises:
        ImportError: If networkx is not installed.
    """
    if not AVAILABLE:
        raise ImportError(_INSTALL_HINT)

    names = sorted(field_data.keys())
    if len(names) < 2:
        return {
            "nodes": names,
            "edges": [],
            "communities": [names] if names else [],
        }

    G = nx.Graph()
    G.add_nodes_from(names)

    for i, name_a in enumerate(names):
        arr_a = np.asarray(field_data[name_a], dtype=float)
        for j in range(i + 1, len(names)):
            name_b = names[j]
            arr_b = np.asarray(field_data[name_b], dtype=float)

            corr = _safe_correlation(arr_a, arr_b)
            if corr is not None and abs(corr) > threshold:
                G.add_edge(name_a, name_b, weight=float(corr))

    edges = [
        {
            "source": str(u),
            "target": str(v),
            "weight": float(d["weight"]),
        }
        for u, v, d in G.edges(data=True)
    ]

    communities = [
        sorted(c) for c in nx.connected_components(G)
    ]

    return {
        "nodes": names,
        "edges": edges,
        "communities": communities,
    }


def _safe_correlation(a: np.ndarray, b: np.ndarray) -> float | None:
    """Compute Pearson correlation, handling NaN and constant arrays."""
    # Align lengths
    n = min(len(a), len(b))
    if n < 3:
        return None

    a = a[:n]
    b = b[:n]

    # Remove paired NaN
    mask = ~(np.isnan(a) | np.isnan(b))
    a_clean = a[mask]
    b_clean = b[mask]

    if len(a_clean) < 3:
        return None

    if np.std(a_clean) == 0 or np.std(b_clean) == 0:
        return None

    corr = float(np.corrcoef(a_clean, b_clean)[0, 1])
    if np.isnan(corr):
        return None
    return corr


# ---------------------------------------------------------------------------
# Find root causes
# ---------------------------------------------------------------------------

def find_root_causes(
    graph_data: dict,
    drifted_fields: list[str],
    top_k: int = 5,
) -> list[dict]:
    """Identify likely root causes of drift using PageRank on the correlation graph.

    Nodes that are connected to many drifted fields and have high
    centrality are reported as potential root causes.

    Args:
        graph_data: Output of :func:`build_correlation_graph`.
        drifted_fields: List of field names that have been flagged as
            drifted.
        top_k: Maximum number of root causes to return.

    Returns:
        [
            {
                "field": str,
                "score": float,
                "connected_drifted": list[str],
            },
            ...
        ]
        Sorted by score descending.

    Raises:
        ImportError: If networkx is not installed.
    """
    if not AVAILABLE:
        raise ImportError(_INSTALL_HINT)

    nodes = graph_data.get("nodes", [])
    edges = graph_data.get("edges", [])

    if not nodes or not drifted_fields:
        return []

    G = nx.Graph()
    G.add_nodes_from(nodes)
    for edge in edges:
        G.add_edge(
            edge["source"],
            edge["target"],
            weight=abs(edge.get("weight", 1.0)),
        )

    # PageRank with personalisation biased toward drifted fields
    drifted_set = set(drifted_fields) & set(nodes)
    if not drifted_set:
        return []

    personalization = {n: 1.0 for n in nodes}
    for n in drifted_set:
        personalization[n] = 10.0

    try:
        pr = nx.pagerank(G, personalization=personalization, weight="weight")
    except nx.PowerIterationFailedConvergence:
        pr = {n: 1.0 / len(nodes) for n in nodes}

    # Build results
    results = []
    for field in nodes:
        neighbours = set(G.neighbors(field))
        connected_drifted = sorted(neighbours & drifted_set)
        score = pr.get(field, 0.0)
        # Boost score by number of connected drifted fields
        if connected_drifted:
            score *= 1 + len(connected_drifted)
        results.append({
            "field": field,
            "score": float(round(score, 6)),
            "connected_drifted": connected_drifted,
        })

    # Sort by score descending, take top_k
    results.sort(key=lambda r: r["score"], reverse=True)
    return results[:top_k]

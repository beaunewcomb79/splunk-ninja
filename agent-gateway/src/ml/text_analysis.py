"""Text analysis utilities for log messages.

Provides pattern extraction, entity extraction, vocabulary drift, and
TF-IDF similarity.  No optional dependencies -- uses only stdlib, numpy,
and sklearn (all core deps).
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity as sklearn_cosine


# ---------------------------------------------------------------------------
# Pattern extraction
# ---------------------------------------------------------------------------

def extract_patterns(
    messages: list[str],
    min_frequency: int = 3,
) -> list[dict]:
    """Discover common token-level patterns in log messages.

    Uses token frequency analysis to find recurring structural motifs.

    Args:
        messages: List of raw log message strings.
        min_frequency: Minimum number of occurrences for a pattern to
            be included.

    Returns:
        [{"pattern": str, "count": int, "examples": list[str]}, ...]
        Sorted by count descending.
    """
    if not messages:
        return []

    # Tokenise each message and build n-gram patterns
    pattern_counter: Counter[str] = Counter()
    pattern_examples: dict[str, list[str]] = {}

    for msg in messages:
        # Normalise: replace specific values with type tokens
        normalised = _normalise_message(msg)
        pattern_counter[normalised] += 1
        if normalised not in pattern_examples:
            pattern_examples[normalised] = []
        if len(pattern_examples[normalised]) < 3:
            pattern_examples[normalised].append(msg)

    results = []
    for pattern, count in pattern_counter.most_common():
        if count < min_frequency:
            break
        results.append({
            "pattern": pattern,
            "count": count,
            "examples": pattern_examples.get(pattern, []),
        })

    return results


def _normalise_message(msg: str) -> str:
    """Replace concrete values with type placeholders."""
    # IP addresses -> <IP>
    result = re.sub(
        r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", "<IP>", msg
    )
    # Hex sequences (8+ chars) -> <HEX>
    result = re.sub(r"\b[0-9a-fA-F]{8,}\b", "<HEX>", result)
    # Pure numbers -> <NUM>
    result = re.sub(r"\b\d+\b", "<NUM>", result)
    # Quoted strings -> <STR>
    result = re.sub(r'"[^"]*"', "<STR>", result)
    result = re.sub(r"'[^']*'", "<STR>", result)
    # File paths -> <PATH>
    result = re.sub(r"(/[\w.\-]+){2,}", "<PATH>", result)
    return result


# ---------------------------------------------------------------------------
# Entity extraction
# ---------------------------------------------------------------------------

_IP_RE = re.compile(r"\b(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})\b")
_HOSTNAME_RE = re.compile(
    r"\b([a-zA-Z][a-zA-Z0-9\-]{1,62}\.(?:[a-zA-Z]{2,}\.?)+)\b"
)
_PATH_RE = re.compile(r"(/[\w.\-]+){2,}")
_ERROR_CODE_RE = re.compile(
    r"\b(?:(?:error|err|errno|code|status|rc|exit)[=: ]*(\d{1,5}))\b",
    re.IGNORECASE,
)
_HTTP_CODE_RE = re.compile(r"\b([1-5]\d{2})\b")


def extract_entities(messages: list[str]) -> dict:
    """Extract structured entities from log messages using regex.

    Extracts IP addresses, hostnames, file paths, and error codes.

    Args:
        messages: List of raw log message strings.

    Returns:
        {
            "ips": list[str],
            "hostnames": list[str],
            "paths": list[str],
            "error_codes": list[str],
        }
        Each list contains unique values sorted alphabetically.
    """
    ips: set[str] = set()
    hostnames: set[str] = set()
    paths: set[str] = set()
    error_codes: set[str] = set()

    for msg in messages:
        for m in _IP_RE.finditer(msg):
            ip = m.group(1)
            # Basic validity check
            parts = ip.split(".")
            if all(0 <= int(p) <= 255 for p in parts):
                ips.add(ip)

        for m in _HOSTNAME_RE.finditer(msg):
            hostname = m.group(1).rstrip(".")
            # Skip if it looks like a version number or IP fragment
            if not re.match(r"^\d", hostname):
                hostnames.add(hostname)

        for m in _PATH_RE.finditer(msg):
            paths.add(m.group(0))

        for m in _ERROR_CODE_RE.finditer(msg):
            error_codes.add(m.group(1))

    return {
        "ips": sorted(ips),
        "hostnames": sorted(hostnames),
        "paths": sorted(paths),
        "error_codes": sorted(error_codes),
    }


# ---------------------------------------------------------------------------
# Vocabulary drift
# ---------------------------------------------------------------------------

def vocabulary_drift(
    baseline_messages: list[str],
    current_messages: list[str],
    top_n: int = 100,
) -> dict:
    """Compare vocabulary between baseline and current message sets.

    Uses word frequency comparison to detect lexical drift.

    Args:
        baseline_messages: Messages from the reference window.
        current_messages: Messages from the current window.
        top_n: Number of top terms to consider in each corpus.

    Returns:
        {
            "new_terms": list[str],
            "missing_terms": list[str],
            "frequency_changes": [
                {"term": str, "baseline_freq": float, "current_freq": float},
                ...
            ],
            "jaccard_similarity": float,
        }
    """
    if not baseline_messages and not current_messages:
        return {
            "new_terms": [],
            "missing_terms": [],
            "frequency_changes": [],
            "jaccard_similarity": 1.0,
        }

    b_words = _word_frequencies(baseline_messages)
    c_words = _word_frequencies(current_messages)

    # Top-N terms from each corpus
    b_top = set(t for t, _ in b_words.most_common(top_n))
    c_top = set(t for t, _ in c_words.most_common(top_n))

    new_terms = sorted(c_top - b_top)
    missing_terms = sorted(b_top - c_top)

    # Jaccard on full vocabulary
    all_b = set(b_words.keys())
    all_c = set(c_words.keys())
    union = all_b | all_c
    intersection = all_b & all_c
    jaccard = len(intersection) / len(union) if union else 1.0

    # Frequency changes for shared top terms
    b_total = max(sum(b_words.values()), 1)
    c_total = max(sum(c_words.values()), 1)
    shared_top = b_top & c_top
    frequency_changes = []
    for term in sorted(shared_top):
        b_freq = b_words[term] / b_total
        c_freq = c_words[term] / c_total
        frequency_changes.append({
            "term": term,
            "baseline_freq": float(round(b_freq, 6)),
            "current_freq": float(round(c_freq, 6)),
        })

    return {
        "new_terms": new_terms,
        "missing_terms": missing_terms,
        "frequency_changes": frequency_changes,
        "jaccard_similarity": float(round(jaccard, 6)),
    }


def _word_frequencies(messages: list[str]) -> Counter:
    """Tokenise messages and count word frequencies."""
    counter: Counter[str] = Counter()
    for msg in messages:
        tokens = re.findall(r"[a-zA-Z_]\w{2,}", msg)
        counter.update(t.lower() for t in tokens)
    return counter


# ---------------------------------------------------------------------------
# TF-IDF similarity
# ---------------------------------------------------------------------------

def tfidf_similarity(
    corpus1: list[str],
    corpus2: list[str],
) -> dict:
    """Compute TF-IDF based similarity between two corpora.

    Fits a single TF-IDF vectorizer on the combined corpus, then
    computes cosine similarity between the two document groups.

    Args:
        corpus1: First collection of documents.
        corpus2: Second collection of documents.

    Returns:
        {
            "cosine_similarity": float,
            "top_distinguishing_terms": list[str],
        }
    """
    if not corpus1 or not corpus2:
        return {
            "cosine_similarity": 0.0,
            "top_distinguishing_terms": [],
        }

    combined = corpus1 + corpus2
    vectorizer = TfidfVectorizer(max_features=5000, stop_words="english")

    try:
        tfidf_matrix = vectorizer.fit_transform(combined)
    except ValueError:
        # All documents empty or only stop words
        return {
            "cosine_similarity": 0.0,
            "top_distinguishing_terms": [],
        }

    n1 = len(corpus1)
    # Average TF-IDF vector for each corpus (convert sparse -> dense)
    vec1 = np.asarray(tfidf_matrix[:n1].mean(axis=0))
    vec2 = np.asarray(tfidf_matrix[n1:].mean(axis=0))

    sim = float(sklearn_cosine(vec1, vec2)[0, 0])

    # Find terms that distinguish the two corpora
    diff = np.asarray(vec1 - vec2).flatten()
    feature_names = vectorizer.get_feature_names_out()
    # Top terms by absolute difference
    top_idx = np.argsort(np.abs(diff))[::-1][:20]
    top_terms = [str(feature_names[i]) for i in top_idx if abs(diff[i]) > 0.01]

    return {
        "cosine_similarity": float(round(sim, 6)),
        "top_distinguishing_terms": top_terms,
    }

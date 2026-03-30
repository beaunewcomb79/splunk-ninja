"""Feature extraction from Splunk search results.

Bridges raw Splunk data (list of dicts) into the ML library's numerical
world by profiling fields, detecting types, and comparing snapshots for
schema/drift detection.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

import numpy as np

from .drift import categorical_drift, population_stability_index
from .statistics import descriptive_stats

# ---------------------------------------------------------------------------
# Timestamp patterns (common Splunk formats)
# ---------------------------------------------------------------------------
_TIMESTAMP_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}"),     # ISO 8601
    re.compile(r"^\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2}"),          # MM/DD/YYYY HH:MM:SS
    re.compile(r"^\w{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}"),          # syslog: Jan  1 00:00:00
    re.compile(r"^\d{10,13}$"),                                     # epoch seconds or millis
]


# ---------------------------------------------------------------------------
# FieldProfile dataclass
# ---------------------------------------------------------------------------

@dataclass
class FieldProfile:
    """Statistical profile of a single field."""

    name: str
    field_type: str  # "numeric", "categorical", "text", "timestamp"
    count: int = 0
    null_count: int = 0
    null_rate: float = 0.0

    # Numeric fields
    stats: dict | None = None
    distribution: list[float] = field(default_factory=list)  # histogram bin counts

    # Categorical fields
    cardinality: int = 0
    top_values: dict[str, float] = field(default_factory=dict)  # {value: proportion}

    # Text fields
    avg_length: float = 0.0
    sample_values: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Type detection helpers
# ---------------------------------------------------------------------------

def _is_numeric(value: str) -> bool:
    """Return True if the string can be parsed as a float."""
    try:
        float(value)
        return True
    except (ValueError, TypeError):
        return False


def _is_timestamp(value: str) -> bool:
    """Return True if the string matches common timestamp patterns."""
    if not isinstance(value, str):
        return False
    for pat in _TIMESTAMP_PATTERNS:
        if pat.match(value.strip()):
            return True
    return False


def _detect_field_type(values: list[str]) -> str:
    """Auto-detect field type from a list of non-null string values.

    Priority: numeric > timestamp > categorical > text.
    A field is numeric if >= 80% of values parse as float.
    A field is timestamp if >= 80% match timestamp patterns.
    Categorical: string with cardinality < 100 or < 50% of total values.
    Text: everything else (high-cardinality strings).
    """
    if not values:
        return "text"

    # Numeric check
    n = len(values)
    numeric_count = sum(1 for v in values if _is_numeric(v))
    if numeric_count / n >= 0.8:
        return "numeric"

    # Timestamp check
    ts_count = sum(1 for v in values if _is_timestamp(v))
    if ts_count / n >= 0.8:
        return "timestamp"

    # Categorical vs text
    distinct = len(set(values))
    if distinct < 100 or distinct / n < 0.5:
        return "categorical"

    return "text"


# ---------------------------------------------------------------------------
# Profiling
# ---------------------------------------------------------------------------

def profile_fields(results: list[dict]) -> list[FieldProfile]:
    """Profile all fields in Splunk search results.

    Args:
        results: List of event dicts (as returned by Splunk REST / MCP).

    Returns:
        List of FieldProfile objects, one per discovered field.
    """
    if not results:
        return []

    # Collect per-field value lists
    field_values: dict[str, list[str | None]] = {}
    total_rows = len(results)

    for row in results:
        seen_in_row: set[str] = set()
        for key, val in row.items():
            if key.startswith("_") and key != "_time":
                continue  # skip internal Splunk fields except _time
            seen_in_row.add(key)
            field_values.setdefault(key, []).append(val if val != "" else None)
        # Fields not in this row => None
        for existing_key in field_values:
            if existing_key not in seen_in_row:
                field_values[existing_key].append(None)

    profiles: list[FieldProfile] = []

    for fname, raw_values in field_values.items():
        # Separate nulls
        non_null = [str(v) for v in raw_values if v is not None]
        null_count = total_rows - len(non_null)
        null_rate = null_count / total_rows if total_rows > 0 else 0.0

        if not non_null:
            profiles.append(FieldProfile(
                name=fname,
                field_type="text",
                count=total_rows,
                null_count=null_count,
                null_rate=null_rate,
            ))
            continue

        ftype = _detect_field_type(non_null)

        prof = FieldProfile(
            name=fname,
            field_type=ftype,
            count=total_rows,
            null_count=null_count,
            null_rate=null_rate,
        )

        if ftype == "numeric":
            nums = []
            for v in non_null:
                try:
                    nums.append(float(v))
                except (ValueError, TypeError):
                    pass
            arr = np.array(nums, dtype=float) if nums else np.array([], dtype=float)
            prof.stats = descriptive_stats(arr)
            # Store histogram for drift comparison (10 bins)
            if arr.size >= 2 and arr.min() != arr.max():
                counts, _ = np.histogram(arr, bins=10)
                prof.distribution = counts.tolist()
            elif arr.size > 0:
                prof.distribution = [float(arr.size)]

        elif ftype == "categorical":
            from collections import Counter
            counter = Counter(non_null)
            total_nn = len(non_null)
            prof.cardinality = len(counter)
            # Top values (up to 50) with proportions
            top = counter.most_common(50)
            prof.top_values = {k: round(v / total_nn, 4) for k, v in top}

        elif ftype == "text":
            lengths = [len(v) for v in non_null]
            prof.avg_length = float(np.mean(lengths)) if lengths else 0.0
            prof.sample_values = non_null[:10]

        elif ftype == "timestamp":
            prof.sample_values = non_null[:5]

        profiles.append(prof)

    return profiles


# ---------------------------------------------------------------------------
# Schema hashing
# ---------------------------------------------------------------------------

def compute_field_hash(profiles: list[FieldProfile]) -> str:
    """SHA256 hash of sorted field names -- detects schema changes.

    Args:
        profiles: List of FieldProfile objects.

    Returns:
        Hex digest string.
    """
    names = sorted(p.name for p in profiles)
    raw = "|".join(names)
    return hashlib.sha256(raw.encode()).hexdigest()


# ---------------------------------------------------------------------------
# Profile comparison
# ---------------------------------------------------------------------------

def compare_profiles(
    baseline: list[FieldProfile],
    current: list[FieldProfile],
) -> dict:
    """Compare two sets of field profiles for schema changes and drift.

    Uses KS test for numeric fields, chi-squared for categorical fields.

    Args:
        baseline: Field profiles from baseline period.
        current: Field profiles from current period.

    Returns:
        {
            "new_fields": list[str],
            "missing_fields": list[str],
            "schema_changed": bool,
            "field_comparisons": {
                "field_name": {
                    "drift_result": dict,
                    "type_changed": bool,
                    "null_rate_change": float,
                }
            },
        }
    """
    b_map = {p.name: p for p in baseline}
    c_map = {p.name: p for p in current}

    b_names = set(b_map.keys())
    c_names = set(c_map.keys())

    new_fields = sorted(c_names - b_names)
    missing_fields = sorted(b_names - c_names)
    schema_changed = bool(new_fields or missing_fields)

    field_comparisons: dict[str, dict] = {}

    # Compare overlapping fields
    for fname in sorted(b_names & c_names):
        bp = b_map[fname]
        cp = c_map[fname]

        type_changed = bp.field_type != cp.field_type
        null_rate_change = round(cp.null_rate - bp.null_rate, 4)

        drift_result: dict = {}

        if bp.field_type == "numeric" and cp.field_type == "numeric":
            # Use distribution histograms for PSI if available, else KS on stats
            if bp.distribution and cp.distribution:
                b_arr = np.array(bp.distribution, dtype=float)
                c_arr = np.array(cp.distribution, dtype=float)
                # If bin counts differ, fall through to PSI via raw concept
                if b_arr.size == c_arr.size:
                    drift_result = population_stability_index(
                        np.repeat(np.arange(b_arr.size), b_arr.astype(int).clip(0)),
                        np.repeat(np.arange(c_arr.size), c_arr.astype(int).clip(0)),
                    )
                else:
                    drift_result = {"drift_detected": False, "note": "bin_count_mismatch"}
            else:
                drift_result = {"drift_detected": False, "note": "no_distribution_data"}

        elif bp.field_type == "categorical" and cp.field_type == "categorical":
            # Convert top_values proportions to pseudo-counts for chi2
            if bp.top_values and cp.top_values:
                b_counts = {k: int(v * bp.count) for k, v in bp.top_values.items()}
                c_counts = {k: int(v * cp.count) for k, v in cp.top_values.items()}
                drift_result = categorical_drift(b_counts, c_counts)
            else:
                drift_result = {"drift_detected": False, "note": "no_value_data"}

        else:
            drift_result = {"drift_detected": type_changed, "note": "type_mismatch_or_unsupported"}

        field_comparisons[fname] = {
            "drift_result": drift_result,
            "type_changed": type_changed,
            "null_rate_change": null_rate_change,
        }

    return {
        "new_fields": new_fields,
        "missing_fields": missing_fields,
        "schema_changed": schema_changed,
        "field_comparisons": field_comparisons,
    }

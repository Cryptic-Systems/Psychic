"""Feature-specific paired effect sizes for synthetic Spatial audits.

All effects are descriptive. Baseline MAD is a within-feature, within-family
reference spread, not a perceptual threshold or calibrated confidence score.
"""
from __future__ import annotations

import math
import statistics


def _finite_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def summarize_paired_feature_effect(baseline_values, treatment_values) -> dict:
    """Summarize one feature using baseline-only robust scale and paired deltas.

    Inputs must be aligned by base-scene seed. Missing/abstained values must be
    filtered by the caller and reported separately; they must never be encoded
    as zero. The function rejects unequal or non-finite input sequences.
    """
    baseline = list(baseline_values)
    treatment = list(treatment_values)
    if not baseline or len(baseline) != len(treatment):
        raise ValueError("baseline and treatment must be non-empty paired sequences")
    if any(not _finite_number(value) for value in baseline + treatment):
        raise ValueError("paired feature values must be finite numbers")

    baseline = [float(value) for value in baseline]
    treatment = [float(value) for value in treatment]
    deltas = [after - before for before, after in zip(baseline, treatment)]
    baseline_median = statistics.median(baseline)
    baseline_mad = statistics.median(abs(value - baseline_median) for value in baseline)
    robust_scale = 1.4826 * baseline_mad
    median_absolute_delta = statistics.median(abs(value) for value in deltas)

    return {
        "paired_count": len(deltas),
        "baseline_median": baseline_median,
        "baseline_mad": baseline_mad,
        "baseline_robust_scale": robust_scale,
        "median_delta": statistics.median(deltas),
        "median_absolute_delta": median_absolute_delta,
        "delta_p10": _percentile(deltas, 0.10),
        "delta_p50": _percentile(deltas, 0.50),
        "delta_p90": _percentile(deltas, 0.90),
        "normalized_median_absolute_delta": (
            median_absolute_delta / robust_scale if robust_scale > 0.0 else None
        ),
        "normalization": "median_absolute_delta / (1.4826 * baseline_MAD); baseline only",
        "interpretation": "descriptive synthetic feature sensitivity; not perceptual salience or a calibrated threshold",
    }

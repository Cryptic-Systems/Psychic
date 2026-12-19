"""Interpretable movement evidence summaries with deliberate abstention.

This module reports spatial-change and content-change proxies independently.
It does not classify perceived movement. Thresholds are intentionally absent
until they can be calibrated on train data and evaluated on held-out splits.
"""
from __future__ import annotations

import math


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        raise ValueError("percentile requires at least one value")
    position = (len(ordered) - 1) * fraction
    lower = int(math.floor(position))
    upper = int(math.ceil(position))
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def _ild_to_equal_power_pan(ild_db: float) -> float:
    """Approximate the equal-power pan law for a single mono source."""
    theta = math.atan(10.0 ** (-ild_db / 20.0))
    return 2.0 * theta / math.pi - 1.0


def summarize_movement_evidence(track: dict) -> dict:
    """Summarize spatial excursion and content stability without classifying.

    All metrics are engineering proxies. The output always abstains from a
    movement label until thresholds have been calibrated and independently
    validated. Low-energy or too-short tracks get a specific abstention reason.
    """
    ild = track.get("ild_db_by_window", [])
    rms = [
        float(value) for value in track.get("rms_by_window", [])
        if value is not None and math.isfinite(float(value)) and float(value) >= 0.0
    ]
    similarities = [
        float(value) for value in track.get("adjacent_spectral_similarity", [])
        if value is not None and math.isfinite(float(value))
    ]
    valid_ild = [
        float(value) for value in ild
        if value is not None and math.isfinite(float(value))
    ]
    pan = [_ild_to_equal_power_pan(value) for value in valid_ild]
    pan_steps = [abs(b - a) for a, b in zip(pan, pan[1:])]
    rms_mean = sum(rms) / len(rms) if rms else 0.0
    rms_std = math.sqrt(sum((value-rms_mean)**2 for value in rms) / len(rms)) if rms else 0.0
    rms_cv = rms_std / rms_mean if rms_mean > 1e-12 else None

    if len(pan) < 3 or len(rms) < 3 or max(rms, default=0.0) < 1e-8:
        abstention_reason = "insufficient_valid_signal_windows"
    else:
        abstention_reason = "thresholds_not_calibrated"

    return {
        "spatial_change_evidence": {
            "valid_ild_windows": len(valid_ild),
            "pan_position_p90_p10_range": (
                _percentile(pan, 0.9) - _percentile(pan, 0.1) if pan else None
            ),
            "mean_absolute_pan_step": (
                sum(pan_steps) / len(pan_steps) if pan_steps else None
            ),
            "semantics": "equal-power pan-law inversion of broadband ILD; single-source engineering proxy",
        },
        "content_change_evidence": {
            "valid_adjacent_spectral_pairs": len(similarities),
            "mean_adjacent_spectral_similarity": (
                sum(similarities) / len(similarities) if similarities else None
            ),
            "rms_coefficient_of_variation": rms_cv,
            "valid_rms_windows": len(rms),
            "semantics": "coarse spectral similarity and envelope variability; not a causal content model",
        },
        "diagnostic_state": "abstain",
        "abstention_reason": abstention_reason,
        "movement_label": None,
        "interpretation": (
            "spatial excursion and content change are reported independently; "
            "no movement label is emitted"
        ),
    }

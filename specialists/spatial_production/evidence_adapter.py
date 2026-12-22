"""Adapter for existing Spatial audio-only feature measurements.

Only measurements explicitly present in the extractor output are serialized.
Movement remains a proxy; no movement class, depth, ambience, or separation
label is inferred here. Synthetic renderer targets are never read by this code.
"""
from __future__ import annotations

import math
from collections.abc import Mapping

from specialists.shared.evidence_contract import SCHEMA_VERSION, validate_evidence_record

SPECIALIST_VERSION = "spatial-production-adapter-0.1.0"
_FIELDS = {
    "mid_side_energy_ratio_db": "decibel",
    "interchannel_correlation": "correlation",
    "channel_balance_db_left_over_right": "decibel",
    "ild_mean_db": "decibel",
    "ild_std_db": "decibel",
    "ild_range_db": "decibel",
    "ild_mean_absolute_step_db": "decibel",
    "ild_linear_slope_db_per_s": "decibel_per_second",
    "pan_position_std": "normalized_pan",
    "pan_position_p90_p10_range": "normalized_pan",
    "pan_total_variation": "normalized_pan",
    "pan_directional_consistency": "ratio",
    "pan_direction_reversals": "count",
    "pan_autocorrelation_peak": "correlation",
    "pan_autocorrelation_peak_lag_windows": "windows",
    "content_zero_crossing_rate": "ratio",
    "content_crest_factor_db": "decibel",
    "content_rms_envelope_cv": "ratio",
    "content_transient_ratio": "log_ratio",
    "content_spectral_flatness": "ratio",
    "content_spectral_centroid_hz": "hertz",
}


def _finite(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError):
        return False


def to_shared_evidence_record(extraction: Mapping, analysis_id: str, support: Mapping,
                              specialist_version: str = SPECIALIST_VERSION) -> dict:
    """Serialize extract_audio_features output using caller-supplied support.

    The support object must include observations, coverage, and a non-empty
    reference identifying the measurement run/configuration. These values are
    never guessed from duration or synthetic construction metadata.
    """
    if not isinstance(extraction, Mapping) or not isinstance(extraction.get("features"), Mapping):
        raise ValueError("extraction.features mapping is required")
    if not isinstance(analysis_id, str) or not analysis_id.strip():
        raise ValueError("analysis_id must be non-empty")
    if not isinstance(specialist_version, str) or not specialist_version.strip():
        raise ValueError("specialist_version must be non-empty")
    if not isinstance(support, Mapping):
        raise ValueError("support metadata is required")
    observations, coverage, reference = (
        support.get("observations"), support.get("coverage"), support.get("reference")
    )
    if not isinstance(observations, int) or isinstance(observations, bool) or observations < 0:
        raise ValueError("support.observations must be a non-negative integer")
    if not _finite(coverage) or not 0.0 <= coverage <= 1.0:
        raise ValueError("support.coverage must be in [0, 1]")
    if not isinstance(reference, str) or not reference.strip():
        raise ValueError("support.reference must be non-empty")

    features = extraction["features"]
    evidence = []
    for field, unit in _FIELDS.items():
        value = features.get(field)
        valid = _finite(value) and observations > 0 and coverage > 0
        name = "spatial_production." + field
        evidence.append({
            "evidence_id": analysis_id + ":" + field,
            "name": name,
            "value": float(value) if valid else None,
            "unit": unit,
            "status": "valid" if valid else "insufficient_support",
            "time_scope": {"kind": "track"},
            "support": {
                "observations": observations if valid else 0,
                "coverage": float(coverage) if valid else 0.0,
            },
            "provenance": {"origin": "dsp_proxy", "reference": reference},
        })
    record = {
        "schema_version": SCHEMA_VERSION,
        "specialist_id": "spatial_production",
        "specialist_version": specialist_version,
        "analysis_id": analysis_id,
        "evidence": evidence,
    }
    validate_evidence_record(record)
    return record

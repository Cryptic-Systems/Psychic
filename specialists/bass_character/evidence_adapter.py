"""Adapter for existing Bass reports into the shared evidence envelope.

This module serializes existing host-side Bass summaries; it does not invoke
Bass inference, alter its model, or promote heuristic confidence to calibration.
"""
from __future__ import annotations

import math
from collections.abc import Mapping

from specialists.shared.evidence_contract import SCHEMA_VERSION, validate_evidence_record

SPECIALIST_VERSION = "bass-character-adapter-0.1.0"
_FIELDS = {
    "deep_band_prominence_db": "decibel",
    "upper_bass_prominence_db": "decibel",
    "spectral_separation_db": "decibel",
    "crest_p90_db": "decibel",
    "high_crest_seconds_ratio": "ratio",
}


def _finite(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError):
        return False


def to_shared_evidence_record(report: Mapping, analysis_id: str, support: Mapping,
                              specialist_version: str = SPECIALIST_VERSION) -> dict:
    """Serialize a BassCharacterReport-shaped mapping as track evidence.

    support must explicitly describe the source scan (observations, coverage).
    The adapter intentionally omits the categorical decision: the shared
    contract currently carries numeric measurements, not class-label taxonomies.
    """
    if not isinstance(report, Mapping):
        raise ValueError("report must be a mapping")
    if not isinstance(analysis_id, str) or not analysis_id.strip():
        raise ValueError("analysis_id must be non-empty")
    if not isinstance(specialist_version, str) or not specialist_version.strip():
        raise ValueError("specialist_version must be non-empty")
    if not isinstance(support, Mapping):
        raise ValueError("support metadata is required")
    observations, coverage = support.get("observations"), support.get("coverage")
    if not isinstance(observations, int) or isinstance(observations, bool) or observations < 0:
        raise ValueError("support.observations must be a non-negative integer")
    if not _finite(coverage) or not 0.0 <= coverage <= 1.0:
        raise ValueError("support.coverage must be in [0, 1]")

    sufficient = report.get("sufficient_data") is True and observations > 0 and coverage > 0
    evidence = []
    for field, unit in _FIELDS.items():
        value = report.get(field)
        valid = sufficient and _finite(value)
        name = "bass_character." + field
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
            "provenance": {"origin": "derived"},
        })
    record = {
        "schema_version": SCHEMA_VERSION,
        "specialist_id": "bass_character",
        "specialist_version": specialist_version,
        "analysis_id": analysis_id,
        "evidence": evidence,
    }
    validate_evidence_record(record)
    return record

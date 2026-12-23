"""Versioned, provenance-aware evidence envelope for Psychic specialists.

This is an interchange contract, not a shared feature vector or a model API.
It deliberately supports track-, interval-, frame-, and event-scoped evidence.
"""
from __future__ import annotations

import math
from typing import Any, Mapping

SCHEMA_VERSION = "1.0.0"
SPECIALISTS = {
    "bass_character",
    "rhythm_percussion",
    "tonal_harmonic",
    "spatial_production",
}
TIME_SCOPES = {"track", "interval", "frame", "event"}
STATUSES = {"valid", "insufficient_support", "not_observable", "invalid", "abstained"}
PROVENANCE = {
    "measured",
    "derived",
    "synthetic_construction",
    "dsp_proxy",
    "human_gold",
    "silver",
    "model_inference",
}
CONFIDENCE_SEMANTICS = {"uncalibrated", "heuristic", "calibrated"}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _finite_number(value: Any) -> bool:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError):
        return False


def validate_evidence_record(record: Mapping[str, Any]) -> None:
    """Validate one JSON-compatible specialist evidence envelope.

    Raises ValueError on the first contract violation. Unknown specialist
    payloads are intentionally not accepted at this shared boundary.
    """
    _require(isinstance(record, Mapping), "record must be an object")
    _require(record.get("schema_version") == SCHEMA_VERSION, "unsupported schema_version")
    specialist = record.get("specialist_id")
    _require(isinstance(specialist, str) and specialist in SPECIALISTS, "unknown specialist_id")
    _require(isinstance(record.get("specialist_version"), str) and bool(record["specialist_version"].strip()),
             "specialist_version must be a non-empty string")
    _require(isinstance(record.get("analysis_id"), str) and bool(record["analysis_id"].strip()),
             "analysis_id must be a non-empty string")
    _require(isinstance(record.get("evidence"), list) and bool(record["evidence"]),
             "evidence must be a non-empty list")

    for index, item in enumerate(record["evidence"]):
        prefix = f"evidence[{index}]"
        _require(isinstance(item, Mapping), f"{prefix} must be an object")
        _require(isinstance(item.get("evidence_id"), str) and bool(item["evidence_id"].strip()),
                 f"{prefix}.evidence_id is required")
        name = item.get("name")
        _require(isinstance(name, str) and name.startswith(specialist + ".") and len(name) > len(specialist) + 1,
                 f"{prefix}.name must be namespaced to {specialist}")
        _require(isinstance(item.get("unit"), str) and bool(item["unit"].strip()),
                 f"{prefix}.unit is required")

        status = item.get("status")
        _require(isinstance(status, str) and status in STATUSES, f"{prefix}.status is invalid")
        value = item.get("value")
        if status == "valid":
            _require(_finite_number(value), f"{prefix}.value must be finite when status is valid")
        else:
            _require(value is None, f"{prefix}.value must be null unless status is valid")

        scope = item.get("time_scope")
        _require(isinstance(scope, Mapping), f"{prefix}.time_scope is required")
        scope_kind = scope.get("kind")
        _require(isinstance(scope_kind, str) and scope_kind in TIME_SCOPES, f"{prefix}.time_scope.kind is invalid")
        if scope_kind == "track":
            _require("start_seconds" not in scope and "end_seconds" not in scope,
                     f"{prefix}: track scope must not invent interval bounds")
        else:
            start = scope.get("start_seconds")
            end = scope.get("end_seconds")
            _require(_finite_number(start) and _finite_number(end) and start >= 0 and end > start,
                     f"{prefix}: non-track scopes require finite increasing time bounds")
        if scope_kind == "frame":
            _require(isinstance(scope.get("frame_index"), int) and not isinstance(scope["frame_index"], bool) and scope["frame_index"] >= 0,
                     f"{prefix}: frame scope requires a non-negative frame_index")

        support = item.get("support")
        _require(isinstance(support, Mapping), f"{prefix}.support is required")
        observations = support.get("observations")
        _require(isinstance(observations, int) and not isinstance(observations, bool) and observations >= 0,
                 f"{prefix}.support.observations must be a non-negative integer")
        coverage = support.get("coverage")
        _require(_finite_number(coverage) and 0.0 <= coverage <= 1.0,
                 f"{prefix}.support.coverage must be in [0, 1]")
        if status == "valid":
            _require(observations > 0 and coverage > 0.0,
                     f"{prefix}: valid evidence requires non-zero support")

        provenance = item.get("provenance")
        _require(isinstance(provenance, Mapping) and isinstance(provenance.get("origin"), str) and provenance["origin"] in PROVENANCE,
                 f"{prefix}.provenance.origin is invalid")
        if provenance.get("origin") in {"human_gold", "silver", "synthetic_construction", "dsp_proxy"}:
            _require(isinstance(provenance.get("reference"), str) and bool(provenance["reference"].strip()),
                     f"{prefix}: labelled/proxy provenance requires a reference")

        confidence = item.get("confidence")
        if confidence is not None:
            _require(isinstance(confidence, Mapping), f"{prefix}.confidence must be an object")
            _require(_finite_number(confidence.get("value")) and 0.0 <= confidence["value"] <= 1.0,
                     f"{prefix}.confidence.value must be in [0, 1]")
            _require(isinstance(confidence.get("semantics"), str) and confidence["semantics"] in CONFIDENCE_SEMANTICS,
                     f"{prefix}.confidence.semantics is invalid")
            if confidence.get("semantics") == "calibrated":
                _require(isinstance(confidence.get("calibration_reference"), str) and
                         bool(confidence["calibration_reference"].strip()),
                         f"{prefix}: calibrated confidence requires calibration_reference")

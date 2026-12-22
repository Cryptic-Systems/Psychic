""""Matched-scene counterfactual diagnostics without evidence fusion.

Each pair changes exactly one declared renderer parameter. Specialist evidence
is compared by namespaced feature and status; deltas are diagnostics, not labels
or claims that a particular specialist ought to respond.
"""
from __future__ import annotations

import math
from dataclasses import asdict
from typing import Any

from specialists.shared.shared_scene_runner import run_shared_scene
from specialists.shared.evidence_contract import validate_evidence_record


def _finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _records_by_specialist(result: dict) -> dict[str, dict]:
    records = result.get("evidence_records")
    if not isinstance(records, list):
        raise ValueError("scene result must include evidence_records")
    mapped = {}
    for record in records:
        validate_evidence_record(record)
        specialist = record.get("specialist_id")
        if specialist in mapped:
            raise ValueError("duplicate specialist in scene result")
        mapped[specialist] = record
    return mapped


def compare_scene_evidence(reference: dict, variant: dict, changed_parameter: str) -> dict:
    """Compare specialist-owned evidence across a one-factor matched pair."""
    if not isinstance(changed_parameter, str) or not changed_parameter.strip():
        raise ValueError("changed_parameter must be non-empty")
    left_scene, right_scene = reference.get("scene", {}), variant.get("scene", {})
    for key in ("sample_rate_hz", "channels", "duration_seconds", "split"):
        if left_scene.get(key) != right_scene.get(key):
            raise ValueError(f"counterfactual pair differs in non-target scene field: {key}")
    if left_scene.get("audio_sha256") == right_scene.get("audio_sha256"):
        raise ValueError("counterfactual pair must render distinct audio bytes")

    left = _records_by_specialist(reference)
    right = _records_by_specialist(variant)
    if set(left) != set(right):
        raise ValueError("counterfactual pair must have identical specialist participation")

    specialists = {}
    for specialist in sorted(left):
        left_items = {item["name"]: item for item in left[specialist]["evidence"]}
        right_items = {item["name"]: item for item in right[specialist]["evidence"]}
        if set(left_items) != set(right_items):
            raise ValueError(f"evidence feature set changed for {specialist}")
        comparisons = []
        valid_shared = 0
        changed_values = 0
        status_transitions = 0
        for name in sorted(left_items):
            a, b = left_items[name], right_items[name]
            delta = None
            if a["status"] == "valid" and b["status"] == "valid":
                if not (_finite(a["value"]) and _finite(b["value"])):
                    raise ValueError("valid evidence must contain finite numeric values")
                delta = b["value"] - a["value"]
                valid_shared += 1
                if delta != 0:
                    changed_values += 1
            if a["status"] != b["status"]:
                status_transitions += 1
            comparisons.append({
                "name": name,
                "reference_status": a["status"],
                "variant_status": b["status"],
                "delta": delta,
                "reference_provenance": a["provenance"]["origin"],
                "variant_provenance": b["provenance"]["origin"],
            })
        specialists[specialist] = {
            "feature_count": len(comparisons),
            "valid_in_both": valid_shared,
            "changed_valid_values": changed_values,
            "status_transitions": status_transitions,
            "features": comparisons,
        }

    return {
        "schema_version": "1.0.0",
        "changed_parameter": changed_parameter,
        "reference_audio_sha256": left_scene["audio_sha256"],
        "variant_audio_sha256": right_scene["audio_sha256"],
        "participating_specialists": sorted(specialists),
        "fusion_performed": False,
        "interpretation": (
            "Matched-pair feature deltas and support/status transitions only; "
            "no perceptual correctness, causal attribution, or cross-specialist agreement is inferred."
        ),
        "specialists": specialists,
    }


def summarize_counterfactual_matrix(results: list[dict]) -> dict:
    """Summarize response/support counts without mixing feature units.

    Fractions use explicit denominators. This is a descriptive coverage report,
    not a sensitivity score, perceptual metric, or cross-specialist correlation.
    """
    if not isinstance(results, list) or not results:
        raise ValueError("results must be a non-empty list of counterfactual comparisons")

    factors = {}
    for result in results:
        if not isinstance(result, dict) or result.get("fusion_performed") is not False:
            raise ValueError("every matrix result must be a no-fusion comparison")
        factor = result.get("changed_parameter")
        specialists = result.get("specialists")
        if not isinstance(factor, str) or not factor or not isinstance(specialists, dict):
            raise ValueError("matrix result is missing factor or specialist summaries")
        if factor in factors:
            raise ValueError(f"duplicate counterfactual factor: {factor}")
        factor_summary = {}
        for specialist, summary in specialists.items():
            features = summary.get("features")
            if not isinstance(features, list) or not features:
                raise ValueError(f"{factor}/{specialist} has no feature comparisons")
            feature_count = len(features)
            valid_count = 0
            changed_count = 0
            transition_count = 0
            for feature in features:
                if feature.get("delta") is not None:
                    if not _finite(feature["delta"]):
                        raise ValueError("feature deltas must be finite when present")
                    valid_count += 1
                    if feature["delta"] != 0:
                        changed_count += 1
                if feature.get("reference_status") != feature.get("variant_status"):
                    transition_count += 1
            if summary.get("feature_count") != feature_count:
                raise ValueError("feature_count does not match feature comparison list")
            factor_summary[specialist] = {
                "feature_count": feature_count,
                "valid_in_both": valid_count,
                "changed_valid_values": changed_count,
                "status_transitions": transition_count,
                "valid_fraction": valid_count / feature_count,
                "changed_fraction_of_valid": (
                    changed_count / valid_count if valid_count else None
                ),
                "status_transition_fraction": transition_count / feature_count,
            }
        factors[factor] = factor_summary

    return {
        "schema_version": "1.0.0",
        "factor_count": len(factors),
        "factors": factors,
        "fusion_performed": False,
        "interpretation": (
            "Descriptive per-factor/per-specialist evidence coverage, value-change "
            "and status-transition rates. Feature units are not pooled; no "
            "cross-specialist correlation, perceptual sensitivity or correctness is inferred."
        ),
    }


def run_matched_counterfactual(reference_config, variant_config, changed_parameter: str,
                               split: str = "diagnostic",
                               bass_bridge_path=None, tonal_bridge_path=None) -> dict:
    """Render and compare configs differing in exactly one declared field."""
    left_config, right_config = asdict(reference_config), asdict(variant_config)
    changed = [key for key in left_config if left_config[key] != right_config[key]]
    if changed != [changed_parameter]:
        raise ValueError("configs must differ in exactly the declared changed_parameter")
    if reference_config.seed != variant_config.seed:
        raise ValueError("matched configs must use the same seed")
    common = {
        "split": split,
        "bass_bridge_path": bass_bridge_path,
        "tonal_bridge_path": tonal_bridge_path,
    }
    reference = run_shared_scene(seed=reference_config.seed,
                                 scene_config=reference_config, **common)
    variant = run_shared_scene(seed=variant_config.seed,
                               scene_config=variant_config, **common)
    return compare_scene_evidence(reference, variant, changed_parameter)

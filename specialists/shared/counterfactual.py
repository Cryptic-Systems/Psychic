""""Matched-scene counterfactual diagnostics without evidence fusion.

Each pair changes exactly one declared renderer parameter. Specialist evidence
is compared by namespaced feature and status; deltas are diagnostics, not labels
or claims that a particular specialist ought to respond.
"""
from __future__ import annotations

import math
import statistics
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
    """Summarize repeated matched pairs without pooling unlike feature units.

    For each factor/specialist/feature, report median delta, median absolute
    deviation, and sign consistency over valid matched observations. These are
    descriptive repeatability diagnostics, not inferential statistics.
    """
    if not isinstance(results, list) or not results:
        raise ValueError("results must be a non-empty list of counterfactual comparisons")

    grouped = {}
    for result in results:
        if not isinstance(result, dict) or result.get("fusion_performed") is not False:
            raise ValueError("every matrix result must be a no-fusion comparison")
        factor = result.get("changed_parameter")
        specialists = result.get("specialists")
        if not isinstance(factor, str) or not factor or not isinstance(specialists, dict):
            raise ValueError("matrix result is missing factor or specialist summaries")
        factor_group = grouped.setdefault(factor, [])
        factor_group.append(result)

    factors = {}
    for factor, replicates in grouped.items():
        replicate_seeds = [item.get("seed") for item in replicates]
        if any(not isinstance(seed, int) or isinstance(seed, bool) for seed in replicate_seeds):
            raise ValueError(f"{factor} replicate is missing an integer seed")
        if len(set(replicate_seeds)) != len(replicate_seeds):
            raise ValueError(f"{factor} contains duplicate replicate seeds")
        expected_specialists = set(replicates[0]["specialists"])
        if not expected_specialists:
            raise ValueError(f"{factor} has no participating specialists")
        factor_summary = {}
        for result in replicates:
            if set(result["specialists"]) != expected_specialists:
                raise ValueError(f"specialist participation changed across {factor} replicates")
        for specialist in sorted(expected_specialists):
            per_replicate = []
            expected_names = None
            for result in replicates:
                summary = result["specialists"][specialist]
                features = summary.get("features")
                if not isinstance(features, list) or not features:
                    raise ValueError(f"{factor}/{specialist} has no feature comparisons")
                if summary.get("feature_count") != len(features):
                    raise ValueError("feature_count does not match feature comparison list")
                feature_map = {item.get("name"): item for item in features}
                if None in feature_map or len(feature_map) != len(features):
                    raise ValueError("feature names must be present and unique")
                names = set(feature_map)
                if expected_names is None:
                    expected_names = names
                elif names != expected_names:
                    raise ValueError(f"feature set changed across {factor}/{specialist} replicates")
                # Validate cached per-specialist aggregates against the actual
                # feature rows before using the matrix. This prevents stale or
                # hand-edited summary counters from silently biasing coverage.
                expected_valid = 0
                expected_changed = 0
                expected_transitions = 0
                for feature in feature_map.values():
                    ref_status = feature.get("reference_status")
                    var_status = feature.get("variant_status")
                    allowed_statuses = {
                        "valid", "insufficient_support", "not_observable",
                        "invalid", "abstained",
                    }
                    if ref_status not in allowed_statuses or var_status not in allowed_statuses:
                        raise ValueError("feature comparison contains an unknown evidence status")
                    both_valid = ref_status == "valid" and var_status == "valid"
                    delta = feature.get("delta")
                    if both_valid:
                        if delta is None or not _finite(delta):
                            raise ValueError("valid matched evidence must have a finite delta")
                        expected_valid += 1
                        expected_changed += int(delta != 0)
                    elif delta is not None:
                        raise ValueError("non-valid matched evidence must not carry a numeric delta")
                    expected_transitions += int(ref_status != var_status)
                expected_counts = {
                    "valid_in_both": expected_valid,
                    "changed_valid_values": expected_changed,
                    "status_transitions": expected_transitions,
                }
                for field, expected in expected_counts.items():
                    if summary.get(field) != expected:
                        raise ValueError(
                            f"{factor}/{specialist} {field} does not match feature rows"
                        )
                per_replicate.append(feature_map)

            feature_summaries = []
            for name in sorted(expected_names):
                deltas = []
                transitions = 0
                transition_pairs = {}
                for feature_map in per_replicate:
                    feature = feature_map[name]
                    reference_status = feature.get("reference_status")
                    variant_status = feature.get("variant_status")
                    allowed_statuses = {
                        "valid", "insufficient_support", "not_observable",
                        "invalid", "abstained",
                    }
                    if reference_status not in allowed_statuses or variant_status not in allowed_statuses:
                        raise ValueError("feature comparison contains an unknown evidence status")
                    delta = feature.get("delta")
                    both_valid = reference_status == "valid" and variant_status == "valid"
                    if both_valid:
                        if delta is None or not _finite(delta):
                            raise ValueError("valid matched evidence must have a finite delta")
                        deltas.append(float(delta))
                    elif delta is not None:
                        raise ValueError("non-valid matched evidence must not carry a numeric delta")
                    if reference_status != variant_status:
                        transitions += 1
                        pair = f"{reference_status}->{variant_status}"
                        transition_pairs[pair] = transition_pairs.get(pair, 0) + 1
                median_delta = None
                mad = None
                sign_consistency = None
                median_absolute_delta = None
                max_absolute_delta = None
                if deltas:
                    median_delta = statistics.median(deltas)
                    mad = statistics.median(abs(value - median_delta) for value in deltas)
                    absolute_deltas = [abs(value) for value in deltas]
                    median_absolute_delta = statistics.median(absolute_deltas)
                    max_absolute_delta = max(absolute_deltas)
                    if any(value != 0 for value in deltas):
                        sign_consistency = max(
                            sum(value > 0 for value in deltas),
                            sum(value < 0 for value in deltas),
                        ) / len([value for value in deltas if value != 0])
                feature_summaries.append({
                    "name": name,
                    "valid_in_both_replicates": len(deltas),
                    "changed_valid_replicates": sum(value != 0 for value in deltas),
                    "status_transitions": transitions,
                    "status_transition_counts": transition_pairs,
                    "median_delta": median_delta,
                    "median_absolute_deviation": mad,
                    "median_absolute_delta": median_absolute_delta,
                    "max_absolute_delta": max_absolute_delta,
                    "zero_delta_replicates": sum(value == 0 for value in deltas),
                    "nonzero_direction_consistency": sign_consistency,
                })

            total_features = len(expected_names) * len(replicates)
            valid_total = sum(item["valid_in_both_replicates"] for item in feature_summaries)
            changed_total = sum(item["changed_valid_replicates"] for item in feature_summaries)
            transition_total = sum(item["status_transitions"] for item in feature_summaries)
            factor_summary[specialist] = {
                "replicate_count": len(replicates),
                "replicate_seeds": sorted(replicate_seeds),
                "feature_count_per_replicate": len(expected_names),
                "valid_in_both": valid_total,
                "changed_valid_values": changed_total,
                "status_transitions": transition_total,
                "valid_fraction": valid_total / total_features,
                "changed_fraction_of_valid": changed_total / valid_total if valid_total else None,
                "status_transition_fraction": transition_total / total_features,
                "features": feature_summaries,
            }
        factors[factor] = factor_summary

    return {
        "schema_version": "1.1.0",
        "factor_count": len(factors),
        "factors": factors,
        "fusion_performed": False,
        "interpretation": (
            "Repeated-seed descriptive feature-level median deltas, median absolute "
            "deviation, median/max absolute delta magnitudes, zero-delta counts, "
            "nonzero direction consistency, coverage and status transitions. "
            "Units are never pooled; no statistical significance, perceptual sensitivity, "
            "causal truth or cross-specialist agreement is inferred."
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
    comparison = compare_scene_evidence(reference, variant, changed_parameter)
    comparison["seed"] = reference_config.seed
    return comparison

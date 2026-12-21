"""Evaluate a frozen flat-envelope movement estimator on paired envelope variants.

The model is fitted only on flat-profile training scenes. Test scenes are unseen
base renders, each evaluated as flat, front-decay, and late-ramp variants.
Per-scene predictions are never retained in the aggregate report. Audio is
runtime-local and ephemeral. This is synthetic construction-setting evidence,
not perceptual validation or calibrated confidence.
"""
from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path

try:
    from .generator import SceneConfig, render_scene
    from .envelope_counterfactual import PROFILES, apply_envelope_counterfactual
    from .feature_extraction import extract_audio_features, FEATURE_SCHEMA_VERSION
    from .measurement_quality import summarize_measurement_quality
    from .dsp_measurements import measure_stereo
    from .tiered_training import (
        _fit_weighted_ridge, silver_proxy_targets, SILVER_WEIGHT,
    )
    from .baseline_training import _fit_transform, _vector, _metrics
except ImportError:
    from generator import SceneConfig, render_scene
    from envelope_counterfactual import PROFILES, apply_envelope_counterfactual
    from feature_extraction import extract_audio_features, FEATURE_SCHEMA_VERSION
    from measurement_quality import summarize_measurement_quality
    from dsp_measurements import measure_stereo
    from tiered_training import (
        _fit_weighted_ridge, silver_proxy_targets, SILVER_WEIGHT,
    )
    from baseline_training import _fit_transform, _vector, _metrics

TARGET = "movement_extent_setting"
KINDS = ("harmonic", "noise", "percussive")


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    return ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2


def _scene_config(kind: str, seed: int, movement: float) -> SceneConfig:
    return SceneConfig(
        seed=seed, source_seed=seed, sample_rate=12000, duration_s=2.0,
        source_count=1, placement_pan=0.0, movement_extent=movement,
        movement_cycles=1.0, stereo_width=0.0, reverb_decay_s=0.0,
        source_level_db=-6.0, source_kinds=(kind,),
    )


def _make_training_row(scene_id: str, split: str, features: dict,
                       movement: float) -> dict:
    targets = {TARGET: {"value": movement}}
    return {
        "scene_id": scene_id,
        "split": split,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "features": features,
        "strata": {},
        "gold_targets": {
            TARGET: {
                "value": movement, "tier": "gold",
                "origin": "synthetic_construction", "confidence": 1.0,
            }
        },
        "silver_targets": ({
            TARGET: {
                "value": silver_proxy_targets(features)[TARGET],
                "tier": "silver", "origin": "dsp_proxy", "confidence": 0.5,
            }
        } if split == "train" else {}),
        "targets": targets,
    }


def run_paired_estimator_audit(output_dir: str | Path,
                               scenes_per_kind: int = 30,
                               seed: int = 61027) -> dict:
    if not isinstance(scenes_per_kind, int) or scenes_per_kind < 8:
        raise ValueError("scenes_per_kind must be an integer >= 8")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    train_rows: list[dict] = []
    paired_test: dict[str, list[dict]] = {kind: [] for kind in KINDS}
    split_counts = {"train": 0, "validation": 0, "test": 0}

    n_train = int(scenes_per_kind * 0.6)
    n_validation = int(scenes_per_kind * 0.2)
    # Remaining scenes form the untouched paired test partition.
    for kind_index, kind in enumerate(KINDS):
        for index in range(scenes_per_kind):
            scene_seed = seed + kind_index * 1_000_000 + index
            movement = round(rng.uniform(0.04, 0.22), 6)
            split = ("train" if index < n_train else
                     "validation" if index < n_train + n_validation else "test")
            scene_id = f"{kind}-{index:04d}"
            base = root / f"{scene_id}-base.wav"
            render_scene(_scene_config(kind, scene_seed, movement), base)
            profile_features = {}
            profile_quality = {}
            profile_abstentions = {}
            for profile in PROFILES:
                path = root / f"{scene_id}-{profile}.wav"
                apply_envelope_counterfactual(base, path, profile)
                measured = measure_stereo(path)
                profile_quality[profile] = summarize_measurement_quality(measured)
                try:
                    profile_features[profile] = extract_audio_features(path)["features"]
                    profile_abstentions[profile] = False
                except ValueError as exc:
                    if "fewer than three valid-energy windows" not in str(exc):
                        raise
                    profile_features[profile] = None
                    profile_abstentions[profile] = True

            split_counts[split] += 1
            if split in {"train", "validation"}:
                # Training and validation contain flat-profile features only.
                train_rows.append(_make_training_row(
                    scene_id, split, profile_features["flat"], movement
                ))
            else:
                paired_test[kind].append({
                    "scene_id": scene_id,
                    "movement": movement,
                    "features": profile_features,
                    "quality": profile_quality,
                    "abstentions": profile_abstentions,
                })

    train = [row for row in train_rows if row["split"] == "train"]
    validation = [row for row in train_rows if row["split"] == "validation"]
    if len(train) < 2 or len(validation) < 2 or sum(map(len, paired_test.values())) < 2:
        raise ValueError("insufficient train, validation, or paired test scenes")

    # Feature normalization and weights are frozen from flat training data.
    transform = _fit_transform(train)
    weights = _fit_weighted_ridge(train, TARGET, transform)
    train_mean = sum(row["gold_targets"][TARGET]["value"] for row in train) / len(train)

    by_profile: dict[str, list[dict]] = {profile: [] for profile in PROFILES}
    by_kind: dict[str, dict[str, list[dict]]] = {
        kind: {profile: [] for profile in PROFILES} for kind in KINDS
    }
    paired_deltas: dict[str, list[float]] = {
        profile: [] for profile in PROFILES if profile != "flat"
    }
    support_by_profile = {profile: [] for profile in PROFILES}

    for kind in KINDS:
        for scene in paired_test[kind]:
            scene_results = {}
            for profile in PROFILES:
                features = scene["features"][profile]
                quality = scene["quality"][profile]
                support_by_profile[profile].append(quality["valid_window_fraction"])
                if features is None or not quality["trajectory_summary_supported"]:
                    result = {
                        "abstained": True, "absolute_error": None,
                        "signed_error": None, "prediction": None,
                    }
                else:
                    row = {"features": features}
                    vector = _vector(row, transform)
                    prediction = sum(a * b for a, b in zip(vector, weights))
                    error = prediction - scene["movement"]
                    result = {
                        "abstained": False,
                        "absolute_error": abs(error),
                        "signed_error": error,
                        "prediction": prediction,
                    }
                    by_profile[profile].append({
                        "actual": scene["movement"], "predicted": prediction,
                    })
                    by_kind[kind][profile].append({
                        "actual": scene["movement"], "predicted": prediction,
                    })
                scene_results[profile] = result

            flat_result = scene_results["flat"]
            for profile in paired_deltas:
                changed = scene_results[profile]
                if not flat_result["abstained"] and not changed["abstained"]:
                    paired_deltas[profile].append(
                        changed["absolute_error"] - flat_result["absolute_error"]
                    )

    def summarize(results: list[dict]) -> dict:
        if not results:
            return {"scored_count": 0, "mae": None, "rmse": None, "r2": None}
        actual = [row["actual"] for row in results]
        predicted = [row["predicted"] for row in results]
        return _metrics(actual, predicted)

    profile_reports = {}
    for profile in PROFILES:
        total_test = sum(len(rows) for rows in paired_test.values())
        scored = len(by_profile[profile])
        profile_reports[profile] = {
            "test_scene_count": total_test,
            "scored_count": scored,
            "abstention_count": total_test - scored,
            "abstention_fraction": (total_test - scored) / total_test,
            "movement_metrics": summarize(by_profile[profile]),
            "median_valid_window_fraction": _median(support_by_profile[profile]),
            "by_source_kind": {
                kind: {
                    "test_scene_count": len(paired_test[kind]),
                    "scored_count": len(by_kind[kind][profile]),
                    "abstention_count": len(paired_test[kind]) - len(by_kind[kind][profile]),
                    "movement_metrics": summarize(by_kind[kind][profile]),
                } for kind in KINDS
            },
        }

    paired_report = {}
    for profile, deltas in paired_deltas.items():
        paired_report[profile] = {
            "paired_scene_count": len(deltas),
            "median_absolute_error_delta_vs_flat": _median(deltas),
            "mean_absolute_error_delta_vs_flat": (
                sum(deltas) / len(deltas) if deltas else None
            ),
            "scenes_with_higher_error_than_flat": sum(delta > 0 for delta in deltas),
            "scenes_with_lower_error_than_flat": sum(delta < 0 for delta in deltas),
            "scenes_with_equal_error_to_flat": sum(delta == 0 for delta in deltas),
        }

    return {
        "schema_version": 1,
        "experiment": "frozen_flat_envelope_movement_estimator_paired_test",
        "seed": seed,
        "scenes_per_source_kind": scenes_per_kind,
        "split_policy": {
            "per_source_kind": {
                "train": n_train,
                "validation": n_validation,
                "test": scenes_per_kind - n_train - n_validation,
            },
            "feature_profile_for_train_validation": "flat_only",
            "test": "unseen base scenes; each tested as paired flat/front_decay/late_ramp variants",
        },
        "split_scene_counts_total": split_counts,
        "model": "confidence_weighted_standardized_ridge",
        "target": TARGET,
        "silver_weight_multiplier": SILVER_WEIGHT,
        "training": {
            "flat_scene_count": len(train),
            "validation_flat_scene_count": len(validation),
            "human_gold_present": False,
            "silver_used_for_training_only": True,
        },
        "profile_metrics": profile_reports,
        "paired_absolute_error_deltas": paired_report,
        "interpretation_limits": [
            "synthetic renderer-setting recovery only",
            "no human perceptual validation or real-recording claim",
            "no quality thresholds or calibrated confidence",
            "paired test variants are not independent samples",
            "abstentions are reported and are not scored as zero error",
        ],
        "audio_retention": "runtime-only; aggregate report only",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--scenes-per-kind", type=int, default=30)
    parser.add_argument("--seed", type=int, default=61027)
    parser.add_argument("--report", required=True)
    args = parser.parse_args(argv)
    report = run_paired_estimator_audit(args.output_dir, args.scenes_per_kind, args.seed)
    destination = Path(args.report)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

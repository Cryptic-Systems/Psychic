"""Frozen single-source movement baseline stress-tested on mixtures.

Predictions on mixtures are diagnostics only. Construction movement is reported
per source; a scalar target is scored only when all sources share one extent.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import tempfile
from pathlib import Path

try:
    from .parameter_sweep import build_parameter_sweep
    from .feature_extraction import extract_feature_dataset
    from .tiered_training import build_tiered_rows, _fit_weighted_ridge
    from .baseline_training import _fit_transform, _vector
    from .generator import SceneConfig, render_scene
except ImportError:
    from parameter_sweep import build_parameter_sweep
    from feature_extraction import extract_feature_dataset
    from tiered_training import build_tiered_rows, _fit_weighted_ridge
    from baseline_training import _fit_transform, _vector
    from generator import SceneConfig, render_scene


CASES = {
    "colocated_static": ((0.0, 0.0), (0.0, 0.0), 0.0, True),
    "separated_static": ((-0.45, 0.45), (0.0, 0.0), 0.0, True),
    "separated_one_mover": ((-0.25, 0.25), (0.15, 0.0), 0.0, False),
    "separated_two_equal_movers": ((-0.25, 0.25), (0.15, 0.15), 0.0, True),
}


def _metrics(actual: list[float], predicted: list[float]) -> dict:
    errors = [p - y for y, p in zip(actual, predicted)]
    return {
        "n": len(actual),
        "mae": statistics.mean(abs(x) for x in errors),
        "mean_signed_error": statistics.mean(errors),
    }


def run_audit(output_dir: str | Path, seeds: int = 8,
              train_count: int = 180, validation_count: int = 40,
              test_count: int = 40, seed_offset: int = 0) -> dict:
    if not isinstance(seeds, int) or not 2 <= seeds <= 100:
        raise ValueError("seeds must be an integer in [2, 100]")
    if min(train_count, validation_count, test_count) < 2:
        raise ValueError("each training split must contain at least two scenes")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="psychic-spatial-mixture-") as tmp:
        work = Path(tmp)
        manifest_dir = work / "single_source"
        records, _ = build_parameter_sweep(
            manifest_dir, {"train": train_count, "validation": validation_count,
                           "test": test_count}, render=True, seed_offset=seed_offset)
        features_path = work / "single_source_features.jsonl"
        extract_feature_dataset(manifest_dir / "manifest.jsonl", manifest_dir,
                                features_path)
        rows = build_tiered_rows(features_path)
        train = [row for row in rows if row["split"] == "train"]
        transform = _fit_transform(train)
        weights = _fit_weighted_ridge(train, "movement_extent_setting", transform)

        observed = {name: [] for name in CASES}
        for seed in range(seeds):
            for name, (pans, extents, width, scalar_truth_valid) in CASES.items():
                wav = work / f"{name}-{seed:03d}.wav"
                config = SceneConfig(
                    seed=81000 + seed,
                    source_seed=91000 + seed,
                    sample_rate=12000,
                    duration_s=2.0,
                    source_count=2,
                    placement_pan=0.0,
                    movement_extent=0.0,
                    movement_cycles=1.0,
                    stereo_width=width,
                    source_level_db=-6.0,
                    source_kinds=("harmonic", "noise"),
                    source_pan_offsets=pans,
                    source_movement_extents=extents,
                )
                render_scene(config, wav)
                extracted = __import__(
                    "feature_extraction" if __package__ in (None, "") else
                    f"{__package__}.feature_extraction", fromlist=["extract_audio_features"]
                ).extract_audio_features(wav)
                row = {"features": extracted["features"]}
                prediction = sum(a * b for a, b in zip(
                    _vector(row, transform), weights))
                if not math.isfinite(prediction):
                    raise ValueError("non-finite frozen-estimator prediction")
                observed[name].append({
                    "prediction": prediction,
                    "valid_scalar_construction_target": scalar_truth_valid,
                    "construction_movement_extents": list(extents),
                    "construction_source_pan_offsets": list(pans),
                })

    groups = {}
    for name, rows_for_case in observed.items():
        predictions = [row["prediction"] for row in rows_for_case]
        extents = rows_for_case[0]["construction_movement_extents"]
        scalar_valid = rows_for_case[0]["valid_scalar_construction_target"]
        group = {
            "scene_count": len(rows_for_case),
            "mean_frozen_prediction": statistics.mean(predictions),
            "prediction_population_stddev": statistics.pstdev(predictions),
            "prediction_min": min(predictions),
            "prediction_max": max(predictions),
            "construction_source_movement_extents": extents,
            "construction_source_pan_offsets": rows_for_case[0]["construction_source_pan_offsets"],
            "scalar_movement_target_is_semantically_unambiguous": scalar_valid,
            "evaluation": "construction-setting diagnostic only; not perceived movement",
        }
        if scalar_valid:
            actual = [statistics.mean(extents)] * len(predictions)
            group["construction_setting_comparison"] = _metrics(actual, predictions)
        else:
            group["construction_setting_comparison"] = None
            group["abstention_note"] = (
                "sources have different movement extents; no single scalar mixture target "
                "is defined, so predictions are not scored"
            )
        groups[name] = group

    return {
        "schema_version": 1,
        "experiment": "frozen_single_source_movement_estimator_on_multisource_counterfactuals",
        "training": {
            "source_count": 1,
            "train_scenes": train_count,
            "validation_scenes": validation_count,
            "test_scenes": test_count,
            "seed_offset": seed_offset,
            "features_are_audio_only": True,
            "mixture_scenes_used_for_fitting": False,
        },
        "evaluation": {
            "mixture_scenes_per_case": seeds,
            "case_count": len(CASES),
            "mixture_scenes_used_for_fitting_or_model_selection": False,
            "source_count_metadata_used_as_feature": False,
            "construction_truth_used_as_feature": False,
            "human_gold_present": False,
            "scope": "synthetic construction-setting stress test only; not perceptual movement or real-recording validation",
        },
        "groups": groups,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--seeds", type=int, default=8)
    parser.add_argument("--train", type=int, default=180)
    parser.add_argument("--validation", type=int, default=40)
    parser.add_argument("--test", type=int, default=40)
    parser.add_argument("--seed-offset", type=int, default=0)
    args = parser.parse_args(argv)
    report = run_audit(args.output_dir, args.seeds, args.train, args.validation,
                       args.test, args.seed_offset)
    output = Path(args.report)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                      encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

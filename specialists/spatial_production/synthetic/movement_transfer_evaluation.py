"""Evaluate a frozen movement calibration on a separate mixed-condition dataset.

The calibration parameters and selected feature are loaded from the controlled
isolation experiment. No fitting, feature selection, or threshold tuning occurs
on the external dataset. This is a distribution-shift diagnostic, not a
perceptual movement estimator.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from .feature_extraction import FEATURE_SCHEMA_VERSION
    from .tiered_training import build_tiered_rows, _metrics
except ImportError:
    from feature_extraction import FEATURE_SCHEMA_VERSION
    from tiered_training import build_tiered_rows, _metrics


def evaluate_frozen_calibration(
    calibration_path: str | Path,
    features_path: str | Path,
    output_path: str | Path,
) -> dict:
    calibration = json.loads(Path(calibration_path).read_text(encoding="utf-8"))
    if calibration.get("experiment") != "spatial_movement_univariate_calibration":
        raise ValueError("unsupported calibration report")
    if calibration.get("feature_schema_version") != FEATURE_SCHEMA_VERSION:
        raise ValueError("calibration feature schema mismatch")
    feature = calibration.get("selected_feature")
    parameters = calibration.get("selected_parameters", {})
    if not isinstance(feature, str) or not parameters:
        raise ValueError("calibration report is missing its selected model")
    slope = float(parameters["slope"])
    intercept = float(parameters["intercept"])

    rows = build_tiered_rows(features_path)
    if not rows:
        raise ValueError("external feature dataset is empty")
    if any(row["feature_schema_version"] != FEATURE_SCHEMA_VERSION for row in rows):
        raise ValueError("unsupported external feature schema")
    if any(feature not in row["features"] for row in rows):
        raise ValueError(f"external dataset is missing selected feature: {feature}")

    split_results = {}
    for split in ("train", "validation", "test"):
        partition = [row for row in rows if row["split"] == split]
        if not partition:
            continue
        actual = [row["gold_targets"]["movement_extent_setting"]["value"]
                  for row in partition]
        predicted = [slope * float(row["features"][feature]) + intercept
                     for row in partition]
        split_results[split] = _metrics(actual, predicted)

    result = {
        "experiment": "spatial_movement_frozen_calibration_mixed_condition_transfer",
        "version": 1,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "source_calibration_experiment": calibration["experiment"],
        "selected_feature": feature,
        "frozen_parameters": {"slope": slope, "intercept": intercept},
        "evaluation_policy": (
            "load feature and parameters selected in controlled isolation; "
            "evaluate unchanged on every external split; no fitting or selection "
            "using external data"
        ),
        "external_dataset": "mixed_condition_movement_region_holdout",
        "split_metrics": split_results,
        "split_counts": {
            split: sum(row["split"] == split for row in rows)
            for split in ("train", "validation", "test")
        },
        "human_gold_present": False,
        "scope": (
            "frozen synthetic renderer-setting transfer under mixed source and "
            "spatial conditions; not human movement perception or real-recording "
            "generalization"
        ),
    }
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n",
                   encoding="utf-8")
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calibration", required=True)
    parser.add_argument("--features", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    print(json.dumps(evaluate_frozen_calibration(
        args.calibration, args.features, args.output
    ), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

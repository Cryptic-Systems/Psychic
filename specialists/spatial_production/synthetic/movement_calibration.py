"""Training-only one-feature calibration for controlled movement extrapolation.

Candidate choice is made on validation MAE; the test partition is evaluated
only after the feature is selected. This is renderer-setting research, not a
perceptual movement estimator.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from .feature_extraction import FEATURE_SCHEMA_VERSION
    from .tiered_training import (
        _fit_weighted_ridge, build_tiered_rows, _metrics,
    )
    from .baseline_training import _fit_transform, _vector
except ImportError:
    from feature_extraction import FEATURE_SCHEMA_VERSION
    from tiered_training import _fit_weighted_ridge, build_tiered_rows, _metrics
    from baseline_training import _fit_transform, _vector

TARGET = "movement_extent_setting"
CANDIDATE_FEATURES = (
    "pan_position_p90_p10_range",
    "pan_position_std",
    "pan_total_variation",
)


def _fit_univariate(rows: list[dict], feature: str) -> tuple[float, float]:
    pairs = [(float(row["features"][feature]),
              float(row["gold_targets"][TARGET]["value"])) for row in rows]
    mean_x = sum(x for x, _ in pairs) / len(pairs)
    mean_y = sum(y for _, y in pairs) / len(pairs)
    variance = sum((x - mean_x) ** 2 for x, _ in pairs)
    if variance <= 1e-15:
        raise ValueError(f"training feature {feature} has no variation")
    slope = sum((x - mean_x) * (y - mean_y) for x, y in pairs) / variance
    return slope, mean_y - slope * mean_x


def _predict(rows: list[dict], feature: str, slope: float, intercept: float) -> list[float]:
    return [slope * float(row["features"][feature]) + intercept for row in rows]


def run_movement_calibration(
    features_path: str | Path,
    output_path: str | Path,
    dataset_condition: str = "controlled_movement_isolation",
) -> dict:
    if not dataset_condition or not isinstance(dataset_condition, str):
        raise ValueError("dataset_condition must be a non-empty string")
    rows = build_tiered_rows(features_path)
    train = [row for row in rows if row["split"] == "train"]
    validation = [row for row in rows if row["split"] == "validation"]
    test = [row for row in rows if row["split"] == "test"]
    if min(len(train), len(validation), len(test)) < 2:
        raise ValueError("train, validation, and test each need at least two scenes")
    if any(row["feature_schema_version"] != FEATURE_SCHEMA_VERSION for row in rows):
        raise ValueError("unsupported feature schema")

    candidates = []
    for feature in CANDIDATE_FEATURES:
        slope, intercept = _fit_univariate(train, feature)
        actual = [row["gold_targets"][TARGET]["value"] for row in validation]
        predicted = _predict(validation, feature, slope, intercept)
        candidates.append({
            "feature": feature,
            "slope": slope,
            "intercept": intercept,
            "validation_metrics": _metrics(actual, predicted),
        })
    selected = min(candidates, key=lambda item: item["validation_metrics"]["mae"])
    selected_feature = selected["feature"]
    test_actual = [row["gold_targets"][TARGET]["value"] for row in test]
    test_predicted = _predict(test, selected_feature, selected["slope"], selected["intercept"])

    transform = _fit_transform(train)
    ridge_weights = _fit_weighted_ridge(train, TARGET, transform)
    ridge_test_predicted = [
        sum(a * b for a, b in zip(_vector(row, transform), ridge_weights))
        for row in test
    ]
    ridge_validation_predicted = [
        sum(a * b for a, b in zip(_vector(row, transform), ridge_weights))
        for row in validation
    ]
    validation_actual = [row["gold_targets"][TARGET]["value"] for row in validation]

    result = {
        "experiment": "spatial_movement_univariate_calibration",
        "version": 1,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "target": TARGET,
        "dataset_condition": dataset_condition,
        "candidate_features": list(CANDIDATE_FEATURES),
        "selection_policy": (
            "fit each one-feature affine calibration on train; select lowest "
            "validation MAE; evaluate selected candidate once on untouched test"
        ),
        "selected_feature": selected_feature,
        "selected_parameters": {
            "slope": selected["slope"],
            "intercept": selected["intercept"],
        },
        "candidate_validation_metrics": candidates,
        "selected_candidate": {
            "validation": selected["validation_metrics"],
            "test": _metrics(test_actual, test_predicted),
        },
        "tiered_ridge_comparator": {
            "validation": _metrics(validation_actual, ridge_validation_predicted),
            "test": _metrics(test_actual, ridge_test_predicted),
        },
        "split_counts": {
            "train": len(train), "validation": len(validation), "test": len(test),
        },
        "human_gold_present": False,
        "scope": (
            "synthetic renderer-setting extrapolation under " + dataset_condition
            + "; not human movement perception or real-recording generalization"
        ),
    }
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--dataset-condition", default="controlled_movement_isolation")
    args = parser.parse_args(argv)
    print(json.dumps(run_movement_calibration(
        args.features, args.output, args.dataset_condition
    ), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

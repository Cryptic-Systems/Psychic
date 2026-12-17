"""Fit and evaluate a small synthetic-setting ridge baseline.

Only audio-derived features enter the model. Renderer targets are separate
supervision metadata. This is not a perceptual model or a production artifact.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

try:
    from .feature_extraction import FEATURE_NAMES, FEATURE_SCHEMA_VERSION
except ImportError:
    from feature_extraction import FEATURE_NAMES, FEATURE_SCHEMA_VERSION

TARGET_NAMES = (
    "base_pan_setting",
    "movement_extent_setting",
    "stereo_width_transform_setting",
)
RIDGE_LAMBDA = 1.0


def _read_rows(path: str | Path) -> list[dict]:
    with Path(path).open("r", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def _solve(matrix: list[list[float]], vector: list[float]) -> list[float]:
    """Gauss-Jordan solve with partial pivoting for a small dense system."""
    n = len(vector)
    augmented = [list(matrix[i]) + [vector[i]] for i in range(n)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda row: abs(augmented[row][col]))
        if abs(augmented[pivot][col]) < 1e-12:
            raise ValueError("singular ridge system")
        augmented[col], augmented[pivot] = augmented[pivot], augmented[col]
        scale = augmented[col][col]
        augmented[col] = [x / scale for x in augmented[col]]
        for row in range(n):
            if row == col:
                continue
            factor = augmented[row][col]
            if factor:
                augmented[row] = [
                    a - factor * b for a, b in zip(augmented[row], augmented[col])
                ]
    return [augmented[i][-1] for i in range(n)]


def _fit_transform(train_rows: list[dict]):
    columns = []
    for name in FEATURE_NAMES:
        observed = [row["features"][name] for row in train_rows
                    if row["features"][name] is not None]
        mean = sum(observed) / len(observed) if observed else 0.0
        variance = (sum((x - mean) ** 2 for x in observed) / len(observed)
                    if observed else 0.0)
        scale = math.sqrt(variance) if variance > 1e-12 else 1.0
        columns.append((mean, scale))
    return columns


def _vector(row: dict, transform) -> list[float]:
    values = []
    for name, (mean, scale) in zip(FEATURE_NAMES, transform):
        value = row["features"][name]
        value = mean if value is None else float(value)
        values.append((value - mean) / scale)
    return [1.0] + values


def _fit_ridge(train_rows: list[dict], target_name: str, transform) -> list[float]:
    width = len(FEATURE_NAMES) + 1
    gram = [[0.0] * width for _ in range(width)]
    rhs = [0.0] * width
    for row in train_rows:
        x = _vector(row, transform)
        y = float(row["targets"][target_name]["value"])
        for i in range(width):
            rhs[i] += x[i] * y
            for j in range(width):
                gram[i][j] += x[i] * x[j]
    for i in range(1, width):
        gram[i][i] += RIDGE_LAMBDA
    return _solve(gram, rhs)


def _predict(row: dict, transform, weights) -> float:
    x = _vector(row, transform)
    return sum(a * b for a, b in zip(x, weights))


def _target_summary(values: list[float]) -> dict:
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / len(values)
    return {
        "n": len(values),
        "min": min(values),
        "max": max(values),
        "mean": mean,
        "std": math.sqrt(variance),
    }


def _pearson(left: list[float], right: list[float]):
    if len(left) != len(right) or len(left) < 2:
        return None
    left_mean = sum(left) / len(left)
    right_mean = sum(right) / len(right)
    left_centered = [value - left_mean for value in left]
    right_centered = [value - right_mean for value in right]
    left_ss = sum(value * value for value in left_centered)
    right_ss = sum(value * value for value in right_centered)
    denominator = math.sqrt(left_ss * right_ss)
    if denominator < 1e-12:
        return None
    return sum(a * b for a, b in zip(left_centered, right_centered)) / denominator


def _feature_target_correlations(rows: list[dict], target_name: str) -> dict:
    target_values = [float(row["targets"][target_name]["value"]) for row in rows]
    result = {}
    for feature_name in FEATURE_NAMES:
        pairs = [
            (float(row["features"][feature_name]), target)
            for row, target in zip(rows, target_values)
            if row["features"][feature_name] is not None
        ]
        result[feature_name] = _pearson(
            [pair[0] for pair in pairs], [pair[1] for pair in pairs]
        )
    return result


def _metrics(actual: list[float], predicted: list[float]) -> dict:
    errors = [p - y for y, p in zip(actual, predicted)]
    mae = sum(abs(e) for e in errors) / len(errors)
    rmse = math.sqrt(sum(e * e for e in errors) / len(errors))
    mean_y = sum(actual) / len(actual)
    total = sum((y - mean_y) ** 2 for y in actual)
    residual = sum(e * e for e in errors)
    return {
        "n": len(actual),
        "mae": mae,
        "rmse": rmse,
        "r2": 1.0 - residual / total if total > 1e-12 else None,
    }


def _stratified_metrics(subset: list[dict], target: str, transform, weights, train_mean: float) -> dict:
    """Report per-factor error without turning nuisance metadata into inputs."""
    fields = ("source_kind", "stereo_width_band", "movement_cycles_band", "source_level_band")
    result = {}
    for field in fields:
        groups = {}
        for row in subset:
            value = row.get("strata", {}).get(field, "unknown")
            groups.setdefault(str(value), []).append(row)
        result[field] = {}
        for value, group in sorted(groups.items()):
            actual = [float(row["targets"][target]["value"]) for row in group]
            predicted = [_predict(row, transform, weights) for row in group]
            constant = [train_mean] * len(group)
            result[field][value] = {
                "n": len(group),
                "ridge": _metrics(actual, predicted),
                "train_mean_constant": _metrics(actual, constant),
                "mae_improvement_over_constant": (
                    _metrics(actual, constant)["mae"] - _metrics(actual, predicted)["mae"]
                ),
            }
    return result


def run_baseline(features_path: str | Path, output_path: str | Path) -> dict:
    rows = _read_rows(features_path)
    if not rows:
        raise ValueError("feature dataset is empty")
    for row in rows:
        if row.get("feature_schema_version") != FEATURE_SCHEMA_VERSION:
            raise ValueError("unsupported feature schema version")
        if set(row.get("features", {})) != set(FEATURE_NAMES):
            raise ValueError("feature names do not match the declared schema")
        if set(row.get("targets", {})) != set(TARGET_NAMES):
            raise ValueError("target names do not match the declared target contract")
        if set(row["features"]).intersection(row["targets"]):
            raise ValueError("target leakage: feature and target names overlap")
        if row.get("split") not in {"train", "validation", "test"}:
            raise ValueError("unknown data split")
    train = [r for r in rows if r["split"] == "train"]
    validation = [r for r in rows if r["split"] == "validation"]
    test = [r for r in rows if r["split"] == "test"]
    if min(len(train), len(validation), len(test)) < 2:
        raise ValueError("train, validation, and test each need at least two scenes")

    transform = _fit_transform(train)
    reports = {}
    for target in TARGET_NAMES:
        weights = _fit_ridge(train, target, transform)
        reports[target] = {}
        for split_name, subset in (("validation", validation), ("test", test)):
            actual = [float(r["targets"][target]["value"]) for r in subset]
            predicted = [_predict(r, transform, weights) for r in subset]
            train_mean = sum(float(r["targets"][target]["value"]) for r in train) / len(train)
            constant = [train_mean] * len(subset)
            reports[target][split_name] = {
                "target_distribution": _target_summary(actual),
                "feature_target_pearson_r": _feature_target_correlations(subset, target),
                "ridge": _metrics(actual, predicted),
                "train_mean_constant": _metrics(actual, constant),
                "mae_improvement_over_constant": (
                    _metrics(actual, constant)["mae"] - _metrics(actual, predicted)["mae"]
                ),
                "stratified_metrics": _stratified_metrics(subset, target, transform, weights, train_mean),
            }

    result = {
        "experiment": "psychic_spatial_synthetic_setting_baseline",
        "experiment_version": "0.3.1",
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "model": "standardized_ridge_regression",
        "ridge_lambda": RIDGE_LAMBDA,
        "feature_names": list(FEATURE_NAMES),
        "target_names": list(TARGET_NAMES),
        "split_counts": {
            split: sum(r["split"] == split for r in rows)
            for split in ("train", "validation", "test")
        },
        "metrics_by_target": reports,
        "scope": "synthetic renderer-setting recovery only; not perceptual evaluation",
        "not_evaluated": [
            "human-perceived stereo width",
            "perceived placement or movement",
            "depth",
            "ambience",
            "perceptual source separation",
            "real-recording generalization",
        ],
        "audio_retention": "audio is not read or copied by this stage; retain raw audio locally only",
    }
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n",
                   encoding="utf-8")
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    print(json.dumps(run_baseline(args.features, args.output), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

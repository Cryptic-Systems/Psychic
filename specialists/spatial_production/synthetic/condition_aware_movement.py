"""Condition-aware movement-setting experiment using observable audio proxies only.

Uses main effects plus predeclared interactions between pan-trajectory proxies
and measured width/content proxies. Nuisance labels and generator settings are
audit-only and never enter the model. Validation selects ridge strength; test
is evaluated once. This is synthetic renderer-setting recovery, not perception.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

try:
    from .feature_extraction import FEATURE_NAMES, FEATURE_SCHEMA_VERSION
    from .baseline_training import _metrics, _solve
except ImportError:
    from feature_extraction import FEATURE_NAMES, FEATURE_SCHEMA_VERSION
    from baseline_training import _metrics, _solve

TARGET = "movement_extent_setting"
PAN_FEATURES = (
    "pan_position_p90_p10_range",
    "pan_position_std",
    "pan_total_variation",
)
CONDITION_FEATURES = (
    "mid_side_energy_ratio_db",
    "interchannel_correlation",
    "ild_std_db",
    "ild_range_db",
    "ild_mean_absolute_step_db",
    "ild_linear_slope_db_per_s",
    "pan_directional_consistency",
    "pan_direction_reversals",
    "pan_autocorrelation_peak",
)
RIDGE_GRID = (0.01, 0.1, 1.0, 10.0, 100.0)


def _read_rows(path: str | Path) -> list[dict]:
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()
            if line.strip()]
    if not rows:
        raise ValueError("feature dataset is empty")
    for row in rows:
        if row.get("feature_schema_version") != FEATURE_SCHEMA_VERSION:
            raise ValueError("unsupported feature schema")
        if set(row.get("features", {})) != set(FEATURE_NAMES):
            raise ValueError("feature schema mismatch")
        if TARGET not in row.get("targets", {}):
            raise ValueError("movement target missing")
        if row.get("split") not in {"train", "validation", "test"}:
            raise ValueError("invalid split")
    return rows


def _design_features(row: dict, condition_aware: bool) -> dict[str, float | None]:
    source = row["features"]
    values = {name: source[name] for name in FEATURE_NAMES}
    if condition_aware:
        # Interactions are predeclared from the ablation evidence. They let the
        # pan-excursion proxy change calibration with observable acoustic context.
        for pan_name in PAN_FEATURES:
            for context_name in CONDITION_FEATURES:
                left, right = source[pan_name], source[context_name]
                values[f"{pan_name}__x__{context_name}"] = (
                    None if left is None or right is None
                    else float(left) * float(right)
                )
    return values


def _fit_transform(rows: list[dict], condition_aware: bool):
    names = list(_design_features(rows[0], condition_aware))
    transform = []
    for name in names:
        observed = []
        for row in rows:
            value = _design_features(row, condition_aware)[name]
            if value is not None and math.isfinite(float(value)):
                observed.append(float(value))
        mean = sum(observed) / len(observed) if observed else 0.0
        variance = sum((value - mean) ** 2 for value in observed) / len(observed) if observed else 0.0
        scale = math.sqrt(variance) if variance > 1e-12 else 1.0
        transform.append((name, mean, scale))
    return transform


def _vector(row: dict, transform, condition_aware: bool) -> list[float]:
    raw = _design_features(row, condition_aware)
    result = [1.0]
    for name, mean, scale in transform:
        value = raw[name]
        value = mean if value is None else float(value)
        result.append((value - mean) / scale)
    return result


def _fit_ridge(rows: list[dict], transform, condition_aware: bool, ridge_lambda: float):
    width = len(transform) + 1
    gram = [[0.0] * width for _ in range(width)]
    rhs = [0.0] * width
    for row in rows:
        x = _vector(row, transform, condition_aware)
        y = float(row["targets"][TARGET]["value"])
        for i in range(width):
            rhs[i] += x[i] * y
            for j in range(width):
                gram[i][j] += x[i] * x[j]
    for i in range(1, width):
        gram[i][i] += ridge_lambda
    return _solve(gram, rhs)


def _predict(rows, transform, condition_aware, weights):
    return [
        sum(a * b for a, b in zip(_vector(row, transform, condition_aware), weights))
        for row in rows
    ]


def _group_metrics(rows, predicted):
    actual = [float(row["targets"][TARGET]["value"]) for row in rows]
    result = {}
    for field in ("source_kind", "stereo_width_band"):
        groups = {}
        for index, row in enumerate(rows):
            key = str(row.get("strata", {}).get(field, "unknown"))
            groups.setdefault(key, []).append(index)
        result[field] = {
            key: {
                "n": len(indices),
                "metrics": _metrics([actual[i] for i in indices],
                                    [predicted[i] for i in indices]),
            }
            for key, indices in sorted(groups.items())
        }
    return result


def _evaluate_model(train, validation, test, condition_aware):
    transform = _fit_transform(train, condition_aware)
    candidates = []
    for ridge_lambda in RIDGE_GRID:
        weights = _fit_ridge(train, transform, condition_aware, ridge_lambda)
        val_pred = _predict(validation, transform, condition_aware, weights)
        val_actual = [float(row["targets"][TARGET]["value"]) for row in validation]
        candidates.append({
            "ridge_lambda": ridge_lambda,
            "validation_metrics": _metrics(val_actual, val_pred),
            "weights": weights,
        })
    selected = min(candidates, key=lambda item: (
        item["validation_metrics"]["mae"], item["ridge_lambda"]
    ))
    test_pred = _predict(test, transform, condition_aware, selected["weights"])
    test_actual = [float(row["targets"][TARGET]["value"]) for row in test]
    return {
        "selected_ridge_lambda": selected["ridge_lambda"],
        "validation_metrics": selected["validation_metrics"],
        "test_metrics": _metrics(test_actual, test_pred),
        "test_group_metrics": _group_metrics(test, test_pred),
        "feature_count": len(transform),
        "features": [item[0] for item in transform],
    }


def run_condition_aware_movement(features_path: str | Path, output_path: str | Path) -> dict:
    rows = _read_rows(features_path)
    train = [row for row in rows if row["split"] == "train"]
    validation = [row for row in rows if row["split"] == "validation"]
    test = [row for row in rows if row["split"] == "test"]
    if min(len(train), len(validation), len(test)) < 2:
        raise ValueError("train, validation, and test each need at least two rows")
    global_model = _evaluate_model(train, validation, test, False)
    aware_model = _evaluate_model(train, validation, test, True)
    result = {
        "experiment": "spatial_condition_aware_movement_interactions",
        "version": 1,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "target": TARGET,
        "model_policy": (
            "Gold-only ridge; predeclared pan-trajectory x acoustic-context interactions; "
            "ridge strength selected by validation MAE; untouched test evaluated once"
        ),
        "condition_inputs": list(CONDITION_FEATURES),
        "pan_inputs": list(PAN_FEATURES),
        "condition_metadata_used_as_features": False,
        "generator_settings_used_as_features": False,
        "models": {
            "global_audio_feature_ridge": global_model,
            "condition_aware_interaction_ridge": aware_model,
        },
        "split_counts": {
            name: sum(row["split"] == name for row in rows)
            for name in ("train", "validation", "test")
        },
        "human_gold_present": False,
        "scope": "synthetic renderer-setting extrapolation only; no perceptual or real-recording claim",
    }
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n",
                                 encoding="utf-8")
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    print(json.dumps(run_condition_aware_movement(args.features, args.output),
                     indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

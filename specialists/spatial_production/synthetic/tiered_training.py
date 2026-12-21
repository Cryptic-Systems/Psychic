"""Gold/Silver-tier synthetic spatial baseline.

Gold means exact renderer construction truth, never human review. Silver means
explicit DSP-proxy targets and is used only as low-weight training evidence.
Validation and test are always evaluated against construction truth only.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

try:
    from .baseline_training import (
        FEATURE_NAMES, TARGET_NAMES, _fit_transform, _metrics, _solve, _vector,
    )
    from .feature_extraction import FEATURE_SCHEMA_VERSION
except ImportError:
    from baseline_training import (
        FEATURE_NAMES, TARGET_NAMES, _fit_transform, _metrics, _solve, _vector,
    )
    from feature_extraction import FEATURE_SCHEMA_VERSION

SILVER_WEIGHT = 0.20
RIDGE_LAMBDA = 1.0


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def silver_proxy_targets(features: dict) -> dict:
    """Produce deliberately weak signal proxies; never treated as ground truth."""
    ild = float(features["ild_mean_db"])
    pan = 2.0 * math.atan(10.0 ** (-ild / 20.0)) / math.pi * 2.0 - 1.0
    movement = 0.5 * float(features["pan_position_p90_p10_range"])
    width_db = float(features["mid_side_energy_ratio_db"])
    width = _clamp((width_db + 24.0) / 36.0)
    return {
        "base_pan_setting": _clamp(pan, -1.0, 1.0),
        "movement_extent_setting": _clamp(movement),
        "stereo_width_transform_setting": _clamp(width, 0.0, 0.9),
    }


def build_tiered_rows(features_path: str | Path) -> list[dict]:
    rows = []
    for line_number, raw in enumerate(Path(features_path).read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        row = json.loads(raw)
        if row.get("feature_schema_version") != FEATURE_SCHEMA_VERSION:
            raise ValueError(f"line {line_number}: unsupported feature schema")
        if set(row.get("features", {})) != set(FEATURE_NAMES):
            raise ValueError(f"line {line_number}: feature schema mismatch")
        if set(row.get("targets", {})) != set(TARGET_NAMES):
            raise ValueError(f"line {line_number}: construction targets mismatch")
        split = row.get("split")
        if split not in {"train", "validation", "test"}:
            raise ValueError(f"line {line_number}: invalid split")
        gold = {}
        for target in TARGET_NAMES:
            value = row["targets"][target].get("value")
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"line {line_number}: invalid construction target {target}")
            gold[target] = {
                "value": float(value), "tier": "gold",
                "origin": "synthetic_construction", "confidence": 1.0,
            }
        silver = {}
        if split == "train":
            for target, value in silver_proxy_targets(row["features"]).items():
                silver[target] = {
                    "value": value, "tier": "silver",
                    "origin": "dsp_proxy", "confidence": 0.5,
                }
        rows.append({
            "scene_id": row.get("scene_id", f"line-{line_number}"),
            "split": split,
            "feature_schema_version": FEATURE_SCHEMA_VERSION,
            "features": row["features"],
            # Audit-only nuisance metadata; never passed to the feature vector.
            "strata": row.get("strata", {}),
            "gold_targets": gold,
            "silver_targets": silver,
        })
    if not rows:
        raise ValueError("feature dataset is empty")
    return rows


def _fit_weighted_ridge(train_rows: list[dict], target: str, transform) -> list[float]:
    width = len(FEATURE_NAMES) + 1
    gram = [[0.0] * width for _ in range(width)]
    rhs = [0.0] * width
    total_weight = 0.0
    for row in train_rows:
        x = _vector(row, transform)
        for collection, tier_weight in (("gold_targets", 1.0), ("silver_targets", SILVER_WEIGHT)):
            label = row[collection].get(target)
            if label is None:
                continue
            weight = float(label["confidence"]) * tier_weight
            y = float(label["value"])
            total_weight += weight
            for i in range(width):
                rhs[i] += weight * x[i] * y
                for j in range(width):
                    gram[i][j] += weight * x[i] * x[j]
    if total_weight <= 0:
        raise ValueError(f"no positive-weight training evidence for {target}")
    for i in range(1, width):
        gram[i][i] += RIDGE_LAMBDA * total_weight
    return _solve(gram, rhs)


def _pearson(left: list[float], right: list[float]):
    if len(left) != len(right) or len(left) < 2:
        return None
    left_mean = sum(left) / len(left)
    right_mean = sum(right) / len(right)
    a = [value - left_mean for value in left]
    b = [value - right_mean for value in right]
    denominator = math.sqrt(sum(value * value for value in a) * sum(value * value for value in b))
    return sum(x * y for x, y in zip(a, b)) / denominator if denominator > 1e-12 else None


def _diagnostics(subset: list[dict], target: str, predicted: list[float]) -> dict:
    actual = [row["gold_targets"][target]["value"] for row in subset]
    correlations = {}
    for name in FEATURE_NAMES:
        pairs = [(float(row["features"][name]), truth)
                 for row, truth in zip(subset, actual)
                 if row["features"][name] is not None]
        correlations[name] = _pearson([pair[0] for pair in pairs],
                                       [pair[1] for pair in pairs])
    groups = {}
    for field in ("source_kind", "stereo_width_band", "movement_cycles_band", "source_level_band"):
        groups[field] = {}
        for value in sorted({str(row.get("strata", {}).get(field, "unknown")) for row in subset}):
            indices = [i for i, row in enumerate(subset)
                       if str(row.get("strata", {}).get(field, "unknown")) == value]
            if not indices:
                continue
            group_actual = [actual[i] for i in indices]
            group_predicted = [predicted[i] for i in indices]
            groups[field][value] = {
                "n": len(indices),
                "metrics": _metrics(group_actual, group_predicted),
            }
    return {
        "target_distribution": {
            "min": min(actual),
            "max": max(actual),
            "mean": sum(actual) / len(actual),
        },
        "feature_target_pearson_r": correlations,
        "nuisance_group_metrics": groups,
    }


def run_tiered_baseline(features_path: str | Path, output_path: str | Path) -> dict:
    rows = build_tiered_rows(features_path)
    train = [row for row in rows if row["split"] == "train"]
    validation = [row for row in rows if row["split"] == "validation"]
    test = [row for row in rows if row["split"] == "test"]
    if min(len(train), len(validation), len(test)) < 2:
        raise ValueError("train, validation, and test each need at least two scenes")
    transform = _fit_transform(train)
    reports = {}
    for target in TARGET_NAMES:
        weights = _fit_weighted_ridge(train, target, transform)
        reports[target] = {}
        for name, subset in (("validation", validation), ("test", test)):
            actual = [row["gold_targets"][target]["value"] for row in subset]
            predicted = [sum(a*b for a,b in zip(_vector(row, transform), weights)) for row in subset]
            reports[target][name] = {
                "evaluation_tier": "gold_only",
                "evaluation_origin": "synthetic_construction",
                "metrics": _metrics(actual, predicted),
                "diagnostics": _diagnostics(subset, target, predicted),
            }
    result = {
        "experiment": "psychic_spatial_synthetic_gold_silver_baseline",
        "version": 1,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "model": "confidence_weighted_standardized_ridge",
        "silver_weight_multiplier": SILVER_WEIGHT,
        "training_tiers": {
            "gold": "exact synthetic renderer construction truth; not human reviewed",
            "silver": "low-weight DSP-derived proxy suggestions; not ground truth",
            "validation_test": "gold-only construction truth; silver excluded",
        },
        "split_counts": {name: sum(row["split"] == name for row in rows)
                         for name in ("train", "validation", "test")},
        "silver_training_examples": sum(bool(row["silver_targets"]) for row in train),
        "metrics_by_target": reports,
        "scope": "synthetic construction recovery only; no perceptual or real-recording claim",
        "human_gold_present": False,
    }
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    print(json.dumps(run_tiered_baseline(args.features, args.output), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Training-support distance challenger for Spatial mixture abstention.

Compares raw classifier margin with nearest-neighbour distance in the
training-only standardized audio-feature space. The classifier and feature
transform are frozen before held-out evaluation. This is a synthetic research
diagnostic, not calibrated OOD detection or a production abstention policy.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import tempfile
from pathlib import Path

try:
    from .feature_extraction import extract_audio_features
    from .generator import render_scene
    from .baseline_training import _fit_transform, _vector
    from .mixture_ambiguity_detector import (
        _auc, _confusion, _fit_binary_ridge, _score, _select_threshold,
    )
    from .mixture_ambiguity_domain_randomization import (
        _build_configs, _make_split,
    )
    from .counterfactual_stability_abstention import _scenario_rows
except ImportError:
    from feature_extraction import extract_audio_features
    from generator import render_scene
    from baseline_training import _fit_transform, _vector
    from mixture_ambiguity_detector import (
        _auc, _confusion, _fit_binary_ridge, _score, _select_threshold,
    )
    from mixture_ambiguity_domain_randomization import (
        _build_configs, _make_split,
    )
    from counterfactual_stability_abstention import _scenario_rows

COVERAGES = (0.25, 0.50, 0.75, 1.0)


def _nearest_support_distance(row: dict, train_vectors: list[list[float]], transform) -> float:
    vector = _vector(row, transform)
    distances = [
        math.sqrt(sum((a - b) ** 2 for a, b in zip(vector[1:], candidate[1:])))
        for candidate in train_vectors
    ]
    if not distances:
        raise ValueError("training support set is empty")
    return min(distances)


_TRANSFORM = None


def _risk_curve(records: list[dict], key: str, descending: bool,
                threshold: float) -> list[dict]:
    ordered = sorted(records, key=lambda row: row[key], reverse=descending)
    result = []
    for coverage in COVERAGES:
        count = max(2, int(round(len(ordered) * coverage)))
        selected = ordered[:count]
        metrics = _confusion(
            [row["label"] for row in selected],
            [row["score"] for row in selected], threshold,
        )
        result.append({
            "target_coverage": coverage,
            "actual_coverage": count / len(ordered),
            "retained_examples": count,
            "balanced_accuracy": metrics["balanced_accuracy"],
            "error_rate": 1.0 - metrics["balanced_accuracy"],
            "false_alarm_rate_single_source": metrics["false_alarm_rate_single_source"],
            "miss_rate_mixture": metrics["miss_rate_mixture"],
        })
    return result


def _render_heldout(work: Path, scenarios: list[dict], transform,
                    weights, train_vectors: list[list[float]], threshold: float) -> list[dict]:
    records = []
    for index, scenario in enumerate(scenarios):
        single, mixture = _build_configs(
            scenario["seed"], scenario["source_seed"],
            scenario["primary"], scenario["secondary"], scenario["condition"],
        )
        for label, config in ((0, single), (1, mixture)):
            wav = work / f"heldout-{index:05d}-{label}.wav"
            render_scene(config, wav)
            row = {"features": extract_audio_features(wav)["features"], "label": label}
            score = _score(row, transform, weights)
            records.append({
                "label": label,
                "score": score,
                "margin": abs(score - threshold),
                "support_distance": _nearest_support_distance(row, train_vectors, transform),
            })
    return records


_THRESHOLD = 0.5


def run_audit(output_dir: str | Path, train_scenarios: int = 60,
              validation_scenarios: int = 24, test_scenarios: int = 32,
              seed_offset: int = 0) -> dict:
    if min(train_scenarios, validation_scenarios, test_scenarios) < 4:
        raise ValueError("each split needs at least four paired scenarios")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="psychic-spatial-support-") as tmp:
        work = Path(tmp)
        train = _make_split(work, "train", train_scenarios, seed_offset)
        validation = _make_split(
            work, "validation", validation_scenarios, seed_offset + 1000000,
        )
        transform = _fit_transform(train)
        weights = _fit_binary_ridge(train, transform)
        validation_labels = [row["label"] for row in validation]
        validation_scores = [_score(row, transform, weights) for row in validation]
        threshold = _select_threshold(validation_labels, validation_scores)
        train_vectors = [_vector(row, transform) for row in train]
        scenarios = _scenario_rows(
            work, test_scenarios, seed_offset + 3000000, "heldout_pairs",
        )
        records = _render_heldout(work, scenarios, transform, weights, train_vectors, threshold)

    labels = [row["label"] for row in records]
    scores = [row["score"] for row in records]
    distances = [row["support_distance"] for row in records]
    if not all(math.isfinite(value) for value in scores + distances):
        raise ValueError("non-finite score or support distance")
    return {
        "schema_version": 1,
        "experiment": "audio_only_training_support_distance_abstention_challenger",
        "model": "frozen_domain_randomized_standardized_ridge",
        "training": {
            "paired_scenarios": train_scenarios,
            "examples": len(train),
            "support_reference": "training-only standardized audio feature vectors",
            "metadata_excluded_from_distance": True,
        },
        "validation": {
            "paired_scenarios": validation_scenarios,
            "decision_threshold": threshold,
            "threshold_selected_on_validation_only": True,
        },
        "heldout": {
            "paired_scenarios": test_scenarios,
            "examples": len(records),
            "source_pair_composition": "unseen percussive+percussive and noise+percussive pairs",
            "test_used_for_threshold_or_model_selection": False,
            "classification": _confusion(labels, scores, threshold),
            "roc_auc": _auc(labels, scores),
            "mean_support_distance_correct": (statistics.mean(
                row["support_distance"] for row in records
                if (row["score"] >= threshold) == bool(row["label"])
            ) if any((row["score"] >= threshold) == bool(row["label"]) for row in records) else None),
            "mean_support_distance_incorrect": (statistics.mean(
                row["support_distance"] for row in records
                if (row["score"] >= threshold) != bool(row["label"])
            ) if any((row["score"] >= threshold) != bool(row["label"]) for row in records) else None),
            "risk_coverage": {
                "raw_margin": _risk_curve(records, "margin", True, threshold),
                "training_support_distance": _risk_curve(
                    records, "support_distance", False, threshold,
                ),
            },
        },
        "interpretation": {
            "human_gold_present": False,
            "production_abstention_enabled": False,
            "risk_curves_are_calibrated_guarantees": False,
            "limitations": [
                "nearest-neighbour distance is a simple support proxy, not a calibrated OOD probability",
                "the feature space may encode nuisance factors and source-family identity",
                "procedural source-count labels do not establish perceptual source count",
                "synthetic results do not establish transfer to real recordings",
            ],
        },
        "audio_retention": "temporary WAVs deleted; aggregate metrics only",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--train-scenarios", type=int, default=60)
    parser.add_argument("--validation-scenarios", type=int, default=24)
    parser.add_argument("--test-scenarios", type=int, default=32)
    parser.add_argument("--seed-offset", type=int, default=0)
    args = parser.parse_args(argv)
    report = run_audit(
        args.output_dir, args.train_scenarios, args.validation_scenarios,
        args.test_scenarios, args.seed_offset,
    )
    output = Path(args.report)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                      encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

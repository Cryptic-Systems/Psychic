"""Counterfactual-stability abstention challenger for Spatial mixture ambiguity.

A frozen audio-only mixture detector is evaluated on matched views of each
scene. Transformations preserve the synthetic source-count label. Stability
and raw score margin are compared at matched coverage; validation alone sets
the operating thresholds. This is a research diagnostic, not calibrated
confidence or production abstention.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import tempfile
from pathlib import Path

try:
    from .feature_extraction import extract_audio_features
    from .generator import SceneConfig, render_scene
    from .mixture_ambiguity_detector import (
        _auc, _confusion, _fit_binary_ridge, _score, _select_threshold,
    )
    from .mixture_ambiguity_domain_randomization import (
        TRAIN_PAIRS, _build_configs, _fit_transform, _make_split, _random_condition,
    )
except ImportError:
    from feature_extraction import extract_audio_features
    from generator import SceneConfig, render_scene
    from mixture_ambiguity_detector import (
        _auc, _confusion, _fit_binary_ridge, _score, _select_threshold,
    )
    from mixture_ambiguity_domain_randomization import (
        TRAIN_PAIRS, _build_configs, _fit_transform, _make_split, _random_condition,
    )


COVERAGES = (0.25, 0.50, 0.75, 1.0)


def _variant_conditions(condition: dict) -> list[dict]:
    """Deterministic label-preserving pan/width/level/frequency perturbations."""
    base = dict(condition)
    variants = []
    pan = dict(base)
    pan["primary_pan"] = max(-0.85, min(0.85, base["primary_pan"] + 0.18))
    pan["secondary_pan"] = max(-0.9, min(0.9, base["secondary_pan"] + 0.18))
    variants.append(pan)
    width = dict(base)
    width["width"] = min(0.9, base["width"] + 0.12)
    variants.append(width)
    level = dict(base)
    level["level_offset"] = max(-24.0, min(24.0, base["level_offset"] + 6.0))
    variants.append(level)
    return variants


def _render_views(work: Path, index: int, seed: int, source_seed: int,
                  primary: str, secondary: str, condition: dict) -> tuple[int, list[float]]:
    scores = []
    for view_index, view_condition in enumerate([condition, *_variant_conditions(condition)]):
        single_cfg, mixture_cfg = _build_configs(
            seed, source_seed,
            primary, secondary, view_condition)
        for label, config in ((0, single_cfg), (1, mixture_cfg)):
            wav = work / f"{index:06d}-v{view_index}-y{label}.wav"
            render_scene(config, wav)
            row = {"features": extract_audio_features(wav)["features"], "label": label}
            scores.append((label, _score(row, _ACTIVE_TRANSFORM[0], _ACTIVE_WEIGHTS[0])))
    # Return the matched single/mixture scores separately. The label is stable
    # across views; the caller retains the paired rows for aggregate metrics.
    return scores


_ACTIVE_TRANSFORM = [None]
_ACTIVE_WEIGHTS = [None]


def _scenario_rows(work: Path, count: int, seed_offset: int,
                   split_name: str) -> list[dict]:
    rows = []
    for i in range(count):
        seed = 910000 + seed_offset + i * 29
        source_seed = 1010000 + seed_offset + i * 43
        rng = random.Random(1110000 + seed_offset + i * 59)
        if split_name == "heldout_pairs":
            primary, secondary = (("percussive", "percussive"),
                                  ("noise", "percussive"))[i % 2]
        else:
            primary, secondary = TRAIN_PAIRS[rng.randrange(len(TRAIN_PAIRS))]
        condition = _random_condition(rng)
        rows.append({
            "seed": seed, "source_seed": source_seed,
            "primary": primary, "secondary": secondary,
            "condition": condition,
        })
    return rows


def _evaluate_scenarios(work: Path, scenarios: list[dict], transform,
                        weights, threshold: float) -> dict:
    records = []
    for i, scenario in enumerate(scenarios):
        global _ACTIVE_TRANSFORM, _ACTIVE_WEIGHTS
        _ACTIVE_TRANSFORM[0] = transform
        _ACTIVE_WEIGHTS[0] = weights
        view_scores = _render_views(
            work, i, scenario["seed"], scenario["source_seed"],
            scenario["primary"], scenario["secondary"], scenario["condition"])
        # Four views, two labels, fixed order: view-major then label.
        for label in (0, 1):
            scores = [view_scores[v * 2 + label][1] for v in range(4)]
            base = scores[0]
            instability = statistics.median(abs(value - base) for value in scores[1:])
            records.append({
                "label": label, "base_score": base,
                "instability": instability,
                "correct": int((base >= threshold) == bool(label)),
                "margin": abs(base - threshold),
            })
    return _summarize(records, threshold)


def _risk_curve(records: list[dict], key: str, descending: bool) -> list[dict]:
    ordered = sorted(records, key=lambda row: row[key], reverse=descending)
    result = []
    for coverage in COVERAGES:
        n = max(2, int(round(len(ordered) * coverage)))
        selected = ordered[:n]
        labels = [row["label"] for row in selected]
        scores = [row["base_score"] for row in selected]
        metrics = _confusion(labels, scores, _ACTIVE_THRESHOLD[0])
        result.append({
            "target_coverage": coverage,
            "actual_coverage": n / len(ordered),
            "retained_examples": n,
            "error_rate": 1.0 - metrics["balanced_accuracy"],
            "balanced_accuracy": metrics["balanced_accuracy"],
            "false_alarm_rate_single_source": metrics["false_alarm_rate_single_source"],
            "miss_rate_mixture": metrics["miss_rate_mixture"],
        })
    return result


_ACTIVE_THRESHOLD = [0.5]


def _summarize(records: list[dict], threshold: float) -> dict:
    _ACTIVE_THRESHOLD[0] = threshold
    labels = [row["label"] for row in records]
    scores = [row["base_score"] for row in records]
    instability = [row["instability"] for row in records]
    errors = [1 - row["correct"] for row in records]
    if not all(math.isfinite(value) for value in scores + instability):
        raise ValueError("non-finite score or instability")
    return {
        "examples": len(records),
        "classification": _confusion(labels, scores, threshold),
        "roc_auc": _auc(labels, scores),
        "mean_instability_correct": (statistics.mean(
            row["instability"] for row in records if row["correct"])
            if any(row["correct"] for row in records) else None),
        "mean_instability_incorrect": (statistics.mean(
            row["instability"] for row in records if not row["correct"])
            if any(not row["correct"] for row in records) else None),
        "spearman_not_computed": "rank association omitted; risk/coverage is primary",
        "risk_coverage": {
            "raw_margin": _risk_curve(records, "margin", True),
            "counterfactual_stability": _risk_curve(records, "instability", False),
        },
        "error_count": sum(errors),
    }


def run_audit(output_dir: str | Path, train_scenarios: int = 60,
              validation_scenarios: int = 24, test_scenarios: int = 32,
              seed_offset: int = 0) -> dict:
    if min(train_scenarios, validation_scenarios, test_scenarios) < 4:
        raise ValueError("each split needs at least four paired scenarios")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="psychic-spatial-stability-") as tmp:
        work = Path(tmp)
        train = _make_split(work, "train", train_scenarios, seed_offset)
        validation = _make_split(work, "validation", validation_scenarios,
                                 seed_offset + 1000000)
        transform = _fit_transform(train)
        weights = _fit_binary_ridge(train, transform)
        val_labels = [row["label"] for row in validation]
        val_scores = [_score(row, transform, weights) for row in validation]
        threshold = _select_threshold(val_labels, val_scores)
        validation_scenarios_rows = _scenario_rows(
            work, validation_scenarios, seed_offset + 2000000, "validation")
        heldout_scenarios_rows = _scenario_rows(
            work, test_scenarios, seed_offset + 3000000, "heldout_pairs")
        validation_report = _evaluate_scenarios(
            work, validation_scenarios_rows, transform, weights, threshold)
        heldout_report = _evaluate_scenarios(
            work, heldout_scenarios_rows, transform, weights, threshold)

    return {
        "schema_version": 1,
        "experiment": "audio_only_counterfactual_stability_abstention_challenger",
        "model": "frozen_domain_randomized_standardized_ridge",
        "training": {
            "paired_scenarios": train_scenarios,
            "examples": len(train),
            "audio_features_only": True,
            "renderer_metadata_excluded_from_features": True,
        },
        "validation": {
            "paired_scenarios": validation_scenarios,
            "decision_threshold": threshold,
            "threshold_selected_on_validation_only": True,
            "report": validation_report,
        },
        "heldout": {
            "paired_scenarios": test_scenarios,
            "source_pair_composition": "unseen percussive+percussive and noise+percussive pairs",
            "threshold_or_policy_selected_on_test": False,
            "report": heldout_report,
        },
        "counterfactual_views": [
            "base audio",
            "matched global pan shift",
            "matched stereo-width increase",
            "matched secondary-source level increase",
        ],
        "view_settings_passed_to_extractor_or_model": False,
        "audio_retention": "temporary WAVs deleted; aggregate metrics only",
        "interpretation": {
            "human_gold_present": False,
            "risk_curves_are_calibrated_guarantees": False,
            "production_abstention_enabled": False,
            "scope": "synthetic label-preserving transformation stability only",
            "limitations": [
                "procedural source-count labels do not establish perceptual source count",
                "the fixed perturbations sample only a narrow family of transformations",
                "a stable prediction can still be confidently wrong",
                "results do not establish transfer to real recordings",
            ],
        },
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
    report = run_audit(args.output_dir, args.train_scenarios,
                       args.validation_scenarios, args.test_scenarios,
                       args.seed_offset)
    output = Path(args.report)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                      encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

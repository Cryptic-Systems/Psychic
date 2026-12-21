"""Domain-randomized audio-only mixture ambiguity challenger.

Training/validation vary source families and acoustic conditions while excluding
one predeclared joint-condition corner. Held-out tests target unseen source-pair
compositions, that joint acoustic corner, and extreme relative levels. A score
margin is audited for selective risk but is not treated as calibrated confidence.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import tempfile
from pathlib import Path

try:
    from .baseline_training import _fit_transform
    from .feature_extraction import extract_audio_features
    from .generator import SceneConfig, render_scene
    from .mixture_ambiguity_detector import (
        _auc, _confusion, _fit_binary_ridge, _score, _select_threshold,
    )
except ImportError:
    from baseline_training import _fit_transform
    from feature_extraction import extract_audio_features
    from generator import SceneConfig, render_scene
    from mixture_ambiguity_detector import (
        _auc, _confusion, _fit_binary_ridge, _score, _select_threshold,
    )


KINDS = ("harmonic", "noise", "percussive")
HELDOUT_PAIRS = (("percussive", "percussive"), ("noise", "percussive"))
TRAIN_PAIRS = tuple((a, b) for a in KINDS for b in KINDS
                    if (a, b) not in HELDOUT_PAIRS)
LEVELS_TRAIN = (-18.0, -12.0, -6.0, 0.0, 6.0, 12.0)


def _random_condition(rng: random.Random) -> dict:
    """Sample broad marginals while excluding a predeclared interaction corner."""
    for _ in range(100):
        primary_pan = rng.uniform(-0.45, 0.45)
        separation = rng.choice((-1.0, 1.0)) * rng.uniform(0.05, 0.70)
        secondary_pan = max(-0.9, min(0.9, primary_pan + separation))
        width = rng.uniform(0.0, 0.85)
        movement = rng.uniform(0.0, 0.14)
        frequency_offset = rng.choice((0.0, 35.0, 170.0, 260.0))
        level_offset = rng.choice(LEVELS_TRAIN)
        corner = (width > 0.72 and movement > 0.11
                  and frequency_offset <= 35.0 and abs(level_offset) >= 6.0)
        if not corner:
            return {
                "primary_pan": primary_pan,
                "secondary_pan": secondary_pan,
                "width": width,
                "movement": movement,
                "frequency_offset": frequency_offset,
                "level_offset": level_offset,
            }
    raise RuntimeError("could not sample outside held-out interaction corner")


def _build_configs(seed: int, source_seed: int, primary: str, secondary: str,
                   condition: dict) -> tuple[SceneConfig, SceneConfig]:
    primary_pan = condition["primary_pan"]
    secondary_pan = condition["secondary_pan"]
    width = condition["width"]
    movement = condition["movement"]
    frequency_offset = condition["frequency_offset"]
    level_offset = condition["level_offset"]
    common = {
        "seed": seed, "source_seed": source_seed, "sample_rate": 12000,
        "duration_s": 2.0, "placement_pan": 0.0, "movement_extent": movement,
        "movement_cycles": 1.0, "stereo_width": width, "source_level_db": -6.0,
    }
    single = SceneConfig(
        **common, source_count=1, source_kinds=(primary,),
        source_pan_offsets=(primary_pan,), source_movement_extents=(movement,),
        source_frequency_offsets_hz=(0.0,), source_level_offsets_db=(0.0,),
    )
    mixture = SceneConfig(
        **common, source_count=2, source_kinds=(primary, secondary),
        source_pan_offsets=(primary_pan, secondary_pan),
        source_movement_extents=(movement, movement),
        source_frequency_offsets_hz=(0.0, frequency_offset),
        source_level_offsets_db=(0.0, level_offset),
    )
    return single, mixture


def _render_pair(work: Path, index: int, seed: int, source_seed: int,
                 primary: str, secondary: str, condition_name: str,
                 condition: dict) -> list[dict]:
    single_cfg, mixture_cfg = _build_configs(seed, source_seed, primary,
                                               secondary, condition)
    rows = []
    for label, config, suffix in ((0, single_cfg, "single"),
                                  (1, mixture_cfg, "mixture")):
        wav = work / f"{index:05d}-{suffix}.wav"
        render_scene(config, wav)
        features = extract_audio_features(wav)["features"]
        rows.append({
            "features": features, "label": label,
            "condition": condition_name,
            "primary_kind": primary, "secondary_kind": secondary,
            "secondary_level_offset_db": condition["level_offset"],
        })
    return rows


def _make_split(work: Path, split: str, count: int,
                seed_offset: int) -> list[dict]:
    rows = []
    for i in range(count):
        seed = 510000 + seed_offset + i * 19
        source_seed = 610000 + seed_offset + i * 37
        rng = random.Random(710000 + seed_offset + i * 53)
        if split in {"train", "validation"}:
            primary, secondary = TRAIN_PAIRS[rng.randrange(len(TRAIN_PAIRS))]
            condition = _random_condition(rng)
            condition_name = "domain_randomized_training_distribution"
        elif split == "test_pairs":
            primary, secondary = HELDOUT_PAIRS[i % len(HELDOUT_PAIRS)]
            condition = _random_condition(rng)
            condition_name = "heldout_source_pair_composition"
        elif split == "test_interaction":
            primary, secondary = TRAIN_PAIRS[i % len(TRAIN_PAIRS)]
            condition = {
                "primary_pan": -0.25, "secondary_pan": 0.45,
                "width": 0.80, "movement": 0.13,
                "frequency_offset": 35.0, "level_offset": 12.0,
            }
            condition_name = "heldout_joint_acoustic_corner"
        elif split == "test_levels":
            primary, secondary = TRAIN_PAIRS[i % len(TRAIN_PAIRS)]
            condition = {
                "primary_pan": -0.15, "secondary_pan": 0.15,
                "width": 0.0, "movement": 0.0,
                "frequency_offset": 170.0,
                "level_offset": (-24.0, -18.0, 18.0, 24.0)[i % 4],
            }
            condition_name = "heldout_relative_level_extremes"
        else:
            raise ValueError(f"unknown split: {split}")
        rows.extend(_render_pair(work, len(rows), seed, source_seed,
                                 primary, secondary, condition_name, condition))
    return rows


def _selective_risk(labels: list[int], scores: list[float],
                    threshold: float) -> list[dict]:
    ranked = sorted(range(len(scores)),
                    key=lambda i: abs(scores[i] - threshold), reverse=True)
    curve = []
    for fraction in (0.25, 0.5, 0.75, 1.0):
        count = max(2, int(round(len(ranked) * fraction)))
        selected = ranked[:count]
        selected_labels = [labels[i] for i in selected]
        selected_scores = [scores[i] for i in selected]
        metrics = _confusion(selected_labels, selected_scores, threshold)
        curve.append({
            "coverage": count / len(ranked),
            "retained_examples": count,
            "balanced_accuracy": metrics["balanced_accuracy"],
            "false_alarm_rate_single_source": metrics["false_alarm_rate_single_source"],
            "miss_rate_mixture": metrics["miss_rate_mixture"],
        })
    return curve


def _evaluate(rows: list[dict], transform, weights, threshold: float) -> dict:
    labels = [row["label"] for row in rows]
    scores = [_score(row, transform, weights) for row in rows]
    by_level = {}
    for level in sorted({row["secondary_level_offset_db"] for row in rows}):
        indices = [i for i, row in enumerate(rows)
                   if row["secondary_level_offset_db"] == level]
        by_level[str(level)] = _confusion(
            [labels[i] for i in indices], [scores[i] for i in indices], threshold)
    by_pair = {}
    for pair in sorted({(row["primary_kind"], row["secondary_kind"])
                        for row in rows}):
        indices = [i for i, row in enumerate(rows)
                   if (row["primary_kind"], row["secondary_kind"]) == pair]
        by_pair[f"{pair[0]}+{pair[1]}"] = _confusion(
            [labels[i] for i in indices], [scores[i] for i in indices], threshold)
    return {
        "classification": _confusion(labels, scores, threshold),
        "roc_auc": _auc(labels, scores),
        "score_distribution": {
            "single_source_mean": statistics.mean(
                s for y, s in zip(labels, scores) if y == 0),
            "mixture_mean": statistics.mean(
                s for y, s in zip(labels, scores) if y == 1),
            "median_absolute_threshold_margin": statistics.median(
                abs(s - threshold) for s in scores),
        },
        "by_secondary_level_offset_db": by_level,
        "by_source_pair": by_pair,
        "selective_risk_curve": _selective_risk(labels, scores, threshold),
    }


def run_audit(output_dir: str | Path, train_scenarios: int = 80,
              validation_scenarios: int = 32, test_scenarios: int = 40,
              seed_offset: int = 0) -> dict:
    if min(train_scenarios, validation_scenarios, test_scenarios) < 4:
        raise ValueError("each split needs at least four paired scenarios")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="psychic-spatial-domain-randomized-") as tmp:
        work = Path(tmp)
        train = _make_split(work, "train", train_scenarios, seed_offset)
        validation = _make_split(work, "validation", validation_scenarios,
                                 seed_offset + 1000000)
        test_pairs = _make_split(work, "test_pairs", test_scenarios,
                                 seed_offset + 2000000)
        test_interaction = _make_split(work, "test_interaction", test_scenarios,
                                       seed_offset + 3000000)
        test_levels = _make_split(work, "test_levels", test_scenarios,
                                  seed_offset + 4000000)
        transform = _fit_transform(train)
        weights = _fit_binary_ridge(train, transform)
        validation_labels = [row["label"] for row in validation]
        validation_scores = [_score(row, transform, weights) for row in validation]
        threshold = _select_threshold(validation_labels, validation_scores)
        reports = {
            "validation": _evaluate(validation, transform, weights, threshold),
            "heldout_source_pair_composition": _evaluate(
                test_pairs, transform, weights, threshold),
            "heldout_joint_acoustic_corner": _evaluate(
                test_interaction, transform, weights, threshold),
            "heldout_relative_level_extremes": _evaluate(
                test_levels, transform, weights, threshold),
        }

    return {
        "schema_version": 1,
        "experiment": "domain_randomized_audio_only_mixture_ambiguity_challenger",
        "model": "standardized_ridge_binary_score",
        "feature_schema_version": "0.6.0",
        "training": {
            "paired_scenarios": train_scenarios,
            "examples": len(train),
            "source_kinds": list(KINDS),
            "trained_source_pairs": [list(pair) for pair in TRAIN_PAIRS],
            "domain_randomization": {
                "primary_pan_range": [-0.45, 0.45],
                "secondary_pan_clamp": [-0.9, 0.9],
                "stereo_width_range": [0.0, 0.85],
                "movement_extent_range": [0.0, 0.14],
                "secondary_frequency_offsets_hz": [0.0, 35.0, 170.0, 260.0],
                "secondary_level_offsets_db": list(LEVELS_TRAIN),
                "heldout_joint_corner_excluded": True,
            },
            "audio_features_only": True,
            "source_count_and_renderer_metadata_excluded_from_features": True,
            "seed_offset": seed_offset,
        },
        "validation": {
            "paired_scenarios": validation_scenarios,
            "examples": len(validation),
            "threshold_selection": "maximum validation balanced accuracy; ties prefer threshold nearest 0.5",
            "selected_research_threshold": threshold,
        },
        "heldout_tests": {
            "paired_scenarios_per_condition": test_scenarios,
            "examples_per_condition": test_scenarios * 2,
            "unseen_source_pairs": [list(pair) for pair in HELDOUT_PAIRS],
            "joint_corner": "within trained marginal ranges but excluded as a joint training/validation condition",
            "relative_level_extremes_db": [-24.0, -18.0, 18.0, 24.0],
            "test_data_used_for_threshold_or_model_selection": False,
        },
        "reports": reports,
        "interpretation": {
            "human_gold_present": False,
            "scope": "synthetic source-count discrimination only; not perceptual source separation or real-recording validation",
            "threshold_is_production_calibrated": False,
            "automatic_abstention_enabled": False,
            "scores_are_probabilities": False,
            "selective_risk_is_report_only": True,
            "limitations": [
                "procedural source families do not represent the diversity of real recordings",
                "two-source construction labels do not establish perceptual source count",
                "a single acoustic mixture can be non-identifiable from available stereo features",
                "selective margins may be confidently wrong under domain shift",
            ],
        },
        "audio_retention": "WAVs are temporary and deleted; report contains aggregate metrics only",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--train-scenarios", type=int, default=80)
    parser.add_argument("--validation-scenarios", type=int, default=32)
    parser.add_argument("--test-scenarios", type=int, default=40)
    parser.add_argument("--seed-offset", type=int, default=0)
    args = parser.parse_args(argv)
    report = run_audit(args.output_dir, args.train_scenarios,
                       args.validation_scenarios, args.test_scenarios,
                       args.seed_offset)
    output = Path(args.report)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\\n",
                      encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

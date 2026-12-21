"""Audio-only multi-source ambiguity challenger (research-only).

Paired counterfactual scenes share the primary source seed and settings. A
binary source-count label supervises the experiment, but source count and all
renderer metadata are excluded from the feature vector. Validation selects a
research threshold; the held-out test never selects features or thresholds.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import tempfile
from pathlib import Path

try:
    from .baseline_training import _fit_transform, _solve, _vector
    from .feature_extraction import extract_audio_features
    from .generator import SceneConfig, render_scene
except ImportError:
    from baseline_training import _fit_transform, _solve, _vector
    from feature_extraction import extract_audio_features
    from generator import SceneConfig, render_scene


RIDGE_LAMBDA = 3.0
TRAIN_FAMILIES = (("harmonic", "noise"), ("noise", "harmonic"),
                  ("harmonic", "harmonic"), ("noise", "noise"))


def _fit_binary_ridge(rows: list[dict], transform) -> list[float]:
    width = len(_vector(rows[0], transform))
    gram = [[0.0] * width for _ in range(width)]
    rhs = [0.0] * width
    for row in rows:
        x = _vector(row, transform)
        y = float(row["label"])
        for i in range(width):
            rhs[i] += x[i] * y
            for j in range(width):
                gram[i][j] += x[i] * x[j]
    for i in range(1, width):
        gram[i][i] += RIDGE_LAMBDA
    return _solve(gram, rhs)


def _score(row: dict, transform, weights) -> float:
    return sum(a * b for a, b in zip(_vector(row, transform), weights))


def _auc(labels: list[int], scores: list[float]):
    positives = sum(labels)
    negatives = len(labels) - positives
    if not positives or not negatives:
        return None
    wins = 0.0
    for i, label in enumerate(labels):
        if label:
            wins += sum(1.0 if scores[i] > scores[j] else
                        0.5 if scores[i] == scores[j] else 0.0
                        for j, other in enumerate(labels) if not other)
    return wins / (positives * negatives)


def _confusion(labels: list[int], scores: list[float], threshold: float) -> dict:
    tp = sum(y == 1 and s >= threshold for y, s in zip(labels, scores))
    fn = sum(y == 1 and s < threshold for y, s in zip(labels, scores))
    fp = sum(y == 0 and s >= threshold for y, s in zip(labels, scores))
    tn = sum(y == 0 and s < threshold for y, s in zip(labels, scores))
    tpr = tp / (tp + fn) if tp + fn else 0.0
    tnr = tn / (tn + fp) if tn + fp else 0.0
    return {
        "n": len(labels), "true_positive": tp, "false_negative": fn,
        "false_positive": fp, "true_negative": tn,
        "recall_mixture": tpr, "specificity_single_source": tnr,
        "false_alarm_rate_single_source": fp / (fp + tn) if fp + tn else 0.0,
        "miss_rate_mixture": fn / (fn + tp) if fn + tp else 0.0,
        "balanced_accuracy": 0.5 * (tpr + tnr),
        "precision_mixture": tp / (tp + fp) if tp + fp else 0.0,
    }


def _select_threshold(labels: list[int], scores: list[float]) -> float:
    candidates = sorted({0.5, *scores})
    ranked = [(_confusion(labels, scores, t)["balanced_accuracy"],
               -abs(t - 0.5), -t, t) for t in candidates]
    return max(ranked)[-1]


def _scenario_config(seed: int, source_seed: int, primary: str,
                     secondary: str | None, condition: str,
                     secondary_level_offset_db: float = 0.0) -> tuple[SceneConfig, SceneConfig]:
    if condition == "in_distribution":
        primary_pan, secondary_pan = -0.15, 0.15
        width, movement, offsets = 0.0, 0.0, (0.0, 170.0)
    elif condition == "heldout_source_family":
        primary_pan, secondary_pan = -0.25, 0.25
        width, movement, offsets = 0.15, 0.04, (0.0, 260.0)
    elif condition == "heldout_overlap_and_width":
        primary_pan, secondary_pan = -0.4, 0.4
        width, movement, offsets = 0.55, 0.08, (0.0, 35.0)
    elif condition == "heldout_relative_levels":
        primary_pan, secondary_pan = -0.15, 0.15
        width, movement, offsets = 0.0, 0.0, (0.0, 170.0)
    else:
        raise ValueError(f"unknown condition: {condition}")

    single = SceneConfig(
        seed=seed, source_seed=source_seed, sample_rate=12000, duration_s=2.0,
        source_count=1, placement_pan=0.0, movement_extent=movement,
        movement_cycles=1.0, stereo_width=width, source_level_db=-6.0,
        source_kinds=(primary,), source_pan_offsets=(primary_pan,),
        source_movement_extents=(movement,), source_frequency_offsets_hz=(0.0,),
        source_level_offsets_db=(0.0,),
    )
    kinds = (primary,) if secondary is None else (primary, secondary)
    pans = (primary_pan,) if secondary is None else (primary_pan, secondary_pan)
    extents = (movement,) if secondary is None else (movement, movement)
    frequency_offsets = (0.0,) if secondary is None else offsets
    mixture = SceneConfig(
        seed=seed, source_seed=source_seed, sample_rate=12000, duration_s=2.0,
        source_count=len(kinds), placement_pan=0.0, movement_extent=movement,
        movement_cycles=1.0, stereo_width=width, source_level_db=-6.0,
        source_kinds=kinds, source_pan_offsets=pans,
        source_movement_extents=extents,
        source_frequency_offsets_hz=frequency_offsets,
        source_level_offsets_db=((0.0,) if secondary is None else
                                 (0.0, secondary_level_offset_db)),
    )
    return single, mixture


def _render_pair(work: Path, index: int, seed: int, source_seed: int,
                 primary: str, secondary: str | None, condition: str,
                 secondary_level_offset_db: float) -> list[dict]:
    single_cfg, mixture_cfg = _scenario_config(seed, source_seed, primary,
                                                 secondary, condition,
                                                 secondary_level_offset_db)
    rows = []
    for label, config, suffix in (
        (0, single_cfg, "single"), (1, mixture_cfg, "mixture")
    ):
        wav = work / f"{index:05d}-{suffix}.wav"
        render_scene(config, wav)
        extracted = extract_audio_features(wav)
        rows.append({
            "features": extracted["features"],
            "label": label,
            "condition": condition,
            "primary_kind": primary,
            "secondary_kind": secondary or "none",
            "secondary_level_offset_db": secondary_level_offset_db,
        })
    return rows


def _make_split(work: Path, split: str, count: int, seed_offset: int) -> list[dict]:
    rows = []
    for i in range(count):
        seed = 300000 + seed_offset + i * 17
        source_seed = 400000 + seed_offset + i * 31
        if split == "test_family":
            primary = "percussive"
            secondary = ("harmonic", "noise")[i % 2]
            condition = "heldout_source_family"
            level_offset = (-18.0, -6.0, 0.0, 6.0, 12.0)[i % 5]
        elif split == "test_acoustics":
            primary = ("harmonic", "noise")[i % 2]
            secondary = ("noise", "harmonic")[i % 2]
            condition = "heldout_overlap_and_width"
            level_offset = (-18.0, -6.0, 0.0, 6.0, 12.0)[i % 5]
        elif split == "test_levels":
            primary = ("harmonic", "noise")[i % 2]
            secondary = ("noise", "harmonic")[i % 2]
            condition = "heldout_relative_levels"
            level_offset = (-24.0, -18.0, 12.0, 18.0)[i % 4]
        else:
            primary, secondary = TRAIN_FAMILIES[i % len(TRAIN_FAMILIES)]
            condition = "in_distribution"
            level_offset = (-12.0, -6.0, 0.0, 6.0)[i % 4]
        rows.extend(_render_pair(work, len(rows), seed, source_seed,
                                 primary, secondary, condition, level_offset))
    return rows


def _evaluate(rows: list[dict], transform, weights, threshold: float) -> dict:
    labels = [row["label"] for row in rows]
    scores = [_score(row, transform, weights) for row in rows]
    groups = {}
    for condition in sorted({row["condition"] for row in rows}):
        indices = [i for i, row in enumerate(rows) if row["condition"] == condition]
        groups[condition] = _confusion([labels[i] for i in indices],
                                       [scores[i] for i in indices], threshold)
    level_groups = {}
    for level in sorted({row["secondary_level_offset_db"] for row in rows}):
        indices = [i for i, row in enumerate(rows)
                   if row["secondary_level_offset_db"] == level]
        level_groups[str(level)] = _confusion(
            [labels[i] for i in indices], [scores[i] for i in indices], threshold)
    margins = [abs(score - threshold) for score in scores]
    return {
        "classification": _confusion(labels, scores, threshold),
        "roc_auc": _auc(labels, scores),
        "score_distribution": {
            "single_source_mean": statistics.mean(
                score for label, score in zip(labels, scores) if label == 0),
            "mixture_mean": statistics.mean(
                score for label, score in zip(labels, scores) if label == 1),
            "median_absolute_threshold_margin": statistics.median(margins),
        },
        "by_condition": groups,
        "by_secondary_level_offset_db": level_groups,
    }


def run_audit(output_dir: str | Path, train_scenarios: int = 80,
              validation_scenarios: int = 32, test_scenarios: int = 48,
              seed_offset: int = 0) -> dict:
    if min(train_scenarios, validation_scenarios, test_scenarios) < 4:
        raise ValueError("each split needs at least four paired scenarios")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="psychic-spatial-mixture-detector-") as tmp:
        work = Path(tmp)
        train = _make_split(work, "train", train_scenarios, seed_offset)
        validation = _make_split(work, "validation", validation_scenarios,
                                 seed_offset + 1000000)
        test_family = _make_split(work, "test_family", test_scenarios,
                                  seed_offset + 2000000)
        test_acoustics = _make_split(work, "test_acoustics", test_scenarios,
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
            "heldout_source_family": _evaluate(test_family, transform, weights, threshold),
            "heldout_overlap_width": _evaluate(test_acoustics, transform, weights, threshold),
            "heldout_relative_levels": _evaluate(test_levels, transform, weights, threshold),
        }

    return {
        "schema_version": 1,
        "experiment": "audio_only_multisource_ambiguity_challenger",
        "model": "standardized_ridge_binary_score",
        "feature_schema_version": "0.6.0",
        "training": {
            "paired_scenarios": train_scenarios,
            "examples": len(train),
            "source_families": ["harmonic", "noise"],
            "secondary_source_level_offsets_db": [-12.0, -6.0, 0.0, 6.0],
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
            "source_family_test": "percussive primary with harmonic/noise secondary; unseen source family",
            "acoustic_test": "held-out pan separation, width, movement and near-overlapping frequency offsets",
            "relative_level_test": "unseen secondary-source gain offsets of -24, -18, +12 and +18 dB, with matched single-source controls",
            "test_data_used_for_threshold_or_model_selection": False,
        },
        "reports": reports,
        "interpretation": {
            "human_gold_present": False,
            "scope": "synthetic source-count discrimination only; not perceptual source separation or real-recording validation",
            "threshold_is_production_calibrated": False,
            "automatic_abstention_enabled": False,
            "scores_are_probabilities": False,
            "limitations": [
                "relative source levels are varied in training, validation, and a separate held-out extreme-level test; broader real-world level distributions remain untested",
                "procedural source families do not represent the diversity of real recordings",
                "two-source construction labels do not establish perceptual source count",
                "a single acoustic mixture can be non-identifiable from the available stereo features",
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
    parser.add_argument("--test-scenarios", type=int, default=48)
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

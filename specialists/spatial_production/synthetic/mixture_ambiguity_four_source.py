"""Generalize audio-only mixture detection from one-to-three sources to four.

Training/validation contain single-, two-, and three-source scenes. The frozen
binary model is tested on four-source mixtures, including held-out acoustic and
relative-level conditions. Construction metadata never enters model features.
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
    from .mixture_ambiguity_domain_randomization import (
        KINDS, _random_condition, _selective_risk,
    )
except ImportError:
    from baseline_training import _fit_transform
    from feature_extraction import extract_audio_features
    from generator import SceneConfig, render_scene
    from mixture_ambiguity_detector import (
        _auc, _confusion, _fit_binary_ridge, _score, _select_threshold,
    )
    from mixture_ambiguity_domain_randomization import (
        KINDS, _random_condition, _selective_risk,
    )


TEST_QUADS = (
    ("harmonic", "noise", "percussive", "harmonic"),
    ("percussive", "percussive", "noise", "harmonic"),
    ("noise", "noise", "percussive", "percussive"),
    ("harmonic", "harmonic", "harmonic", "percussive"),
)


def _complete_condition(rng: random.Random, count: int) -> dict:
    base = _random_condition(rng)
    extra_pans = [rng.uniform(-0.9, 0.9) for _ in range(count - 2)]
    extra_freqs = [rng.choice((0.0, 35.0, 170.0, 260.0))
                   for _ in range(count - 2)]
    # Symmetric gain randomization prevents the model from relying on a
    # one-sided "quieter extra source" shortcut.
    gain_levels = (-24.0, -18.0, -12.0, -6.0, 0.0, 6.0, 12.0, 18.0, 24.0)
    extra_levels = [rng.choice(gain_levels) for _ in range(count - 2)]
    return {
        **base, "extra_pans": extra_pans,
        "frequency_offset": rng.choice((0.0, 35.0, 170.0, 260.0)),
        "level_offset": rng.choice(gain_levels),
        "extra_freqs": extra_freqs, "extra_levels": extra_levels,
    }


def _render_pair(work: Path, index: int, seed: int, source_seed: int,
                 kinds: tuple[str, ...], condition_name: str,
                 condition: dict) -> list[dict]:
    count = len(kinds)
    pans = [condition["primary_pan"], condition["secondary_pan"]]
    pans.extend(condition["extra_pans"])
    frequency_offsets = [0.0, condition["frequency_offset"]]
    frequency_offsets.extend(condition["extra_freqs"])
    level_offsets = [0.0, condition["level_offset"]]
    level_offsets.extend(condition["extra_levels"])
    movement = condition["movement"]
    common = {
        "seed": seed, "source_seed": source_seed, "sample_rate": 12000,
        "duration_s": 2.0, "placement_pan": 0.0, "movement_extent": movement,
        "movement_cycles": 1.0, "stereo_width": condition["width"],
        "source_level_db": -6.0,
    }
    single = SceneConfig(
        **common, source_count=1, source_kinds=(kinds[0],),
        source_pan_offsets=(pans[0],), source_movement_extents=(movement,),
        source_frequency_offsets_hz=(0.0,), source_level_offsets_db=(0.0,),
    )
    mixture = SceneConfig(
        **common, source_count=count, source_kinds=kinds,
        source_pan_offsets=tuple(pans),
        source_movement_extents=tuple([movement] * count),
        source_frequency_offsets_hz=tuple(frequency_offsets),
        source_level_offsets_db=tuple(level_offsets),
    )
    rows = []
    for label, config, suffix in ((0, single, "single"), (1, mixture, "mixture")):
        wav = work / f"{index:05d}-{suffix}.wav"
        render_scene(config, wav)
        rows.append({
            "features": extract_audio_features(wav)["features"],
            "label": label, "condition": condition_name,
            "source_kinds": list(kinds),
            "secondary_level_offsets_db": list(level_offsets[1:]),
        })
    return rows


def _make_train_split(work: Path, count: int, seed_offset: int) -> list[dict]:
    rows = []
    for i in range(count):
        seed = 1410000 + seed_offset + i * 31
        source_seed = 1510000 + seed_offset + i * 47
        rng = random.Random(1610000 + seed_offset + i * 67)
        source_count = 2 + (i % 2)  # balanced two- and three-source mixtures
        kinds = tuple(rng.choice(KINDS) for _ in range(source_count))
        condition = _complete_condition(rng, source_count)
        rows.extend(_render_pair(work, len(rows), seed, source_seed, kinds,
                                 "domain_randomized_one_to_three_source_training",
                                 condition))
    return rows


def _make_four_source_test(work: Path, split: str, count: int,
                           seed_offset: int) -> list[dict]:
    rows = []
    for i in range(count):
        seed = 1710000 + seed_offset + i * 37
        source_seed = 1810000 + seed_offset + i * 53
        rng = random.Random(1910000 + seed_offset + i * 71)
        kinds = TEST_QUADS[i % len(TEST_QUADS)]
        if split == "general":
            condition = _complete_condition(rng, 4)
            name = "heldout_four_source_generalization"
        elif split == "interaction":
            condition = {
                "primary_pan": -0.25, "secondary_pan": 0.45,
                "extra_pans": [0.80, -0.80],
                "width": 0.80, "movement": 0.13,
                "frequency_offset": 35.0,
                "extra_freqs": [35.0, 35.0],
                "level_offset": 12.0,
                "extra_levels": [-12.0, 6.0],
            }
            name = "heldout_four_source_acoustic_corner"
        elif split == "levels":
            # Untouched negative-gain extremes outside the symmetric training range;
            # positive offsets respect the renderer's +24 dB safety bound.
            levels = ((-48.0, -48.0, -48.0),
                      (-48.0, 24.0, -36.0),
                      (24.0, -48.0, 24.0),
                      (24.0, 24.0, 24.0))
            a, b, c = levels[i % len(levels)]
            condition = {
                "primary_pan": -0.15, "secondary_pan": 0.15,
                "extra_pans": [0.45, -0.45],
                "width": 0.0, "movement": 0.0,
                "frequency_offset": 170.0,
                "extra_freqs": [260.0, 35.0],
                "level_offset": a, "extra_levels": [b, c],
            }
            name = "heldout_four_source_relative_levels"
        else:
            raise ValueError(f"unknown four-source test split: {split}")
        rows.extend(_render_pair(work, len(rows), seed, source_seed,
                                 kinds, name, condition))
    return rows


def _evaluate(rows: list[dict], transform, weights, threshold: float) -> dict:
    labels = [row["label"] for row in rows]
    scores = [_score(row, transform, weights) for row in rows]
    by_quad = {}
    for quad in sorted({tuple(row["source_kinds"]) for row in rows}):
        indices = [i for i, row in enumerate(rows)
                   if tuple(row["source_kinds"]) == quad]
        by_quad["+".join(quad)] = _confusion(
            [labels[i] for i in indices], [scores[i] for i in indices], threshold)
    by_levels = {}
    for levels in sorted({tuple(row["secondary_level_offsets_db"]) for row in rows}):
        indices = [i for i, row in enumerate(rows)
                   if tuple(row["secondary_level_offsets_db"]) == levels]
        by_levels[str(levels)] = _confusion(
            [labels[i] for i in indices], [scores[i] for i in indices], threshold)
    return {
        "classification": _confusion(labels, scores, threshold),
        "roc_auc": _auc(labels, scores),
        "by_source_quad": by_quad,
        "by_secondary_level_offsets_db": by_levels,
        "selective_risk_curve": _selective_risk(labels, scores, threshold),
        "score_distribution": {
            "single_source_mean": statistics.mean(s for y, s in zip(labels, scores) if y == 0),
            "four_source_mean": statistics.mean(s for y, s in zip(labels, scores) if y == 1),
        },
    }


def run_audit(output_dir: str | Path, train_scenarios: int = 80,
              validation_scenarios: int = 32, test_scenarios: int = 40,
              seed_offset: int = 0) -> dict:
    if min(train_scenarios, validation_scenarios, test_scenarios) < 4:
        raise ValueError("each split needs at least four paired scenarios")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="psychic-spatial-four-source-") as tmp:
        work = Path(tmp)
        train = _make_train_split(work, train_scenarios, seed_offset)
        validation = _make_train_split(work, validation_scenarios, seed_offset + 1000000)
        test_general = _make_four_source_test(work, "general", test_scenarios,
                                              seed_offset + 2000000)
        test_interaction = _make_four_source_test(work, "interaction", test_scenarios,
                                                  seed_offset + 3000000)
        test_levels = _make_four_source_test(work, "levels", test_scenarios,
                                             seed_offset + 4000000)
        transform = _fit_transform(train)
        weights = _fit_binary_ridge(train, transform)
        val_labels = [row["label"] for row in validation]
        val_scores = [_score(row, transform, weights) for row in validation]
        threshold = _select_threshold(val_labels, val_scores)
        reports = {
            "validation": _evaluate(validation, transform, weights, threshold),
            "heldout_four_source_generalization": _evaluate(
                test_general, transform, weights, threshold),
            "heldout_four_source_acoustic_corner": _evaluate(
                test_interaction, transform, weights, threshold),
            "heldout_four_source_relative_levels": _evaluate(
                test_levels, transform, weights, threshold),
        }
    return {
        "schema_version": 1,
        "experiment": "one_to_three_source_trained_detector_on_four_source_mixtures",
        "model": "standardized_ridge_binary_score",
        "feature_schema_version": "0.6.0",
        "training": {
            "paired_scenarios": train_scenarios,
            "examples": len(train),
            "source_kinds": list(KINDS),
            "source_counts_seen_in_training": [1, 2, 3],
            "domain_randomization": "pan, width, movement, frequency offsets, and symmetric per-source relative gains",
            "training_relative_gain_offsets_db": [-24.0, 24.0],
            "audio_features_only": True,
            "source_count_and_renderer_metadata_excluded_from_features": True,
            "single_source_control_matches_primary_source_gain": True,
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
            "source_counts_seen_in_test": [1, 4],
            "source_count_four_seen_in_training": False,
            "test_data_used_for_threshold_or_model_selection": False,
        },
        "reports": reports,
        "interpretation": {
            "human_gold_present": False,
            "scope": "synthetic source-count generalization only; not perceptual source separation or real-recording validation",
            "threshold_is_production_calibrated": False,
            "automatic_abstention_enabled": False,
            "scores_are_probabilities": False,
            "selective_risk_is_report_only": True,
            "limitations": [
                "procedural source families are not recordings",
                "four-source construction does not establish perceived source count",
                "relative source levels and masking may remain non-identifiable from aggregate stereo features",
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
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                      encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Three-source generalization stress test for the audio-only mixture challenger.

The model is trained on single- and two-source scenes with every ordered
procedural source-family pair. Held-out tests contain three-source mixtures.
Source count is a construction label only, never an input feature.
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
        KINDS, _random_condition, _render_pair, _selective_risk,
    )
except ImportError:
    from baseline_training import _fit_transform
    from feature_extraction import extract_audio_features
    from generator import SceneConfig, render_scene
    from mixture_ambiguity_detector import (
        _auc, _confusion, _fit_binary_ridge, _score, _select_threshold,
    )
    from mixture_ambiguity_domain_randomization import (
        KINDS, _random_condition, _render_pair, _selective_risk,
    )


ALL_TRAIN_PAIRS = tuple((a, b) for a in KINDS for b in KINDS)
TEST_TRIPLETS = (
    ("harmonic", "noise", "percussive"),
    ("percussive", "percussive", "noise"),
    ("noise", "noise", "percussive"),
    ("harmonic", "harmonic", "percussive"),
)


def _render_triple_pair(work: Path, index: int, seed: int, source_seed: int,
                        kinds: tuple[str, str, str], condition_name: str,
                        condition: dict) -> list[dict]:
    primary_pan = condition["primary_pan"]
    secondary_pan = condition["secondary_pan"]
    tertiary_pan = condition["tertiary_pan"]
    movement = condition["movement"]
    width = condition["width"]
    frequency_offsets = (0.0, condition["frequency_offset"],
                         condition["tertiary_frequency_offset"])
    level_offsets = (0.0, condition["level_offset"],
                     condition["tertiary_level_offset"])
    common = {
        "seed": seed, "source_seed": source_seed, "sample_rate": 12000,
        "duration_s": 2.0, "placement_pan": 0.0, "movement_extent": movement,
        "movement_cycles": 1.0, "stereo_width": width, "source_level_db": -6.0,
    }
    single = SceneConfig(
        **common, source_count=1, source_kinds=(kinds[0],),
        source_pan_offsets=(primary_pan,), source_movement_extents=(movement,),
        source_frequency_offsets_hz=(0.0,), source_level_offsets_db=(0.0,),
    )
    triple = SceneConfig(
        **common, source_count=3, source_kinds=kinds,
        source_pan_offsets=(primary_pan, secondary_pan, tertiary_pan),
        source_movement_extents=(movement, movement, movement),
        source_frequency_offsets_hz=frequency_offsets,
        source_level_offsets_db=level_offsets,
    )
    rows = []
    for label, config, suffix in ((0, single, "single"), (1, triple, "triple")):
        wav = work / f"{index:05d}-{suffix}.wav"
        render_scene(config, wav)
        rows.append({
            "features": extract_audio_features(wav)["features"],
            "label": label,
            "condition": condition_name,
            "source_triplet": list(kinds),
            "secondary_level_offsets_db": list(level_offsets[1:]),
        })
    return rows


def _make_training_split(work: Path, split: str, count: int,
                         seed_offset: int) -> list[dict]:
    rows = []
    for i in range(count):
        seed = 810000 + seed_offset + i * 23
        source_seed = 910000 + seed_offset + i * 41
        rng = random.Random(1010000 + seed_offset + i * 59)
        primary, secondary = ALL_TRAIN_PAIRS[rng.randrange(len(ALL_TRAIN_PAIRS))]
        condition = _random_condition(rng)
        paired_rows = _render_pair(work, len(rows), seed, source_seed,
                                   primary, secondary,
                                   "domain_randomized_two_source_training", condition)
        for row in paired_rows:
            row["source_triplet"] = [primary, secondary, "none"]
            row["secondary_level_offsets_db"] = [row["secondary_level_offset_db"], 0.0]
        rows.extend(paired_rows)
    return rows


def _make_triple_test(work: Path, split: str, count: int,
                      seed_offset: int) -> list[dict]:
    rows = []
    for i in range(count):
        seed = 1110000 + seed_offset + i * 29
        source_seed = 1210000 + seed_offset + i * 43
        rng = random.Random(1310000 + seed_offset + i * 61)
        kinds = TEST_TRIPLETS[i % len(TEST_TRIPLETS)]
        if split == "general":
            sampled = _random_condition(rng)
            condition = {
                **sampled,
                "tertiary_pan": rng.uniform(-0.9, 0.9),
                "tertiary_frequency_offset": rng.choice((0.0, 35.0, 170.0, 260.0)),
                "tertiary_level_offset": rng.choice((-18.0, -6.0, 0.0, 6.0, 12.0)),
            }
            name = "heldout_three_source_generalization"
        elif split == "interaction":
            condition = {
                "primary_pan": -0.25, "secondary_pan": 0.45,
                "tertiary_pan": 0.80, "width": 0.80, "movement": 0.13,
                "frequency_offset": 35.0, "tertiary_frequency_offset": 35.0,
                "level_offset": 12.0, "tertiary_level_offset": -12.0,
            }
            name = "heldout_three_source_acoustic_corner"
        elif split == "levels":
            levels = ((-24.0, -24.0), (-24.0, 18.0),
                      (18.0, -24.0), (24.0, 24.0))
            level_a, level_b = levels[i % len(levels)]
            condition = {
                "primary_pan": -0.15, "secondary_pan": 0.15,
                "tertiary_pan": 0.45, "width": 0.0, "movement": 0.0,
                "frequency_offset": 170.0, "tertiary_frequency_offset": 260.0,
                "level_offset": level_a, "tertiary_level_offset": level_b,
            }
            name = "heldout_three_source_relative_levels"
        else:
            raise ValueError(f"unknown triple test split: {split}")
        rows.extend(_render_triple_pair(work, len(rows), seed, source_seed,
                                         kinds, name, condition))
    return rows


def _evaluate(rows: list[dict], transform, weights, threshold: float) -> dict:
    labels = [row["label"] for row in rows]
    scores = [_score(row, transform, weights) for row in rows]
    by_triplet = {}
    for triplet in sorted({tuple(row["source_triplet"]) for row in rows}):
        indices = [i for i, row in enumerate(rows)
                   if tuple(row["source_triplet"]) == triplet]
        by_triplet["+".join(triplet)] = _confusion(
            [labels[i] for i in indices], [scores[i] for i in indices], threshold)
    by_level = {}
    for level_pair in sorted({tuple(row["secondary_level_offsets_db"])
                               for row in rows}):
        indices = [i for i, row in enumerate(rows)
                   if tuple(row["secondary_level_offsets_db"]) == level_pair]
        by_level[str(level_pair)] = _confusion(
            [labels[i] for i in indices], [scores[i] for i in indices], threshold)
    return {
        "classification": _confusion(labels, scores, threshold),
        "roc_auc": _auc(labels, scores),
        "by_source_triplet": by_triplet,
        "by_secondary_level_offsets_db": by_level,
        "selective_risk_curve": _selective_risk(labels, scores, threshold),
        "score_distribution": {
            "single_source_mean": statistics.mean(
                s for y, s in zip(labels, scores) if y == 0),
            "three_source_mean": statistics.mean(
                s for y, s in zip(labels, scores) if y == 1),
        },
    }


def run_audit(output_dir: str | Path, train_scenarios: int = 80,
              validation_scenarios: int = 32, test_scenarios: int = 40,
              seed_offset: int = 0) -> dict:
    if min(train_scenarios, validation_scenarios, test_scenarios) < 4:
        raise ValueError("each split needs at least four paired scenarios")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="psychic-spatial-three-source-") as tmp:
        work = Path(tmp)
        train = _make_training_split(work, "train", train_scenarios, seed_offset)
        validation = _make_training_split(work, "validation", validation_scenarios,
                                          seed_offset + 1000000)
        test_general = _make_triple_test(work, "general", test_scenarios,
                                         seed_offset + 2000000)
        test_interaction = _make_triple_test(work, "interaction", test_scenarios,
                                             seed_offset + 3000000)
        test_levels = _make_triple_test(work, "levels", test_scenarios,
                                        seed_offset + 4000000)
        transform = _fit_transform(train)
        weights = _fit_binary_ridge(train, transform)
        val_labels = [row["label"] for row in validation]
        val_scores = [_score(row, transform, weights) for row in validation]
        threshold = _select_threshold(val_labels, val_scores)
        reports = {
            "validation": _evaluate(validation, transform, weights, threshold),
            "heldout_three_source_generalization": _evaluate(
                test_general, transform, weights, threshold),
            "heldout_three_source_acoustic_corner": _evaluate(
                test_interaction, transform, weights, threshold),
            "heldout_three_source_relative_levels": _evaluate(
                test_levels, transform, weights, threshold),
        }
    return {
        "schema_version": 1,
        "experiment": "two_source_trained_detector_on_three_source_mixtures",
        "model": "standardized_ridge_binary_score",
        "feature_schema_version": "0.6.0",
        "training": {
            "paired_scenarios": train_scenarios,
            "examples": len(train),
            "source_kinds": list(KINDS),
            "all_ordered_two_source_pairs_trained": [list(pair) for pair in ALL_TRAIN_PAIRS],
            "source_counts_seen_in_training": [1, 2],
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
            "source_count_seen_in_test": [1, 3],
            "source_count_three_seen_in_training": False,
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
                "all three source families are procedural, not recordings",
                "three-source construction does not establish perceived source count",
                "source count may be acoustically non-identifiable in stereo aggregates",
                "score margins can remain confidently wrong under domain shift",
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

"""Matched factorial robustness test for frequency-resolved spatial movement proxies.

All WAVs are temporary. Only aggregate paired deltas and coverage summaries are
written. This is a synthetic identifiability diagnostic, not a perceptual model.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import statistics
import tempfile
from collections import defaultdict
from pathlib import Path

try:
    from .frequency_resolved_spatial_ild import BAND_NAMES, measure_frequency_resolved_ild
    from .generator import SceneConfig, render_scene
except ImportError:
    from frequency_resolved_spatial_ild import BAND_NAMES, measure_frequency_resolved_ild
    from generator import SceneConfig, render_scene

RECIPES = (("harmonic", "harmonic"), ("harmonic", "noise"),
           ("harmonic", "percussive"))
FREQUENCY_OFFSETS_HZ = (0.0, 30.0, 180.0, 600.0)
MOVING_SOURCE_LEVEL_DB = (0.0, -12.0)
MOVEMENT_CYCLES = (0.5, 1.0, 2.0)
STEREO_WIDTH = (0.0, 0.5)
METRICS = ("std_ild_db", "p90_p10_ild_range_db")


def _percentile(values: list[float], q: float) -> float:
    values = sorted(values)
    if not values:
        return 0.0
    pos = (len(values) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return values[lo] * (hi - pos) + values[hi] * (pos - lo)


def _summary(values: list[float]) -> dict:
    return {
        "count": len(values),
        "median": statistics.median(values) if values else None,
        "p10": _percentile(values, 0.1) if values else None,
        "p90": _percentile(values, 0.9) if values else None,
        "positive_fraction": sum(v > 0 for v in values) / len(values) if values else None,
    }


def run_factorial(output_dir: str | Path, pairs_per_cell: int = 4,
                  seed_offset: int = 0) -> dict:
    if not isinstance(pairs_per_cell, int) or not 2 <= pairs_per_cell <= 20:
        raise ValueError("pairs_per_cell must be an integer in [2, 20]")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    factors = list(itertools.product(RECIPES, FREQUENCY_OFFSETS_HZ,
                                     MOVING_SOURCE_LEVEL_DB, MOVEMENT_CYCLES,
                                     STEREO_WIDTH))
    deltas = defaultdict(list)
    coverage = defaultdict(list)
    strata_count = 0
    with tempfile.TemporaryDirectory(prefix="psychic-movement-factorial-") as tmp:
        work = Path(tmp)
        for cell_index, (recipe, offset, moving_level, cycles, width) in enumerate(factors):
            strata_count += 1
            for pair_index in range(pairs_per_cell):
                seed = 910000 + seed_offset + cell_index * 1009 + pair_index * 37
                shared = dict(
                    seed=seed, source_seed=seed + 500000,
                    sample_rate=12000, duration_s=2.0, source_count=2,
                    source_level_db=-6.0,
                    source_level_offsets_db=(0.0, moving_level),
                    source_kinds=recipe,
                    source_pan_offsets=(-0.35, 0.35),
                    source_frequency_offsets_hz=(0.0, offset),
                    movement_cycles=cycles, stereo_width=width,
                )
                for condition, extent in (("static", 0.0), ("moving", 0.18)):
                    config = SceneConfig(
                        **shared,
                        source_movement_extents=(0.0, extent),
                    )
                    wav = work / f"{cell_index:03d}-{pair_index:02d}-{condition}.wav"
                    render_scene(config, wav)
                    measured = measure_frequency_resolved_ild(wav)
                    key = (recipe, offset, moving_level, cycles, width, pair_index)
                    for band in BAND_NAMES:
                        band_data = measured["band_summaries"][band]
                        coverage[(band, "static" if condition == "static" else "moving")].append(
                            band_data["valid_frame_fraction"])
                        for metric in METRICS:
                            value = band_data[metric]
                            if value is not None:
                                deltas[(key, band, metric, condition)] = value

    paired = defaultdict(list)
    for (key, band, metric, condition), value in deltas.items():
        if condition == "moving":
            static = deltas.get((key, band, metric, "static"))
            if static is not None:
                paired[(band, metric)].append(value - static)

    factor_summaries = {}
    for factor_name, factor_values in (
        ("recipe", RECIPES), ("frequency_offset_hz", FREQUENCY_OFFSETS_HZ),
        ("moving_source_level_db", MOVING_SOURCE_LEVEL_DB),
        ("movement_cycles", MOVEMENT_CYCLES), ("stereo_width", STEREO_WIDTH),
    ):
        factor_summaries[factor_name] = {}
        factor_index = {
            "recipe": 0, "frequency_offset_hz": 1,
            "moving_source_level_db": 2, "movement_cycles": 3,
            "stereo_width": 4,
        }[factor_name]
        for factor_value in factor_values:
            display = "+".join(factor_value) if isinstance(factor_value, tuple) else str(factor_value)
            cell_deltas = defaultdict(list)
            for (recipe, offset, level, cycles, width), band, metric, pair_index in []:
                pass
            for (key, band, metric, condition), value in deltas.items():
                factor_tuple = key[:5]
                if factor_tuple[factor_index] == factor_value and condition == "moving":
                    static = deltas.get((key, band, metric, "static"))
                    if static is not None:
                        cell_deltas[(band, metric)].append(value - static)
            factor_summaries[factor_name][display] = {
                band: {metric: _summary(cell_deltas[(band, metric)]) for metric in METRICS}
                for band in BAND_NAMES
            }

    return {
        "schema_version": 1,
        "experiment": "matched_frequency_movement_robustness_factorial",
        "seed_offset": seed_offset,
        "pairs_per_cell": pairs_per_cell,
        "factorial_cells": strata_count,
        "paired_scene_count": strata_count * pairs_per_cell,
        "rendered_scene_count": strata_count * pairs_per_cell * 2,
        "factors": {
            "source_recipes": [list(x) for x in RECIPES],
            "source_1_frequency_offset_hz": list(FREQUENCY_OFFSETS_HZ),
            "moving_source_level_db_relative_to_source_0": list(MOVING_SOURCE_LEVEL_DB),
            "movement_cycles_per_two_second_scene": list(MOVEMENT_CYCLES),
            "stereo_width": list(STEREO_WIDTH),
            "moving_source_pan_extent": 0.18,
            "static_source_pan_offsets": [-0.35, 0.35],
        },
        "paired_delta_moving_minus_static": {
            band: {metric: _summary(paired[(band, metric)]) for metric in METRICS}
            for band in BAND_NAMES
        },
        "factor_stratified_paired_deltas": factor_summaries,
        "valid_frame_fraction_median": {
            band: {
                condition: statistics.median(values)
                for condition, values in (
                    ("static", coverage[(band, "static")]),
                    ("moving", coverage[(band, "moving")]),
                ) if values
            } for band in BAND_NAMES
        },
        "estimator_fitted": False,
        "thresholds_calibrated": False,
        "human_gold_present": False,
        "audio_retention": "temporary WAVs deleted; aggregate summaries only",
        "interpretation_limit": (
            "synthetic matched counterfactuals only; source identity, perceptual motion, "
            "real-recording transfer, and source separation are not established"),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--pairs-per-cell", type=int, default=4)
    parser.add_argument("--seed-offset", type=int, default=0)
    args = parser.parse_args(argv)
    report = run_factorial(args.output_dir, args.pairs_per_cell, args.seed_offset)
    output = Path(args.report)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

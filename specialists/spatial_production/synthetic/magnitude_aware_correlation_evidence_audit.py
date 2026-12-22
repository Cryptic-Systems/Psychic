"""Magnitude-aware source-correlation and movement evidence-floor audit.

Procedural synthetic counterfactuals only. No classifier, fitted threshold,
per-scene retention, or production feature promotion.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import statistics
import tempfile
from pathlib import Path

try:
    from .generator import SceneConfig, render_scene
    from .time_frequency_spatial_cues import extract_time_frequency_cues
except ImportError:
    from generator import SceneConfig, render_scene
    from time_frequency_spatial_cues import extract_time_frequency_cues


CORRELATIONS = (0.0, 0.5, 0.9, 1.0)
LEVEL_DIFFERENCES_DB = (0.0, 12.0)
MOVEMENT_EXTENTS = (0.0, 0.05, 0.15, 0.45)
ENVELOPE_RECIPES = ("flat", "asymmetric")
MAGNITUDE_FLOORS_DB = (0.01, 0.03, 0.1)


def _median(values):
    return statistics.median(values) if values else None


def _quantile(values, fraction):
    ordered = sorted(values)
    if not ordered:
        return None
    position = (len(ordered) - 1) * fraction
    lower, upper = math.floor(position), math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] * (upper - position) + ordered[upper] * (position - lower)


def _condition_config(seed, rho, level_difference_db, movement_extent, envelope):
    if envelope == "flat":
        depths, rates, phases = (0.0, 0.0), (0.0, 0.0), (0.0, 0.0)
    else:
        depths, rates, phases = (0.25, 0.75), (0.7, 1.4), (0.0, 1.7)
    return SceneConfig(
        seed=seed,
        source_seed=seed + 9101,
        source_count=2,
        source_kinds=("noise", "noise"),
        source_waveform_group_ids=(0, 0),
        source_waveform_correlation=(rho, rho),
        source_level_offsets_db=(-level_difference_db / 2.0,
                                 level_difference_db / 2.0),
        source_pan_offsets=(-0.42, 0.42),
        source_movement_extents=(movement_extent, 0.0),
        source_envelope_modulation_depths=depths,
        source_envelope_modulation_rates_hz=rates,
        source_envelope_modulation_phases_rad=phases,
    )


def _transition_metrics(report):
    frames = [frame for frame in report["frames"] if frame["valid"]]
    frequencies = report["probe_frequencies_hz"]
    transitions = []
    for previous, current in zip(frames, frames[1:]):
        if len(previous["cues"]) != len(frequencies) or len(current["cues"]) != len(frequencies):
            continue
        deltas = [
            current["cues"][index]["ild_db_left_over_right"]
            - previous["cues"][index]["ild_db_left_over_right"]
            for index in range(len(frequencies))
        ]
        signs = [1 if value > 0 else -1 for value in deltas if abs(value) > 1e-6]
        if sum(abs(value) for value in deltas) < 1e-9 or len(signs) < 2:
            continue
        transitions.append({
            "sign_agreement": abs(sum(signs) / len(signs)),
            "median_abs_delta_db": _median([abs(value) for value in deltas]),
            "band_delta_spread_db": max(deltas) - min(deltas),
        })
    return report["valid_frame_fraction"], transitions


def run_evidence_floor_audit(output_dir, seeds=6, seed_offset=0):
    if not isinstance(seeds, int) or seeds < 6:
        raise ValueError("at least six seeds are required")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    conditions = list(itertools.product(
        CORRELATIONS, LEVEL_DIFFERENCES_DB, MOVEMENT_EXTENTS, ENVELOPE_RECIPES
    ))
    rows = {condition: [] for condition in conditions}
    with tempfile.TemporaryDirectory(dir=root) as temporary:
        temp = Path(temporary)
        for index in range(seeds):
            seed = seed_offset + index * 7919 + 190007
            for rho, level_delta, movement, envelope in conditions:
                name = f"rho{rho}-level{level_delta}-move{movement}-{envelope}-{seed}"
                wav = temp / f"{name}.wav"
                config = _condition_config(seed, rho, level_delta, movement, envelope)
                render_scene(config, wav)
                rows[(rho, level_delta, movement, envelope)].append(
                    _transition_metrics(extract_time_frequency_cues(wav))
                )
    summaries = []
    for (rho, level_delta, movement, envelope), scenes in rows.items():
        valid_fractions = [item[0] for item in scenes]
        transitions = [transition for _, items in scenes for transition in items]
        magnitudes = [item["median_abs_delta_db"] for item in transitions]
        signs = [item["sign_agreement"] for item in transitions]
        spreads = [item["band_delta_spread_db"] for item in transitions]
        floor_results = {}
        for floor in MAGNITUDE_FLOORS_DB:
            supported = [item for item in transitions
                         if item["median_abs_delta_db"] >= floor]
            floor_results[str(floor)] = {
                "supported_transition_count": len(supported),
                "support_fraction": (len(supported) / len(transitions)
                                     if transitions else 0.0),
                "median_sign_agreement_when_supported": _median(
                    [item["sign_agreement"] for item in supported]),
            }
        summaries.append({
            "rho": rho,
            "source_level_difference_db": level_delta,
            "moving_source_extent": movement,
            "envelope_recipe": envelope,
            "scene_count": len(scenes),
            "valid_frame_fraction_p50": _median(valid_fractions),
            "usable_transition_count": len(transitions),
            "median_abs_band_delta_db": _median(magnitudes),
            "median_cross_band_delta_sign_agreement": _median(signs),
            "median_cross_band_delta_spread_db": _median(spreads),
            "magnitude_floor_support": floor_results,
            "magnitude_p10_db": _quantile(magnitudes, 0.1),
            "magnitude_p90_db": _quantile(magnitudes, 0.9),
        })
    return {
        "schema_version": "0.1.0",
        "experiment": "magnitude_aware_source_correlation_evidence_floor",
        "seed_offset": seed_offset,
        "seeds_per_condition": seeds,
        "condition_count": len(conditions),
        "scene_count": len(conditions) * seeds,
        "correlations": list(CORRELATIONS),
        "source_level_differences_db": list(LEVEL_DIFFERENCES_DB),
        "movement_extents": list(MOVEMENT_EXTENTS),
        "envelope_recipes": list(ENVELOPE_RECIPES),
        "magnitude_floors_db": list(MAGNITUDE_FLOORS_DB),
        "conditions": summaries,
        "audio_retained": False,
        "per_scene_metrics_retained": False,
        "model_fitted": False,
        "threshold_selected": False,
        "production_features_changed": False,
        "truth_semantics": "synthetic renderer construction only; not perceptual labels",
        "limitations": [
            "procedural shared-noise correlation is not a real recording correlation model",
            "simplified stereo panning; no HRTF or measured-room binaural rendering",
            "magnitude floors are diagnostic probes, not selected thresholds",
            "movement extent is renderer construction truth, not perceptual movement",
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--seeds", type=int, default=6)
    parser.add_argument("--seed-offset", type=int, default=0)
    args = parser.parse_args(argv)
    report = run_evidence_floor_audit(args.output_dir, args.seeds, args.seed_offset)
    destination = Path(args.report)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, sort_keys=True) + "\\n",
                           encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

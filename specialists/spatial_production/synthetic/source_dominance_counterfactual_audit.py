"""Matched movement-versus-source-dominance counterfactual audit.

Synthetic renderer-setting experiments only. No model fitting or thresholds.
Generated audio and per-scene trajectories are temporary and never retained.
"""
from __future__ import annotations

import argparse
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


def _percentile(values, fraction):
    ordered = sorted(values)
    if not ordered:
        return None
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(len(ordered) - 1, lower + 1)
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def _summarize(report):
    frames = [frame for frame in report["frames"] if frame["valid"]]
    bands = []
    for index, frequency in enumerate(report["probe_frequencies_hz"]):
        values = [frame["cues"][index]["ild_db_left_over_right"] for frame in frames]
        if not values:
            continue
        steps = [abs(right - left) for left, right in zip(values, values[1:])]
        bands.append({
            "frequency_hz": frequency,
            "ild_p90_p10_range_db": _percentile(values, 0.9) - _percentile(values, 0.1),
            "median_abs_frame_step_db": statistics.median(steps) if steps else 0.0,
            "total_variation_db": sum(steps),
        })
    coherence = [value for value in report[
        "interframe_cross_spectral_coherence_by_frequency"].values()
        if value is not None]
    def median_metric(key):
        values = [row[key] for row in bands]
        return statistics.median(values) if values else None
    return {
        "valid_frame_fraction": report["valid_frame_fraction"],
        "median_band_ild_p90_p10_range_db": median_metric("ild_p90_p10_range_db"),
        "median_band_abs_frame_step_db": median_metric("median_abs_frame_step_db"),
        "median_band_total_variation_db": median_metric("total_variation_db"),
        "median_interframe_coherence": statistics.median(coherence) if coherence else None,
        "supported_band_count": len(bands),
    }


def run_audit(output_dir: str | Path, seeds: int = 16, seed_offset: int = 0) -> dict:
    if not isinstance(seeds, int) or seeds < 6:
        raise ValueError("at least six seeds are required")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    conditions = {
        "single_stationary_modulated": lambda seed: SceneConfig(
            seed=seed, source_seed=seed + 7001, source_count=1,
            source_kinds=("harmonic",), movement_extent=0.0,
            source_envelope_modulation_depths=(0.85,),
            source_envelope_modulation_rates_hz=(1.1,),
            source_envelope_modulation_phases_rad=(0.0,)),
        "single_moving_same_modulation": lambda seed: SceneConfig(
            seed=seed, source_seed=seed + 7001, source_count=1,
            source_kinds=("harmonic",), movement_extent=0.55,
            source_envelope_modulation_depths=(0.85,),
            source_envelope_modulation_rates_hz=(1.1,),
            source_envelope_modulation_phases_rad=(0.0,)),
        "single_moving_flat": lambda seed: SceneConfig(
            seed=seed, source_seed=seed + 7001, source_count=1,
            source_kinds=("harmonic",), movement_extent=0.55),
        "two_stationary_opposed_dominance": lambda seed: SceneConfig(
            seed=seed, source_seed=seed + 7001, source_count=2,
            source_kinds=("harmonic", "harmonic"),
            source_frequency_offsets_hz=(-90.0, 90.0),
            source_pan_offsets=(-0.5, 0.5),
            source_movement_extents=(0.0, 0.0),
            source_envelope_modulation_depths=(0.85, 0.85),
            source_envelope_modulation_rates_hz=(1.1, 1.1),
            source_envelope_modulation_phases_rad=(0.0, math.pi)),
        "two_stationary_inphase_dominance": lambda seed: SceneConfig(
            seed=seed, source_seed=seed + 7001, source_count=2,
            source_kinds=("harmonic", "harmonic"),
            source_frequency_offsets_hz=(-90.0, 90.0),
            source_pan_offsets=(-0.5, 0.5),
            source_movement_extents=(0.0, 0.0),
            source_envelope_modulation_depths=(0.85, 0.85),
            source_envelope_modulation_rates_hz=(1.1, 1.1),
            source_envelope_modulation_phases_rad=(0.0, 0.0)),
    }
    rows = {name: [] for name in conditions}
    with tempfile.TemporaryDirectory(dir=root) as temporary:
        temp = Path(temporary)
        for index in range(seeds):
            seed = seed_offset + index * 7919 + 101
            for name, factory in conditions.items():
                audio = temp / f"{name}-{seed}.wav"
                render_scene(factory(seed), audio)
                rows[name].append(_summarize(extract_time_frequency_cues(audio)))

    metrics = tuple(next(iter(rows.values()))[0].keys())
    summaries = {}
    for name, records in rows.items():
        summaries[name] = {
            "scene_count": len(records),
            **{
                metric: statistics.median([
                    record[metric] for record in records if record[metric] is not None
                ]) if any(record[metric] is not None for record in records) else None
                for metric in metrics
            },
        }
    paired = {}
    for moving_name, stationary_name in (
        ("single_moving_same_modulation", "single_stationary_modulated"),
        ("single_moving_flat", "single_stationary_modulated"),
    ):
        deltas = []
        for moving, stationary in zip(rows[moving_name], rows[stationary_name]):
            a = moving["median_band_ild_p90_p10_range_db"]
            b = stationary["median_band_ild_p90_p10_range_db"]
            if a is not None and b is not None:
                deltas.append(a - b)
        paired[f"{moving_name}_minus_{stationary_name}"] = {
            "paired_scene_count": len(deltas),
            "median_delta_p90_p10_ild_range_db": statistics.median(deltas) if deltas else None,
            "positive_count": sum(value > 0 for value in deltas),
            "negative_count": sum(value < 0 for value in deltas),
            "zero_count": sum(value == 0 for value in deltas),
        }
    return {
        "schema_version": "0.1.0",
        "experiment": "matched_movement_vs_source_dominance_counterfactuals",
        "seed_offset": seed_offset,
        "seeds_per_condition": seeds,
        "scene_count": seeds * len(conditions),
        "conditions": summaries,
        "paired_comparisons": paired,
        "audio_retained": False,
        "per_scene_trajectories_retained": False,
        "model_fitted": False,
        "threshold_selected": False,
        "truth_semantics": "synthetic renderer construction only; not perceptual labels",
        "limitations": [
            "amplitude modulation is a simplified controlled envelope, not a complete natural source model",
            "renderer is not HRTF or measured-room binaural ground truth",
            "fixed-frequency probes are not a full auditory filterbank",
            "summary statistics are descriptive and cannot establish perceptual movement",
            "same-pan or acoustically indistinguishable sources may be unidentifiable from stereo cues"
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--seeds", type=int, default=16)
    parser.add_argument("--seed-offset", type=int, default=0)
    args = parser.parse_args(argv)
    report = run_audit(args.output_dir, args.seeds, args.seed_offset)
    destination = Path(args.report)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, sort_keys=True) + "\\n",
                           encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

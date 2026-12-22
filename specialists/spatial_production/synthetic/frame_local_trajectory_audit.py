"""Frame-local cross-band trajectory diagnostics for Spatial counterfactuals.

Descriptive synthetic research only. No classifier, fitted threshold, or retained audio.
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


def _median(values):
    return statistics.median(values) if values else None


def _trajectory_metrics(report):
    frames = [row for row in report["frames"] if row["valid"]]
    frequencies = report["probe_frequencies_hz"]
    deltas_by_step = []
    for previous, current in zip(frames, frames[1:]):
        if len(previous["cues"]) != len(frequencies) or len(current["cues"]) != len(frequencies):
            continue
        deltas = [
            current["cues"][index]["ild_db_left_over_right"]
            - previous["cues"][index]["ild_db_left_over_right"]
            for index in range(len(frequencies))
        ]
        if sum(abs(value) for value in deltas) < 1e-9:
            continue
        nonzero_signs = [1 if value > 0 else -1 for value in deltas if abs(value) > 1e-6]
        if len(nonzero_signs) < 2:
            continue
        sign_agreement = abs(sum(nonzero_signs) / len(nonzero_signs))
        deltas_by_step.append({
            "sign_agreement": sign_agreement,
            "median_abs_delta_db": _median([abs(value) for value in deltas]),
            "band_delta_spread_db": max(deltas) - min(deltas),
        })
    return {
        "valid_frame_fraction": report["valid_frame_fraction"],
        "usable_transition_count": len(deltas_by_step),
        "median_cross_band_delta_sign_agreement": _median(
            [row["sign_agreement"] for row in deltas_by_step]),
        "median_abs_band_delta_db": _median(
            [row["median_abs_delta_db"] for row in deltas_by_step]),
        "median_cross_band_delta_spread_db": _median(
            [row["band_delta_spread_db"] for row in deltas_by_step]),
    }


def run_audit(output_dir: str | Path, seeds: int = 12, seed_offset: int = 0) -> dict:
    if not isinstance(seeds, int) or seeds < 6:
        raise ValueError("at least six seeds are required")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    conditions = {
        "single_moving_broadband": lambda seed: SceneConfig(
            seed=seed, source_seed=seed + 9101, source_count=1,
            source_kinds=("noise",), movement_extent=0.55),
        "two_stationary_broadband_opposed_envelopes": lambda seed: SceneConfig(
            seed=seed, source_seed=seed + 9101, source_count=2,
            source_kinds=("noise", "noise"),
            source_pan_offsets=(-0.5, 0.5),
            source_movement_extents=(0.0, 0.0),
            source_envelope_modulation_depths=(0.85, 0.85),
            source_envelope_modulation_rates_hz=(1.1, 1.1),
            source_envelope_modulation_phases_rad=(0.0, math.pi)),
        "two_stationary_broadband_inphase_envelopes": lambda seed: SceneConfig(
            seed=seed, source_seed=seed + 9101, source_count=2,
            source_kinds=("noise", "noise"),
            source_frequency_offsets_hz=(-80.0, 80.0),
            source_pan_offsets=(-0.5, 0.5),
            source_movement_extents=(0.0, 0.0),
            source_envelope_modulation_depths=(0.85, 0.85),
            source_envelope_modulation_rates_hz=(1.1, 1.1),
            source_envelope_modulation_phases_rad=(0.0, 0.0)),
        "two_stationary_broadband_independent_envelopes": lambda seed: SceneConfig(
            seed=seed, source_seed=seed + 9101, source_count=2,
            source_kinds=("noise", "noise"),
            source_envelope_modulation_depths=(0.35 + (seed % 4) * 0.15, 0.25 + (seed % 5) * 0.14),
            source_envelope_modulation_rates_hz=(0.35 + (seed % 7) * 0.21, 0.55 + (seed % 5) * 0.43),
            source_envelope_modulation_phases_rad=((seed * 0.173) % (2.0 * math.pi), (seed * 0.317 + 1.1) % (2.0 * math.pi)),
            source_pan_offsets=(-0.5, 0.5),
            source_movement_extents=(0.0, 0.0),
            source_level_offsets_db=(-18.0 + (seed % 7) * 2.0, 0.0),
            source_envelope_modulation_depths=(0.85, 0.85),
            source_envelope_modulation_rates_hz=(1.1, 1.1),
            source_envelope_modulation_phases_rad=(0.0, math.pi)),
        "one_moving_one_static_broadband": lambda seed: SceneConfig(
            seed=seed, source_seed=seed + 9101, source_count=2,
            source_kinds=("noise", "noise"),
            source_pan_offsets=(-0.25, 0.25),
            source_movement_extents=(0.45, 0.0),
            source_envelope_modulation_depths=(0.4, 0.8),
            source_envelope_modulation_rates_hz=(0.7, 1.4),
            source_envelope_modulation_phases_rad=((seed * 0.173) % (2.0 * math.pi), (seed * 0.317 + 1.1) % (2.0 * math.pi))),
        "two_stationary_same_pan": lambda seed: SceneConfig(
            seed=seed, source_seed=seed + 9101, source_count=2,
            source_kinds=("noise", "noise"),
            source_pan_offsets=(0.0, 0.0),
            source_movement_extents=(0.0, 0.0)),
    }
    rows = {name: [] for name in conditions}
    with tempfile.TemporaryDirectory(dir=root) as temporary:
        temp = Path(temporary)
        for index in range(seeds):
            seed = seed_offset + index * 6151 + 211
            for name, factory in conditions.items():
                audio = temp / f"{name}-{seed}.wav"
                render_scene(factory(seed), audio)
                rows[name].append(_trajectory_metrics(extract_time_frequency_cues(audio)))
    summaries = {}
    metric_names = tuple(next(iter(rows.values()))[0].keys())
    for name, records in rows.items():
        summaries[name] = {
            "scene_count": len(records),
            **{
                metric: _median([row[metric] for row in records if row[metric] is not None])
                for metric in metric_names
            },
        }
    return {
        "schema_version": "0.2.0",
        "experiment": "frame_local_cross_band_trajectory_stress_counterfactuals",
        "seed_offset": seed_offset,
        "seeds_per_condition": seeds,
        "scene_count": seeds * len(conditions),
        "conditions": summaries,
        "audio_retained": False,
        "per_scene_trajectories_retained": False,
        "model_fitted": False,
        "threshold_selected": False,
        "truth_semantics": "synthetic renderer construction only; not perceptual labels",
        "interpretation_guardrail": (
            "all multi-source conditions use broadband noise; frequency offsets are "
            "not a spectral-separation control. Cross-band sign agreement is "
            "descriptive only and may fail under other source envelopes, levels, "
            "correlations, reverberation, or moving-plus-static mixtures"
        ),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--seeds", type=int, default=12)
    parser.add_argument("--seed-offset", type=int, default=0)
    args = parser.parse_args(argv)
    report = run_audit(args.output_dir, args.seeds, args.seed_offset)
    destination = Path(args.report)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

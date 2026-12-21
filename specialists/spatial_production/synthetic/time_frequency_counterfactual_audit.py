"""Matched time-frequency spatial-cue counterfactual audit (synthetic only)."""
from __future__ import annotations

import argparse
import json
import statistics
import tempfile
from pathlib import Path

try:
    from .generator import SceneConfig, render_scene
    from .time_frequency_spatial_cues import extract_time_frequency_cues
except ImportError:
    from generator import SceneConfig, render_scene
    from time_frequency_spatial_cues import extract_time_frequency_cues


def _summarize(report):
    valid = [frame for frame in report["frames"] if frame["valid"]]
    by_frequency = {}
    for index, frequency in enumerate(report["probe_frequencies_hz"]):
        values = [frame["cues"][index]["ild_db_left_over_right"] for frame in valid]
        by_frequency[str(frequency)] = statistics.median(values) if values else None
    supported = [value for value in by_frequency.values() if value is not None]
    cross_band_spread = (max(supported) - min(supported)) if len(supported) >= 2 else None
    temporal_ild_range = {}
    for index, frequency in enumerate(report["probe_frequencies_hz"]):
        values = [frame["cues"][index]["ild_db_left_over_right"] for frame in valid]
        temporal_ild_range[str(frequency)] = max(values) - min(values) if values else None
    temporal_values = [x for x in temporal_ild_range.values() if x is not None]
    coherence = [x for x in report["interframe_cross_spectral_coherence_by_frequency"].values()
                 if x is not None]
    return {
        "valid_frame_fraction": report["valid_frame_fraction"],
        "median_band_ild_spread_db": cross_band_spread,
        "median_band_temporal_ild_range_db": statistics.median(temporal_values) if temporal_values else None,
        "median_interframe_coherence": statistics.median(coherence) if coherence else None,
    }


def run_audit(output_dir: str | Path, seeds: int = 12, seed_offset: int = 0) -> dict:
    if seeds < 4:
        raise ValueError("at least four seeds are required")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    conditions = {
        "single_frequency_panned": lambda seed: SceneConfig(
            seed=seed, source_count=1, source_pan_low_offsets=(-0.45,),
            source_pan_high_offsets=(0.45,), frequency_pan_crossover_hz=700.0,
            source_kinds=("harmonic",), source_seed=seed + 901),
        "two_stationary_spectrally_separated": lambda seed: SceneConfig(
            seed=seed, source_count=2, source_pan_offsets=(-0.55, 0.55),
            source_movement_extents=(0.0, 0.0), source_frequency_offsets_hz=(-90.0, 90.0),
            source_kinds=("harmonic", "harmonic"), source_seed=seed + 901),
        "two_stationary_spectrally_overlapping": lambda seed: SceneConfig(
            seed=seed, source_count=2, source_pan_offsets=(-0.55, 0.55),
            source_movement_extents=(0.0, 0.0), source_frequency_offsets_hz=(-8.0, 8.0),
            source_kinds=("harmonic", "harmonic"), source_seed=seed + 901),
        "two_stationary_same_pan": lambda seed: SceneConfig(
            seed=seed, source_count=2, source_pan_offsets=(0.0, 0.0),
            source_movement_extents=(0.0, 0.0), source_frequency_offsets_hz=(-90.0, 90.0),
            source_kinds=("harmonic", "harmonic"), source_seed=seed + 901),
        "single_moving_source": lambda seed: SceneConfig(
            seed=seed, source_count=1, placement_pan=0.0, movement_extent=0.55,
            source_kinds=("harmonic",), source_seed=seed + 901),
        "one_moving_one_static": lambda seed: SceneConfig(
            seed=seed, source_count=2, source_pan_offsets=(-0.45, 0.45),
            source_movement_extents=(0.45, 0.0), source_frequency_offsets_hz=(-90.0, 90.0),
            source_kinds=("harmonic", "noise"), source_seed=seed + 901),
    }
    summaries = {}
    all_scene_count = 0
    with tempfile.TemporaryDirectory(dir=root) as temporary:
        temp = Path(temporary)
        for name, config_factory in conditions.items():
            rows = []
            for index in range(seeds):
                seed = seed_offset + index * 7919 + 31
                audio = temp / f"{name}-{seed}.wav"
                render_scene(config_factory(seed), audio)
                cues = extract_time_frequency_cues(audio)
                rows.append(_summarize(cues))
                all_scene_count += 1
            summaries[name] = {
                metric: statistics.median([row[metric] for row in rows if row[metric] is not None])
                if any(row[metric] is not None for row in rows) else None
                for metric in rows[0]
            }
            summaries[name]["scene_count"] = len(rows)
    return {
        "schema_version": "0.1.0",
        "experiment": "matched_time_frequency_spatial_cue_counterfactuals",
        "seed_offset": seed_offset,
        "scene_count": all_scene_count,
        "seeds_per_condition": seeds,
        "conditions": summaries,
        "audio_retained": False,
        "per_scene_features_retained": False,
        "model_fitted": False,
        "threshold_selected": False,
        "truth_semantics": "synthetic renderer construction only; not perceptual labels",
        "limitations": [
            "current renderer is not HRTF or measured-room binaural ground truth",
            "fixed-frequency probes are not a full-resolution auditory filterbank",
            "summary statistics are descriptive and not a classifier or calibrated confidence",
            "spectral overlap is a controlled renderer probe, not a complete masking model"
        ]
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--seeds", type=int, default=12)
    parser.add_argument("--seed-offset", type=int, default=0)
    args = parser.parse_args(argv)
    report = run_audit(args.output_dir, args.seeds, args.seed_offset)
    Path(args.report).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                 encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

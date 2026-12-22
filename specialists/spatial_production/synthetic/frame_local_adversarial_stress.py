"""Adversarial stress audit for frame-local cross-band movement diagnostics.

Synthetic renderer-setting counterfactuals only. No classifier, threshold, or audio retained.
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
    from .generator import SceneConfig, render_scene
    from .frame_local_trajectory_audit import _trajectory_metrics
    from .time_frequency_spatial_cues import extract_time_frequency_cues
except ImportError:
    from generator import SceneConfig, render_scene
    from frame_local_trajectory_audit import _trajectory_metrics
    from time_frequency_spatial_cues import extract_time_frequency_cues


def _quantile(values, fraction):
    ordered = sorted(values)
    if not ordered:
        return None
    position = (len(ordered) - 1) * fraction
    lower = int(math.floor(position))
    upper = int(math.ceil(position))
    if lower == upper:
        return ordered[lower]
    return ordered[lower] * (upper - position) + ordered[upper] * (position - lower)


def _factory(name, seed):
    rng = random.Random(seed * 7919 + 31)
    pan = rng.uniform(0.28, 0.78)
    depth_a, depth_b = rng.uniform(0.05, 0.90), rng.uniform(0.05, 0.90)
    rate_a, rate_b = rng.uniform(0.15, 4.5), rng.uniform(0.15, 4.5)
    phase_a, phase_b = rng.uniform(-math.pi, math.pi), rng.uniform(-math.pi, math.pi)
    level = rng.uniform(-24.0, 12.0)
    common = dict(seed=seed, source_seed=seed + 9101, source_kinds=("noise", "noise"))
    if name == "moving_reference":
        return SceneConfig(**{**common, "source_count": 1, "source_kinds": ("noise",),
                              "movement_extent": rng.uniform(0.30, 0.75),
                              "placement_pan": rng.uniform(-0.15, 0.15)})
    if name == "moving_frequency_dependent_pan":
        return SceneConfig(**{**common, "source_count": 1, "source_kinds": ("noise",),
                              "movement_extent": rng.uniform(0.30, 0.75),
                              "placement_pan": rng.uniform(-0.10, 0.10),
                              "source_pan_low_offsets": (rng.uniform(-0.65, 0.65),),
                              "source_pan_high_offsets": (rng.uniform(-0.65, 0.65),),
                              "frequency_pan_crossover_hz": rng.choice((350.0, 700.0, 1400.0))})
    if name in ("stationary_independent_envelopes", "stationary_reverb_width"):
        return SceneConfig(**{**common, "source_count": 2,
                              "source_pan_offsets": (-pan, pan),
                              "source_movement_extents": (0.0, 0.0),
                              "source_level_offsets_db": (level, 0.0),
                              "source_envelope_modulation_depths": (depth_a, depth_b),
                              "source_envelope_modulation_rates_hz": (rate_a, rate_b),
                              "source_envelope_modulation_phases_rad": (phase_a, phase_b),
                              "stereo_width": rng.uniform(0.0, 1.0) if name.endswith("width") else 0.0,
                              "reverb_decay_s": rng.uniform(0.15, 1.8) if name.endswith("width") else 0.0,
                              "direct_to_reverb_db": rng.uniform(6.0, 24.0)})
    if name == "stationary_near_same_pan":
        center = rng.uniform(-0.6, 0.6)
        separation = rng.uniform(0.0, 0.08)
        return SceneConfig(**{**common, "source_count": 2,
                              "source_pan_offsets": (center - separation / 2, center + separation / 2),
                              "source_movement_extents": (0.0, 0.0),
                              "source_level_offsets_db": (level, 0.0),
                              "source_envelope_modulation_depths": (depth_a, depth_b),
                              "source_envelope_modulation_rates_hz": (rate_a, rate_b),
                              "source_envelope_modulation_phases_rad": (phase_a, phase_b)})
    if name == "moving_plus_stationary":
        return SceneConfig(**{**common, "source_count": 2,
                              "source_pan_offsets": (-pan / 2, pan / 2),
                              "source_movement_extents": (rng.uniform(0.25, 0.65), 0.0),
                              "source_level_offsets_db": (level, 0.0),
                              "source_envelope_modulation_depths": (depth_a, depth_b),
                              "source_envelope_modulation_rates_hz": (rate_a, rate_b),
                              "source_envelope_modulation_phases_rad": (phase_a, phase_b),
                              "stereo_width": rng.uniform(0.0, 0.5),
                              "reverb_decay_s": rng.uniform(0.0, 0.8)})
    if name == "stationary_dominance_crossover":
        # Opposing, independently modulated sources with a deliberately changing
        # relative level; this tests whether dominance changes mimic a moving source.
        return SceneConfig(**{**common, "source_count": 2,
                              "source_pan_offsets": (-pan, pan),
                              "source_movement_extents": (0.0, 0.0),
                              "source_level_offsets_db": (0.0, rng.uniform(-18.0, 18.0)),
                              "source_envelope_modulation_depths": (0.85, 0.85),
                              "source_envelope_modulation_rates_hz": (rng.uniform(0.2, 1.2), rng.uniform(0.2, 1.2)),
                              "source_envelope_modulation_phases_rad": (phase_a, phase_b)})
    raise KeyError(name)


def run_stress_audit(output_dir: str | Path, seeds: int = 8, seed_offset: int = 0) -> dict:
    if not isinstance(seeds, int) or seeds < 6:
        raise ValueError("at least six seeds are required")
    conditions = (
        "moving_reference",
        "moving_frequency_dependent_pan",
        "stationary_independent_envelopes",
        "stationary_reverb_width",
        "stationary_near_same_pan",
        "moving_plus_stationary",
        "stationary_dominance_crossover",
    )
    records = {name: [] for name in conditions}
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as temporary:
        temp = Path(temporary)
        for index in range(seeds):
            seed = seed_offset + index * 6151 + 50021
            for name in conditions:
                audio = temp / f"{name}-{seed}.wav"
                render_scene(_factory(name, seed), audio)
                records[name].append(_trajectory_metrics(extract_time_frequency_cues(audio)))
    metric_names = (
        "valid_frame_fraction",
        "usable_transition_count",
        "median_cross_band_delta_sign_agreement",
        "median_abs_band_delta_db",
        "median_cross_band_delta_spread_db",
    )
    summaries = {}
    for name, scenes in records.items():
        summary = {"scene_count": len(scenes)}
        for metric in metric_names:
            values = [row[metric] for row in scenes if row[metric] is not None]
            summary[metric] = {
                "n": len(values),
                "p10": _quantile(values, 0.10),
                "p50": _quantile(values, 0.50),
                "p90": _quantile(values, 0.90),
            }
        summaries[name] = summary
    return {
        "schema_version": "0.1.0",
        "experiment": "frame_local_adversarial_stress_counterfactuals",
        "seed_offset": seed_offset,
        "seeds_per_condition": seeds,
        "scene_count": seeds * len(conditions),
        "conditions": summaries,
        "audio_retained": False,
        "per_scene_metrics_retained": False,
        "model_fitted": False,
        "threshold_selected": False,
        "source_correlation_control": "not explicitly controlled; sources use deterministic independent source-index waveforms",
        "truth_semantics": "synthetic renderer construction only; not perceptual labels",
        "interpretation_guardrail": (
            "descriptive diagnostic only; simplified stereo panning and synthetic feedback-delay reverb; "
            "frequency-dependent panning is a renderer stressor, not a physical HRTF model"
        ),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--seeds", type=int, default=8)
    parser.add_argument("--seed-offset", type=int, default=0)
    args = parser.parse_args(argv)
    report = run_stress_audit(args.output_dir, args.seeds, args.seed_offset)
    destination = Path(args.report)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

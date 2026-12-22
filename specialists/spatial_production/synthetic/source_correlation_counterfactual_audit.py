"""Matched source-waveform correlation counterfactual audit; no model fitting."""
from __future__ import annotations

import argparse
import json
import math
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
    values = sorted(values)
    if not values:
        return None
    p = (len(values) - 1) * fraction
    lo, hi = math.floor(p), math.ceil(p)
    return values[lo] if lo == hi else values[lo] * (hi - p) + values[hi] * (p - lo)


def _config(condition, seed):
    correlations = {
        "stationary_independent": 0.0,
        "stationary_partial": 0.5,
        "stationary_identical": 1.0,
        "mixed_independent": 0.0,
        "mixed_partial": 0.5,
        "mixed_identical": 1.0,
    }
    if condition == "moving_single_reference":
        return SceneConfig(seed=seed, source_seed=seed + 9101, source_count=1,
            source_kinds=("noise",), movement_extent=0.45, placement_pan=0.0)
    rho = correlations[condition]
    moving = condition.startswith("mixed_")
    return SceneConfig(
        seed=seed, source_seed=seed + 9101, source_count=2,
        source_kinds=("noise", "noise"),
        source_waveform_group_ids=(0, 0),
        source_waveform_correlation=(rho, rho),
        source_pan_offsets=(-0.42, 0.42),
        source_movement_extents=((0.42, 0.0) if moving else (0.0, 0.0)),
        source_level_offsets_db=(0.0, 0.0),
        source_envelope_modulation_depths=(0.0, 0.0),
        source_envelope_modulation_rates_hz=(0.0, 0.0),
        source_envelope_modulation_phases_rad=(0.0, 0.0),
    )


def run_correlation_audit(output_dir, seeds=8, seed_offset=0):
    if not isinstance(seeds, int) or seeds < 6:
        raise ValueError("at least six seeds are required")
    conditions = (
        "moving_single_reference", "stationary_independent",
        "stationary_partial", "stationary_identical",
        "mixed_independent", "mixed_partial", "mixed_identical",
    )
    metrics = ("valid_frame_fraction", "usable_transition_count",
               "median_cross_band_delta_sign_agreement",
               "median_abs_band_delta_db", "median_cross_band_delta_spread_db")
    rows = {name: [] for name in conditions}
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        temp = Path(tmp)
        for i in range(seeds):
            seed = seed_offset + 7103 * i + 88001
            for name in conditions:
                wav = temp / f"{name}-{seed}.wav"
                render_scene(_config(name, seed), wav)
                rows[name].append(_trajectory_metrics(extract_time_frequency_cues(wav)))
    summaries = {}
    for name, scenes in rows.items():
        summary = {"scene_count": len(scenes)}
        for metric in metrics:
            values = [r[metric] for r in scenes if r[metric] is not None]
            summary[metric] = {"n": len(values),
                "p10": _quantile(values, .10), "p50": _quantile(values, .50),
                "p90": _quantile(values, .90)}
        summaries[name] = summary
    return {
        "schema_version": "0.1.0",
        "experiment": "matched_source_waveform_correlation_counterfactuals",
        "seed_offset": seed_offset, "seeds_per_condition": seeds,
        "scene_count": seeds * len(conditions), "conditions": summaries,
        "waveform_correlation": "controlled shared-noise mixture; rho in {0, 0.5, 1}",
        "matched_recipe": "noise sources, equal levels, equal zero-depth envelopes, fixed opposing pans",
        "audio_retained": False, "per_scene_metrics_retained": False,
        "model_fitted": False, "threshold_selected": False,
        "truth_semantics": "synthetic renderer construction only; not perceptual labels",
        "limitations": [
            "correlation is controlled at procedural waveform-noise generation, not a real source-recording model",
            "simplified stereo panning; no HRTF or measured-room binaural rendering",
            "source motion is renderer construction truth, not perceptual motion annotation",
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--seeds", type=int, default=8)
    parser.add_argument("--seed-offset", type=int, default=0)
    args = parser.parse_args(argv)
    report = run_correlation_audit(args.output_dir, args.seeds, args.seed_offset)
    path = Path(args.report)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

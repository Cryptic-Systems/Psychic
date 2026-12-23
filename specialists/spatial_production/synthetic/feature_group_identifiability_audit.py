"""Feature-group identifiability audit using matched synthetic audio pairs.

Only aggregate paired deltas are retained. Generator settings are never passed to
audio feature extraction and are used solely to define controlled interventions.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import tempfile
from dataclasses import replace
from pathlib import Path

try:
    from .feature_extraction import extract_audio_features
    from .generator import SceneConfig, render_scene
except ImportError:
    from feature_extraction import extract_audio_features
    from generator import SceneConfig, render_scene

FEATURE_GROUPS = {
    "temporal_movement": (
        "ild_std_db", "ild_range_db", "ild_mean_absolute_step_db",
        "ild_linear_slope_db_per_s", "pan_position_std",
        "pan_position_p90_p10_range", "pan_total_variation",
        "pan_directional_consistency", "pan_direction_reversals",
        "pan_autocorrelation_peak", "pan_autocorrelation_peak_lag_windows",
    ),
    "interchannel_level": ("ild_mean_db", "channel_balance_db_left_over_right"),
    "interchannel_coherence_width": ("mid_side_energy_ratio_db", "interchannel_correlation"),
    "spectral_content": (
        "content_zero_crossing_rate", "content_crest_factor_db",
        "content_rms_envelope_cv", "content_transient_ratio",
        "content_spectral_flatness", "content_spectral_centroid_hz",
    ),
}
INTERVENTIONS = {
    "intended_movement": "temporal_movement",
    "static_geometry": "interchannel_level",
    "stereo_width": "interchannel_coherence_width",
    "source_content": "spectral_content",
    "global_level": "global_level",
}


def _valid(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _extract(config, path):
    render_scene(config, path)
    return extract_audio_features(path)["features"]


def _pair_summary(before, after):
    deltas = [float(b) - float(a) for a, b in zip(before, after)
              if _valid(a) and _valid(b)]
    if not deltas:
        return {"valid_pairs": 0, "median_delta": None,
                "median_absolute_delta": None, "p10_delta": None, "p90_delta": None}
    ordered = sorted(deltas)
    return {
        "valid_pairs": len(deltas),
        "median_delta": statistics.median(deltas),
        "median_absolute_delta": statistics.median(abs(x) for x in deltas),
        "p10_delta": ordered[max(0, int((len(ordered) - 1) * 0.1))],
        "p90_delta": ordered[min(len(ordered) - 1, int((len(ordered) - 1) * 0.9))],
    }


def run_feature_group_identifiability_audit(output_dir, seed_count=12, seed_offset=730000):
    if not isinstance(seed_count, int) or isinstance(seed_count, bool) or seed_count < 4:
        raise ValueError("seed_count must be an integer of at least four")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    # Each intervention changes one declared construction factor while retaining
    # the paired seed/source seed. This is a sensitivity audit, not perceptual truth.
    specs = {
        "intended_movement": (
            dict(source_count=1, source_kinds=("harmonic",), source_pan_offsets=(0.0,),
                 source_movement_extents=(0.0,), stereo_width=0.0, source_level_db=-9.0),
            {"source_movement_extents": (0.5,)},
        ),
        "static_geometry": (
            dict(source_count=2, source_kinds=("harmonic", "noise"),
                 source_pan_offsets=(-0.1, 0.1), source_movement_extents=(0.0, 0.0),
                 stereo_width=0.0, source_level_db=-9.0),
            {"source_pan_offsets": (-0.55, 0.55)},
        ),
        "stereo_width": (
            dict(source_count=2, source_kinds=("harmonic", "noise"),
                 source_pan_offsets=(-0.25, 0.25), source_movement_extents=(0.0, 0.0),
                 stereo_width=0.0, source_level_db=-9.0),
            {"stereo_width": 0.8},
        ),
        "source_content": (
            dict(source_count=1, source_kinds=("harmonic",), source_pan_offsets=(0.0,),
                 source_movement_extents=(0.0,), stereo_width=0.0, source_level_db=-9.0),
            {"source_kinds": ("noise",)},
        ),
        "global_level": (
            dict(source_count=1, source_kinds=("harmonic",), source_pan_offsets=(0.0,),
                 source_movement_extents=(0.0,), stereo_width=0.0, source_level_db=-18.0),
            {"source_level_db": -3.0},
        ),
    }
    results = {}
    rendered = 0
    with tempfile.TemporaryDirectory(prefix="psychic-feature-groups-", dir=root) as tmp:
        work = Path(tmp)
        for intervention, (base_fields, changes) in specs.items():
            before = {}
            after = {}
            for i in range(seed_count):
                seed = seed_offset + i * 7919 + 31
                base = SceneConfig(seed=seed, source_seed=seed + 17011,
                                   sample_rate=12000, duration_s=1.5,
                                   reverb_decay_s=0.0, **base_fields)
                variant = replace(base, **changes)
                a = _extract(base, work / f"{intervention}-{seed}-a.wav")
                b = _extract(variant, work / f"{intervention}-{seed}-b.wav")
                rendered += 2
                for name in a:
                    before.setdefault(name, []).append(a[name])
                    after.setdefault(name, []).append(b.get(name))
            results[intervention] = {
                "intended_group": INTERVENTIONS[intervention],
                "feature_effects": {
                    name: _pair_summary(before[name], after[name])
                    for name in sorted(before)
                },
                "group_effects": {
                    group: {
                        "median_absolute_delta_across_features": statistics.median(
                            _pair_summary(before[name], after[name])["median_absolute_delta"]
                            for name in names
                            if _pair_summary(before[name], after[name])["median_absolute_delta"] is not None
                        ) if any(_pair_summary(before[name], after[name])["median_absolute_delta"] is not None
                                 for name in names) else None,
                        "features": list(names),
                    }
                    for group, names in FEATURE_GROUPS.items()
                },
            }
    return {
        "schema_version": "1.0.0",
        "experiment": "spatial_feature_group_identifiability",
        "seed_count_per_intervention": seed_count,
        "rendered_scene_count": rendered,
        "feature_groups": {k: list(v) for k, v in FEATURE_GROUPS.items()},
        "interventions": results,
        "global_level_feature_coverage": "no dedicated absolute loudness/RMS feature exists in the current 21-feature schema; global-level intervention is a negative/control audit of incidental sensitivity only",
        "audio_retained": False,
        "per_scene_features_retained": False,
        "generator_settings_passed_to_extractor": False,
        "model_fitted": False,
        "production_features_changed": False,
        "truth_semantics": "synthetic construction factors only; not perceptual ground truth",
        "limitations": [
            "procedural source recipes do not establish transfer to real recordings",
            "feature-group deltas are native-unit sensitivities, not directly comparable salience scores",
            "single-factor tests do not identify all interactions",
            "the current schema lacks an explicit calibrated absolute loudness measure",
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--seeds", type=int, default=12)
    args = parser.parse_args(argv)
    report = run_feature_group_identifiability_audit(args.output_dir, args.seeds)
    destination = Path(args.report)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

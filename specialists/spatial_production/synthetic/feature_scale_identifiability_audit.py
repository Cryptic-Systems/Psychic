"""Feature-scaled matched-pair audit of existing audio-only Spatial features.

Generates ephemeral synthetic WAVs, extracts features without config metadata,
and retains aggregate summaries only. Construction settings are not perceptual truth.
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
    from .feature_extraction import FEATURE_NAMES, extract_audio_features
    from .feature_scale import summarize_paired_feature_effect
    from .generator import SceneConfig, render_scene
except ImportError:
    from feature_extraction import FEATURE_NAMES, extract_audio_features
    from feature_scale import summarize_paired_feature_effect
    from generator import SceneConfig, render_scene


FAMILIES = {
    "movement": {
        "baseline": {"source_count": 1, "source_kinds": ("harmonic",),
                     "source_pan_offsets": (0.0,), "source_movement_extents": (0.0,),
                     "stereo_width": 0.0},
        "treatments": {
            "extent_0.2": {"source_movement_extents": (0.2,)},
            "extent_0.5": {"source_movement_extents": (0.5,)},
        },
    },
    "source_geometry": {
        "baseline": {"source_count": 2, "source_kinds": ("harmonic", "noise"),
                     "source_pan_offsets": (-0.1, 0.1),
                     "source_movement_extents": (0.0, 0.0), "stereo_width": 0.0},
        "treatments": {
            "pan_separation_0.6": {"source_pan_offsets": (-0.3, 0.3)},
            "pan_separation_1.2": {"source_pan_offsets": (-0.6, 0.6)},
        },
    },
    "stereo_width": {
        "baseline": {"source_count": 2, "source_kinds": ("harmonic", "noise"),
                     "source_pan_offsets": (-0.25, 0.25),
                     "source_movement_extents": (0.0, 0.0), "stereo_width": 0.0},
        "treatments": {
            "width_0.4": {"stereo_width": 0.4},
            "width_0.8": {"stereo_width": 0.8},
        },
    },
}


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _extract(config, path):
    render_scene(config, path)
    return extract_audio_features(path)["features"]


def _summarize_feature(baselines, treatments):
    paired_baseline = []
    paired_treatment = []
    for before, after in zip(baselines, treatments):
        if _finite(before) and _finite(after):
            paired_baseline.append(float(before))
            paired_treatment.append(float(after))
    result = {
        "valid_pair_count": len(paired_baseline),
        "excluded_pair_count": len(baselines) - len(paired_baseline),
        "seed_count": len(baselines),
    }
    if paired_baseline:
        result.update(summarize_paired_feature_effect(paired_baseline, paired_treatment))
    else:
        result.update({
            "baseline_median": None, "baseline_mad": None,
            "baseline_robust_scale": None, "median_delta": None,
            "median_absolute_delta": None, "delta_p10": None,
            "delta_p50": None, "delta_p90": None,
            "normalized_median_absolute_delta": None,
            "normalization": "unavailable: no valid matched pairs",
        })
    return result


def run_feature_scale_identifiability_audit(output_dir, seed_count=30, seed_offset=410000):
    """Run paired movement, geometry, and width tests; retain no scene-level data."""
    if not isinstance(seed_count, int) or isinstance(seed_count, bool) or seed_count < 6:
        raise ValueError("seed_count must be an integer of at least six")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    aggregates = {}
    rendered_count = 0
    with tempfile.TemporaryDirectory(dir=root) as temporary:
        temp = Path(temporary)
        for family_name, definition in FAMILIES.items():
            baseline_rows = {name: [] for name in FEATURE_NAMES}
            treatment_rows = {label: {name: [] for name in FEATURE_NAMES}
                              for label in definition["treatments"]}
            for index in range(seed_count):
                seed = seed_offset + index * 7919 + 17
                common = SceneConfig(seed=seed, source_seed=seed + 10101,
                                     sample_rate=12000, duration_s=1.5,
                                     source_level_db=-9.0, reverb_decay_s=0.0,
                                     **definition["baseline"])
                baseline = _extract(common, temp / f"{family_name}-{seed}-base.wav")
                rendered_count += 1
                for name in FEATURE_NAMES:
                    baseline_rows[name].append(baseline.get(name))
                for label, changes in definition["treatments"].items():
                    variant = replace(common, **changes)
                    features = _extract(variant, temp / f"{family_name}-{seed}-{label}.wav")
                    rendered_count += 1
                    for name in FEATURE_NAMES:
                        treatment_rows[label][name].append(features.get(name))
            family_report = {}
            for label in definition["treatments"]:
                family_report[label] = {
                    name: _summarize_feature(baseline_rows[name], treatment_rows[label][name])
                    for name in FEATURE_NAMES
                }
            aggregates[family_name] = {
                "seed_count": seed_count,
                "paired_treatments": family_report,
                "construction_only": True,
            }
    report = {
        "schema_version": "0.1.0",
        "experiment": "feature_scale_spatial_identifiability",
        "feature_schema_version": "0.6.0",
        "feature_names": list(FEATURE_NAMES),
        "families": aggregates,
        "seed_count_per_family": seed_count,
        "rendered_scene_count": rendered_count,
        "audio_retained": False,
        "per_scene_features_retained": False,
        "renderer_settings_passed_to_extractor": False,
        "model_fitted": False,
        "threshold_selected": False,
        "production_features_changed": False,
        "truth_semantics": "synthetic renderer construction only; not perceptual labels",
        "interpretation": (
            "Each feature is evaluated in its native units. The normalized effect is "
            "median absolute paired delta divided by 1.4826 times baseline-only MAD. "
            "It is undefined when baseline MAD is zero and must not be interpreted "
            "as perceptual salience or compared across feature dimensions."
        ),
        "limitations": [
            "single synthetic source recipe per family; recipe transfer is not established",
            "simplified equal-power panning and stereo widening; no HRTF or measured rooms",
            "feature sensitivity is not perceptual localization or source-separation accuracy",
            "content descriptors are included as negative-control/confound indicators",
        ],
    }
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--seeds", type=int, default=30)
    parser.add_argument("--seed-offset", type=int, default=410000)
    args = parser.parse_args(argv)
    report = run_feature_scale_identifiability_audit(args.output_dir, args.seeds, args.seed_offset)
    destination = Path(args.report)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

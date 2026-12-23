"""Factorial audit separating source movement, static geometry, and stereo width.

All inference is from rendered audio. Construction controls are never passed to
the extractor. WAVs and per-scene features are ephemeral; only paired aggregates
are returned. Synthetic construction is not perceptual ground truth.
"""
from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

try:
    from .feature_extraction import FEATURE_NAMES, extract_audio_features
    from .feature_scale import summarize_paired_feature_effect
    from .generator import SceneConfig, render_scene
except ImportError:
    from feature_extraction import FEATURE_NAMES, extract_audio_features
    from feature_scale import summarize_paired_feature_effect
    from generator import SceneConfig, render_scene


GEOMETRIES = {"sep_0.2": 0.2, "sep_0.6": 0.6, "sep_1.2": 1.2}
MOTIONS = {
    "static": (0.0, 0.0),
    "both_move_0.2": (0.2, 0.2),
    "one_moves_0.2": (0.2, 0.0),
}
WIDTHS = (0.0, 0.4, 0.8)


def _valid(value):
    import math
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _paired_summary(before_rows, after_rows):
    output = {}
    for name in FEATURE_NAMES:
        before, after = [], []
        for left, right in zip(before_rows, after_rows):
            a, b = left.get(name), right.get(name)
            if _valid(a) and _valid(b):
                before.append(float(a))
                after.append(float(b))
        result = {
            "valid_pair_count": len(before),
            "excluded_pair_count": len(before_rows) - len(before),
            "seed_count": len(before_rows),
        }
        if before:
            result.update(summarize_paired_feature_effect(before, after))
        else:
            result.update({
                "baseline_median": None, "baseline_mad": None,
                "baseline_robust_scale": None, "median_delta": None,
                "median_absolute_delta": None, "delta_p10": None,
                "delta_p50": None, "delta_p90": None,
                "normalized_median_absolute_delta": None,
                "normalization": "unavailable: no valid matched pairs",
            })
        output[name] = result
    return output


def run_factorial_audit(output_dir, seed_count=20, seed_offset=520000):
    if not isinstance(seed_count, int) or isinstance(seed_count, bool) or seed_count < 6:
        raise ValueError("seed_count must be an integer of at least six")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    # One complete factorial for geometry x motion, plus width x motion at
    # medium geometry. The width=0 cells reuse the geometry/motion factorial.
    conditions = {}
    for geometry, separation in GEOMETRIES.items():
        for motion, extents in MOTIONS.items():
            conditions[(geometry, motion, 0.0)] = (separation, extents)
    for motion in ("static", "one_moves_0.2"):
        for width in (0.4, 0.8):
            conditions[("sep_0.6", motion, width)] = (0.6, MOTIONS[motion])

    observations = {key: [] for key in conditions}
    with tempfile.TemporaryDirectory(dir=root) as temporary:
        temp = Path(temporary)
        for index in range(seed_count):
            seed = seed_offset + index * 7919 + 31
            for condition, (separation, extents) in conditions.items():
                geometry, motion, width = condition
                config = SceneConfig(
                    seed=seed,
                    source_seed=seed + 10101,
                    sample_rate=12000,
                    duration_s=1.5,
                    source_level_db=-9.0,
                    reverb_decay_s=0.0,
                    source_count=2,
                    source_kinds=("harmonic", "noise"),
                    source_pan_offsets=(-separation / 2.0, separation / 2.0),
                    source_movement_extents=extents,
                    stereo_width=width,
                )
                path = temp / f"{index:03d}-{geometry}-{motion}-w{width:.1f}.wav"
                render_scene(config, path)
                # Deliberately pass only the rendered audio path.
                observations[condition].append(extract_audio_features(path)["features"])

    movement = {}
    for geometry in GEOMETRIES:
        base = observations[(geometry, "static", 0.0)]
        movement[geometry] = {
            motion: _paired_summary(base, observations[(geometry, motion, 0.0)])
            for motion in ("both_move_0.2", "one_moves_0.2")
        }

    geometry_effects = {}
    for motion in MOTIONS:
        base = observations[("sep_0.2", motion, 0.0)]
        geometry_effects[motion] = {
            geometry: _paired_summary(base, observations[(geometry, motion, 0.0)])
            for geometry in ("sep_0.6", "sep_1.2")
        }

    width_effects = {}
    for motion in ("static", "one_moves_0.2"):
        base = observations[("sep_0.6", motion, 0.0)]
        width_effects[motion] = {
            f"width_{width:.1f}": _paired_summary(
                base, observations[("sep_0.6", motion, width)])
            for width in (0.4, 0.8)
        }

    return {
        "schema_version": "0.1.0",
        "experiment": "spatial_movement_geometry_width_factorial",
        "feature_schema_version": "0.6.0",
        "feature_names": list(FEATURE_NAMES),
        "seed_count": seed_count,
        "rendered_scene_count": seed_count * len(conditions),
        "geometry_separation_values": GEOMETRIES,
        "movement_extent_conditions": MOTIONS,
        "width_conditions": list(WIDTHS),
        "movement_effects_at_fixed_geometry": movement,
        "geometry_effects_at_fixed_movement": geometry_effects,
        "width_effects_at_fixed_movement": width_effects,
        "audio_retained": False,
        "per_scene_features_retained": False,
        "renderer_settings_passed_to_extractor": False,
        "model_fitted": False,
        "threshold_selected": False,
        "production_features_changed": False,
        "truth_semantics": "synthetic renderer construction only; not perceptual labels",
        "limitations": [
            "one harmonic-plus-noise source recipe; recipe transfer is not established",
            "simplified panning and width transform; no HRTF or measured rooms",
            "no claim of perceptual movement, localization, or source separation",
            "factorial effects are descriptive and do not establish causal independence in real mixtures",
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--seed-offset", type=int, default=520000)
    args = parser.parse_args(argv)
    report = run_factorial_audit(args.output_dir, args.seeds, args.seed_offset)
    destination = Path(args.report)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

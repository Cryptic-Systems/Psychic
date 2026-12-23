"""Matched multi-recipe factorial audit for spatial feature identifiability.

Every contrast reuses the same seed, source recipe, source count, source level
profile, geometry, and baseline waveform seed. Only the named factor changes.
Audio and per-scene features are ephemeral; only paired aggregate effects leave
the temporary directory. This is synthetic construction diagnostics, not
perceptual ground truth.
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


RECIPES = {
    "harmonic_noise_2": ("harmonic", "noise"),
    "harmonic_percussive_2": ("harmonic", "percussive"),
    "harmonic_noise_percussive_3": ("harmonic", "noise", "percussive"),
}
GEOMETRIES = (0.2, 0.6, 1.0)
MOTIONS = ("static", "one_moves", "all_move")
WIDTHS = (0.0, 0.6)
LEVEL_PROFILES = ("balanced", "moving_source_quiet")


def _source_pans(count: int, separation: float) -> tuple[float, ...]:
    if count == 2:
        return (-separation / 2.0, separation / 2.0)
    if count == 3:
        return (-separation, 0.0, separation)
    raise ValueError("audit supports two or three sources")


def _motion_extents(count: int, motion: str) -> tuple[float, ...]:
    if motion == "static":
        return (0.0,) * count
    if motion == "one_moves":
        return (0.2,) + (0.0,) * (count - 1)
    if motion == "all_move":
        return (0.2,) * count
    raise ValueError(f"unknown motion condition: {motion}")


def _level_offsets(count: int, profile: str, motion: str) -> tuple[float, ...]:
    if profile == "balanced":
        return (0.0,) * count
    if profile == "moving_source_quiet":
        return (-12.0,) + (0.0,) * (count - 1)
    raise ValueError(f"unknown level profile: {profile}")


def _paired_effect(before_rows: list[dict], after_rows: list[dict]) -> dict:
    output = {}
    for name in FEATURE_NAMES:
        before, after = [], []
        for a, b in zip(before_rows, after_rows):
            x, y = a.get(name), b.get(name)
            if (isinstance(x, (int, float)) and not isinstance(x, bool)
                    and isinstance(y, (int, float)) and not isinstance(y, bool)):
                before.append(float(x))
                after.append(float(y))
        effect = {"valid_pair_count": len(before),
                  "excluded_pair_count": len(before_rows) - len(before)}
        if before:
            effect.update(summarize_paired_feature_effect(before, after))
        else:
            effect.update({"median_delta": None, "median_absolute_delta": None,
                           "delta_p10": None, "delta_p50": None, "delta_p90": None})
        output[name] = effect
    return output


def run_matched_mixture_audit(output_dir: str | Path, seed_count: int = 8,
                              seed_offset: int = 731000) -> dict:
    if not isinstance(seed_count, int) or isinstance(seed_count, bool) or seed_count < 6:
        raise ValueError("seed_count must be an integer of at least six")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    observations = {}
    # The full crossed design includes recipe, source level, geometry, motion,
    # and width. Source waveforms are regenerated from identical seeds across
    # every counterfactual cell; only the declared factor changes.
    with tempfile.TemporaryDirectory(dir=root) as temp_dir:
        temp = Path(temp_dir)
        for recipe_name, kinds in RECIPES.items():
            count = len(kinds)
            for level_profile in LEVEL_PROFILES:
                for geometry in GEOMETRIES:
                    for motion in MOTIONS:
                        for width in WIDTHS:
                            key = (recipe_name, level_profile, geometry, motion, width)
                            observations[key] = []
                            for index in range(seed_count):
                                seed = seed_offset + index * 7919 + 97
                                config = SceneConfig(
                                    seed=seed,
                                    source_seed=seed + 19001,
                                    sample_rate=12000,
                                    duration_s=1.5,
                                    source_level_db=-9.0,
                                    source_count=count,
                                    source_kinds=kinds,
                                    source_pan_offsets=_source_pans(count, geometry),
                                    source_movement_extents=_motion_extents(count, motion),
                                    source_level_offsets_db=_level_offsets(count, level_profile, motion),
                                    stereo_width=width,
                                    reverb_decay_s=0.0,
                                )
                                path = temp / (
                                    f"{index:03d}-{recipe_name}-{level_profile}-"
                                    f"g{geometry:.1f}-{motion}-w{width:.1f}.wav"
                                )
                                render_scene(config, path)
                                observations[key].append(
                                    extract_audio_features(path)["features"]
                                )

    movement_effects = {}
    for recipe_name in RECIPES:
        movement_effects[recipe_name] = {}
        for level_profile in LEVEL_PROFILES:
            movement_effects[recipe_name][level_profile] = {}
            for geometry in GEOMETRIES:
                for width in WIDTHS:
                    base = observations[(recipe_name, level_profile, geometry, "static", width)]
                    for motion in ("one_moves", "all_move"):
                        key = f"g{geometry:.1f}_w{width:.1f}_{motion}"
                        target = observations[(recipe_name, level_profile, geometry, motion, width)]
                        movement_effects[recipe_name][level_profile][key] = _paired_effect(base, target)

    geometry_effects = {}
    for recipe_name in RECIPES:
        geometry_effects[recipe_name] = {}
        for level_profile in LEVEL_PROFILES:
            for motion in MOTIONS:
                for width in WIDTHS:
                    base = observations[(recipe_name, level_profile, GEOMETRIES[0], motion, width)]
                    for geometry in GEOMETRIES[1:]:
                        key = f"{level_profile}_{motion}_w{width:.1f}_g{geometry:.1f}"
                        target = observations[(recipe_name, level_profile, geometry, motion, width)]
                        geometry_effects[recipe_name][key] = _paired_effect(base, target)

    width_effects = {}
    for recipe_name in RECIPES:
        width_effects[recipe_name] = {}
        for level_profile in LEVEL_PROFILES:
            for geometry in GEOMETRIES:
                for motion in MOTIONS:
                    base = observations[(recipe_name, level_profile, geometry, motion, 0.0)]
                    target = observations[(recipe_name, level_profile, geometry, motion, 0.6)]
                    key = f"{level_profile}_g{geometry:.1f}_{motion}"
                    width_effects[recipe_name][key] = _paired_effect(base, target)

    return {
        "schema_version": "1.0.0",
        "experiment": "spatial_matched_multirecipe_mixture_factorial",
        "feature_schema_version": "0.6.0",
        "feature_names": list(FEATURE_NAMES),
        "seed_count": seed_count,
        "recipe_definitions": {name: list(kinds) for name, kinds in RECIPES.items()},
        "geometry_separations": list(GEOMETRIES),
        "motion_conditions": list(MOTIONS),
        "width_conditions": list(WIDTHS),
        "source_level_profiles": {
            "balanced": "all sources at equal relative level",
            "moving_source_quiet": "source 0 is 12 dB below the other sources; this balance is held fixed across motion counterfactuals",
        },
        "rendered_scene_count": seed_count * len(RECIPES) * len(LEVEL_PROFILES) * len(GEOMETRIES) * len(MOTIONS) * len(WIDTHS),
        "movement_effects_at_fixed_nuisance": movement_effects,
        "geometry_effects_at_fixed_motion": geometry_effects,
        "width_effects_at_fixed_motion": width_effects,
        "audio_retained": False,
        "per_scene_features_retained": False,
        "renderer_settings_passed_to_extractor": False,
        "model_fitted": False,
        "threshold_selected": False,
        "production_features_changed": False,
        "truth_semantics": "synthetic renderer construction only; not perceptual labels",
        "limitations": [
            "procedural harmonic, noise, and percussive sources are not real recordings",
            "the renderer uses simplified equal-power panning and a synthetic width transform",
            "source count is construction metadata, not perceptual source separation",
            "results establish neither human movement perception nor real-recording generalization",
        ],
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--seeds", type=int, default=8)
    parser.add_argument("--seed-offset", type=int, default=731000)
    args = parser.parse_args(argv)
    report = run_matched_mixture_audit(args.output_dir, args.seeds, args.seed_offset)
    destination = Path(args.report)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

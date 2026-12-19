"""Paired, confound, overlap, and recipe-held-out synthetic benchmark cases."""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, replace
from pathlib import Path

try:
    from .generator import SceneConfig, render_scene
    from .source_references import render_source_references
except ImportError:
    from generator import SceneConfig, render_scene
    from source_references import render_source_references

CATALOG_VERSION = "0.3.0"


def scenarios():
    base = SceneConfig(duration_s=2.0, source_count=2)
    rows = [
        ("width_mono_control", "width", "control", {}),
        ("width_wide_treatment", "width", "treatment", {"stereo_width": 0.85}),
        ("placement_left", "placement", "treatment", {"placement_pan": -0.8}),
        ("placement_center", "placement", "control", {"placement_pan": 0.0}),
        ("placement_right", "placement", "treatment", {"placement_pan": 0.8}),
        ("movement_static_control", "movement", "control", {}),
        ("movement_active_treatment", "movement", "treatment", {"movement_extent": 0.75, "movement_cycles": 1.5}),
        ("ambience_dry_control", "ambience", "control", {}),
        ("ambience_wet_treatment", "ambience", "treatment", {"reverb_decay_s": 0.75, "direct_to_reverb_db": 8.0}),
        ("depth_direct_dominant", "depth_proxy", "control", {"reverb_decay_s": 0.65, "direct_to_reverb_db": 22.0}),
        ("depth_wet_dominant", "depth_proxy", "treatment", {"reverb_decay_s": 0.65, "direct_to_reverb_db": 3.0}),
        ("separation_single_source", "source_count", "control", {"source_count": 1}),
        ("separation_dense_sources", "source_count", "treatment", {"source_count": 5, "source_spacing_hz": 55.0}),
        ("counter_wide_crowded", "counterexample", "counterexample", {"stereo_width": 0.9, "source_count": 6, "source_spacing_hz": 35.0}),
        ("counter_dry_distinct", "counterexample", "counterexample", {"reverb_decay_s": 0.0, "source_count": 3, "source_spacing_hz": 650.0}),
        ("counter_wet_narrow", "counterexample", "counterexample", {"stereo_width": 0.0, "reverb_decay_s": 0.9, "direct_to_reverb_db": 5.0}),
        ("counter_static_positioned", "counterexample", "counterexample", {"placement_pan": -0.65, "movement_extent": 0.0}),
        ("source_independent_positions", "source_placement", "treatment", {"source_count": 3, "source_pan_offsets": (-0.7, 0.0, 0.7)}),
        ("source_independent_motion", "source_movement", "treatment", {"source_count": 3, "source_pan_offsets": (-0.6, 0.0, 0.6), "source_movement_extents": (0.0, 0.65, 0.0)}),
        ("source_mixed_recipes", "source_recipe", "treatment", {"source_count": 3, "source_kinds": ("harmonic", "percussive", "noise")}),
        ("spectral_overlap_wide_control", "spectral_overlap", "control", {"source_count": 2, "source_frequency_offsets_hz": (-80.0, 80.0)}),
        ("spectral_overlap_near", "spectral_overlap", "treatment", {"source_count": 2, "source_frequency_offsets_hz": (-4.0, 4.0)}),
        ("spectral_overlap_identical", "spectral_overlap", "stress", {"source_count": 2, "source_frequency_offsets_hz": (0.0, 0.0)}),
        ("spectral_overlap_spatially_split", "spectral_overlap", "counterexample", {"source_count": 2, "source_frequency_offsets_hz": (-4.0, 4.0), "source_pan_offsets": (-0.8, 0.8)}),
        ("frequency_pan_split_bands", "frequency_dependent_pan", "treatment", {"source_count": 2, "source_frequency_offsets_hz": (-4.0, 4.0), "source_pan_low_offsets": (-0.75, 0.75), "source_pan_high_offsets": (0.75, -0.75)}),
        ("frequency_pan_co_located_control", "frequency_dependent_pan", "control", {"source_count": 2, "source_frequency_offsets_hz": (-4.0, 4.0), "source_pan_low_offsets": (0.0, 0.0), "source_pan_high_offsets": (0.0, 0.0)}),
        ("movement_content_change_fixed_pan", "movement_confounds", "counterexample", {"source_count": 2, "source_kinds": ("percussive", "noise"), "source_pan_offsets": (-0.55, 0.55), "source_movement_extents": (0.0, 0.0)}),
        ("movement_constant_content_pan", "movement_confounds", "treatment", {"source_count": 2, "source_kinds": ("harmonic", "harmonic"), "source_pan_offsets": (-0.55, 0.55), "source_movement_extents": (0.0, 0.7)}),
        ("recipe_family_train_harmonic", "recipe_family", "train", {"source_count": 2, "source_kinds": ("harmonic", "harmonic")}),
        ("recipe_family_validation_percussive", "recipe_family", "validation", {"source_count": 2, "source_kinds": ("percussive", "percussive")}),
        ("recipe_family_test_noise", "recipe_family", "test", {"source_count": 2, "source_kinds": ("noise", "noise")}),
    ]
    return [{"case_id": case_id, "factor": factor, "role": role,
             "config": replace(base, **changes)}
            for case_id, factor, role, changes in rows]


def split_for_seed(seed: int) -> str:
    return {101: "train", 202: "validation", 303: "test"}.get(seed, "unassigned")


def recipe_split_for_case(case_id: str) -> str:
    if case_id == "recipe_family_train_harmonic":
        return "train"
    if case_id == "recipe_family_validation_percussive":
        return "validation"
    if case_id == "recipe_family_test_noise":
        return "test"
    return "not_in_recipe_holdout"


def build_manifest(output_dir: str | Path, seeds=(101, 202, 303), render=True):
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    records = []
    for seed in seeds:
        for item in scenarios():
            config = replace(item["config"], seed=seed)
            case_id = item["case_id"]
            wav_name = f"{case_id}__seed-{seed}.wav"
            record = {
                "catalog_version": CATALOG_VERSION,
                "case_id": case_id,
                "factor": item["factor"],
                "role": item["role"],
                "seed": seed,
                "seed_split": split_for_seed(seed),
                "recipe_split": recipe_split_for_case(case_id),
                "config": asdict(config),
                "truth_semantics": "construction parameters only; not human perceptual labels",
                "recipe_holdout_scope": "coarse procedural-family holdout: harmonic/train, percussive/validation, noise/test; mixed families are excluded from this split",
            }
            if render:
                render_scene(config, root / wav_name)
                record["audio_file"] = wav_name
                if item["factor"] in {"source_count", "source_recipe", "spectral_overlap", "recipe_family", "frequency_dependent_pan", "movement_confounds"}:
                    ref_dir = root / f"{case_id}__seed-{seed}_references"
                    refs = render_source_references(config, ref_dir)
                    record["source_references_dir"] = ref_dir.name
                    record["source_reference_count"] = len(refs["sources"])
            records.append(record)
    (root / "manifest.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in records),
        encoding="utf-8")
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="/tmp/psychic-spatial-benchmark")
    parser.add_argument("--manifest-only", action="store_true")
    args = parser.parse_args()
    records = build_manifest(args.output_dir, render=not args.manifest_only)
    print(json.dumps({"records": len(records), "output_dir": args.output_dir,
                      "seed_splits": sorted({r["seed_split"] for r in records}),
                      "recipe_splits": sorted({r["recipe_split"] for r in records})}, indent=2))


if __name__ == "__main__":
    main()

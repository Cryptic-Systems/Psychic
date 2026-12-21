"""Deterministic parameter-sweep dataset for controlled spatial-setting recovery.

This creates synthetic single-source scenes with construction targets only.
It is not a perceptual-label dataset. Audio is optional and runtime-only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from dataclasses import asdict
from pathlib import Path

try:
    from .generator import SceneConfig, render_scene
except ImportError:
    from generator import SceneConfig, render_scene

DATASET_VERSION = "0.3.0"
SPLIT_SEEDS = {"train": 17011, "validation": 27011, "test": 37011}
MOVEMENT_ISOLATION_SETTINGS = {
    "sample_rate": 12000, "duration_s": 2.0, "source_count": 1,
    "placement_pan": 0.0, "movement_cycles": 1.0, "stereo_width": 0.0,
    "direct_to_reverb_db": 18.0, "reverb_decay_s": 0.0,
    "source_level_db": -6.0, "source_kind": "harmonic", "source_seed": 90210,
}
MOVEMENT_ABLATIONS = ("placement_pan", "stereo_width", "source_kind")


def _sample_config(
    rng: random.Random,
    used_render_seeds: set[int],
    movement_range: tuple[float, float] = (0.0, 0.22),
    movement_isolation: bool = False,
    movement_ablation: str | None = None,
) -> SceneConfig:
    render_seed = rng.randrange(1, 2_000_000_000)
    while render_seed in used_render_seeds:
        render_seed = rng.randrange(1, 2_000_000_000)
    if movement_isolation or movement_ablation:
        settings = dict(MOVEMENT_ISOLATION_SETTINGS)
        if movement_ablation == "placement_pan":
            settings["placement_pan"] = round(rng.uniform(-0.7, 0.7), 6)
        elif movement_ablation == "stereo_width":
            settings["stereo_width"] = round(rng.uniform(0.0, 0.9), 6)
        elif movement_ablation == "source_kind":
            settings["source_kind"] = rng.choice(("harmonic", "percussive", "noise"))
        return SceneConfig(
            seed=render_seed, sample_rate=settings["sample_rate"],
            duration_s=settings["duration_s"], source_count=settings["source_count"],
            placement_pan=settings["placement_pan"],
            movement_extent=round(rng.uniform(*movement_range), 6),
            movement_cycles=settings["movement_cycles"],
            stereo_width=settings["stereo_width"],
            direct_to_reverb_db=settings["direct_to_reverb_db"],
            reverb_decay_s=settings["reverb_decay_s"],
            source_level_db=settings["source_level_db"],
            source_kinds=(settings["source_kind"],),
            source_seed=settings["source_seed"],
        )
    kind = rng.choice(("harmonic", "percussive", "noise"))
    return SceneConfig(
        seed=render_seed, sample_rate=12000,
        duration_s=round(rng.uniform(1.5, 2.5), 4), source_count=1,
        placement_pan=round(rng.uniform(-0.7, 0.7), 6),
        movement_extent=round(rng.uniform(*movement_range), 6),
        movement_cycles=round(rng.uniform(0.5, 2.0), 6),
        stereo_width=round(rng.uniform(0.0, 0.9), 6),
        direct_to_reverb_db=18.0, reverb_decay_s=0.0,
        source_level_db=round(rng.uniform(-12.0, -3.0), 4),
        source_kinds=(kind,),
    )


def _signature(config: SceneConfig) -> str:
    values = asdict(config)
    values.pop("seed", None)
    payload = json.dumps(values, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_parameter_sweep(
    output_dir: str | Path,
    counts: dict[str, int] | None = None,
    render: bool = False,
    movement_region_holdout: bool = False,
    movement_isolation: bool = False,
    movement_ablation: str | None = None,
    seed_offset: int = 0,
) -> tuple[list[dict], dict]:
    """Write a split-audited manifest; render WAVs only when requested.

    Holdout partitions movement extent into disjoint regions. Isolation fixes
    every nuisance setting. Ablation varies exactly one named nuisance.
    """
    counts = counts or {"train": 300, "validation": 100, "test": 100}
    if set(counts) != set(SPLIT_SEEDS):
        raise ValueError("counts must define train, validation, and test")
    if any(not isinstance(v, int) or v < 1 for v in counts.values()):
        raise ValueError("each split count must be a positive integer")
    if movement_isolation and movement_ablation:
        raise ValueError("movement isolation and nuisance ablation are mutually exclusive")
    if movement_ablation is not None and movement_ablation not in MOVEMENT_ABLATIONS:
        raise ValueError(f"movement_ablation must be one of {MOVEMENT_ABLATIONS}")
    if not isinstance(seed_offset, int) or seed_offset < 0:
        raise ValueError("seed_offset must be a non-negative integer")

    split_seeds = {split: seed + seed_offset for split, seed in SPLIT_SEEDS.items()}
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    used_render_seeds: set[int] = set()
    seen_signatures: dict[str, str] = {}
    records: list[dict] = []
    movement_ranges = (
        {"train": (0.0, 0.12), "validation": (0.12, 0.17), "test": (0.17, 0.22)}
        if movement_region_holdout else
        {"train": (0.0, 0.22), "validation": (0.0, 0.22), "test": (0.0, 0.22)}
    )

    for split, count in counts.items():
        rng = random.Random(split_seeds[split])
        for index in range(count):
            config = _sample_config(
                rng, used_render_seeds, movement_ranges[split],
                movement_isolation=movement_isolation,
                movement_ablation=movement_ablation,
            )
            used_render_seeds.add(config.seed)
            signature = _signature(config)
            if signature in seen_signatures:
                raise RuntimeError(
                    f"duplicate configuration across {seen_signatures[signature]} and {split}"
                )
            seen_signatures[signature] = split
            scene_id = f"{split}-{index:06d}"
            row = {
                "dataset_version": DATASET_VERSION, "scene_id": scene_id,
                "split": split,
                "experiment_condition": (
                    f"movement_ablation_{movement_ablation}" if movement_ablation else
                    "movement_isolation_fixed_nuisance" if movement_isolation else
                    "mixed_nuisance"
                ),
                "ablation_variable": movement_ablation,
                "split_policy": (
                    "movement-extent region holdout; train [0.0, 0.12], validation [0.12, 0.17], test [0.17, 0.22]"
                    if movement_region_holdout else
                    "independent deterministic parameter draws; no render/window crosses splits"
                ),
                "configuration_signature_sha256": signature,
                "config": asdict(config),
                "targets": {
                    "base_pan_setting": {
                        "value": config.placement_pan,
                        "unit": "normalized_pan_minus1_to_plus1",
                        "semantics": "renderer setting; not perceived source placement",
                    },
                    "movement_extent_setting": {
                        "value": config.movement_extent,
                        "unit": "normalized_pan_excursion",
                        "semantics": "renderer setting; not perceived movement",
                    },
                    "stereo_width_transform_setting": {
                        "value": config.stereo_width,
                        "unit": "normalized_synthetic_transform_0_to_1",
                        "semantics": "renderer transform; not perceived stereo width",
                    },
                },
                "nuisance_settings": {
                    "movement_cycles": {
                        "value": config.movement_cycles,
                        "semantics": "fixed nuisance setting" if movement_isolation or movement_ablation else "varied nuisance setting",
                    },
                    "source_kind": config.source_kinds[0],
                    "fixed_nuisance_settings": (
                        dict(MOVEMENT_ISOLATION_SETTINGS) if movement_isolation or movement_ablation else {}
                    ),
                    "ablation_variable": movement_ablation,
                },
                "truth_semantics": "synthetic construction settings only; not human perceptual labels",
                "audio_retention": "runtime-only; do not commit or upload",
            }
            if render:
                wav_name = f"{scene_id}.wav"
                render_scene(config, root / wav_name)
                row["audio_file"] = wav_name
            records.append(row)

    (root / "manifest.jsonl").write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in records),
        encoding="utf-8",
    )
    audit = {
        "dataset_version": DATASET_VERSION,
        "seed_offset": seed_offset,
        "split_seeds": split_seeds,
        "record_count": len(records),
        "split_counts": {split: sum(r["split"] == split for r in records) for split in SPLIT_SEEDS},
        "unique_configuration_signatures": len(seen_signatures),
        "unique_render_seeds": len(used_render_seeds),
        "cross_split_configuration_overlap": 0,
        "cross_split_render_seed_overlap": 0,
        "audio_rendered": render,
        "movement_region_holdout": movement_region_holdout,
        "movement_isolation": movement_isolation,
        "movement_ablation": movement_ablation,
        "fixed_nuisance_settings": (
            dict(MOVEMENT_ISOLATION_SETTINGS) if movement_isolation or movement_ablation else None
        ),
        "movement_extent_ranges": (
            {"train": [0.0, 0.12], "validation": [0.12, 0.17], "test": [0.17, 0.22]}
            if movement_region_holdout else
            {"train": [0.0, 0.22], "validation": [0.0, 0.22], "test": [0.0, 0.22]}
        ),
        "scope": "synthetic renderer-setting recovery; not perceptual evaluation",
    }
    (root / "split_audit.json").write_text(
        json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return records, audit


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="/tmp/psychic-spatial-sweep")
    parser.add_argument("--train", type=int, default=300)
    parser.add_argument("--validation", type=int, default=100)
    parser.add_argument("--test", type=int, default=100)
    parser.add_argument("--movement-region-holdout", action="store_true")
    parser.add_argument("--movement-isolation", action="store_true")
    parser.add_argument("--movement-ablation", choices=MOVEMENT_ABLATIONS)
    parser.add_argument("--seed-offset", type=int, default=0,
                        help="Non-negative offset applied to each deterministic split seed")
    parser.add_argument("--render", action="store_true")
    args = parser.parse_args(argv)
    _, audit = build_parameter_sweep(
        args.output_dir,
        {"train": args.train, "validation": args.validation, "test": args.test},
        render=args.render, movement_region_holdout=args.movement_region_holdout,
        movement_isolation=args.movement_isolation,
        movement_ablation=args.movement_ablation,
        seed_offset=args.seed_offset,
    )
    print(json.dumps(audit, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

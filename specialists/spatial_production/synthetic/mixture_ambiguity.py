"""Controlled multi-source counterfactuals for broadband ILD movement ambiguity.

This is a descriptive synthetic probe, not source separation or perceptual evaluation.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import tempfile
from pathlib import Path

try:
    from .feature_extraction import extract_audio_features
    from .generator import SceneConfig, render_scene
    from .measurement_quality import summarize_measurement_quality
    from .dsp_measurements import measure_stereo
except ImportError:
    from feature_extraction import extract_audio_features
    from generator import SceneConfig, render_scene
    from measurement_quality import summarize_measurement_quality
    from dsp_measurements import measure_stereo


CASES = {
    "colocated_static": {
        "source_pan_offsets": (0.0, 0.0),
        "source_movement_extents": (0.0, 0.0),
        "stereo_width": 0.0,
    },
    "separated_static": {
        "source_pan_offsets": (-0.45, 0.45),
        "source_movement_extents": (0.0, 0.0),
        "stereo_width": 0.0,
    },
    "separated_one_mover": {
        "source_pan_offsets": (-0.25, 0.25),
        "source_movement_extents": (0.15, 0.0),
        "stereo_width": 0.0,
    },
    "separated_two_movers": {
        "source_pan_offsets": (-0.25, 0.25),
        "source_movement_extents": (0.15, 0.15),
        "stereo_width": 0.0,
    },
    "separated_static_wide": {
        "source_pan_offsets": (-0.45, 0.45),
        "source_movement_extents": (0.0, 0.0),
        "stereo_width": 0.7,
    },
}


def _mean(values):
    return statistics.mean(values) if values else None


def _spread(values):
    return statistics.pstdev(values) if len(values) > 1 else 0.0


def run_probe(output_dir: str | Path, seeds: int = 8) -> dict:
    if not isinstance(seeds, int) or seeds < 2 or seeds > 100:
        raise ValueError("seeds must be an integer in [2, 100]")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    measurements = {name: [] for name in CASES}
    source_kinds = ("harmonic", "noise")

    for seed in range(seeds):
        for name, settings in CASES.items():
            wav = root / f"{name}-{seed:03d}.wav"
            config = SceneConfig(
                seed=7000 + seed,
                source_seed=9000 + seed,
                sample_rate=12000,
                duration_s=2.0,
                source_count=2,
                placement_pan=0.0,
                movement_extent=0.0,
                movement_cycles=1.0,
                source_level_db=-6.0,
                source_kinds=source_kinds,
                **settings,
            )
            render_scene(config, wav)
            extracted = extract_audio_features(wav)
            measured = measure_stereo(wav)
            quality = summarize_measurement_quality(measured)
            features = extracted["features"]
            row = {
                "pan_position_std": features["pan_position_std"],
                "pan_position_p90_p10_range": features["pan_position_p90_p10_range"],
                "pan_total_variation": features["pan_total_variation"],
                "pan_direction_reversals": features["pan_direction_reversals"],
                "valid_window_fraction": quality["valid_window_fraction"],
                "valid_trajectory_span_fraction": quality["valid_trajectory_span_fraction"],
                "construction_source_movement_extents": list(settings["source_movement_extents"]),
                "construction_source_pan_offsets": list(settings["source_pan_offsets"]),
                "construction_stereo_width": settings["stereo_width"],
            }
            if any(not math.isfinite(value) for key, value in row.items()
                   if isinstance(value, (int, float))):
                raise ValueError(f"non-finite diagnostic for {name} seed {seed}")
            measurements[name].append(row)

    summaries = {}
    for name, rows in measurements.items():
        metrics = (
            "pan_position_std",
            "pan_position_p90_p10_range",
            "pan_total_variation",
            "pan_direction_reversals",
            "valid_window_fraction",
            "valid_trajectory_span_fraction",
        )
        summaries[name] = {
            "scene_count": len(rows),
            "metrics": {
                metric: {
                    "mean": _mean([row[metric] for row in rows]),
                    "population_stddev": _spread([row[metric] for row in rows]),
                    "min": min(row[metric] for row in rows),
                    "max": max(row[metric] for row in rows),
                }
                for metric in metrics
            },
            "construction": {
                "source_count": 2,
                "source_kinds": list(source_kinds),
                "source_pan_offsets": rows[0]["construction_source_pan_offsets"],
                "source_movement_extents": rows[0]["construction_source_movement_extents"],
                "stereo_width": rows[0]["construction_stereo_width"],
            },
        }
    return {
        "schema_version": 1,
        "experiment": "spatial_multisource_ild_ambiguity_probe",
        "scope": "controlled synthetic counterfactuals; broadband ILD proxies are not source tracks, source separation, or perceptual movement",
        "seed_count_per_case": seeds,
        "case_count": len(CASES),
        "record_count": seeds * len(CASES),
        "estimator_fitted": False,
        "quality_thresholds_calibrated": False,
        "groups": summaries,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--seeds", type=int, default=8)
    args = parser.parse_args(argv)
    report = run_probe(args.output_dir, args.seeds)
    output = Path(args.report)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                      encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

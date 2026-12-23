"""Frequency-resolved stereo ILD diagnostics for controlled Spatial mixtures.

This offline probe asks whether broadband pan ambiguity can be reduced by
measuring channel balance in coarse spectral bands. It fits no model and emits
no source tracks. All outputs are engineering proxies, not perceptual labels.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import tempfile
from pathlib import Path

try:
    from .dsp_measurements import _read_stereo_pcm16
    from .generator import SceneConfig, render_scene
except ImportError:
    from dsp_measurements import _read_stereo_pcm16
    from generator import SceneConfig, render_scene

FRAME_SIZE = 256
HOP_SIZE = 128
BAND_BINS = (
    (1, 2, 3),
    (4, 6, 8),
    (12, 16, 24),
    (32, 48, 64),
)
BAND_NAMES = ("low", "low_mid", "high_mid", "high")
MIN_RELATIVE_BAND_POWER = 0.03


def _goertzel_power(samples: list[float], coefficient: float) -> float:
    previous = 0.0
    previous2 = 0.0
    for sample in samples:
        current = sample + coefficient * previous - previous2
        previous2, previous = previous, current
    return max(0.0, previous2 * previous2 + previous * previous
               - coefficient * previous * previous2)


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    position = (len(ordered) - 1) * fraction
    lo, hi = int(math.floor(position)), int(math.ceil(position))
    weight = position - lo
    return ordered[lo] * (1.0 - weight) + ordered[hi] * weight


def measure_frequency_resolved_ild(path: str | Path) -> dict:
    """Measure coarse-band ILD trajectories with per-band energy gating."""
    rate, left, right = _read_stereo_pcm16(path)
    if len(left) < FRAME_SIZE:
        raise ValueError("audio is too short for frequency-resolved ILD")
    window = [0.5 - 0.5 * math.cos(2.0 * math.pi * i / (FRAME_SIZE - 1))
              for i in range(FRAME_SIZE)]
    coeffs = {
        k: 2.0 * math.cos(2.0 * math.pi * k / FRAME_SIZE)
        for group in BAND_BINS for k in group
    }
    trajectories = {name: [] for name in BAND_NAMES}
    frame_count = 0
    for start in range(0, len(left) - FRAME_SIZE + 1, HOP_SIZE):
        l_frame = [left[start+i] * window[i] for i in range(FRAME_SIZE)]
        r_frame = [right[start+i] * window[i] for i in range(FRAME_SIZE)]
        for name, bins in zip(BAND_NAMES, BAND_BINS):
            l_power = sum(_goertzel_power(l_frame, coeffs[k]) for k in bins)
            r_power = sum(_goertzel_power(r_frame, coeffs[k]) for k in bins)
            trajectories[name].append((l_power, r_power))
        frame_count += 1

    valid_ild = {}
    for name, rows in trajectories.items():
        peak = max((l+r for l, r in rows), default=0.0)
        valid = []
        for l_power, r_power in rows:
            combined = l_power + r_power
            if peak > 1e-20 and combined >= peak * MIN_RELATIVE_BAND_POWER:
                valid.append(10.0 * math.log10(max(l_power, 1e-20)
                                               / max(r_power, 1e-20)))
        valid_ild[name] = valid

    band_summaries = {}
    for name, values in valid_ild.items():
        band_summaries[name] = {
            "valid_frames": len(values),
            "valid_frame_fraction": len(values) / frame_count,
            "mean_ild_db": statistics.mean(values) if values else None,
            "std_ild_db": statistics.pstdev(values) if len(values) > 1 else None,
            "p90_p10_ild_range_db": (_percentile(values, 0.9)
                                     - _percentile(values, 0.1)) if values else None,
        }

    cross_band_spread = []
    for frame_index in range(frame_count):
        frame_values = []
        for name in BAND_NAMES:
            rows = trajectories[name]
            peak = max((l+r for l, r in rows), default=0.0)
            l_power, r_power = rows[frame_index]
            if peak > 1e-20 and l_power + r_power >= peak * MIN_RELATIVE_BAND_POWER:
                frame_values.append(10.0 * math.log10(max(l_power, 1e-20)
                                                       / max(r_power, 1e-20)))
        if len(frame_values) >= 2:
            cross_band_spread.append(max(frame_values) - min(frame_values))

    means = [row["mean_ild_db"] for row in band_summaries.values()
             if row["mean_ild_db"] is not None]
    temporal_stds = [row["std_ild_db"] for row in band_summaries.values()
                     if row["std_ild_db"] is not None]
    temporal_ranges = [row["p90_p10_ild_range_db"] for row in band_summaries.values()
                       if row["p90_p10_ild_range_db"] is not None]
    return {
        "frame_count": frame_count,
        "band_summaries": band_summaries,
        "median_band_temporal_ild_std_db": (
            statistics.median(temporal_stds) if temporal_stds else None),
        "median_band_temporal_ild_range_db": (
            statistics.median(temporal_ranges) if temporal_ranges else None),
        "mean_band_ild_spread_db": max(means) - min(means) if len(means) >= 2 else None,
        "median_within_frame_cross_band_spread_db": (
            statistics.median(cross_band_spread) if cross_band_spread else None),
        "frames_with_two_or_more_valid_bands_fraction": (
            len(cross_band_spread) / frame_count if frame_count else 0.0),
        "semantics": "coarse Goertzel-band ILD engineering proxy; not source separation or perceptual position",
    }


CASES = {
    "colocated_static_pair": {
        "source_count": 2, "source_pan_offsets": (0.0, 0.0),
        "source_movement_extents": (0.0, 0.0),
    },
    "separated_static_pair": {
        "source_count": 2, "source_pan_offsets": (-0.45, 0.45),
        "source_movement_extents": (0.0, 0.0),
    },
    "separated_equal_movers": {
        "source_count": 2, "source_pan_offsets": (-0.25, 0.25),
        "source_movement_extents": (0.15, 0.15),
    },
    "one_of_two_sources_static_control": {
        "source_count": 2, "source_pan_offsets": (-0.35, 0.35),
        "source_movement_extents": (0.0, 0.0),
        "source_frequency_offsets_hz": (0.0, 600.0),
    },
    "one_of_two_sources_moves": {
        "source_count": 2, "source_pan_offsets": (-0.35, 0.35),
        "source_movement_extents": (0.0, 0.18),
        "source_frequency_offsets_hz": (0.0, 600.0),
    },
    "single_moving_source": {
        "source_count": 1, "source_pan_offsets": (0.0,),
        "source_movement_extents": (0.15,),
    },
    "single_frequency_panned_source": {
        "source_count": 1, "source_pan_offsets": (0.0,),
        "source_movement_extents": (0.0,),
        "source_pan_low_offsets": (-0.7,), "source_pan_high_offsets": (0.7,),
    },
    "single_frequency_panned_matched_control": {
        "source_count": 1, "source_pan_offsets": (0.0,),
        "source_movement_extents": (0.0,),
        "source_pan_low_offsets": (-0.45,), "source_pan_high_offsets": (0.45,),
        "frequency_pan_crossover_hz": 250.0,
    },
    "mixture_exact_frequency_overlap": {
        "source_count": 2, "source_pan_offsets": (-0.45, 0.45),
        "source_movement_extents": (0.0, 0.0),
        "source_frequency_offsets_hz": (0.0, 0.0),
    },
    "mixture_near_frequency_overlap": {
        "source_count": 2, "source_pan_offsets": (-0.45, 0.45),
        "source_movement_extents": (0.0, 0.0),
        "source_frequency_offsets_hz": (0.0, 30.0),
    },
    "mixture_partial_harmonic_overlap": {
        "source_count": 2, "source_pan_offsets": (-0.45, 0.45),
        "source_movement_extents": (0.0, 0.0),
        "source_frequency_offsets_hz": (0.0, 180.0),
    },
    "mixture_spectrally_separated": {
        "source_count": 2, "source_pan_offsets": (-0.45, 0.45),
        "source_movement_extents": (0.0, 0.0),
        "source_frequency_offsets_hz": (0.0, 600.0),
    },
}


def run_probe(output_dir: str | Path, scenes_per_case: int = 12,
              seed_offset: int = 0) -> dict:
    if not isinstance(scenes_per_case, int) or not 4 <= scenes_per_case <= 100:
        raise ValueError("scenes_per_case must be an integer in [4, 100]")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    source_pairs = (("harmonic", "noise"), ("harmonic", "percussive"),
                    ("noise", "percussive"))
    rows = {name: [] for name in CASES}
    with tempfile.TemporaryDirectory(prefix="psychic-frequency-pan-") as tmp:
        work = Path(tmp)
        for case_index, (case_name, settings) in enumerate(CASES.items()):
            for index in range(scenes_per_case):
                source_count = settings["source_count"]
                if case_name.startswith("mixture_"):
                    kinds = ("harmonic", "harmonic")
                elif case_name == "single_frequency_panned_matched_control":
                    kinds = ("harmonic",)
                else:
                    kinds = source_pairs[index % len(source_pairs)]
                config_values = {
                    "seed": 810000 + seed_offset + index * 37,
                    "source_seed": 820000 + seed_offset + index * 53,
                    "sample_rate": 12000, "duration_s": 2.0,
                    "source_count": source_count, "placement_pan": 0.0,
                    "movement_extent": max(settings["source_movement_extents"]),
                    "movement_cycles": 1.0, "stereo_width": 0.0,
                    "source_level_db": -6.0,
                    "source_kinds": kinds[:source_count],
                    "source_pan_offsets": settings["source_pan_offsets"],
                    "source_movement_extents": settings["source_movement_extents"],
                }
                if "source_pan_low_offsets" in settings:
                    config_values["source_pan_low_offsets"] = settings["source_pan_low_offsets"]
                    config_values["source_pan_high_offsets"] = settings["source_pan_high_offsets"]
                if "source_frequency_offsets_hz" in settings:
                    config_values["source_frequency_offsets_hz"] = settings["source_frequency_offsets_hz"]
                if "frequency_pan_crossover_hz" in settings:
                    config_values["frequency_pan_crossover_hz"] = settings["frequency_pan_crossover_hz"]
                config = SceneConfig(**config_values)
                wav = work / f"{case_index:02d}-{index:04d}.wav"
                render_scene(config, wav)
                measurement = measure_frequency_resolved_ild(wav)
                rows[case_name].append(measurement)

    summaries = {}
    for name, measurements in rows.items():
        fields = ("mean_band_ild_spread_db",
                  "median_within_frame_cross_band_spread_db",
                  "frames_with_two_or_more_valid_bands_fraction",
                  "median_band_temporal_ild_std_db",
                  "median_band_temporal_ild_range_db")
        summaries[name] = {
            "scene_count": len(measurements),
            "metrics": {
                field: {
                    "median": statistics.median(
                        row[field] for row in measurements if row[field] is not None),
                    "p10": _percentile(
                        [row[field] for row in measurements if row[field] is not None], 0.1),
                    "p90": _percentile(
                        [row[field] for row in measurements if row[field] is not None], 0.9),
                } for field in fields
                if any(row[field] is not None for row in measurements)
            },
            "valid_band_fraction_median": {
                band: statistics.median(
                    row["band_summaries"][band]["valid_frame_fraction"]
                    for row in measurements) for band in BAND_NAMES
            },
            "band_temporal_ild_std_db_median": {
                band: statistics.median(
                    row["band_summaries"][band]["std_ild_db"]
                    for row in measurements
                    if row["band_summaries"][band]["std_ild_db"] is not None)
                if any(row["band_summaries"][band]["std_ild_db"] is not None
                       for row in measurements) else None
                for band in BAND_NAMES
            },
            "band_temporal_ild_range_db_median": {
                band: statistics.median(
                    row["band_summaries"][band]["p90_p10_ild_range_db"]
                    for row in measurements
                    if row["band_summaries"][band]["p90_p10_ild_range_db"] is not None)
                if any(row["band_summaries"][band]["p90_p10_ild_range_db"] is not None
                       for row in measurements) else None
                for band in BAND_NAMES
            },
        }
    paired_movement_contrasts = {}
    static_rows = rows["one_of_two_sources_static_control"]
    moving_rows = rows["one_of_two_sources_moves"]
    for band in BAND_NAMES:
        paired_movement_contrasts[band] = {}
        for metric in ("std_ild_db", "p90_p10_ild_range_db"):
            deltas = []
            for static, moving in zip(static_rows, moving_rows):
                before = static["band_summaries"][band][metric]
                after = moving["band_summaries"][band][metric]
                if before is not None and after is not None:
                    deltas.append(after - before)
            paired_movement_contrasts[band][metric] = {
                "paired_count": len(deltas),
                "median_delta_moving_minus_static": (
                    statistics.median(deltas) if deltas else None),
                "median_absolute_delta": (
                    statistics.median(abs(value) for value in deltas) if deltas else None),
                "p10_delta": _percentile(deltas, 0.1) if deltas else None,
                "p90_delta": _percentile(deltas, 0.9) if deltas else None,
            }

    return {
        "schema_version": 2,
        "experiment": "frequency_resolved_spatial_ild_diagnostic",
        "seed_offset": seed_offset,
        "scenes_per_case": scenes_per_case,
        "case_count": len(CASES),
        "record_count": scenes_per_case * len(CASES),
        "band_bins": {name: list(bins) for name, bins in zip(BAND_NAMES, BAND_BINS)},
        "estimator_fitted": False,
        "thresholds_calibrated": False,
        "human_gold_present": False,
        "scope": "synthetic measurement diagnostic only; not source separation, perceptual localization, or real-recording validation",
        "counterfactual_extension": "matched harmonic source-frequency overlap sweep and single-source frequency-panned control; matched source seeds and harmonic recipes across this counterfactual family; construction settings are never estimator inputs",
        "spectral_overlap_family": {
            "mixture_source_recipe": ["harmonic", "harmonic"],
            "single_source_control_recipe": ["harmonic"],
            "paired_scene_seed_policy": "same scene and source seeds across all case indices for each scene index",
            "frequency_offsets_hz": [0.0, 30.0, 180.0, 600.0],
        },
        "groups": summaries,
        "paired_movement_contrasts": paired_movement_contrasts,
        "paired_movement_contrast_semantics": (
            "within-band temporal ILD variability in matched two-source scenes; "
            "same scene/source seeds, source recipes, frequency offsets, static geometry, "
            "and source levels; only source 1 movement differs; descriptive synthetic effect"),
        "audio_retention": "WAVs temporary and deleted; aggregate metrics only",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--scenes-per-case", type=int, default=12)
    parser.add_argument("--seed-offset", type=int, default=0)
    args = parser.parse_args(argv)
    report = run_probe(args.output_dir, args.scenes_per_case, args.seed_offset)
    output = Path(args.report)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                      encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

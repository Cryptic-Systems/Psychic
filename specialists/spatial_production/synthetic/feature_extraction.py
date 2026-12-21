"""Audio-only feature extraction for the synthetic spatial-setting sweep.

The output feature vector intentionally excludes generator config, seed, file name,
and scene identity. Target metadata is carried separately for supervised experiments.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

try:
    from .dsp_measurements import measure_stereo
    from .content_characterization import extract_content_features
except ImportError:
    from dsp_measurements import measure_stereo
    from content_characterization import extract_content_features

FEATURE_SCHEMA_VERSION = "0.6.0"
FEATURE_NAMES = (
    "mid_side_energy_ratio_db",
    "interchannel_correlation",
    "channel_balance_db_left_over_right",
    "ild_mean_db",
    "ild_std_db",
    "ild_range_db",
    "ild_mean_absolute_step_db",
    "ild_linear_slope_db_per_s",
    "pan_position_std",
    "pan_position_p90_p10_range",
    "pan_total_variation",
    "pan_directional_consistency",
    "pan_direction_reversals",
    "pan_autocorrelation_peak",
    "pan_autocorrelation_peak_lag_windows",
    "content_zero_crossing_rate",
    "content_crest_factor_db",
    "content_rms_envelope_cv",
    "content_transient_ratio",
    "content_spectral_flatness",
    "content_spectral_centroid_hz",
)


def _mean(values):
    return sum(values) / len(values) if values else 0.0


def _ild_to_equal_power_pan(ild_db: float) -> float:
    """Invert the equal-power pan law for a mono source; still only a proxy."""
    theta = math.atan(10.0 ** (-ild_db / 20.0))
    return 2.0 * theta / math.pi - 1.0


def _percentile(values, fraction):
    ordered = sorted(values)
    if not ordered:
        raise ValueError("cannot compute percentile of an empty sequence")
    position = (len(ordered) - 1) * fraction
    lower = int(math.floor(position))
    upper = int(math.ceil(position))
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def _summarize_trajectory(points):
    points = [point for point in points if point.get("valid", True)]
    values = [float(point["ild_db"]) for point in points]
    pan_positions = [_ild_to_equal_power_pan(value) for value in values]
    times = [float(point["start_s"]) for point in points]
    if len(values) < 3:
        raise ValueError("fewer than three valid-energy windows for ILD trajectory")
    mean_value = _mean(values)
    variance = _mean([(x - mean_value) ** 2 for x in values])
    steps = [abs(b - a) for a, b in zip(values, values[1:])]
    mean_time = _mean(times)
    denom = sum((t - mean_time) ** 2 for t in times)
    slope = (sum((t - mean_time) * (v - mean_value)
                 for t, v in zip(times, values)) / denom) if denom > 1e-15 else 0.0
    pan_steps = [b - a for a, b in zip(pan_positions, pan_positions[1:])]
    total_variation = sum(abs(step) for step in pan_steps)
    net_displacement = pan_positions[-1] - pan_positions[0]
    directions = [1 if step > 1e-4 else -1 for step in pan_steps if abs(step) > 1e-4]
    reversals = sum(a != b for a, b in zip(directions, directions[1:]))
    centered = [value - _mean(pan_positions) for value in pan_positions]
    best_corr, best_lag = None, None
    if sum(value * value for value in centered) > 1e-12:
        for lag in range(2, min(len(centered) // 2, 256) + 1):
            left, right = centered[:-lag], centered[lag:]
            denom_corr = math.sqrt(sum(x*x for x in left) * sum(x*x for x in right))
            corr = sum(a*b for a, b in zip(left, right)) / denom_corr if denom_corr > 1e-12 else None
            if corr is not None and (best_corr is None or corr > best_corr):
                best_corr, best_lag = corr, lag
    return {
        "ild_mean_db": mean_value,
        "ild_std_db": math.sqrt(variance),
        "ild_range_db": max(values) - min(values),
        "ild_mean_absolute_step_db": _mean(steps),
        "ild_linear_slope_db_per_s": slope,
        "pan_position_std": math.sqrt(_mean([(x - _mean(pan_positions)) ** 2 for x in pan_positions])),
        "pan_position_p90_p10_range": _percentile(pan_positions, 0.9) - _percentile(pan_positions, 0.1),
        "pan_total_variation": total_variation,
        "pan_directional_consistency": abs(net_displacement) / total_variation if total_variation > 1e-12 else 0.0,
        "pan_direction_reversals": float(reversals),
        "pan_autocorrelation_peak": best_corr,
        "pan_autocorrelation_peak_lag_windows": float(best_lag) if best_lag is not None else None,
    }


def extract_audio_features(audio_path: str | Path, window_s: float = 0.05) -> dict:
    """Extract fixed-schema, audio-only scalar features from stereo PCM16."""
    measured = measure_stereo(audio_path, window_s=window_s)
    trajectory = _summarize_trajectory(measured["pan_trajectory_ild_proxy"])
    features = {
        "mid_side_energy_ratio_db": measured["width_proxy"]["mid_side_energy_ratio_db"],
        "interchannel_correlation": measured["interchannel_correlation"],
        "channel_balance_db_left_over_right": measured["channel_balance_db_left_over_right"],
        **trajectory,
        **extract_content_features(audio_path),
    }
    if set(features) != set(FEATURE_NAMES):
        raise RuntimeError("feature implementation does not match declared schema")
    for name, value in features.items():
        if value is not None and not math.isfinite(value):
            raise ValueError(f"non-finite feature: {name}")
    return {
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "sample_rate_hz": measured["sample_rate_hz"],
        "duration_s": measured["duration_s"],
        "features": features,
        "feature_semantics": "audio-derived engineering proxies; content descriptors are coarse source-character cues; transient ratio is log-compressed with a PCM16-LSB floor; equal-power pan inversion assumes a single mono source without width or content confounds; not source identities or perceptual judgments",
    }


def _manifest_strata(source: dict) -> dict:
    """Keep nuisance factors for subgroup audits, never as model features."""
    config = source.get("config", {})
    nuisance = source.get("nuisance_settings", {})
    width = float(config.get("stereo_width", 0.0))
    level = float(config.get("source_level_db", -6.0))
    cycles = float(nuisance.get("movement_cycles", {}).get("value", 1.0))
    return {
        "source_kind": nuisance.get("source_kind", "unknown"),
        "stereo_width_band": "narrow" if width < 0.3 else ("medium" if width < 0.6 else "wide"),
        "movement_cycles_band": "slow" if cycles < 1.0 else "fast",
        "source_level_band": "quiet" if level < -9.0 else ("medium" if level < -6.0 else "loud"),
    }


def extract_feature_dataset(
    manifest_path: str | Path,
    audio_root: str | Path,
    output_path: str | Path,
    window_s: float = 0.05,
) -> dict:
    """Create feature/target records without copying config or audio into output."""
    manifest_file = Path(manifest_path)
    root = Path(audio_root).resolve()
    out = Path(output_path)
    rows = []
    seen_ids = set()
    with manifest_file.open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            source = json.loads(line)
            scene_id = source.get("scene_id")
            if not scene_id or scene_id in seen_ids:
                raise ValueError(f"missing or duplicate scene_id at manifest line {line_number}")
            seen_ids.add(scene_id)
            audio_name = source.get("audio_file")
            if not audio_name:
                raise ValueError(f"manifest line {line_number} has no rendered audio_file")
            audio_path = (root / audio_name).resolve()
            if not audio_path.is_relative_to(root):
                raise ValueError("audio_file path escapes audio_root")
            extracted = extract_audio_features(audio_path, window_s=window_s)
            rows.append({
                "scene_id": scene_id,
                "split": source["split"],
                "feature_schema_version": FEATURE_SCHEMA_VERSION,
                "features": extracted["features"],
                "targets": source["targets"],
                "strata": _manifest_strata(source),
                "truth_semantics": source["truth_semantics"],
            })
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
                   encoding="utf-8")
    summary = {
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "record_count": len(rows),
        "split_counts": {split: sum(row["split"] == split for row in rows)
                         for split in ("train", "validation", "test")},
        "feature_names": list(FEATURE_NAMES),
        "targets_separate_from_features": all(
            set(row["features"]).isdisjoint(row["targets"]) for row in rows
        ),
        "contains_generator_config": False,
        "contains_audio_paths": False,
    }
    return summary


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--audio-root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--window", type=float, default=0.05)
    args = parser.parse_args(argv)
    result = extract_feature_dataset(args.manifest, args.audio_root, args.output, args.window)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

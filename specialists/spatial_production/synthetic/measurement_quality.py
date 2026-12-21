"""Metadata-only measurement-quality diagnostics for stereo movement proxies.

These indicators describe signal support and window coverage. They are not
perceptual confidence scores and are not estimator features.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from statistics import median

try:
    from .dsp_measurements import measure_stereo
except ImportError:
    from dsp_measurements import measure_stereo


def _percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = int(math.floor(position))
    upper = int(math.ceil(position))
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def summarize_measurement_quality(measured: dict) -> dict:
    """Summarize ILD-window support without assigning a calibrated quality class."""
    trajectory = measured.get("pan_trajectory_ild_proxy", [])
    valid = [point for point in trajectory if point.get("valid", False)]
    invalid_run = longest_invalid_run = 0
    for point in trajectory:
        if point.get("valid", False):
            longest_invalid_run = max(longest_invalid_run, invalid_run)
            invalid_run = 0
        else:
            invalid_run += 1
    longest_invalid_run = max(longest_invalid_run, invalid_run)

    levels = [float(point["window_rms"]) for point in valid
              if float(point.get("window_rms", 0.0)) > 0.0]
    duration = max(0.0, float(measured.get("duration_s", 0.0)))
    window_s = (duration / len(trajectory)) if trajectory else 0.0
    raw_span_s = (
        max(0.0, float(valid[-1]["start_s"]) - float(valid[0]["start_s"]) + window_s)
        if valid else 0.0
    )
    valid_span_s = min(duration, raw_span_s)
    low = _percentile(levels, 0.05)
    high = _percentile(levels, 0.95)
    level_range_db = (
        20.0 * math.log10(high / low)
        if low is not None and high is not None and low > 0.0 else None
    )
    total = len(trajectory)
    count = len(valid)
    return {
        "schema_version": 1,
        "classification": "not_calibrated",
        "classification_note": "No quality threshold has been validated; indicators are descriptive only.",
        "valid_window_count": count,
        "total_window_count": total,
        "valid_window_fraction": count / total if total else 0.0,
        "longest_invalid_run_windows": longest_invalid_run,
        "valid_trajectory_span_s": valid_span_s,
        "valid_trajectory_span_fraction": valid_span_s / duration if duration > 0.0 else 0.0,
        "valid_window_rms_p05": low,
        "valid_window_rms_p95": high,
        "valid_window_rms_p95_p05_range_db": level_range_db,
        "minimum_windows_for_current_trajectory_summary": 3,
        "trajectory_summary_supported": count >= 3,
    }


def audit_manifest(manifest_path: str | Path, audio_root: str | Path) -> dict:
    """Audit rendered scenes; source/width/level strata are report-only."""
    root = Path(audio_root).resolve()
    rows = []
    with Path(manifest_path).open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            record = json.loads(line)
            audio_name = record.get("audio_file")
            if not audio_name:
                raise ValueError(f"manifest line {line_number} has no audio_file")
            audio_path = (root / audio_name).resolve()
            if not audio_path.is_relative_to(root):
                raise ValueError("audio_file path escapes audio_root")
            measured = measure_stereo(audio_path)
            quality = summarize_measurement_quality(measured)
            nuisance = record.get("nuisance_settings", {})
            config = record.get("config", {})
            rows.append({
                "split": record.get("split", "unknown"),
                "source_kind": nuisance.get("source_kind", "unknown"),
                "stereo_width_band": (
                    "narrow" if float(config.get("stereo_width", 0.0)) < 0.3
                    else "medium" if float(config.get("stereo_width", 0.0)) < 0.6
                    else "wide"
                ),
                "source_level_band": (
                    "quiet" if float(config.get("source_level_db", -6.0)) < -9.0
                    else "medium" if float(config.get("source_level_db", -6.0)) < -6.0
                    else "loud"
                ),
                "quality": quality,
            })
    groups: dict[str, list[dict]] = {}
    for row in rows:
        for key, value in (
            ("all", "all"),
            ("split", row["split"]),
            ("source_kind", row["source_kind"]),
            ("stereo_width_band", row["stereo_width_band"]),
            ("source_level_band", row["source_level_band"]),
        ):
            group = key if value == "all" else f"{key}:{value}"
            groups.setdefault(group, []).append(row["quality"])

    summaries = {}
    for group, values in sorted(groups.items()):
        fractions = [item["valid_window_fraction"] for item in values]
        spans = [item["valid_trajectory_span_fraction"] for item in values]
        level_ranges = [
            item["valid_window_rms_p95_p05_range_db"] for item in values
            if item["valid_window_rms_p95_p05_range_db"] is not None
        ]
        supported = sum(item["trajectory_summary_supported"] for item in values)
        summaries[group] = {
            "scene_count": len(values),
            "trajectory_summary_supported_count": supported,
            "trajectory_summary_supported_fraction": supported / len(values),
            "valid_window_fraction_median": median(fractions),
            "valid_window_fraction_p05": _percentile(fractions, 0.05),
            "valid_trajectory_span_fraction_median": median(spans),
            "valid_window_rms_p95_p05_range_db_median": (
                median(level_ranges) if level_ranges else None
            ),
            "longest_invalid_run_windows_p95": _percentile(
                [item["longest_invalid_run_windows"] for item in values], 0.95
            ),
        }
    return {
        "schema_version": 1,
        "experiment": "spatial_measurement_quality_audit",
        "scope": "descriptive synthetic signal-support diagnostics; not perceptual confidence or calibrated abstention",
        "record_count": len(rows),
        "quality_thresholds_calibrated": False,
        "quality_metrics_are_model_inputs": False,
        "groups": summaries,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--audio-root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    report = audit_manifest(args.manifest, args.audio_root)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                      encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

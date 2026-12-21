"""Post-fit audit of synthetic movement errors against ILD signal support.

Quality indicators are measured after fitting/prediction and are never model inputs.
This is a synthetic association diagnostic, not calibrated confidence.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

try:
    from .dsp_measurements import measure_stereo
    from .measurement_quality import summarize_measurement_quality
    from .tiered_training import (
        FEATURE_NAMES, _fit_transform, _fit_weighted_ridge, _metrics, _vector,
        build_tiered_rows,
    )
except ImportError:
    from dsp_measurements import measure_stereo
    from measurement_quality import summarize_measurement_quality
    from tiered_training import (
        FEATURE_NAMES, _fit_transform, _fit_weighted_ridge, _metrics, _vector,
        build_tiered_rows,
    )


def _percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lo, hi = math.floor(position), math.ceil(position)
    return ordered[lo] * (1.0 - (position - lo)) + ordered[hi] * (position - lo)


def _pearson(left: list[float], right: list[float]) -> float | None:
    if len(left) != len(right) or len(left) < 2:
        return None
    lm, rm = sum(left) / len(left), sum(right) / len(right)
    a, b = [x - lm for x in left], [x - rm for x in right]
    denom = math.sqrt(sum(x*x for x in a) * sum(x*x for x in b))
    return sum(x*y for x, y in zip(a, b)) / denom if denom > 1e-12 else None


def _rank(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        rank = (i + 1 + j) / 2.0
        for k in range(i, j):
            ranks[order[k]] = rank
        i = j
    return ranks


def _association(left: list[float], right: list[float]) -> dict:
    return {
        "pearson_r": _pearson(left, right),
        "spearman_r": _pearson(_rank(left), _rank(right)),
    }


def audit_quality_error(features_path: str | Path, manifest_path: str | Path,
                        audio_root: str | Path) -> dict:
    rows = build_tiered_rows(features_path)
    train = [row for row in rows if row["split"] == "train"]
    test = [row for row in rows if row["split"] == "test"]
    if len(train) < 2 or len(test) < 4:
        raise ValueError("need at least two training and four test scenes")
    transform = _fit_transform(train)
    weights = _fit_weighted_ridge(train, "movement_extent_setting", transform)

    root = Path(audio_root).resolve()
    audio_by_scene = {}
    with Path(manifest_path).open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            record = json.loads(line)
            scene_id = record.get("scene_id")
            audio_name = record.get("audio_file")
            if not scene_id or not audio_name:
                raise ValueError(f"manifest line {line_number}: missing scene_id/audio_file")
            audio_path = (root / audio_name).resolve()
            if not audio_path.is_relative_to(root):
                raise ValueError("manifest audio path escapes audio_root")
            audio_by_scene[scene_id] = audio_path

    observations = []
    for row in test:
        scene_id = row["scene_id"]
        if scene_id not in audio_by_scene:
            raise ValueError(f"test scene {scene_id} missing from manifest")
        predicted = sum(a*b for a, b in zip(_vector(row, transform), weights))
        actual = row["gold_targets"]["movement_extent_setting"]["value"]
        measured = measure_stereo(audio_by_scene[scene_id])
        quality = summarize_measurement_quality(measured)
        observations.append({
            "scene_id": scene_id,
            "absolute_error": abs(predicted - actual),
            "signed_error": predicted - actual,
            "valid_window_fraction": quality["valid_window_fraction"],
            "valid_trajectory_span_fraction": quality["valid_trajectory_span_fraction"],
            "rms_range_db": quality["valid_window_rms_p95_p05_range_db"],
            "source_kind": row.get("strata", {}).get("source_kind", "unknown"),
        })

    coverage = [row["valid_window_fraction"] for row in observations]
    errors = [row["absolute_error"] for row in observations]
    span = [row["valid_trajectory_span_fraction"] for row in observations]
    ranges = [row["rms_range_db"] for row in observations]
    quartile_edges = [_percentile(coverage, q) for q in (0.25, 0.5, 0.75)]
    ordered = sorted(observations, key=lambda row: row["valid_window_fraction"])
    quartile_groups = {}
    for i in range(4):
        start = i * len(ordered) // 4
        end = (i + 1) * len(ordered) // 4
        subset = ordered[start:end]
        quartile_groups[f"coverage_q{i+1}"] = {
            "scene_count": len(subset),
            "coverage_min": min(r["valid_window_fraction"] for r in subset),
            "coverage_max": max(r["valid_window_fraction"] for r in subset),
            "mean_absolute_error": sum(r["absolute_error"] for r in subset) / len(subset),
            "median_absolute_error": _percentile(
                [r["absolute_error"] for r in subset], 0.5
            ),
        }

    source_groups = {}
    for source in sorted({row["source_kind"] for row in observations}):
        subset = [row for row in observations if row["source_kind"] == source]
        group_coverage = [r["valid_window_fraction"] for r in subset]
        group_span = [r["valid_trajectory_span_fraction"] for r in subset]
        group_error = [r["absolute_error"] for r in subset]
        group_rms_range = [r["rms_range_db"] for r in subset]
        source_groups[source] = {
            "scene_count": len(subset),
            "median_coverage": _percentile(group_coverage, 0.5),
            "mean_absolute_error": sum(group_error) / len(subset),
            "median_absolute_error": _percentile(group_error, 0.5),
            "within_source_error_associations": {
                "absolute_error_vs_valid_window_fraction": _association(
                    group_coverage, group_error
                ),
                "absolute_error_vs_valid_trajectory_span_fraction": _association(
                    group_span, group_error
                ),
                "absolute_error_vs_valid_window_rms_range_db": (
                    _association(group_rms_range, group_error)
                    if all(value is not None for value in group_rms_range) else None
                ),
            },
        }

    return {
        "schema_version": 1,
        "experiment": "spatial_postfit_measurement_quality_error_association",
        "scope": "held-out synthetic construction-setting errors versus post-fit signal-support indicators; not calibrated confidence, perceptual validity, or real-recording performance",
        "target": "movement_extent_setting",
        "model": "existing confidence-weighted ridge; quality metrics excluded from model inputs",
        "split_policy": "fit on train only; audit untouched test scenes only",
        "test_scene_count": len(observations),
        "test_metrics": _metrics(
            [row["gold_targets"]["movement_extent_setting"]["value"] for row in test],
            [
                sum(a*b for a, b in zip(_vector(row, transform), weights))
                for row in test
            ],
        ),
        "absolute_error_vs_valid_window_fraction": _association(coverage, errors),
        "absolute_error_vs_valid_trajectory_span_fraction": _association(span, errors),
        "absolute_error_vs_valid_window_rms_range_db": (
            _association(ranges, errors) if all(v is not None for v in ranges) else None
        ),
        "coverage_quartiles": quartile_groups,
        "source_kind_report_only": source_groups,
        "coverage_quartile_edges": quartile_edges,
        "quality_thresholds_calibrated": False,
        "quality_metrics_are_model_inputs": False,
        "per_scene_records_retained": False,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--audio-root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    report = audit_quality_error(args.features, args.manifest, args.audio_root)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                      encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Validate Psychic's versioned, licensed, track-grouped training dataset.

Uses only the Python standard library. This validates data contracts and split
integrity; it does not train a model or infer labels from audio.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

FEATURE_COUNTS = {1: 19, 2: 23}
BASS_CHARACTER_LABELS = {
    "indeterminate",
    "deep_sub_dominant",
    "upper_bass_dominant",
    "transient_weighted",
    "broad_or_balanced",
}
SPLITS = {"train", "validation", "test"}
ALLOWED_LICENSES = {"CC0-1.0", "CC-BY-4.0"}
REQUIRED_PROVENANCE = ("source", "license", "attribution", "labeler")


def validate(path: Path, require_all_splits: bool = False) -> tuple[list[str], dict]:
    errors: list[str] = []
    records = []
    seen_record_ids: set[str] = set()
    group_splits: dict[str, str] = {}
    track_splits: dict[str, str] = {}
    label_counts = Counter()
    split_counts = Counter()
    groups_by_split = defaultdict(set)
    labels_by_split = defaultdict(Counter)
    source_counts = Counter()
    audio_digest_records: dict[str, str] = {}
    confidence_values: list[float] = []
    observed_schema_versions: set[int] = set()

    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return [f"cannot read dataset: {exc}"], {}

    for line_number, raw in enumerate(lines, 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        try:
            row = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"line {line_number}: invalid JSON: {exc.msg}")
            continue
        if not isinstance(row, dict):
            errors.append(f"line {line_number}: record must be an object")
            continue

        prefix = f"line {line_number}"
        record_id = row.get("record_id")
        group_id = row.get("track_group_id")
        if not isinstance(record_id, str) or not record_id.strip():
            errors.append(f"{prefix}: record_id must be a non-empty opaque string")
        elif record_id in seen_record_ids:
            errors.append(f"{prefix}: duplicate record_id {record_id!r}")
        else:
            seen_record_ids.add(record_id)

        if not isinstance(group_id, str) or not group_id.strip():
            errors.append(f"{prefix}: track_group_id must be a non-empty opaque string")
        split_group_id = row.get("split_group_id", group_id)
        if not isinstance(split_group_id, str) or not split_group_id.strip():
            errors.append(f"{prefix}: split_group_id must be a non-empty opaque string")
        split = row.get("split")
        if isinstance(group_id, str) and group_id and isinstance(split, str) and split in SPLITS:
            prior_track_split = track_splits.setdefault(group_id, split)
            if prior_track_split != split:
                errors.append(f"{prefix}: track {group_id!r} leaks across {prior_track_split!r} and {split!r}")
        if not isinstance(split, str) or split not in SPLITS:
            errors.append(f"{prefix}: split must be one of {sorted(SPLITS)}")
        elif isinstance(split_group_id, str) and split_group_id:
            prior = group_splits.setdefault(split_group_id, split)
            if prior != split:
                errors.append(
                    f"{prefix}: split group {split_group_id!r} leaks across {prior!r} and {split!r}"
                )
            groups_by_split[split].add(split_group_id)
            split_counts[split] += 1

        version = row.get("feature_schema_version")
        expected_count = FEATURE_COUNTS.get(version) if isinstance(version, int) and not isinstance(version, bool) else None
        if expected_count is None:
            errors.append(f"{prefix}: feature_schema_version must be one of {sorted(FEATURE_COUNTS)}")
        else:
            observed_schema_versions.add(version)
        features = row.get("features")
        if expected_count is not None and (not isinstance(features, list) or len(features) != expected_count):
            errors.append(f"{prefix}: schema v{version} features must contain exactly {expected_count} values")
        elif expected_count is not None and any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value < 0.0
            or value > 1.0
            for value in features
        ):
            errors.append(f"{prefix}: every feature must be finite and within [0, 1]")

        labels = row.get("labels")
        if not isinstance(labels, dict):
            errors.append(f"{prefix}: labels must be an object")
        else:
            bass = labels.get("bass_character")
            if not isinstance(bass, str) or bass not in BASS_CHARACTER_LABELS:
                errors.append(
                    f"{prefix}: labels.bass_character must be one of "
                    f"{sorted(BASS_CHARACTER_LABELS)}"
                )
            else:
                label_counts[bass] += 1
                if isinstance(split, str) and split in SPLITS:
                    labels_by_split[split][bass] += 1

        heuristic = row.get("heuristic")
        if heuristic is not None:
            if not isinstance(heuristic, dict):
                errors.append(f"{prefix}: heuristic must be an object when present")
            else:
                heuristic_label = heuristic.get("label")
                heuristic_confidence = heuristic.get("confidence")
                if not isinstance(heuristic_label, str) or heuristic_label not in BASS_CHARACTER_LABELS:
                    errors.append(f"{prefix}: heuristic.label must be a known bass-character label")
                if (isinstance(heuristic_confidence, bool)
                    or not isinstance(heuristic_confidence, (int, float))
                    or not math.isfinite(heuristic_confidence)
                    or not 0.0 <= heuristic_confidence <= 1.0):
                    errors.append(f"{prefix}: heuristic.confidence must be finite and within [0, 1]")

        provenance = row.get("provenance")
        if not isinstance(provenance, dict):
            errors.append(f"{prefix}: provenance must be an object")
        else:
            for key in REQUIRED_PROVENANCE:
                value = provenance.get(key)
                if not isinstance(value, str) or not value.strip():
                    errors.append(f"{prefix}: provenance.{key} must be a non-empty string")
            source_name = provenance.get("source")
            if isinstance(source_name, str) and source_name.strip():
                source_counts[source_name] += 1
            license_id = provenance.get("license")
            if isinstance(license_id, str) and license_id not in ALLOWED_LICENSES:
                errors.append(f"{prefix}: provenance.license {license_id!r} is not approved for training")
            audio_digest = provenance.get("audio_sha256")
            if audio_digest is not None and (
                not isinstance(audio_digest, str) or len(audio_digest) != 64
                or any(ch not in "0123456789abcdefABCDEF" for ch in audio_digest)
            ):
                errors.append(f"{prefix}: provenance.audio_sha256 must be a 64-character hex digest")
            confidence = provenance.get("label_confidence")
            if (
                isinstance(confidence, bool)
                or not isinstance(confidence, (int, float))
                or not math.isfinite(confidence)
                or confidence < 0.0
                or confidence > 1.0
            ):
                errors.append(f"{prefix}: provenance.label_confidence must be within [0, 1]")
            else:
                confidence_values.append(float(confidence))
            if isinstance(audio_digest, str) and len(audio_digest) == 64 and all(
                ch in "0123456789abcdefABCDEF" for ch in audio_digest
            ):
                normalized_digest = audio_digest.lower()
                prior_record = audio_digest_records.setdefault(normalized_digest, str(record_id))
                if prior_record != record_id:
                    errors.append(
                        f"{prefix}: duplicate audio_sha256 matches record {prior_record!r}; "
                        "remove duplicate audio or adjudicate the source identity"
                    )
        records.append(row)

    if len(observed_schema_versions) > 1:
        errors.append("dataset mixes feature schema versions; keep v1 and v2 datasets separate")
    if not records:
        errors.append("dataset contains no records")
    if require_all_splits:
        for split in sorted(SPLITS):
            if not groups_by_split[split]:
                errors.append(f"split {split!r} contains no track groups")

    summary = {
        "records": len(records),
        "track_groups": len({row.get("track_group_id") for row in records if isinstance(row.get("track_group_id"), str)}),
        "split_groups": len(group_splits),
        "records_by_split": dict(sorted(split_counts.items())),
        "bass_character_labels": dict(sorted(label_counts.items())),
        "source_diversity": {
            "unique_sources": len(source_counts),
            "records_by_source": dict(sorted(source_counts.items())),
        },
        "labels_by_split": {
            split: dict(sorted(labels_by_split[split].items()))
            for split in sorted(SPLITS)
        },
        "class_balance": {
            "present_classes": len(label_counts),
            "total_classes": len(BASS_CHARACTER_LABELS),
            "missing_classes": sorted(BASS_CHARACTER_LABELS - set(label_counts)),
            "largest_to_smallest_ratio": (
                max(label_counts.values()) / min(label_counts.values())
                if label_counts and min(label_counts.values()) > 0 else None
            ),
        },
        "annotation_quality": {
            "confidence_records": len(confidence_values),
            "mean_label_confidence": (
                sum(confidence_values) / len(confidence_values) if confidence_values else None
            ),
            "minimum_label_confidence": min(confidence_values) if confidence_values else None,
            "below_0_75_count": sum(value < 0.75 for value in confidence_values),
            "below_0_75_fraction": (
                sum(value < 0.75 for value in confidence_values) / len(confidence_values)
                if confidence_values else None
            ),
        },
        "exact_audio_duplicates": {
            "unique_audio_digests": len(audio_digest_records),
            "duplicate_digest_records": max(0, sum(
                1 for row in records
                if isinstance(row.get("provenance"), dict)
                and isinstance(row["provenance"].get("audio_sha256"), str)
                and len(row["provenance"]["audio_sha256"]) == 64
            ) - len(audio_digest_records)),
        },
        "feature_schema_version": next(iter(observed_schema_versions)) if len(observed_schema_versions) == 1 else None,
        "feature_count": FEATURE_COUNTS[next(iter(observed_schema_versions))] if len(observed_schema_versions) == 1 else None,
    }
    return errors, summary


def load_dataset_rows(path: Path) -> list[dict]:
    rows = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        if raw.strip() and not raw.lstrip().startswith("#"):
            try:
                row = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if isinstance(row, dict):
                rows.append(row)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="UTF-8 JSONL dataset file")
    parser.add_argument(
        "--require-all-splits", action="store_true",
        help="require at least one track group in train, validation, and test",
    )
    parser.add_argument(
        "--min-per-class", type=int, default=0,
        help="fail if any taxonomy class has fewer than this many records",
    )
    parser.add_argument(
        "--max-class-imbalance", type=float, default=0.0,
        help="fail if largest/smallest class count exceeds this ratio (0 disables)",
    )
    parser.add_argument(
        "--min-label-confidence", type=float, default=0.0,
        help="fail if any annotation confidence is below this value (0 disables)",
    )
    parser.add_argument(
        "--max-low-confidence-fraction", type=float, default=1.0,
        help="maximum fraction of records below --min-label-confidence",
    )
    args = parser.parse_args()
    if args.min_per_class < 0:
        parser.error("--min-per-class cannot be negative")
    if not math.isfinite(args.max_class_imbalance) or args.max_class_imbalance < 0:
        parser.error("--max-class-imbalance must be finite and non-negative")
    if not math.isfinite(args.min_label_confidence) or not 0.0 <= args.min_label_confidence <= 1.0:
        parser.error("--min-label-confidence must be finite and within [0, 1]")
    if not math.isfinite(args.max_low_confidence_fraction) or not 0.0 <= args.max_low_confidence_fraction <= 1.0:
        parser.error("--max-low-confidence-fraction must be finite and within [0, 1]")
    errors, summary = validate(args.dataset, args.require_all_splits)
    counts = summary.get("bass_character_labels", {})
    if args.min_per_class:
        for label in sorted(BASS_CHARACTER_LABELS):
            if counts.get(label, 0) < args.min_per_class:
                errors.append(f"class {label!r} has {counts.get(label, 0)} records; minimum is {args.min_per_class}")
    ratio = summary.get("class_balance", {}).get("largest_to_smallest_ratio")
    if args.max_class_imbalance and ratio is not None and ratio > args.max_class_imbalance:
        errors.append(f"class imbalance ratio {ratio:.3f} exceeds maximum {args.max_class_imbalance:.3f}")
    quality = summary.get("annotation_quality", {})
    confidence_count = quality.get("confidence_records", 0)
    below_count = sum(
        1 for row in load_dataset_rows(args.dataset)
        if isinstance(row.get("provenance"), dict)
        and isinstance(row["provenance"].get("label_confidence"), (int, float))
        and not isinstance(row["provenance"].get("label_confidence"), bool)
        and row["provenance"]["label_confidence"] < args.min_label_confidence
    ) if args.min_label_confidence > 0 else 0
    if args.min_label_confidence > 0 and confidence_count and below_count:
        errors.append(
            f"{below_count} annotations fall below minimum confidence "
            f"{args.min_label_confidence:.2f}"
        )
    low_fraction = below_count / confidence_count if confidence_count else 0.0
    if low_fraction > args.max_low_confidence_fraction:
        errors.append(
            f"low-confidence annotation fraction {low_fraction:.3f} exceeds "
            f"maximum {args.max_low_confidence_fraction:.3f}"
        )
    print(json.dumps(summary, indent=2, sort_keys=True))
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("Dataset contract and track-group split integrity: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

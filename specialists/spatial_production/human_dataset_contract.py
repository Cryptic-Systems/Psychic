"""Validate future rights-cleared human spatial-audio annotations.

This contract accepts derived metadata/features only. Raw audio remains local
and transient; this module does not acquire, decode, upload, or train on audio.
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
SPECIALIST_ID = "spatial_production"
SPLITS = {"train", "validation", "test"}
LABEL_ORIGINS = {"human_gold", "silver"}
DIMENSIONS = {
    "width", "depth", "placement", "movement", "ambience", "source_separation",
}
REQUIRED_USES = {"model_training", "derived_feature_storage"}
FORBIDDEN_AUDIO_KEYS = {
    "audio", "audio_bytes", "audio_base64", "audio_file", "audio_path",
    "waveform", "waveforms", "samples", "stems", "raw_audio", "raw_audio_path",
}


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _valid_sha256(value: Any) -> bool:
    return (
        isinstance(value, str) and len(value) == 64
        and all(character in "0123456789abcdefABCDEF" for character in value)
    )


def _contains_forbidden_audio_payload(value: Any) -> bool:
    if isinstance(value, dict):
        return any(
            str(key).lower() in FORBIDDEN_AUDIO_KEYS
            or _contains_forbidden_audio_payload(child)
            for key, child in value.items()
        )
    if isinstance(value, list):
        return any(_contains_forbidden_audio_payload(item) for item in value)
    return False


def _valid_timestamp(value: Any) -> bool:
    if not _nonempty(value):
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def validate_record(row: Any, prefix: str = "record") -> list[str]:
    errors: list[str] = []
    if not isinstance(row, dict):
        return [f"{prefix}: record must be an object"]
    if _contains_forbidden_audio_payload(row):
        errors.append(f"{prefix}: raw audio payload/path fields are forbidden")

    if row.get("schema_version") != SCHEMA_VERSION or isinstance(row.get("schema_version"), bool):
        errors.append(f"{prefix}: schema_version must be {SCHEMA_VERSION}")
    if row.get("specialist_id") != SPECIALIST_ID:
        errors.append(f"{prefix}: specialist_id must be {SPECIALIST_ID!r}")
    for field in ("record_id", "recording_group_id", "split_group_id",
                  "taxonomy_version", "feature_schema_version"):
        if not _nonempty(row.get(field)):
            errors.append(f"{prefix}: {field} must be a non-empty string")
    if not isinstance(row.get("split"), str) or row.get("split") not in SPLITS:
        errors.append(f"{prefix}: split must be one of {sorted(SPLITS)}")
    if not isinstance(row.get("label_origin"), str) or row.get("label_origin") not in LABEL_ORIGINS:
        errors.append(f"{prefix}: label_origin must be human_gold or silver")

    excerpt = row.get("excerpt")
    if not isinstance(excerpt, dict):
        errors.append(f"{prefix}: excerpt must be an object")
    else:
        start, end = excerpt.get("start_seconds"), excerpt.get("end_seconds")
        if (isinstance(start, bool) or not isinstance(start, (int, float))
                or not math.isfinite(start) or start < 0):
            errors.append(f"{prefix}: excerpt.start_seconds must be finite and non-negative")
        if (isinstance(end, bool) or not isinstance(end, (int, float))
                or not math.isfinite(end) or not isinstance(start, (int, float))
                or not math.isfinite(start) or end <= start):
            errors.append(f"{prefix}: excerpt.end_seconds must be finite and after start")

    provenance = row.get("provenance")
    if not isinstance(provenance, dict):
        errors.append(f"{prefix}: provenance must be an object")
    else:
        for field in ("source_reference", "rights_evidence_reference",
                      "rights_reviewer_id", "rights_reviewed_at", "attribution"):
            if not _nonempty(provenance.get(field)):
                errors.append(f"{prefix}: provenance.{field} must be non-empty")
        if not _valid_sha256(provenance.get("recording_sha256")):
            errors.append(f"{prefix}: provenance.recording_sha256 must be a 64-character SHA-256")
        if provenance.get("rights_review_status") != "verified":
            errors.append(f"{prefix}: rights_review_status must be verified")
        uses = provenance.get("permitted_uses")
        if not isinstance(uses, list) or not all(_nonempty(item) for item in uses):
            errors.append(f"{prefix}: permitted_uses must be a list of non-empty strings")
        elif not REQUIRED_USES.issubset(set(uses)):
            errors.append(f"{prefix}: permitted_uses must include {sorted(REQUIRED_USES)}")
        if (not isinstance(provenance.get("consent_status"), str)
                or provenance.get("consent_status") not in {"verified", "not_required"}):
            errors.append(f"{prefix}: consent_status must be verified or not_required")

    features = row.get("features")
    if not isinstance(features, dict) or not _nonempty(features.get("extractor")):
        errors.append(f"{prefix}: features must include an extractor name")
    elif not _nonempty(features.get("extractor_version")):
        errors.append(f"{prefix}: features.extractor_version must be non-empty")
    elif not isinstance(features.get("values"), dict) or not features["values"]:
        errors.append(f"{prefix}: features.values must be a non-empty object")
    else:
        for name, value in features["values"].items():
            if not _nonempty(name) or isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                errors.append(f"{prefix}: every feature value must have a name and be finite numeric data")
                break

    judgements = row.get("judgements")
    if not isinstance(judgements, dict):
        errors.append(f"{prefix}: judgements must be an object")
    else:
        if set(judgements) != DIMENSIONS:
            errors.append(f"{prefix}: judgements must contain exactly {sorted(DIMENSIONS)}")
        for dimension in DIMENSIONS.intersection(judgements):
            item = judgements[dimension]
            label_prefix = f"{prefix}: judgements.{dimension}"
            if not isinstance(item, dict):
                errors.append(f"{label_prefix} must be an object")
                continue
            status = item.get("status")
            value = item.get("value")
            if status == "labelled":
                if not _nonempty(value):
                    errors.append(f"{label_prefix}.value must be non-empty when labelled")
            elif status == "not_observable":
                if value is not None:
                    errors.append(f"{label_prefix}.value must be null when not_observable")
            else:
                errors.append(f"{label_prefix}.status must be labelled or not_observable")
            confidence = item.get("confidence")
            if (isinstance(confidence, bool) or not isinstance(confidence, (int, float))
                    or not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0):
                errors.append(f"{label_prefix}.confidence must be finite and within [0, 1]")
            if status == "labelled" and not _nonempty(item.get("evidence_note")):
                errors.append(f"{label_prefix}.evidence_note is required for a labelled judgement")

    review = row.get("review")
    if not isinstance(review, dict):
        errors.append(f"{prefix}: review must be an object")
    else:
        for field in ("reviewer_id", "protocol_version"):
            if not _nonempty(review.get(field)):
                errors.append(f"{prefix}: review.{field} must be non-empty")
        if not _valid_timestamp(review.get("reviewed_at")):
            errors.append(f"{prefix}: review.reviewed_at must be an ISO-8601 timestamp")
    return errors


def validate_dataset(path: Path, require_all_splits: bool = False) -> tuple[list[str], dict]:
    errors: list[str] = []
    seen_ids: set[str] = set()
    digest_records: dict[str, str] = {}
    recording_splits: dict[str, str] = {}
    group_splits: dict[str, str] = {}
    counts = {split: 0 for split in sorted(SPLITS)}
    origins = {origin: 0 for origin in sorted(LABEL_ORIGINS)}
    dimensions = {name: {"labelled": 0, "not_observable": 0} for name in sorted(DIMENSIONS)}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return [f"cannot read dataset: {exc}"], {}

    records = 0
    for line_number, raw in enumerate(lines, 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        prefix = f"line {line_number}"
        try:
            row = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"{prefix}: invalid JSON: {exc.msg}")
            continue
        errors.extend(validate_record(row, prefix))
        if not isinstance(row, dict):
            continue
        records += 1
        record_id = row.get("record_id")
        if _nonempty(record_id):
            if record_id in seen_ids:
                errors.append(f"{prefix}: duplicate record_id {record_id!r}")
            seen_ids.add(record_id)
        recording_id = row.get("recording_group_id")
        split = row.get("split")
        split_group = row.get("split_group_id")
        if _nonempty(recording_id) and isinstance(split, str) and split in SPLITS:
            prior = recording_splits.setdefault(recording_id, split)
            if prior != split:
                errors.append(f"{prefix}: recording group leaks across {prior!r} and {split!r}")
        if _nonempty(split_group) and isinstance(split, str) and split in SPLITS:
            prior = group_splits.setdefault(split_group, split)
            if prior != split:
                errors.append(f"{prefix}: split group leaks across {prior!r} and {split!r}")
        if isinstance(split, str) and split in SPLITS:
            counts[split] += 1
        origin = row.get("label_origin")
        if isinstance(origin, str) and origin in LABEL_ORIGINS:
            origins[origin] += 1
        provenance = row.get("provenance")
        if isinstance(provenance, dict):
            digest = provenance.get("recording_sha256")
            if _valid_sha256(digest):
                digest = digest.lower()
                prior = digest_records.setdefault(digest, str(record_id))
                if prior != record_id:
                    errors.append(f"{prefix}: duplicate recording_sha256 matches record {prior!r}")
        judgements = row.get("judgements")
        if isinstance(judgements, dict):
            for dimension in DIMENSIONS.intersection(judgements):
                item = judgements[dimension]
                if (isinstance(item, dict) and isinstance(item.get("status"), str)
                        and item.get("status") in dimensions[dimension]):
                    dimensions[dimension][item["status"]] += 1

    if records == 0:
        errors.append("dataset contains no records")
    if require_all_splits:
        for split, count in counts.items():
            if count == 0:
                errors.append(f"split {split!r} contains no records")
    return errors, {
        "records": records,
        "records_by_split": counts,
        "label_origins": origins,
        "dimension_coverage": dimensions,
        "unique_recording_groups": len(recording_splits),
        "unique_split_groups": len(group_splits),
        "unique_recording_digests": len(digest_records),
    }


def main() -> int:
    import argparse
    import sys

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--require-all-splits", action="store_true")
    args = parser.parse_args()
    errors, summary = validate_dataset(args.dataset, args.require_all_splits)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

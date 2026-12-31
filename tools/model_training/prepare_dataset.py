#!/usr/bin/env python3
"""Decode approved audio, extract Psychic-native features, and emit grouped JSONL.

Requires ffmpeg for decoding non-WAV formats and the CMake-built native
psychic_extract_track_features executable. Only human-labelled records enter
the supervised dataset; no labels are inferred from filenames or audio.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

LABELS = {
    "indeterminate", "deep_sub_dominant", "upper_bass_dominant",
    "transient_weighted", "broad_or_balanced",
}
SPLIT_THRESHOLDS = (70, 85)


def split_for_group(group_id: str) -> str:
    value = int.from_bytes(hashlib.sha256(group_id.encode("utf-8")).digest()[:8], "big") % 100
    if value < SPLIT_THRESHOLDS[0]:
        return "train"
    if value < SPLIT_THRESHOLDS[1]:
        return "validation"
    return "test"


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def decode_to_wav(source: Path, destination: Path, ffmpeg: str) -> None:
    subprocess.run(
        [ffmpeg, "-nostdin", "-v", "error", "-y", "-i", str(source),
         "-map", "0:a:0", "-vn", "-ac", "2", "-ar", "48000",
         "-c:a", "pcm_f32le", "-f", "wav", str(destination)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )


def prepare(lock_path: Path, dataset_root: Path, extractor: Path,
            output: Path, ffmpeg: str = "ffmpeg", schema_version: int = 1) -> dict:
    if schema_version not in (1, 2):
        raise ValueError("feature schema version must be 1 or 2")
    records = []
    seen_groups = set()
    for line_number, raw in enumerate(lock_path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        item = json.loads(raw)
        required = ("id", "track_group_id", "audio_file", "sha256", "license",
                    "source", "attribution")
        missing = [key for key in required if not isinstance(item.get(key), str) or not item[key].strip()]
        if missing:
            raise ValueError(f"manifest line {line_number}: missing fields {missing}")
        if item["license"] not in {"CC0-1.0", "CC-BY-4.0"}:
            raise ValueError(f"manifest line {line_number}: license not allowlisted")
        source = (dataset_root / item["audio_file"]).resolve()
        if dataset_root.resolve() not in source.parents or not source.is_file():
            raise ValueError(f"manifest line {line_number}: audio path escapes cache or is missing")
        digest = file_sha256(source)
        if digest != item["sha256"].lower():
            raise ValueError(f"manifest line {line_number}: cached audio SHA-256 mismatch")
        label = item.get("bass_character")
        labeler = item.get("labeler")
        confidence = item.get("label_confidence")
        if label not in LABELS or not isinstance(labeler, str) or not labeler.strip():
            raise ValueError(f"manifest line {line_number}: human bass_character label and labeler required")
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not math.isfinite(confidence) or not 0 <= confidence <= 1:
            raise ValueError(f"manifest line {line_number}: label_confidence must be within [0,1]")
        group_id = item["track_group_id"]
        split_group_id = item.get("split_group_id", group_id)
        if not isinstance(split_group_id, str) or not split_group_id.strip():
            raise ValueError(f"manifest line {line_number}: split_group_id must be a non-empty opaque string")
        if group_id in seen_groups:
            raise ValueError(f"manifest line {line_number}: duplicate track_group_id; use one row per source track")
        seen_groups.add(group_id)
        with tempfile.TemporaryDirectory(prefix="psychic-feature-") as temporary:
            wav = Path(temporary) / "decoded.wav"
            decode_to_wav(source, wav, ffmpeg)
            result = subprocess.run(
                [str(extractor), str(wav), "--schema-version", str(schema_version)], check=True, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
        extracted = json.loads(result.stdout)
        if isinstance(extracted, list):
            features, heuristic, extracted_version = extracted, None, 1
        elif isinstance(extracted, dict):
            features, heuristic = extracted.get("features"), extracted.get("heuristic")
            extracted_version = extracted.get("feature_schema_version")
        else:
            features, heuristic = None, None
        expected_count = 19 if schema_version == 1 else 23
        if extracted_version != schema_version or not isinstance(features, list) or len(features) != expected_count or any(
            isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or not 0 <= value <= 1 for value in features
        ):
            raise ValueError(f"manifest line {line_number}: native extractor returned invalid feature vector")
        if heuristic is not None and (
            not isinstance(heuristic, dict) or heuristic.get("label") not in LABELS
            or isinstance(heuristic.get("confidence"), bool)
            or not isinstance(heuristic.get("confidence"), (int, float))
            or not math.isfinite(heuristic["confidence"])
            or not 0 <= heuristic["confidence"] <= 1
        ):
            raise ValueError(f"manifest line {line_number}: native extractor returned invalid heuristic result")
        records.append({
            "record_id": item["id"],
            "track_group_id": group_id,
            "split_group_id": split_group_id,
            "split": split_for_group(split_group_id),
            "feature_schema_version": schema_version,
            "features": features,
            **({"heuristic": heuristic} if heuristic is not None else {}),
            "labels": {"bass_character": label},
            "provenance": {
                "source": item["source"],
                "license": item["license"],
                "attribution": item["attribution"],
                "labeler": labeler,
                "label_confidence": confidence,
                "audio_sha256": digest,
            },
        })
    if not records:
        raise ValueError("no labelled audio records found")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary_output = output.with_suffix(output.suffix + ".tmp")
    with temporary_output.open("w", encoding="utf-8") as destination:
        for row in records:
            destination.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
    temporary_output.replace(output)
    return {
        "feature_schema_version": schema_version,
        "feature_count": 19 if schema_version == 1 else 23,
        "records": len(records),
        "track_groups": len(seen_groups),
        "split_groups": len({row["split_group_id"] for row in records}),
        "records_by_split": {
            split: sum(row["split"] == split for row in records)
            for split in ("train", "validation", "test")
        },
        "output": str(output),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest_lock", type=Path)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--extractor", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--feature-schema-version", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    try:
        result = prepare(args.manifest_lock, args.dataset_root, args.extractor,
                         args.output, args.ffmpeg, args.feature_schema_version)
    except (OSError, ValueError, subprocess.CalledProcessError,
            json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

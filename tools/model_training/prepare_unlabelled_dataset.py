#!/usr/bin/env python3
"""Extract Psychic-native bass features from licensed, unlabelled source audio.

This stage deliberately emits no bass labels. It preserves the native heuristic
only as a correlated signal baseline; the weak-label model must still require
independent evidence families before accepting any silver training label.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

LABELS = {
    "indeterminate", "deep_sub_dominant", "upper_bass_dominant",
    "transient_weighted", "broad_or_balanced",
}


def split_for_group(group_id: str) -> str:
    value = int.from_bytes(hashlib.sha256(group_id.encode("utf-8")).digest()[:8], "big") % 100
    return "train" if value < 70 else "validation" if value < 85 else "test"


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class CorruptAudioError(ValueError):
    """A deterministic media-container/bitstream failure, not an environment error."""


_CORRUPT_MEDIA_MARKERS = (
    "invalid data found when processing input",
    "moov atom not found",
    "ebml header parsing failed",
    "could not find codec parameters",
)


def decode_to_wav(source: Path, destination: Path, ffmpeg: str) -> None:
    try:
        subprocess.run(
            [ffmpeg, "-nostdin", "-v", "error", "-y", "-i", str(source),
             "-map", "0:a:0", "-vn", "-ac", "2", "-ar", "48000",
             "-c:a", "pcm_f32le", "-f", "wav", str(destination)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else str(exc.stderr or "")
        normalized = detail.lower()
        if any(marker in normalized for marker in _CORRUPT_MEDIA_MARKERS):
            raise CorruptAudioError(f"ffmpeg rejected corrupt/undecodable media: {detail.strip()}") from exc
        raise


def prepare(manifest_lock: Path, dataset_root: Path, extractor: Path,
            output: Path, ffmpeg: str = "ffmpeg",
            quarantine_output: Path | None = None,
            schema_version: int = 1) -> dict:
    if schema_version not in (1, 2):
        raise ValueError("feature schema version must be 1 or 2")
    feature_count = 19 if schema_version == 1 else 23
    records = []
    seen_ids: set[str] = set()
    seen_groups: dict[str, str] = {}
    quarantined = []
    for line_number, raw in enumerate(manifest_lock.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        item = json.loads(raw)
        required = ("id", "track_group_id", "audio_file", "sha256", "license",
                    "source", "attribution")
        missing = [key for key in required
                   if not isinstance(item.get(key), str) or not item[key].strip()]
        if missing:
            raise ValueError(f"manifest line {line_number}: missing fields {missing}")
        if item["license"] not in {"CC0-1.0", "CC-BY-4.0"}:
            raise ValueError(f"manifest line {line_number}: license not allowlisted")
        record_id = item["id"]
        if record_id in seen_ids:
            raise ValueError(f"manifest line {line_number}: duplicate record id {record_id}")
        seen_ids.add(record_id)
        group_id = item["track_group_id"]
        stored_split_group = item.get("split_group_id")
        stored_method = item.get("split_group_method")
        if stored_method == "explicit" and stored_split_group != group_id:
            split_group_id = stored_split_group
            grouping_method = "explicit"
        elif stored_method not in (None, "artist", "album", "track_fallback", "legacy_or_track_fallback", "explicit"):
            raise ValueError(f"manifest line {line_number}: unsupported split_group_method {stored_method!r}")
        elif stored_method in (None, "explicit") and stored_split_group and stored_split_group != group_id:
            # Preserve custom legacy groups, but recognize track-id defaults as non-grouping.
            split_group_id = stored_split_group
            grouping_method = "explicit"
        else:
            artist = item.get("artist_id") or item.get("artist")
            album = item.get("album_id") or item.get("album")
            if artist:
                split_group_id = f"artist:{artist.strip().casefold()}"
                grouping_method = "artist"
            elif album:
                split_group_id = f"album:{album.strip().casefold()}"
                grouping_method = "album"
            else:
                split_group_id = group_id
                grouping_method = "track_fallback"
        if not isinstance(split_group_id, str) or not split_group_id.strip():
            raise ValueError(f"manifest line {line_number}: split_group_id must be non-empty")
        prior_split = seen_groups.setdefault(split_group_id, split_for_group(split_group_id))
        source_path = (dataset_root / item["audio_file"]).resolve()
        if dataset_root.resolve() not in source_path.parents or not source_path.is_file():
            raise ValueError(f"manifest line {line_number}: audio path escapes cache or is missing")
        digest = file_sha256(source_path)
        if digest != item["sha256"].lower():
            raise ValueError(f"manifest line {line_number}: cached audio SHA-256 mismatch")
        with tempfile.TemporaryDirectory(prefix="psychic-unlabelled-feature-") as temporary:
            wav = Path(temporary) / "decoded.wav"
            try:
                decode_to_wav(source_path, wav, ffmpeg)
            except CorruptAudioError as exc:
                quarantined.append({
                    "record_id": record_id,
                    "track_group_id": group_id,
                    "source_batch_run_id": item.get("source_batch_run_id") or item.get("run_id"),
                    "audio_sha256": digest,
                    "reason": "corrupt_or_undecodable_media",
                    "detail": str(exc)[:1000],
                    "source": item["source"],
                    "license": item["license"],
                })
                continue
            completed = subprocess.run(
                [str(extractor), str(wav), "--schema-version", str(schema_version)],
                check=False, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            if completed.returncode != 0:
                detail = completed.stderr.strip() or "native extractor returned no diagnostic"
                marker = re.search(r"INELIGIBLE_AUDIO:([a-z0-9_]+)", detail)
                if marker:
                    reason = marker.group(1)
                    if reason not in {"duration_below_5_seconds", "active_audio_below_3_seconds"}:
                        raise ValueError(f"record {record_id}: unknown ineligibility code {reason}")
                    quarantined.append({
                        "record_id": record_id,
                        "track_group_id": group_id,
                        "source_batch_run_id": item.get("source_batch_run_id") or item.get("run_id"),
                        "audio_sha256": digest,
                        "reason": reason,
                        "source": item["source"],
                        "license": item["license"],
                    })
                    continue
                raise ValueError(
                    f"record {record_id}: native feature extraction failed "
                    f"(exit {completed.returncode}): {detail}"
                )
        extracted = json.loads(completed.stdout)
        if isinstance(extracted, list):
            features, heuristic = extracted, None
        elif isinstance(extracted, dict):
            features, heuristic = extracted.get("features"), extracted.get("heuristic")
        else:
            features, heuristic = None, None
        if not isinstance(features, list) or len(features) != feature_count or any(
            isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or not 0 <= value <= 1 for value in features
        ):
            raise ValueError(
                f"manifest line {line_number}: native extractor returned invalid "
                f"{feature_count}-value schema-v{schema_version} features"
            )
        if heuristic is not None and (
            not isinstance(heuristic, dict) or heuristic.get("label") not in LABELS
            or isinstance(heuristic.get("confidence"), bool)
            or not isinstance(heuristic.get("confidence"), (int, float))
            or not math.isfinite(heuristic["confidence"])
            or not 0 <= heuristic["confidence"] <= 1
        ):
            raise ValueError(f"manifest line {line_number}: native extractor returned invalid heuristic")
        records.append({
            "record_id": record_id,
            "track_group_id": group_id,
            "split_group_id": split_group_id,
            "split_group_method": grouping_method,
            "split": prior_split,
            "feature_schema_version": schema_version,
            "features": features,
            **({"heuristic": heuristic} if heuristic is not None else {}),
            "weak_sources": {},
            "targets": {"bass_character": None},
            "provenance": {
                "source": item["source"],
                "license": item["license"],
                "attribution": item["attribution"],
                "audio_sha256": digest,
                **{key: item[key] for key in ("artist_id", "artist", "album_id", "album")
                   if isinstance(item.get(key), str) and item[key].strip()},
            },
        })
    if quarantine_output is not None:
        quarantine_output.parent.mkdir(parents=True, exist_ok=True)
        temporary_quarantine = quarantine_output.with_suffix(quarantine_output.suffix + ".tmp")
        temporary_quarantine.write_text(
            "".join(json.dumps(row, sort_keys=True, allow_nan=False) + "\n"
                    for row in quarantined), encoding="utf-8")
        temporary_quarantine.replace(quarantine_output)
    if not records:
        raise ValueError(
            f"no eligible unlabelled audio records found; quarantined={len(quarantined)}"
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary_output = output.with_suffix(output.suffix + ".tmp")
    temporary_output.write_text(
        "".join(json.dumps(row, sort_keys=True, allow_nan=False) + "\n" for row in records),
        encoding="utf-8",
    )
    temporary_output.replace(output)
    return {
        "records": len(records),
        "accepted_records": len(records),
        "feature_schema_version": schema_version,
        "feature_count": feature_count,
        "quarantined_records": len(quarantined),
        "quarantine_reasons": dict(sorted(Counter(row["reason"] for row in quarantined).items())),
        "split_groups": len(seen_groups),
        "split_grouping_methods": dict(sorted(Counter(
            row.get("split_group_method", "legacy_or_track_fallback") for row in records
        ).items())),
        "records_by_split": {
            split: sum(row["split"] == split for row in records)
            for split in ("train", "validation", "test")
        },
        "records_with_native_heuristic": sum("heuristic" in row for row in records),
        "bass_labels_created": 0,
        "native_heuristic_is_not_independent_evidence": True,
        "output": str(output),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest_lock", type=Path)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--extractor", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--quarantine-output", type=Path)
    parser.add_argument("--feature-schema-version", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    if not args.extractor.is_file():
        parser.error(f"native extractor not found: {args.extractor}")
    try:
        summary = prepare(args.manifest_lock, args.dataset_root, args.extractor,
                          args.output, args.ffmpeg, args.quarantine_output,
                          args.feature_schema_version)
    except (OSError, ValueError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

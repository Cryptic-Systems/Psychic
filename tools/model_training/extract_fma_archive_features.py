#!/usr/bin/env python3
"""Extract a small, individually licence-screened FMA batch via ZIP byte ranges.

Only selected MP3 members are read from the official archive. The ZIP itself is
never downloaded. Raw audio and WAV conversions are temporary; output contains
19-value Psychic features, SHA-256, and source/licence metadata only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

from tools.model_training.inspect_fma_remote_zip import (
    DEFAULT_ARCHIVE,
    RemoteRangeReader,
)

ALLOWED_LICENSES = {"CC0-1.0", "CC-BY-4.0"}
MAX_TRACK_BYTES = 100 * 1024 * 1024
MAX_BATCH_BYTES = 2 * 1024 * 1024 * 1024


def load_candidates(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload.get("candidates") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise ValueError("candidate inventory must contain a candidates array")
    selected = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        track_id = str(row.get("track_id", "")).strip()
        license_id = str(row.get("license", "")).strip()
        if not re.fullmatch(r"[0-9]{1,6}", track_id):
            continue
        track_id = f"{int(track_id):06d}"
        if license_id not in ALLOWED_LICENSES or track_id in seen:
            continue
        if row.get("source_dataset") != "FMA":
            continue
        seen.add(track_id)
        selected.append({
            "track_id": track_id,
            "artist": str(row.get("artist") or ""),
            "title": str(row.get("title") or ""),
            "license": license_id,
            "license_source": str(row.get("license_source") or ""),
            "member": f"fma_large/{track_id[:3]}/{track_id}.mp3",
        })
    return selected


def spread_candidates(candidates: list[dict], count: int) -> list[dict]:
    """Choose a deterministic, evenly spaced sample across the licensed inventory."""
    if count >= len(candidates):
        return candidates
    size = len(candidates)
    indexes = [min(size - 1, int((i + 0.5) * size / count)) for i in range(count)]
    return [candidates[index] for index in indexes]


def extract_features(candidates_path: Path, output_path: Path, extractor: Path,
                     max_tracks: int = 8, archive_url: str = DEFAULT_ARCHIVE,
                     existing_path: Path | None = None) -> dict:
    if not 1 <= max_tracks <= 24:
        raise ValueError("max_tracks must be between 1 and 24")
    if not extractor.is_file():
        raise FileNotFoundError(f"native feature extractor not found: {extractor}")
    candidates = load_candidates(candidates_path)
    existing = set()
    if existing_path and existing_path.is_file():
        previous = json.loads(existing_path.read_text(encoding="utf-8"))
        existing = {str(row.get("track_id")) for row in previous.get("records", [])}
    candidates = spread_candidates(
        [row for row in candidates if row["track_id"] not in existing], max_tracks
    )
    if not candidates:
        raise ValueError("no new individually licensed FMA candidates selected")

    reader = RemoteRangeReader(archive_url)
    records = []
    failures = []
    total_audio_bytes = 0
    try:
        with ZipFile(reader) as archive:
            for index, candidate in enumerate(candidates, 1):
                member = candidate["member"]
                try:
                    info = archive.getinfo(member)
                    if info.file_size <= 4096 or info.file_size > MAX_TRACK_BYTES:
                        raise ValueError(f"unsafe MP3 member size: {info.file_size}")
                    if total_audio_bytes + info.file_size > MAX_BATCH_BYTES:
                        raise ValueError("batch audio byte budget exceeded")
                    with tempfile.TemporaryDirectory(prefix="psychic-fma-") as temp:
                        root = Path(temp)
                        source = root / f"{candidate['track_id']}.mp3"
                        wav = root / f"{candidate['track_id']}.wav"
                        digest = hashlib.sha256()
                        copied = 0
                        with archive.open(member, "r") as zipped, source.open("wb") as out:
                            while True:
                                chunk = zipped.read(1024 * 1024)
                                if not chunk:
                                    break
                                copied += len(chunk)
                                if copied > info.file_size or copied > MAX_TRACK_BYTES:
                                    raise ValueError("MP3 member exceeded declared/safety size")
                                digest.update(chunk)
                                out.write(chunk)
                        if copied != info.file_size:
                            raise ValueError("MP3 member size differs from ZIP directory")
                        with source.open("rb") as audio:
                            header = audio.read(4)
                        if not (header[:3] == b"ID3" or header[0] == 0xFF and header[1] & 0xE0 == 0xE0):
                            raise ValueError("archive member does not have an MP3 frame/ID3 header")
                        subprocess.run(
                            ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(source),
                             "-map", "0:a:0", "-vn", "-ac", "2", "-ar", "48000",
                             "-c:a", "pcm_f32le", "-f", "wav", str(wav)],
                            check=True,
                        )
                        result = subprocess.run(
                            [str(extractor), str(wav)], check=True,
                            capture_output=True, text=True,
                        )
                        payload = json.loads(result.stdout)
                        features = payload.get("features")
                        if (not isinstance(features, list) or len(features) != 19
                                or any(not isinstance(value, (int, float)) or not 0 <= value <= 1
                                       for value in features)):
                            raise ValueError("native extractor returned invalid 19-value feature vector")
                        records.append({
                            **candidate,
                            "audio_sha256": digest.hexdigest(),
                            "audio_bytes": copied,
                            "features": features,
                            "heuristic": payload.get("heuristic", {}),
                        })
                        total_audio_bytes += copied
                    print(f"Extracted {index}/{len(candidates)}: {candidate['track_id']} "
                          f"{candidate['artist']} — {candidate['title']}", flush=True)
                except Exception as exc:
                    failures.append({"track_id": candidate["track_id"], "reason": str(exc)[:400]})
    finally:
        reader.close()

    if not records:
        raise RuntimeError(f"No FMA tracks passed extraction. Failures: {failures[:5]}")
    previous_records = []
    if existing_path and existing_path.is_file():
        previous_records = json.loads(existing_path.read_text(encoding="utf-8")).get("records", [])
    merged = {str(row["track_id"]): row for row in previous_records}
    merged.update({str(row["track_id"]): row for row in records})
    report = {
        "dataset": "FMA",
        "schema_version": 1,
        "records": [merged[key] for key in sorted(merged)],
        "run": {
            "selected": len(candidates),
            "extracted": len(records),
            "failed": len(failures),
            "audio_bytes_extracted": total_audio_bytes,
            "archive_bytes_downloaded": 0,
            "zip_metadata_bytes_read": reader.bytes_read,
            "archive_downloaded": False,
            "raw_audio_retained": False,
            "license_policy": "Only per-track CC0-1.0 and CC-BY-4.0 allowlisted candidates.",
        },
        "failures": failures,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--extractor", type=Path, required=True)
    parser.add_argument("--existing-features", type=Path)
    parser.add_argument("--max-tracks", type=int, default=8)
    parser.add_argument("--archive-url", default=DEFAULT_ARCHIVE)
    args = parser.parse_args()
    report = extract_features(args.candidates, args.output, args.extractor,
                              args.max_tracks, args.archive_url, args.existing_features)
    print(json.dumps({key: value for key, value in report.items() if key != "records"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

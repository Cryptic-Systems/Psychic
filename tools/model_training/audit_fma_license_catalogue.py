#!/usr/bin/env python3
"""Audit the full FMA metadata catalogue for individually allowlisted audio licences.

This stage only inventories metadata. It does not download or infer access to audio.
Only CC-BY-4.0 and CC0-1.0 rows are emitted as acquisition candidates.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import zipfile
from collections import Counter
from pathlib import Path
from typing import Iterable

METADATA_SHA1 = "f0df49ffe5f2a6008d7dc83c6915b31835dfe733"
LICENSE_RE = re.compile(r"https?://creativecommons\.org/licenses/([^/?#]+)/([0-9.]+)/?", re.I)
CC0_RE = re.compile(r"https?://creativecommons\.org/publicdomain/zero/1\.0/?", re.I)
ALLOWED = {"CC-BY-4.0", "CC0-1.0"}


def normalize_license(value: str) -> str | None:
    """Accept only exact FMA licence titles for the two approved licences."""
    normalized = " ".join((value or "").strip().lower().split())
    return {
        "attribution 4.0 international": "CC-BY-4.0",
        "cc0 1.0 universal": "CC0-1.0",
    }.get(normalized)



def _column(names: list[str], token: str, required: bool = True) -> int | None:
    matches = [i for i, name in enumerate(names) if token in name]
    if not matches:
        if required:
            raise ValueError(f"FMA tracks.csv is missing required column: {token}")
        return None
    return max(matches, key=lambda i: len(names[i]))

def iter_tracks(stream: Iterable[str]) -> Iterable[dict[str, str]]:
    """Read the official FMA two-level CSV header; track IDs are the index."""
    reader = csv.reader(stream)
    top = next(reader, [])
    sub = next(reader, [])
    if not top or not sub:
        raise ValueError("FMA tracks.csv is missing its two-level header")
    names = []
    for index in range(max(len(top), len(sub))):
        group = top[index].strip().lower() if index < len(top) else ""
        field = sub[index].strip().lower() if index < len(sub) else ""
        names.append("_".join(part for part in (group, field) if part))
    # The official FMA table stores track_id as the unnamed first/index column.
    if not names or names[0] not in {"", "unnamed:_0"}:
        raise ValueError("Unexpected FMA tracks.csv index column; refusing to guess track IDs")
    columns = {
        "track_id": 0,
        "license": _column(names, "track_license"),
        "artist": _column(names, "artist_name", required=False),
        "title": _column(names, "track_title", required=False),
        "track_url": _column(names, "track_url", required=False),
    }
    for values in reader:
        if not values or not any(value.strip() for value in values):
            continue
        def get(key: str) -> str:
            index = columns[key]
            return values[index].strip() if index is not None and index < len(values) else ""
        yield {key: get(key) for key in columns}

def audit_archive(archive: Path, output: Path, candidates_output: Path,
                  verify_checksum: bool = True, limit: int = 2000) -> dict:
    digest = hashlib.sha1(archive.read_bytes()).hexdigest()
    if verify_checksum and digest != METADATA_SHA1:
        raise ValueError(f"FMA metadata SHA-1 mismatch: {digest}")
    with zipfile.ZipFile(archive) as bundle:
        matches = [name for name in bundle.namelist() if name.lower().endswith("/tracks.csv") or name.lower() == "tracks.csv"]
        if len(matches) != 1:
            raise ValueError(f"Expected exactly one tracks.csv in metadata archive; found {matches}")
        with bundle.open(matches[0]) as raw:
            import io
            text = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
            counts: Counter[str] = Counter()
            candidates = []
            seen_ids = set()
            for row in iter_tracks(text):
                counts["rows_seen"] += 1
                track_id = row["track_id"]
                if not track_id:
                    counts["missing_track_id"] += 1
                    continue
                if track_id in seen_ids:
                    counts["duplicate_track_id"] += 1
                    continue
                seen_ids.add(track_id)
                license_id = normalize_license(row["license"])
                if not license_id:
                    counts["not_allowlisted_or_missing_license"] += 1
                    continue
                counts[f"license_{license_id}"] += 1
                candidates.append({
                    "track_id": track_id,
                    "artist": row["artist"],
                    "title": row["title"],
                    "track_url": row["track_url"],
                    "license": license_id,
                    "license_source": "FMA track.license title",
                    "source_dataset": "FMA",
                    "audio_download_status": "unresolved_not_downloaded",
                })
    candidates.sort(key=lambda item: int(item["track_id"]) if item["track_id"].isdigit() else item["track_id"])
    candidate_payload = {
        "schema_version": 1,
        "source": "https://github.com/mdeff/fma",
        "license_policy": sorted(ALLOWED),
        "candidate_count": len(candidates),
        "archive_sha1": digest,
        "archive_url": "https://os.unil.cloud.switch.ch/fma/fma_metadata.zip",
        "candidates_truncated": len(candidates) > limit,
        "candidates": candidates[:limit],
        "note": "Metadata inventory only. A candidate is not permission to download until its individual track licence and audio URL are revalidated at acquisition time.",
    }
    report = {
        "source": "FMA official metadata archive",
        "archive_sha1": digest,
        "rows_scanned": counts["rows_seen"],
        "unique_track_ids": len(seen_ids),
        "allowlisted_candidate_count": len(candidates),
        "candidate_counts_by_license": {
            key.removeprefix("license_"): value
            for key, value in sorted(counts.items()) if key.startswith("license_")
        },
        "not_allowlisted_or_missing_license": counts["not_allowlisted_or_missing_license"],
        "missing_track_id": counts["missing_track_id"],
        "duplicate_track_id": counts["duplicate_track_id"],
        "candidate_export_limit": limit,
        "candidate_export_truncated": len(candidates) > limit,
        "audio_downloaded": False,
        "raw_audio_uploaded": False,
        "policy": "Only individually identified CC-BY-4.0 and CC0-1.0 licences qualify. No other licence is inferred or accepted.",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    candidates_output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    candidates_output.write_text(json.dumps(candidate_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--skip-checksum", action="store_true")
    parser.add_argument("--limit", type=int, default=2000)
    args = parser.parse_args()
    if not 1 <= args.limit <= 20000:
        parser.error("--limit must be between 1 and 20000")
    report = audit_archive(args.archive, args.report, args.candidates,
                           verify_checksum=not args.skip_checksum, limit=args.limit)
    print(json.dumps(report, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

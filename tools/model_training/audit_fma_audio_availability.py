#!/usr/bin/env python3
"""Probe official FMA per-track audio paths for metadata-audited CC0 candidates.

Only short HTTP range reads are performed. Audio bytes are never saved.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

AUDIO_ROOT = "https://os.unil.cloud.switch.ch/fma/fma_large"
USER_AGENT = "Psychic-FMA-Audio-Availability-Audit/1.0"
ALLOWED_LICENSES = {"CC0-1.0", "CC-BY-4.0"}


def audio_url(track_id: str) -> str:
    if not re.fullmatch(r"[0-9]{1,6}", str(track_id)):
        raise ValueError(f"invalid FMA track ID: {track_id!r}")
    numeric = int(track_id)
    if numeric <= 0 or numeric > 999999:
        raise ValueError(f"FMA track ID out of range: {track_id!r}")
    padded = f"{numeric:06d}"
    return f"{AUDIO_ROOT}/{padded[:3]}/{padded}.mp3"


def looks_like_mp3(header: bytes) -> bool:
    return header.startswith(b"ID3") or (
        len(header) >= 2 and header[0] == 0xFF and (header[1] & 0xE0) == 0xE0
    )


def probe(candidate: dict, timeout: int = 35) -> dict:
    track_id = str(candidate.get("track_id", "")).strip()
    license_id = candidate.get("license")
    base = {
        "track_id": track_id,
        "artist": candidate.get("artist", ""),
        "title": candidate.get("title", ""),
        "license": license_id,
        "license_source": candidate.get("license_source", ""),
    }
    if license_id not in ALLOWED_LICENSES:
        return {**base, "status": "rejected_license", "reason": "candidate licence is not allowlisted"}
    try:
        url = audio_url(track_id)
    except ValueError as exc:
        return {**base, "status": "invalid_track_id", "reason": str(exc)}

    try:
        with requests.get(
            url,
            headers={"User-Agent": USER_AGENT, "Range": "bytes=0-15"},
            stream=True,
            allow_redirects=True,
            timeout=(10, timeout),
        ) as response:
            final = urlparse(response.url)
            if final.scheme != "https" or not (
                final.hostname == "switch.ch" or (final.hostname or "").endswith(".switch.ch")
            ):
                return {**base, "status": "rejected_redirect", "http_status": response.status_code}
            if response.status_code not in (200, 206):
                return {**base, "status": "unavailable", "http_status": response.status_code}
            header = b""
            for chunk in response.iter_content(chunk_size=16):
                if chunk:
                    header = chunk[:16]
                    break
            if not looks_like_mp3(header):
                return {
                    **base, "status": "not_mp3_or_empty", "http_status": response.status_code,
                    "content_type": response.headers.get("Content-Type", ""),
                }
            return {
                **base, "status": "available_mp3", "audio_url": url,
                "http_status": response.status_code,
                "content_type": response.headers.get("Content-Type", ""),
                "content_length": response.headers.get("Content-Length"),
                "range_supported": response.status_code == 206,
                "audio_downloaded": False,
            }
    except requests.RequestException as exc:
        return {**base, "status": "probe_error", "reason": str(exc)[:300]}


def run_audit(candidates_path: Path, output_path: Path, report_path: Path,
              limit: int = 1014, workers: int = 4) -> dict:
    payload = json.loads(candidates_path.read_text(encoding="utf-8"))
    candidates = payload.get("candidates") if isinstance(payload, dict) else None
    if not isinstance(candidates, list):
        raise ValueError("candidate inventory must contain a candidates array")
    if not 1 <= limit <= 2000 or not 1 <= workers <= 8:
        raise ValueError("limit must be 1..2000 and workers must be 1..8")
    selected = candidates[:limit]
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(probe, item) for item in selected]
        for future in concurrent.futures.as_completed(futures):
            results.append(future.result())
    results.sort(key=lambda row: int(row["track_id"]) if row["track_id"].isdigit() else row["track_id"])
    counts = {}
    for row in results:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    report = {
        "source": "FMA official fma_large per-track path convention",
        "candidate_inventory_count": len(candidates),
        "probed_count": len(results),
        "probe_status_counts": dict(sorted(counts.items())),
        "available_mp3_count": counts.get("available_mp3", 0),
        "audio_downloaded": False,
        "audio_saved": False,
        "policy": "Only candidates with an individually allowlisted FMA metadata licence are probed. A range request reads at most the first 16 bytes; no audio file is saved.",
        "note": "Availability is not a replacement for revalidating the individual licence immediately before any later acquisition.",
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps({"results": results}, indent=2) + "\n", encoding="utf-8")
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=1014)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    print(json.dumps(run_audit(args.candidates, args.output, args.report, args.limit, args.workers), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

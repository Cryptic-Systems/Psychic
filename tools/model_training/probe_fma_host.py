#!/usr/bin/env python3
"""Diagnose official FMA archive endpoints separately from per-track URLs.

Only HTTP range requests for the first 16 bytes are made. No archive or audio
payload is saved. Results are diagnostic and do not imply a licence grant.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.parse import urlparse

import requests

ROOT = "https://os.unil.cloud.switch.ch/fma"
ARCHIVES = ("fma_metadata.zip", "fma_small.zip", "fma_medium.zip", "fma_large.zip", "fma_full.zip")
SAMPLE_TRACKS = ("20086", "155275")
USER_AGENT = "Psychic-FMA-Host-Diagnostic/1.0"


def allowed_host(url: str) -> bool:
    parsed = urlparse(url)
    host = parsed.hostname or ""
    return parsed.scheme == "https" and (host == "switch.ch" or host.endswith(".switch.ch"))


def probe_url(url: str, timeout: int = 20) -> dict:
    result = {"url": url}
    try:
        with requests.get(
            url,
            headers={"User-Agent": USER_AGENT, "Range": "bytes=0-15"},
            stream=True,
            allow_redirects=True,
            timeout=(8, timeout),
        ) as response:
            result.update({
                "status": "responded",
                "http_status": response.status_code,
                "final_url": response.url,
                "content_type": response.headers.get("Content-Type", ""),
                "content_range": response.headers.get("Content-Range", ""),
                "content_length": response.headers.get("Content-Length", ""),
                "redirect_count": len(response.history),
                "redirect_hosts_allowed": allowed_host(response.url),
                "range_honored": response.status_code == 206,
                "payload_saved": False,
            })
            if not allowed_host(response.url):
                result["status"] = "rejected_redirect"
            elif response.status_code not in (200, 206):
                result["status"] = "unavailable"
            # Consume at most one small chunk; never write it to disk.
            if response.status_code in (200, 206):
                result["first_bytes_read"] = len(next(
                    (chunk for chunk in response.iter_content(chunk_size=16) if chunk), b""
                ))
    except requests.RequestException as exc:
        result.update({"status": "probe_error", "reason": str(exc)[:300], "payload_saved": False})
    return result


def build_report(timeout: int = 20) -> dict:
    urls = [f"{ROOT}/{name}" for name in ARCHIVES]
    for track_id in SAMPLE_TRACKS:
        padded = f"{int(track_id):06d}"
        urls.append(f"{ROOT}/fma_large/{padded[:3]}/{padded}.mp3")
    probes = [probe_url(url, timeout=timeout) for url in urls]
    counts = {}
    for row in probes:
        key = f"{row['status']}:{row.get('http_status', 'none')}"
        counts[key] = counts.get(key, 0) + 1
    return {
        "source": "FMA official download host",
        "probe_count": len(probes),
        "status_counts": dict(sorted(counts.items())),
        "archive_endpoints": probes[:len(ARCHIVES)],
        "sample_track_endpoints": probes[len(ARCHIVES):],
        "request_policy": "HTTPS only; follow redirects only when final host remains under switch.ch; Range bytes=0-15; no payload saved.",
        "payload_saved": False,
        "interpretation": "Archive endpoint responses distinguish a host/archive outage from missing per-track paths. A successful archive response is not permission to acquire any individual recording.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=20)
    args = parser.parse_args()
    if not 1 <= args.timeout <= 60:
        parser.error("--timeout must be between 1 and 60 seconds")
    report = build_report(args.timeout)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

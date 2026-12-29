#!/usr/bin/env python3
"""Build a checksum-pinned manifest from a Hugging Face Audio dataset split.

Generic source adapter: the caller supplies the dataset, split, SQL filter and
per-row licence mapping. It never assigns specialist labels. It downloads source
audio to a temporary cache, verifies bytes and SHA-256, and emits the manifest
consumed by acquire_audio_corpus.py.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

API = "https://datasets-server.huggingface.co"
USER_AGENT = "Psychic-Source-Adapter/1.0"
MAX_AUDIO_BYTES = 100 * 1024 * 1024


def safe_audio_url(value: str) -> str:
    parsed = urlparse(value)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not (host == "huggingface.co" or host.endswith(".huggingface.co") or host == "hf.co" or host.endswith(".hf.co")):
        raise ValueError("audio URL must use an approved Hugging Face HTTPS host")
    return value


def fetch_page(session: requests.Session, *, dataset: str, config: str,
               split: str, where: str, offset: int, length: int) -> dict:
    params = {"dataset": dataset, "config": config, "split": split,
              "where": where, "offset": offset, "length": length}
    last_error = None
    for attempt in range(1, 7):
        try:
            response = session.get(f"{API}/filter", params=params, timeout=(15, 90))
            if response.status_code >= 500:
                # The filtered endpoint can be unavailable while the plain rows
                # endpoint remains healthy. Read a bounded page and apply the
                # already-required licence allowlist locally in main().
                print(f"Dataset Viewer /filter returned HTTP {response.status_code}; falling back to unfiltered /rows", flush=True)
                rows_params = {"dataset": dataset, "config": config, "split": split,
                               "offset": offset, "length": length}
                rows_response = session.get(f"{API}/rows", params=rows_params, timeout=(15, 90))
                rows_response.raise_for_status()
                payload = rows_response.json()
                break
            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After", "")
                try:
                    delay = min(60.0, max(2.0, float(retry_after)))
                except (TypeError, ValueError):
                    delay = min(60.0, 2.0 ** attempt)
                last_error = f"HTTP {response.status_code}"
                if attempt < 6:
                    print(f"Dataset Viewer {last_error}; retry {attempt}/6 in {delay:.1f}s", flush=True)
                    time.sleep(delay)
                    continue
                raise RuntimeError(f"Dataset Viewer remained rate-limited after 6 attempts ({last_error})")
            response.raise_for_status()
            payload = response.json()
            break
        except (requests.Timeout, requests.ConnectionError) as exc:
            last_error = str(exc)
            if attempt >= 6:
                raise RuntimeError(f"Dataset Viewer request failed after 6 attempts: {last_error}") from exc
            delay = min(60.0, 2.0 ** attempt)
            print(f"Dataset Viewer connection issue; retry {attempt}/6 in {delay:.1f}s", flush=True)
            time.sleep(delay)
    if not isinstance(payload, dict) or not isinstance(payload.get("rows"), list):
        raise ValueError("Dataset Viewer returned an unexpected response")
    return payload


def download_verified(session: requests.Session, url: str, destination: Path) -> tuple[int, str]:
    safe_audio_url(url)
    destination.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    total = 0
    temp = destination.with_suffix(destination.suffix + ".part")
    try:
        with session.get(url, stream=True, timeout=(20, 180)) as response, temp.open("wb") as out:
            response.raise_for_status()
            safe_audio_url(response.url)
            for chunk in response.iter_content(1024 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > MAX_AUDIO_BYTES:
                    raise ValueError("audio exceeds 100 MiB per-track safety limit")
                digest.update(chunk)
                out.write(chunk)
        if total < 4096:
            raise ValueError("audio payload is unexpectedly small")
        temp.replace(destination)
        return total, digest.hexdigest()
    except Exception:
        temp.unlink(missing_ok=True)
        raise


def source_metadata(row: dict) -> dict:
    """Preserve FMA catalogue fields for the shared uploader's split-group policy."""
    artist = str(row.get("artist") or "").strip()
    album = str(row.get("album_title") or row.get("album") or "").strip()
    return {
        "artist": artist or None,
        "album": album or None,
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", required=True)
    p.add_argument("--config", default="default")
    p.add_argument("--split", default="train")
    p.add_argument("--where", required=True, help="Dataset Viewer filter, e.g. \"license\"=6")
    p.add_argument("--license-map", required=True,
                   help="JSON object mapping row license values to SPDX IDs")
    p.add_argument("--license-column", default="license",
                   help="Source column containing the licence value")
    p.add_argument("--limit", type=int, default=100)
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--audio-column", default="audio")
    p.add_argument("--url-column", default="url")
    p.add_argument("--artist-column", default="artist")
    p.add_argument("--title-column", default="title")
    p.add_argument("--album-column", default="album_title")
    p.add_argument("--output-manifest", type=Path, required=True)
    p.add_argument("--cache-dir", type=Path, required=True)
    args = p.parse_args()
    if not 1 <= args.limit <= 500:
        p.error("--limit must be in [1, 500]")
    if args.offset < 0:
        p.error("--offset cannot be negative")
    try:
        license_map = json.loads(args.license_map)
        if not isinstance(license_map, dict) or not license_map:
            raise ValueError("license-map must be a non-empty JSON object")
        if any(value not in {"CC0-1.0", "CC-BY-4.0"} for value in license_map.values()):
            raise ValueError("license-map contains a licence outside the commercial-use allowlist")

        session = requests.Session()
        session.headers.update({"User-Agent": USER_AGENT})
        manifest = []
        seen = set()
        cursor = args.offset
        examined = 0
        while len(manifest) < args.limit:
            page = fetch_page(session, dataset=args.dataset, config=args.config,
                              split=args.split, where=args.where, offset=cursor,
                              length=min(100, args.limit - len(manifest)))
            rows = page["rows"]
            if not rows:
                break
            for item in rows:
                row = item.get("row") or {}
                row_index = item.get("row_idx", item.get("rowIdx", cursor))
                raw_license = row.get(args.license_column)
                license_id = license_map.get(str(raw_license))
                if not license_id:
                    continue
                audio = row.get(args.audio_column)
                if isinstance(audio, dict):
                    audio = [audio]
                if not isinstance(audio, list) or not audio or not isinstance(audio[0], dict):
                    continue
                audio_url = audio[0].get("src") or audio[0].get("path")
                if not isinstance(audio_url, str) or not audio_url:
                    continue
                title = str(row.get(args.title_column) or "").strip()
                artist = str(row.get(args.artist_column) or "").strip()
                album = str(row.get(args.album_column) or "").strip()
                source_page = str(row.get(args.url_column) or "").strip()
                source_host = (urlparse(source_page).hostname or "").lower()
                if source_host not in {"freemusicarchive.org", "www.freemusicarchive.org"}:
                    continue
                identity = f"{args.dataset}:{args.config}:{args.split}:{row_index}"
                if identity in seen:
                    continue
                seen.add(identity)
                row_token = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:20]
                safe_id = f"hf-audio-{row_token}"
                suffix = ".mp3" if audio[0].get("type") == "audio/mpeg" else ".audio"
                cached = args.cache_dir / f"{safe_id}{suffix}"
                try:
                    size, sha = download_verified(session, audio_url, cached)
                except Exception as exc:
                    print(f"SKIP {identity}: {str(exc)[:180]}", flush=True)
                    continue
                metadata = source_metadata({"artist": artist, "album_title": album})
                attribution = f"{artist or 'Unknown creator'} — {title or 'Untitled'}; {source_page}; {license_id}"
                manifest.append({
                    "id": safe_id,
                    "track_group_id": identity,
                    **metadata,
                    "title": title or None,
                    "source_track_id": str(row.get("fma_track_id")) if row.get("fma_track_id") is not None else None,
                    "url": audio_url,
                    "sha256": sha,
                    "bytes": size,
                    "cached_file": str(cached.resolve()),
                    "license": license_id,
                    "source": f"Hugging Face dataset {args.dataset} ({args.config}/{args.split}), row {row_index}; original FMA page {source_page}",
                    "attribution": attribution,
                })
                print(f"Verified {len(manifest)}/{args.limit}: {artist} — {title} [{license_id}]", flush=True)
                if len(manifest) >= args.limit:
                    break
            examined += len(rows)
            cursor += len(rows)
            if len(rows) < 1 or (page.get("num_rows_total") is not None and cursor >= page["num_rows_total"]):
                break
            time.sleep(0.2)

        if not manifest:
            raise RuntimeError("No eligible audio rows could be downloaded and verified")
        args.output_manifest.parent.mkdir(parents=True, exist_ok=True)
        args.output_manifest.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                                        encoding="utf-8")
        print(json.dumps({"dataset": args.dataset, "where": args.where,
                          "rows_examined": examined, "assets_verified": len(manifest),
                          "total_bytes": sum(x["bytes"] for x in manifest),
                          "manifest": str(args.output_manifest)}, indent=2))
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

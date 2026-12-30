#!/usr/bin/env python3
"""Recover historical FMA catalogue metadata into additive per-batch sidecars.

Audio and manifest files are read-only. A sidecar is written only when an
existing manifest record can be matched to an official FMA track ID.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import sys
import time
from collections import Counter
from urllib.parse import urlparse

import requests
from huggingface_hub import HfApi, hf_hub_download

CORPUS_REPO = "innotrepid/psychic-audio-corpus"
FMA_TRACKS_CSV = "https://raw.githubusercontent.com/mdeff/fma/master/metadata/tracks.csv"
TRACK_ID_RE = re.compile(r"(?:freemusicarchive\.org/track/[^\s/;]+/|freemusicarchive\.org/track/)(\d+)(?:[/?#;\s]|$)", re.I)


def fma_id(row):
    value = row.get("source_track_id")
    if value is not None and str(value).strip().isdigit():
        return str(value).strip()
    for field in ("source", "attribution", "url", "source_url"):
        text = str(row.get(field) or "")
        match = TRACK_ID_RE.search(text)
        if match:
            return match.group(1)
        # Also accept an FMA track URL whose final path segment is numeric.
        for token in re.findall(r"https?://[^\s;]+", text):
            parsed = urlparse(token.rstrip(".,)"))
            if (parsed.hostname or "").lower().removeprefix("www.") == "freemusicarchive.org":
                parts = [p for p in parsed.path.split("/") if p]
                if len(parts) >= 2 and parts[0].lower() == "track" and parts[-1].isdigit():
                    return parts[-1]
    return None


def load_catalogue():
    response = requests.get(FMA_TRACKS_CSV, timeout=(20, 120))
    response.raise_for_status()
    rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
    if len(rows) < 4:
        raise ValueError("FMA tracks.csv is unexpectedly short")
    # FMA's first two rows are hierarchical headers; third row is field types.
    fields = [str(x).strip() for x in rows[1]]
    aliases = {
        "track_id": ("track_id",),
        "title": ("track_title", "title"),
        "artist": ("artist_name", "artist"),
        "album": ("album_title", "album"),
        "artist_id": ("artist_id",),
        "album_id": ("album_id",),
    }
    indices = {}
    for key, names in aliases.items():
        for name in names:
            if name in fields:
                indices[key] = fields.index(name)
                break
    required = {"track_id", "title", "artist", "album"}
    if not required.issubset(indices):
        raise ValueError(f"FMA catalogue columns missing: {sorted(required - set(indices))}; saw {fields[:20]}")
    catalogue = {}
    for values in rows[3:]:
        try:
            tid = str(values[indices["track_id"]]).strip()
            if not tid.isdigit():
                continue
            item = {key: (values[idx].strip() if idx < len(values) else "")
                    for key, idx in indices.items()}
            if all(item.get(k) for k in ("title", "artist", "album")):
                catalogue[tid] = item
        except (IndexError, ValueError):
            continue
    if not catalogue:
        raise ValueError("No complete FMA catalogue rows parsed")
    return catalogue


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset-repo", default=CORPUS_REPO)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    token = os.getenv("HF_WRITE_TOKEN") or os.getenv("HF_TOKEN")
    if not token:
        raise ValueError("HF_WRITE_TOKEN is required")
    api = HfApi(token=token)
    files = set(api.list_repo_files(repo_id=args.dataset_repo, repo_type="dataset"))
    manifests = sorted(x for x in files if x.startswith("corpora/shared/runs/") and x.endswith("/manifest.lock.jsonl"))
    if not manifests:
        raise ValueError("No shared corpus manifests found")
    catalogue = load_catalogue()
    print(f"Loaded {len(catalogue)} complete FMA catalogue rows", flush=True)
    session = requests.Session()
    total = Counter()
    unresolved = []
    for manifest_name in manifests:
        prefix = manifest_name.rsplit("/", 1)[0]
        run_id = prefix.rsplit("/", 1)[-1]
        local = hf_hub_download(repo_id=args.dataset_repo, repo_type="dataset", filename=manifest_name, token=token)
        manifest_rows = []
        with open(local, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    manifest_rows.append(json.loads(line))
        sidecar_name = prefix + "/metadata.sidecar.jsonl"
        existing = {}
        if sidecar_name in files:
            path = hf_hub_download(repo_id=args.dataset_repo, repo_type="dataset", filename=sidecar_name, token=token)
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    if line.strip():
                        item = json.loads(line)
                        key = str(item.get("manifest_record_id") or "")
                        if key:
                            existing[key] = item
        additions = []
        for row in manifest_rows:
            rid = str(row.get("id") or "")
            if not rid:
                total["missing_record_id"] += 1
                continue
            old = existing.get(rid, {})
            # Preserve complete, previously verified sidecar records.
            if all(str(old.get(k) or "").strip() for k in ("artist", "album", "title")):
                total["already_complete"] += 1
                continue
            tid = fma_id(row) or fma_id(old)
            if not tid or tid not in catalogue:
                total["unmatched"] += 1
                unresolved.append({"run_id": run_id, "record_id": rid, "fma_track_id": tid})
                continue
            item = catalogue[tid]
            artist, album, title = item["artist"], item["album"], item["title"]
            artist_id, album_id = item.get("artist_id", ""), item.get("album_id", "")
            source_identity = str(row.get("track_group_id") or rid)
            additions.append({
                "manifest_record_id": rid,
                "track_group_id": source_identity,
                "source_track_id": tid,
                "title": title,
                "artist": artist,
                "album": album,
                "artist_id": artist_id or None,
                "album_id": album_id or None,
                "split_group": ("artist:" + artist_id) if artist_id else re.sub(r"\\s+", " ", artist.casefold()).strip(),
                "split_group_method": "artist",
                "metadata_provenance": "Matched by FMA track ID against the official mdeff/fma metadata/tracks.csv catalogue; audio and manifest unchanged."
            })
            total["recovered"] += 1
        # Keep existing sidecar rows and replace only rows for the same manifest ID.
        merged = {str(x.get("manifest_record_id")): x for x in existing.values()}
        for item in additions:
            merged[item["manifest_record_id"]] = item
        if additions and not args.dry_run:
            payload = "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n"
                              for x in sorted(merged.values(), key=lambda x: str(x.get("manifest_record_id", ""))))
            api.upload_file(path_or_fileobj=payload.encode("utf-8"), path_in_repo=sidecar_name,
                            repo_id=args.dataset_repo, repo_type="dataset",
                            commit_message=f"Add historical FMA catalogue sidecar {run_id}")
            check = hf_hub_download(repo_id=args.dataset_repo, repo_type="dataset", filename=sidecar_name,
                                    token=token, force_download=True)
            if open(check, "rb").read() != payload.encode("utf-8"):
                raise IOError(f"sidecar read-back mismatch for {run_id}")
            total["sidecars_uploaded"] += 1
        total["manifest_records"] += len(manifest_rows)
        print(json.dumps({"run_id": run_id, "manifest_records": len(manifest_rows),
                          "existing_sidecar_records": len(existing), "recovered": len(additions),
                          "unmatched": sum(1 for x in unresolved if x["run_id"] == run_id),
                          "uploaded": bool(additions and not args.dry_run)}, sort_keys=True), flush=True)
    print(json.dumps({"totals": dict(total), "unmatched_sample": unresolved[:100],
                      "unmatched_total": len(unresolved), "dry_run": args.dry_run}, indent=2))
    if unresolved:
        print("RECOVERY_INCOMPLETE: some historical records could not be matched by FMA track ID")
        return 2
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("ERROR:", exc, file=sys.stderr)
        raise

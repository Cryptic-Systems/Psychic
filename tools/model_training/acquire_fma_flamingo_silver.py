#!/usr/bin/env python3
"""Acquire a small, licence-checked FMA Music Flamingo batch and extract Psychic features.

Audio is temporary. Only normalized Psychic features, metadata, attribution and
SHA-256 digests are written to the output checkpoints. No bass labels are
invented here; metadata_weak_supervision.py applies the project's explicit
weak-label rules afterward.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import time
from collections import defaultdict
from pathlib import Path


DATASET = "atoof/fma-music-descriptions"
ROWS_API = "https://datasets-server.huggingface.co/rows"
EXCLUDED_ARTISTS = {"maarten schellekens"}
LICENSE_RE = re.compile(
    r"https?://creativecommons\.org/licenses/([^/]+)/([0-9.]+)/?", re.I
)
CC0_RE = re.compile(r"https?://creativecommons\.org/publicdomain/zero/1\.0/?", re.I)
BASS_RULES = {
    "deep_sub_dominant": (
        r"\bdeep[ -]sub(?:-bass)?\b", r"\bsub[ -]bass\b",
        r"\binfra[ -]bass\b", r"\bsubsonic bass\b",
        r"\bdeep bass drone\b", r"\bvery low[- ]frequency bass\b",
    ),
    "upper_bass_dominant": (
        r"\bupper[ -]bass\b", r"\bupper bass register\b",
        r"\bmid[ -]bass(?: emphasis| dominant| heavy)?\b",
    ),
    "transient_weighted": (
        r"\bbass (?:transients?|attacks?) (?:are )?(?:prominent|dominant|strong)\b",
        r"\btransient[- ]heavy bass\b", r"\bpercussive bass (?:line|pattern|sound)\b",
        r"\bprominent kick and bass attacks\b",
    ),
    "broad_or_balanced": (
        r"\bbass (?:is )?(?:broad|balanced|even) across (?:the )?(?:spectrum|range)\b",
        r"\bbalanced low[- ]end\b", r"\bfull[- ]range balanced bass\b",
    ),
}


def approved_license(attribution: str) -> str | None:
    if CC0_RE.search(attribution or ""):
        return "CC0-1.0"
    for identifier, version in LICENSE_RE.findall(attribution or ""):
        key = f"{identifier.lower()}-{version}"
        if key == "by-4.0":
            return "CC-BY-4.0"
        if key == "cc0-1.0":
            return "CC0-1.0"
    return None


def explicit_bass_hint(row: dict) -> str | None:
    text = re.sub(r"[\u2010-\u2015\u2212]", "-", " ".join([
        str(row.get("description") or ""),
        *(str(x) for x in (row.get("tags") or [])),
        *(str(x) for x in (row.get("genre_tags") or [])),
    ]))
    hits = [
        label for label, patterns in BASS_RULES.items()
        if any(re.search(pattern, text, re.I) for pattern in patterns)
    ]
    return hits[0] if len(hits) == 1 else None


def rows_page(session: requests.Session, offset: int, length: int) -> list[dict]:
    retries = 0
    while True:
        response = session.get(
            ROWS_API,
            params={"dataset": DATASET, "config": "default", "split": "train",
                    "offset": offset, "length": length},
            timeout=120,
        )
        if response.ok:
            payload = response.json()
            rows = [item.get("row", {}) for item in payload.get("rows", [])]
            if not rows:
                raise RuntimeError(f"Empty Dataset Viewer page at offset {offset}")
            return rows
        if response.status_code == 422 and length > 1:
            return rows_page(session, offset, max(1, length // 2))
        if response.status_code == 429 and retries < 8:
            retries += 1
            try:
                delay = max(5.0, float(response.headers.get("Retry-After", "15")))
            except ValueError:
                delay = 15.0
            print(f"Rate limited at row {offset}; waiting {delay:.0f}s", flush=True)
            time.sleep(delay)
            continue
        raise RuntimeError(
            f"Dataset Viewer HTTP {response.status_code} at row {offset}: "
            f"{response.text[:500]}"
        )


def scan_candidates(session: requests.Session, existing_ids: set[str],
                    total_rows: int = 594,
                    diagnostics: dict | None = None) -> list[dict]:
    diagnostics = diagnostics if diagnostics is not None else {}
    counters = defaultdict(int)
    by_label: dict[str, list[dict]] = defaultdict(list)
    semantic_only: list[dict] = []
    seen: set[str] = set(existing_ids)
    offset = 0
    while offset < total_rows:
        page = rows_page(session, offset, min(10, total_rows - offset))
        for row in page:
            counters["rows_seen"] += 1
            track_id = str(row.get("track_id") or "").strip()
            artist = str(row.get("artist") or "").strip()
            if not track_id:
                counters["missing_track_id"] += 1
                continue
            if track_id in seen:
                counters["already_in_feature_checkpoint"] += 1
                continue
            if artist.casefold() in EXCLUDED_ARTISTS:
                counters["excluded_artist_pending_license_reconciliation"] += 1
                continue
            license_id = approved_license(str(row.get("attribution") or ""))
            if not license_id:
                counters["license_not_allowlisted_or_missing"] += 1
                continue
            audio = row.get("audio") or []
            if isinstance(audio, dict):
                audio = [audio]
            if not audio or not isinstance(audio[0], dict) or not audio[0].get("src"):
                counters["missing_audio_url"] += 1
                continue
            counters["eligible_with_audio_and_allowlisted_license"] += 1
            seen.add(track_id)
            candidate = {
                "track_id": track_id,
                "audio_url": audio[0]["src"],
                "attribution": str(row.get("attribution") or ""),
                "original_page": str(row.get("original_page") or ""),
                "artist": artist,
                "title": str(row.get("title") or ""),
                "description": str(row.get("description") or ""),
                "tags": row.get("tags") if isinstance(row.get("tags"), list) else [],
                "genre_tags": row.get("genre_tags") if isinstance(row.get("genre_tags"), list) else [],
                "license": license_id,
            }
            hint = explicit_bass_hint(row)
            if hint:
                counters["bass_explicit_candidate_count"] += 1
                by_label[hint].append(candidate)
            else:
                semantic_only.append(candidate)
        offset += len(page)
        print(
            f"Scanned {offset}/{total_rows}; bass-explicit candidates="
            f"{sum(map(len, by_label.values()))}; semantic-only={len(semantic_only)}",
            flush=True,
        )
        time.sleep(0.5)

    # Deterministic artist-diverse ordering: one candidate per artist per pass.
    def artist_round_robin(items: list[dict]) -> list[dict]:
        buckets: dict[str, list[dict]] = defaultdict(list)
        for item in sorted(items, key=lambda x: x["track_id"]):
            buckets[item["artist"].casefold()].append(item)
        result = []
        while any(buckets.values()):
            for artist in sorted(buckets):
                if buckets[artist]:
                    result.append(buckets[artist].pop(0))
        return result

    label_buckets = {label: artist_round_robin(by_label[label]) for label in BASS_RULES}
    ordered = []
    while any(label_buckets.values()):
        for label in BASS_RULES:
            if label_buckets[label]:
                ordered.append(label_buckets[label].pop(0))
    ordered.extend(artist_round_robin(semantic_only))
    diagnostics.update(dict(sorted(counters.items())))
    diagnostics["candidate_count"] = len(ordered)
    diagnostics["bass_explicit_candidate_count"] = counters["bass_explicit_candidate_count"]
    diagnostics["semantic_only_candidate_count"] = len(semantic_only)
    return ordered


def atomic_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8")
    temporary.replace(path)


def append_metadata(path: Path, rows: list[dict]) -> None:
    existing = {}
    if path.exists():
        for raw in path.read_text(encoding="utf-8").splitlines():
            if raw.strip():
                row = json.loads(raw)
                existing[str(row.get("track_id"))] = row
    for row in rows:
        existing[str(row["track_id"])] = {
            key: row[key] for key in (
                "track_id", "title", "artist", "description", "tags",
                "genre_tags", "attribution", "original_page"
            )
        }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(existing[k], ensure_ascii=False) + "\n"
                for k in sorted(existing)),
        encoding="utf-8",
    )


def download_audio(session: requests.Session, url: str, destination: Path) -> None:
    total = 0
    with session.get(url, stream=True, timeout=180) as response:
        response.raise_for_status()
        with destination.open("wb") as output:
            for chunk in response.iter_content(1024 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > 100 * 1024 * 1024:
                    raise ValueError("track exceeds 100 MiB safety limit")
                output.write(chunk)
    if total < 4096:
        raise ValueError("downloaded audio is unexpectedly small")


def extract_one(candidate: dict, audio_dir: Path, extractor: Path,
                session: requests.Session) -> dict:
    track_id = candidate["track_id"]
    source = audio_dir / f"{track_id}.audio"
    wav = audio_dir / f"{track_id}.wav"
    try:
        download_audio(session, candidate["audio_url"], source)
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(source),
             "-map", "0:a:0", "-vn", "-ac", "2", "-ar", "48000",
             "-c:a", "pcm_f32le", "-f", "wav", str(wav)],
            check=True,
        )
        completed = subprocess.run(
            [str(extractor), str(wav)], check=True, capture_output=True, text=True
        )
        result = json.loads(completed.stdout)
        features = result.get("features")
        if (not isinstance(features, list) or len(features) != 19
                or any(not isinstance(x, (int, float)) or not 0 <= x <= 1 for x in features)):
            raise ValueError("native extractor returned invalid 19-value feature vector")
        return {
            "track_id": track_id, "title": candidate["title"],
            "artist": candidate["artist"], "original_page": candidate["original_page"],
            "attribution": candidate["attribution"], "audio_sha256": digest,
            "features": features, "heuristic": result.get("heuristic", {}),
        }
    finally:
        source.unlink(missing_ok=True)
        wav.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features-checkpoint", type=Path, required=True)
    parser.add_argument("--metadata-existing", type=Path, required=True)
    parser.add_argument("--output-features", type=Path, required=True)
    parser.add_argument("--output-metadata", type=Path, required=True)
    parser.add_argument("--audio-dir", type=Path, required=True)
    parser.add_argument("--extractor", type=Path, required=True)
    parser.add_argument("--max-tracks", type=int, default=24)
    args = parser.parse_args()
    if not 1 <= args.max_tracks <= 50:
        parser.error("--max-tracks must be in [1, 50]")
    if not args.extractor.is_file():
        parser.error(f"native extractor not found: {args.extractor}")

    # Keep requests optional at import time so pure candidate-scanning tests
    # can run in the lightweight dataset-contract CI environment.
    import requests

    checkpoint = json.loads(args.features_checkpoint.read_text(encoding="utf-8"))
    if checkpoint.get("dataset") != DATASET or checkpoint.get("schema_version") != 1:
        raise ValueError("feature checkpoint dataset/schema mismatch")
    records = {str(x["track_id"]): x for x in checkpoint.get("records", [])}
    args.audio_dir.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update({"User-Agent": "Psychic-Silver-Corpus/1.0"})
    acquisition_diagnostics = {}
    candidates = scan_candidates(session, set(records), diagnostics=acquisition_diagnostics)
    selected = candidates[:args.max_tracks]
    if not selected:
        # A dry acquisition is not a training failure: preserve the verified
        # checkpoint and emit an empty metadata batch so existing gold/silver
        # data can still be merged and trained without relaxing licence rules.
        atomic_json(args.output_features, checkpoint)
        args.output_metadata.parent.mkdir(parents=True, exist_ok=True)
        args.output_metadata.write_text("", encoding="utf-8")
        report = {
            "source_dataset": DATASET,
            "source_rows_scanned": acquisition_diagnostics.get("rows_seen", 0),
            "candidate_diagnostics": acquisition_diagnostics,
            "selected_limit": args.max_tracks,
            "tracks_extracted_this_run": 0,
            "feature_records_total": len(records),
            "failures": [],
            "no_new_eligible_tracks": True,
            "audio_uploaded": False,
            "excluded_artists_pending_license_reconciliation": sorted(EXCLUDED_ARTISTS),
            "label_policy": "no new audio; continue using existing verified features and labels",
        }
        atomic_json(args.output_features.parent / "acquisition-report.json", report)
        print(json.dumps(report, indent=2), flush=True)
        return 0

    successful_metadata = []
    failures = []
    for index, candidate in enumerate(selected, 1):
        try:
            record = extract_one(candidate, args.audio_dir, args.extractor, session)
            records[record["track_id"]] = record
            successful_metadata.append(candidate)
            checkpoint["records"] = sorted(records.values(), key=lambda x: x["track_id"])
            atomic_json(args.output_features, checkpoint)
            print(
                f"Extracted {index}/{len(selected)}: {candidate['artist']} — "
                f"{candidate['title']} ({candidate['license']})",
                flush=True,
            )
        except Exception as exc:
            failures.append({"track_id": candidate["track_id"], "reason": str(exc)[:400]})
            print(f"Skipped {candidate['track_id']}: {str(exc)[:300]}", flush=True)

    if not successful_metadata:
        raise RuntimeError(f"No tracks passed native extraction. Failures: {failures[:5]}")
    append_metadata(args.metadata_existing, successful_metadata)
    args.output_metadata.parent.mkdir(parents=True, exist_ok=True)
    args.output_metadata.write_text(
        "".join(json.dumps({
            key: row[key] for key in (
                "track_id", "title", "artist", "description", "tags",
                "genre_tags", "attribution", "original_page"
            )
        }, ensure_ascii=False) + "\n" for row in successful_metadata),
        encoding="utf-8",
    )
    report = {
        "source_dataset": DATASET,
        "source_rows_scanned": acquisition_diagnostics.get("rows_seen", 0),
        "candidate_diagnostics": acquisition_diagnostics,
        "selected_limit": args.max_tracks,
        "tracks_extracted_this_run": len(successful_metadata),
        "feature_records_total": len(records),
        "failures": failures,
        "audio_uploaded": False,
        "excluded_artists_pending_license_reconciliation": sorted(EXCLUDED_ARTISTS),
        "label_policy": "feature acquisition only; validated metadata and train-only DSP heuristic silver are applied in later stages",
    }
    atomic_json(args.output_features.parent / "acquisition-report.json", report)
    print(json.dumps(report, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

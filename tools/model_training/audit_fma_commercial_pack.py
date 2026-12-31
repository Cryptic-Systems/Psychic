#!/usr/bin/env python3
"""Enumerate and conservatively audit every row in the FMA commercial-pack split.

This is metadata-only: it never downloads audio, creates labels, or treats the
dataset-level licence tag as a recording licence. The current Psychic allowlist
is deliberately unchanged (CC-BY-4.0 and CC0-1.0 only).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

DATASET = "benjamin-paine/free-music-archive-commercial-16khz-full"
API = "https://datasets-server.huggingface.co"
EXPECTED_ROWS = 8802
PAGE_SIZE = 100
ALLOWED = {
    "CC-BY 4.0": ("CC-BY-4.0", "https://creativecommons.org/licenses/by/4.0/"),
    "CC0 1.0": ("CC0-1.0", "https://creativecommons.org/publicdomain/zero/1.0/"),
}
LICENSES = {
    "0": "CC-BY 1.0", "1": "CC-BY 2.0", "2": "CC-BY 2.5",
    "3": "CC-BY 3.0", "4": "CC-BY 4.0", "5": "CC-Sampling+ 1.0",
    "6": "CC0 1.0", "7": "FMA Sound Recording Common Law",
    "8": "Free Art License", "9": "Public Domain Mark 1.0",
}
LICENSES.update({value: value for value in set(LICENSES.values())})


def normalize_license(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return LICENSES.get(str(value))
    raw = str(value).strip()
    return LICENSES.get(raw, raw if raw in ALLOWED else None)


def track_id_from_url(value):
    """Return a stable identity for modern /track/ and legacy /music/ FMA URLs."""
    if not isinstance(value, str) or not value.strip():
        return None
    parsed = urlparse(value.strip())
    if parsed.scheme not in {"http", "https"} or parsed.hostname not in {
        "freemusicarchive.org", "www.freemusicarchive.org"
    }:
        return None
    path = parsed.path.rstrip("/")
    modern = re.fullmatch(r"/track/([^/]+)", path, re.I)
    if modern:
        return modern.group(1).strip() or None
    # Older FMA permalinks use /music/{artist}/{album}/{track}. A hash of the
    # complete normalized path avoids collisions between equal track slugs.
    if re.fullmatch(r"/music/[^/]+/[^/]+/[^/]+", path, re.I):
        return "legacy-" + hashlib.sha256(path.casefold().encode("utf-8")).hexdigest()[:24]
    return None


def stable_group(row, track_id, row_index):
    artist = str(row.get("artist") or "").strip()
    album = str(row.get("album_title") or "").strip()
    if artist:
        return "artist:" + artist.casefold(), "artist"
    if album:
        return "album:" + album.casefold(), "album"
    return f"source-row:{row_index}", "row_fallback"


def classify_row(item):
    row = item.get("row")
    if not isinstance(row, dict):
        raise ValueError("Dataset Viewer row payload is not an object")
    row_index = item.get("row_idx", item.get("rowIdx"))
    if isinstance(row_index, bool) or not isinstance(row_index, int) or row_index < 0:
        raise ValueError("row has no valid stable row_idx")
    raw_license = row.get("license")
    license_name = normalize_license(raw_license)
    base = {
        "source_dataset": DATASET,
        "source_config": "default",
        "source_split": "train",
        "source_row_index": row_index,
        "raw_license_value": raw_license,
        "license_name": license_name,
        "copyright": str(row.get("copyright") or "").strip(),
        "title": str(row.get("title") or "").strip(),
        "artist": str(row.get("artist") or "").strip(),
        "album": str(row.get("album_title") or "").strip(),
        "original_fma_url": str(row.get("url") or "").strip(),
    }
    if not license_name:
        return None, {**base, "reason": "unknown_or_missing_record_license"}
    if base["copyright"]:
        return None, {**base, "reason": "nonempty_copyright_requires_manual_rights_reconciliation"}
    if license_name not in ALLOWED:
        return None, {**base, "reason": "record_license_outside_existing_psychic_allowlist"}
    track_id = track_id_from_url(base["original_fma_url"])
    if not track_id:
        return None, {**base, "reason": "missing_or_unrecognized_original_fma_track_url"}
    if not base["artist"]:
        return None, {**base, "reason": "missing_artist_identity_for_leakage_control"}
    group_id, group_method = stable_group(row, track_id, row_index)
    candidate = {
        **base,
        "record_id": f"fma-commercial:{track_id}",
        "track_group_id": f"fma:{track_id}",
        "source_track_id": track_id,
        "split_group_id": group_id,
        "split_group_method": group_method,
        "license": ALLOWED[license_name][0],
        "license_url": ALLOWED[license_name][1],
        "source_revision": None,
        "audio_acquisition_status": "not_downloaded_metadata_audit_only",
    }
    return candidate, None


def fetch_all(session, dataset=DATASET, config="default", split="train",
              expected_rows=EXPECTED_ROWS, sleep_seconds=0.0, revision=None):
    offset, seen_indices, rows = 0, set(), []
    reported_total = None
    while True:
        response = session.get(
            f"{API}/rows",
            params={"dataset": dataset, "config": config, "split": split,
                    "offset": offset, "length": PAGE_SIZE, **({"revision": revision} if revision else {})},
            timeout=(20, 180),
        )
        if not response.ok:
            detail = response.text[:2000].replace("\\n", " ")
            raise requests.HTTPError(
                f"{response.status_code} {response.reason} for {response.url}; body={detail}",
                response=response,
            )
        payload = response.json()
        page = payload.get("rows")
        if not isinstance(page, list):
            raise ValueError("Dataset Viewer returned no rows array")
        total = payload.get("num_rows_total")
        if isinstance(total, int):
            if reported_total is not None and total != reported_total:
                raise ValueError("Dataset Viewer total changed during enumeration")
            reported_total = total
        if not page:
            break
        for item in page:
            index = item.get("row_idx", item.get("rowIdx")) if isinstance(item, dict) else None
            if index in seen_indices:
                raise ValueError(f"duplicate row index returned by Dataset Viewer: {index}")
            seen_indices.add(index)
            rows.append(item)
        offset += len(page)
        if reported_total is not None and offset >= reported_total:
            break
        if len(page) < PAGE_SIZE:
            break
        if sleep_seconds:
            time.sleep(sleep_seconds)
    if reported_total is None:
        raise ValueError("Dataset Viewer omitted num_rows_total; completeness cannot be proven")
    if reported_total != expected_rows or len(rows) != expected_rows or offset != reported_total:
        raise ValueError(
            f"incomplete source enumeration: expected {expected_rows}, "
            f"reported_total={reported_total}, fetched={len(rows)}, offset={offset}"
        )
    return rows, reported_total


def audit_rows(items, revision):
    candidates, quarantine = [], []
    seen_tracks, seen_groups = {}, {}
    license_counts, reasons = Counter(), Counter()
    for item in items:
        candidate, rejected = classify_row(item)
        if candidate is None:
            quarantine.append(rejected)
            reasons[rejected["reason"]] += 1
            continue
        license_counts[candidate["license"]] += 1
        track = candidate["source_track_id"]
        if track in seen_tracks:
            quarantine.append({**candidate, "reason": "duplicate_original_fma_track_id",
                               "duplicate_of_row_index": seen_tracks[track]})
            reasons["duplicate_original_fma_track_id"] += 1
            continue
        seen_tracks[track] = candidate["source_row_index"]
        group = candidate["split_group_id"]
        seen_groups.setdefault(group, []).append(candidate["source_row_index"])
        candidate["source_revision"] = revision
        candidates.append(candidate)
    return candidates, quarantine, {
        "rows_audited": len(items),
        "candidate_count": len(candidates),
        "quarantined_count": len(quarantine),
        "candidate_counts_by_license": dict(sorted(license_counts.items())),
        "quarantine_reasons": dict(sorted(reasons.items())),
        "unique_artist_groups": len(seen_groups),
        "grouping_method_counts": dict(Counter(x["split_group_method"] for x in candidates)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--expected-rows", type=int, default=EXPECTED_ROWS)
    parser.add_argument("--revision", required=True, help="Pinned 40-hex dataset commit SHA")
    parser.add_argument("--sleep", type=float, default=1.5)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-fA-F]{40}", args.revision):
        parser.error("--revision must be a 40-character commit SHA")
    if args.expected_rows != EXPECTED_ROWS:
        parser.error("expected row count is pinned to the audited dataset card value 8802")
    session = requests.Session()
    retry = Retry(
        total=8, connect=4, read=4, status=8,
        backoff_factor=3.0, respect_retry_after_header=True,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset({"GET"}),
        raise_on_status=True,
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers.update({"User-Agent": "Psychic-FMA-commercial-audit/1.0"})
    try:
        rows, total = fetch_all(session, expected_rows=args.expected_rows,
                                sleep_seconds=max(0.0, args.sleep),
                                revision=args.revision.lower())
        candidates, quarantine, counts = audit_rows(rows, args.revision.lower())
        if counts["rows_audited"] != total:
            raise ValueError("internal audit count does not match full source enumeration")
        args.output_dir.mkdir(parents=True, exist_ok=True)
        def write_jsonl(path, values):
            path.write_text("".join(json.dumps(x, sort_keys=True, ensure_ascii=False) + "\\n"
                                    for x in values), encoding="utf-8")
        write_jsonl(args.output_dir / "eligible_candidates.jsonl", candidates)
        write_jsonl(args.output_dir / "quarantine.jsonl", quarantine)
        report = {
            "schema_version": 1, "dataset": DATASET, "config": "default", "split": "train",
            "dataset_revision": args.revision.lower(), "dataset_card_expected_rows": EXPECTED_ROWS,
            "viewer_reported_rows": total, **counts,
            "dataset_level_license_used_for_audio_eligibility": False,
            "audio_downloaded": False, "bass_labels_created": 0, "weak_sources_created": 0,
            "license_policy": ["CC-BY-4.0", "CC0-1.0"],
            "copyright_policy": "Any non-empty copyright field is quarantined for manual reconciliation.",
            "source_audio_sample_rate_hz": 16000,
            "limitations": [
                "Metadata-only full-row audit; candidate audio has not been downloaded or decoded.",
                "A blank copyright field is a conservative filter, not a legal opinion or substitute for source-page review.",
                "Artist grouping prevents same-artist split leakage but does not establish identity correctness.",
                "No candidate is promoted to a Bass label or training example by this audit."
            ],
            "candidate_manifest_sha256": hashlib.sha256(
                (args.output_dir / "eligible_candidates.jsonl").read_bytes()
            ).hexdigest(),
        }
        (args.output_dir / "audit_report.json").write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\\n", encoding="utf-8")
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

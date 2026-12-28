#!/usr/bin/env python3
"""Apply completed, audio-reviewed Bass annotations to the gold corpus.

Only rows explicitly marked reviewed/adjudicated are ingested. Pending rows
remain untouched. Existing gold is never silently overwritten.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path

LABELS = {
    "deep_sub_dominant", "upper_bass_dominant",
    "transient_weighted", "broad_or_balanced", "indeterminate",
}
ALLOWED_LICENSES = {"CC0-1.0", "CC-BY-4.0"}
ACCEPTED_STATUSES = {"reviewed", "adjudicated"}


def read_corpus(path: Path) -> list[dict]:
    rows = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        row = json.loads(raw)
        if not isinstance(row, dict):
            raise ValueError(f"corpus line {line_no}: expected object")
        rows.append(row)
    if not rows:
        raise ValueError("corpus contains no records")
    return rows


def apply_reviews(corpus_path: Path, reviews_path: Path,
                  output_path: Path, report_path: Path) -> dict:
    rows = read_corpus(corpus_path)
    by_track: dict[str, dict] = {}
    for row in rows:
        provenance = row.get("provenance") or {}
        track_id = str(provenance.get("track_id") or row.get("track_group_id") or "")
        if track_id:
            if track_id in by_track:
                raise ValueError(f"duplicate corpus track ID: {track_id}")
            by_track[track_id] = row

    seen_reviews: set[str] = set()
    applied = unchanged_gold = pending = 0
    skipped: Counter[str] = Counter()
    with reviews_path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"track_id", "bass_character", "label_confidence",
                    "review_status", "reviewer_id"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError("review CSV is missing required annotation columns")
        for line_no, item in enumerate(reader, 2):
            track_id = str(item.get("track_id") or "").strip()
            if not track_id:
                raise ValueError(f"review line {line_no}: missing track_id")
            if track_id in seen_reviews:
                raise ValueError(f"review line {line_no}: duplicate track_id {track_id}")
            seen_reviews.add(track_id)
            status = str(item.get("review_status") or "").strip().lower()
            if status not in ACCEPTED_STATUSES:
                pending += 1
                continue
            if track_id not in by_track:
                raise ValueError(f"review line {line_no}: track {track_id} not in corpus")
            row = by_track[track_id]
            provenance = row.get("provenance") or {}
            if provenance.get("license") not in ALLOWED_LICENSES:
                raise ValueError(f"review line {line_no}: track {track_id} lacks allowlisted license")
            label = str(item.get("bass_character") or "").strip()
            if label not in LABELS:
                raise ValueError(f"review line {line_no}: invalid Bass label {label!r}")
            try:
                confidence = float(item.get("label_confidence"))
            except (TypeError, ValueError):
                raise ValueError(f"review line {line_no}: confidence must be numeric")
            if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
                raise ValueError(f"review line {line_no}: confidence must be in [0, 1]")
            reviewer = str(item.get("reviewer_id") or "").strip()
            if not reviewer:
                raise ValueError(f"review line {line_no}: reviewer_id is required")

            targets = row.setdefault("targets", {})
            existing = targets.get("bass_character")
            if isinstance(existing, dict) and existing.get("tier") == "gold":
                if existing.get("label") != label:
                    raise ValueError(
                        f"review line {line_no}: refusing to overwrite conflicting gold for {track_id}"
                    )
                unchanged_gold += 1
                continue
            targets["bass_character"] = {
                "label": label,
                "tier": "gold",
                "confidence": confidence,
                "source": "human_annotation",
                "evidence": ["audio_review"],
                "reviewer_id": reviewer,
                "review_status": status,
                "review_notes": str(item.get("review_notes") or "").strip(),
            }
            applied += 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("".join(
        json.dumps(row, sort_keys=True, allow_nan=False) + "\n" for row in rows
    ), encoding="utf-8")
    report = {
        "schema_version": 1,
        "corpus_rows": len(rows),
        "review_rows_seen": len(seen_reviews),
        "gold_annotations_applied": applied,
        "identical_existing_gold_unchanged": unchanged_gold,
        "pending_or_unapproved_rows": pending,
        "silver_promoted_without_human_review": False,
        "existing_gold_overwritten": False,
        "annotation_source": "explicit audio review CSV",
        "output": str(output_path),
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = apply_reviews(args.corpus, args.reviews, args.output, args.report)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

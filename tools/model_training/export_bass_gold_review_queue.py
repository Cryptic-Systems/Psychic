#!/usr/bin/env python3
"""Export a blind, deterministic human-review queue from the licensed Bass corpus.

Existing human-gold rows are excluded. Silver labels and native heuristic
predictions may stratify queue order, but are never copied into the annotation
template or presented to the reviewer as suggested answers.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

LABELS = (
    "deep_sub_dominant",
    "upper_bass_dominant",
    "transient_weighted",
    "broad_or_balanced",
)
ALLOWED_LICENSES = {"CC0-1.0", "CC-BY-4.0"}


def read_rows(path: Path) -> list[dict]:
    rows = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        try:
            row = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {line_no}: invalid JSON: {exc.msg}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"line {line_no}: expected object")
        rows.append(row)
    if not rows:
        raise ValueError("corpus contains no records")
    return rows


def _sampling_bucket(row: dict) -> str | None:
    # Internal stratification only. Never include this value in reviewer output.
    heuristic = row.get("heuristic")
    if isinstance(heuristic, dict) and heuristic.get("label") in LABELS:
        return heuristic["label"]
    target = (row.get("targets") or {}).get("bass_character")
    if isinstance(target, dict) and target.get("tier") == "silver":
        label = target.get("label")
        return label if label in LABELS else None
    return None


def build_queue(input_path: Path, jsonl_path: Path, csv_path: Path,
                report_path: Path) -> dict:
    rows = read_rows(input_path)
    seen: set[str] = set()
    gold_counts: Counter[str] = Counter()
    buckets: dict[str, list[dict]] = defaultdict(list)
    unbucketed: list[dict] = []
    excluded_gold = excluded_license = 0

    for row in rows:
        record_id = row.get("record_id")
        if not isinstance(record_id, str) or not record_id:
            raise ValueError("every row must have a non-empty record_id")
        if record_id in seen:
            raise ValueError(f"duplicate record_id: {record_id}")
        seen.add(record_id)
        provenance = row.get("provenance") or {}
        license_id = provenance.get("license")
        target = (row.get("targets") or {}).get("bass_character")
        if isinstance(target, dict) and target.get("tier") == "gold":
            label = target.get("label")
            if label in LABELS:
                gold_counts[label] += 1
            excluded_gold += 1
            continue
        if license_id not in ALLOWED_LICENSES:
            excluded_license += 1
            continue

        track_id = str(provenance.get("track_id") or row.get("track_group_id") or "")
        if not track_id and record_id.startswith("fma:"):
            track_id = record_id.split(":", 1)[1]
        if not track_id:
            raise ValueError(f"{record_id}: missing track ID")
        candidate = {
            "record_id": record_id,
            "track_id": track_id,
            "title": str(provenance.get("title") or ""),
            "artist": str(provenance.get("artist") or ""),
            "original_page": str(provenance.get("original_page") or ""),
            "license": license_id,
            "attribution": str(provenance.get("attribution") or ""),
            "split_group_id": str(row.get("split_group_id") or ""),
        }
        bucket = _sampling_bucket(row)
        if bucket:
            buckets[bucket].append(candidate)
        else:
            unbucketed.append(candidate)

    for label in LABELS:
        buckets[label].sort(key=lambda item: hashlib.sha256(
            item["record_id"].encode("utf-8")).hexdigest())

    # Round-robin from the least represented gold class. The predicted/silver
    # bucket is deliberately hidden from the reviewer to reduce anchoring bias.
    label_order = sorted(LABELS, key=lambda label: (gold_counts[label], LABELS.index(label)))
    ordered: list[dict] = []
    while any(buckets.values()):
        for label in label_order:
            if buckets[label]:
                ordered.append(buckets[label].pop(0))
    unbucketed.sort(key=lambda item: hashlib.sha256(
        item["record_id"].encode("utf-8")).hexdigest())
    ordered.extend(unbucketed)

    review_rows = []
    for index, item in enumerate(ordered, 1):
        review_rows.append({
            "queue_order": index,
            **item,
            "bass_character": "",
            "label_confidence": "",
            "review_status": "pending",
            "reviewer_id": "",
            "review_notes": "",
        })

    jsonl_path.parent.mkdir(parents=True, exist_ok=True)
    jsonl_path.write_text("".join(
        json.dumps(item, sort_keys=True, allow_nan=False) + "\n"
        for item in review_rows
    ), encoding="utf-8")
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(review_rows[0]) if review_rows else [
        "queue_order", "record_id", "track_id", "title", "artist",
        "original_page", "license", "attribution", "split_group_id",
        "bass_character", "label_confidence", "review_status",
        "reviewer_id", "review_notes",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(review_rows)

    report = {
        "schema_version": 1,
        "corpus_rows": len(rows),
        "gold_rows_excluded": excluded_gold,
        "non_allowlisted_rows_excluded": excluded_license,
        "pending_human_review_rows": len(review_rows),
        "gold_counts_by_class": {label: gold_counts[label] for label in LABELS},
        "sampling_order": "least represented gold classes first; silver/native predictions used only for hidden queue stratification",
        "reviewer_predictions_exposed": False,
        "silver_promoted_to_gold": False,
        "labels": [*LABELS, "indeterminate"],
        "review_policy": (
            "Listen to the track; label the dominant bass character from audio, "
            "not metadata or model suggestions. Use indeterminate when evidence "
            "is insufficient. Record confidence and reviewer identity. "
            "Resolve disagreements by a separate adjudication pass."
        ),
        "outputs": {"jsonl": str(jsonl_path), "csv": str(csv_path)},
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--jsonl", type=Path, required=True)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = build_queue(args.corpus, args.jsonl, args.csv, args.report)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

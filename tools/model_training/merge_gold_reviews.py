#!/usr/bin/env python3
"""Merge completed blinded reviews into a licensed export without changing splits.

Only attributable human reviews become gold. Existing gold rows are immutable;
silver predictions are never promoted or copied into gold.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

BASS_LABELS = (
    "deep_sub_dominant",
    "upper_bass_dominant",
    "transient_weighted",
    "broad_or_balanced",
    "indeterminate",
)
APPROVED_LICENSES = {"CC0-1.0", "CC-BY-4.0"}


def read_jsonl(path: Path, name: str) -> list[dict]:
    rows = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        try:
            item = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{name} line {line_no}: invalid JSON: {exc.msg}") from exc
        if not isinstance(item, dict):
            raise ValueError(f"{name} line {line_no}: expected a JSON object")
        rows.append(item)
    if not rows:
        raise ValueError(f"{name} contains no records")
    return rows


def _aware_timestamp(value: object, record_id: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{record_id}: reviewed_at must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{record_id}: reviewed_at must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{record_id}: reviewed_at must include a timezone")
    return parsed.isoformat()


def merge_reviews(source_rows: list[dict], queue_rows: list[dict]) -> tuple[list[dict], dict]:
    source_by_id = {}
    for row in source_rows:
        record_id = row.get("record_id")
        if not isinstance(record_id, str) or not record_id.strip():
            raise ValueError("source record is missing record_id")
        if record_id in source_by_id:
            raise ValueError(f"duplicate source record_id: {record_id}")
        provenance = row.get("provenance")
        if not isinstance(provenance, dict) or provenance.get("license") not in APPROVED_LICENSES:
            raise ValueError(f"{record_id}: source license is not approved")
        source_by_id[record_id] = row

    output = [json.loads(json.dumps(row)) for row in source_rows]
    output_by_id = {row["record_id"]: row for row in output}
    seen_reviews = set()
    counts = Counter()
    per_split = Counter()
    for review in queue_rows:
        record_id = review.get("record_id")
        if not isinstance(record_id, str) or record_id not in source_by_id:
            raise ValueError(f"review references unknown record_id: {record_id!r}")
        if record_id in seen_reviews:
            raise ValueError(f"duplicate review for record_id: {record_id}")
        seen_reviews.add(record_id)
        source = source_by_id[record_id]
        current = (source.get("targets") or {}).get("bass_character") or {}
        if current.get("tier") == "gold":
            raise ValueError(f"{record_id}: existing gold annotation is immutable")
        if current and current.get("tier") not in {"silver", None}:
            raise ValueError(f"{record_id}: unsupported source annotation tier")
        expected_review_id = "review:" + hashlib.sha256(record_id.encode()).hexdigest()[:16]
        if review.get("review_id") != expected_review_id:
            raise ValueError(f"{record_id}: review_id does not match source record")
        provenance = source["provenance"]
        if review.get("license") != provenance.get("license"):
            raise ValueError(f"{record_id}: review license does not match source")
        if review.get("split") != source.get("split"):
            raise ValueError(f"{record_id}: review split does not match source")
        if review.get("review_task") != "bass_character":
            raise ValueError(f"{record_id}: unsupported review task")
        label = review.get("gold_label")
        reviewer = review.get("reviewer_id")
        reviewed_at = review.get("reviewed_at")
        if (reviewer is None) != (reviewed_at is None):
            raise ValueError(f"{record_id}: reviewer_id and reviewed_at must be supplied together")
        if reviewer is not None:
            if not isinstance(reviewer, str) or not reviewer.strip():
                raise ValueError(f"{record_id}: reviewer_id must be non-empty")
            reviewed_at = _aware_timestamp(reviewed_at, record_id)
        if label is not None:
            if label not in BASS_LABELS:
                raise ValueError(f"{record_id}: unsupported gold label {label!r}")
            if reviewer is None:
                raise ValueError(f"{record_id}: a gold label requires reviewer_id and reviewed_at")
            confidence = review.get("confidence")
            if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
                raise ValueError(f"{record_id}: confidence must be a number from 0 to 1")
            rationale = review.get("rationale", "")
            if not isinstance(rationale, str) or len(rationale) > 500:
                raise ValueError(f"{record_id}: rationale must be text of at most 500 characters")
            target = output_by_id[record_id].setdefault("targets", {})
            target["bass_character"] = {
                "label": label,
                "tier": "gold",
                "confidence": float(confidence),
                "source": "human_review",
                "reviewer_id": reviewer.strip(),
                "reviewed_at": reviewed_at,
                "rationale": rationale.strip(),
            }
            counts[label] += 1
            per_split[(source.get("split") or "unspecified", label)] += 1
            counts["accepted"] += 1
        elif reviewer is not None:
            counts["abstained"] += 1
        else:
            counts["pending"] += 1

    existing_gold = Counter()
    for row in source_rows:
        target = (row.get("targets") or {}).get("bass_character") or {}
        if target.get("tier") == "gold":
            existing_gold[target.get("label", "unknown")] += 1

    report = {
        "schema_version": 1,
        "source_records": len(source_rows),
        "review_records": len(queue_rows),
        "new_gold_records": counts["accepted"],
        "abstained_reviews": counts["abstained"],
        "pending_reviews": counts["pending"],
        "existing_gold_preserved": sum(existing_gold.values()),
        "existing_gold_counts_by_class": dict(sorted(existing_gold.items())),
        "new_gold_counts_by_class": {label: counts[label] for label in BASS_LABELS},
        "new_gold_counts_by_split_and_class": {
            f"{split}:{label}": count
            for (split, label), count in sorted(per_split.items())
        },
        "splits_changed": False,
        "silver_promoted_to_gold": False,
    }
    return output, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_jsonl", type=Path)
    parser.add_argument("review_queue_jsonl", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        source = read_jsonl(args.source_jsonl, "source dataset")
        queue = read_jsonl(args.review_queue_jsonl, "review queue")
        merged, report = merge_reviews(source, queue)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            "".join(json.dumps(row, sort_keys=True, allow_nan=False) + "\n" for row in merged),
            encoding="utf-8",
        )
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2, sort_keys=True))
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Build a blinded, class-aware human review queue from the licensed pilot export.

The queue contains no pre-filled gold labels. Silver hints are omitted by
default to reduce reviewer anchoring; --include-silver-hints is an explicit
opt-in for triage only. Existing gold rows are excluded, never overwritten.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

BASS_LABELS = (
    "deep_sub_dominant",
    "upper_bass_dominant",
    "transient_weighted",
    "broad_or_balanced",
    "indeterminate",
)


def load_rows(path: Path) -> list[dict]:
    rows = []
    seen = set()
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        try:
            row = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {line_no}: invalid JSON: {exc.msg}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"line {line_no}: expected object")
        record_id = row.get("record_id")
        if not isinstance(record_id, str) or not record_id.strip():
            raise ValueError(f"line {line_no}: record_id is required")
        if record_id in seen:
            raise ValueError(f"line {line_no}: duplicate record_id {record_id!r}")
        seen.add(record_id)
        provenance = row.get("provenance")
        if not isinstance(provenance, dict):
            raise ValueError(f"line {line_no}: provenance is required")
        if provenance.get("license") not in {"CC0-1.0", "CC-BY-4.0"}:
            raise ValueError(f"line {line_no}: unapproved license")
        rows.append(row)
    if not rows:
        raise ValueError("dataset contains no records")
    return rows


def build_queue(rows: list[dict], limit: int | None = None,
                include_silver_hints: bool = False) -> tuple[list[dict], dict]:
    gold_counts = Counter()
    candidates = []
    for row in rows:
        provenance = row.get("provenance")
        if not isinstance(provenance, dict) or provenance.get("license") not in {"CC0-1.0", "CC-BY-4.0"}:
            raise ValueError(f"unapproved license for {row.get('record_id')!r}")
        target = (row.get("targets") or {}).get("bass_character") or {}
        if target.get("tier") == "gold":
            label = target.get("label")
            if label in BASS_LABELS:
                gold_counts[label] += 1
            continue
        if target and target.get("tier") not in {"silver", None}:
            raise ValueError(f"unsupported bass label tier for {row['record_id']!r}")
        candidates.append(row)

    # Prefer examples that could help the currently least-represented gold
    # classes, while keeping the reviewer blind to weak labels by default.
    def priority(row: dict) -> tuple:
        target = (row.get("targets") or {}).get("bass_character") or {}
        candidate = target.get("label") if target.get("tier") == "silver" else None
        deficit = gold_counts.get(candidate, 0) if candidate in BASS_LABELS else max(gold_counts.values(), default=0)
        tie = hashlib.sha256(row["record_id"].encode("utf-8")).hexdigest()
        return (deficit, tie)

    candidates.sort(key=priority)
    if limit is not None:
        if limit < 1:
            raise ValueError("limit must be positive")
        candidates = candidates[:limit]

    queue = []
    for row in candidates:
        provenance = row["provenance"]
        target = (row.get("targets") or {}).get("bass_character") or {}
        item = {
            "review_id": "review:" + hashlib.sha256(row["record_id"].encode()).hexdigest()[:16],
            "record_id": row["record_id"],
            "track_id": provenance.get("track_id"),
            "title": provenance.get("title", ""),
            "artist": provenance.get("artist", ""),
            "listen_url": provenance.get("original_page", ""),
            "audio_preview_url": provenance.get("preview_url", ""),
            "license": provenance["license"],
            "license_evidence": {
                "name": provenance.get("license_name") or provenance.get("license"),
                "url": provenance.get("license_url") or "",
                "status": provenance.get("license_status") or "not_supplied",
                "commercial_use": provenance.get("commercial_use"),
                "attribution_required": provenance.get("attribution_required"),
                "share_alike": provenance.get("share_alike"),
                "source_url": provenance.get("license_source_url") or provenance.get("source_page") or provenance.get("original_page") or "",
            },
            "split": row.get("split"),
            "review_task": "bass_character",
            "gold_label": None,
            "reviewer_id": None,
            "reviewed_at": None,
        }
        if include_silver_hints and target.get("tier") == "silver":
            item["silver_hint"] = {
                "label": target.get("label"),
                "confidence": target.get("confidence"),
                "source": target.get("source"),
            }
        queue.append(item)

    report = {
        "schema_version": 1,
        "queue_records": len(queue),
        "existing_gold_records_excluded": sum(
            1 for row in rows
            if ((row.get("targets") or {}).get("bass_character") or {}).get("tier") == "gold"
        ),
        "existing_gold_counts_by_class": {
            label: gold_counts.get(label, 0) for label in BASS_LABELS
        },
        "queue_is_blinded": not include_silver_hints,
        "gold_labels_prefilled": False,
        "silver_is_not_ground_truth": True,
        "splits_preserved_for_gold_only_evaluation": True,
    }
    return queue, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset_jsonl", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--include-silver-hints", action="store_true")
    args = parser.parse_args()
    try:
        rows = load_rows(args.dataset_jsonl)
        queue, report = build_queue(rows, args.limit, args.include_silver_hints)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            "".join(json.dumps(row, sort_keys=True, allow_nan=False) + "\n"
                    for row in queue), encoding="utf-8"
        )
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                               encoding="utf-8")
        print(json.dumps(report, indent=2, sort_keys=True))
    except (OSError, ValueError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

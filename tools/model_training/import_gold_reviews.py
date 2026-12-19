#!/usr/bin/env python3
"""Promote completed human reviews into the licensed merged Psychic corpus.

Silver targets are retained as provenance; the reviewed bass target is replaced
with an explicit gold human_annotation target. Existing gold rows are immutable.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path

LABELS = {
    "deep_sub_dominant", "upper_bass_dominant",
    "transient_weighted", "broad_or_balanced", "indeterminate",
}
APPROVED_LICENSES = {"CC0-1.0", "CC-BY-4.0"}
CANONICAL_LICENSE_URLS = {
    "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
}



def read_jsonl(path: Path) -> list[dict]:
    rows = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        try:
            row = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_no}: invalid JSON: {exc.msg}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"{path}:{line_no}: expected a JSON object")
        rows.append(row)
    return rows


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, sort_keys=True, allow_nan=False) + "\n"
                            for row in rows), encoding="utf-8")


def import_reviews(base_rows: list[dict], silver_rows: list[dict],
                   reviews: list[dict]) -> tuple[list[dict], dict]:
    merged = []
    by_id = {}
    for row in [*base_rows, *silver_rows]:
        record_id = row.get("record_id")
        if not isinstance(record_id, str) or not record_id:
            raise ValueError("every corpus row requires record_id")
        if record_id in by_id:
            raise ValueError(f"duplicate corpus record_id: {record_id}")
        if row.get("split") not in {"train", "validation", "test"}:
            raise ValueError(f"{record_id}: invalid split")
        if not isinstance(row.get("provenance"), dict):
            raise ValueError(f"{record_id}: provenance is required")
        if row["provenance"].get("license") not in APPROVED_LICENSES:
            raise ValueError(f"{record_id}: unapproved corpus license")
        by_id[record_id] = dict(row)
        merged.append(by_id[record_id])

    seen_review_ids = set()
    seen_records = set()
    label_counts = Counter()
    imported = 0
    for review in reviews:
        record_id = review.get("record_id")
        if not isinstance(record_id, str) or record_id not in by_id:
            raise ValueError(f"review references unknown record_id: {record_id!r}")
        if record_id in seen_records:
            raise ValueError(f"duplicate review for record_id: {record_id}")
        seen_records.add(record_id)
        review_id = review.get("review_id")
        if not isinstance(review_id, str) or not review_id or review_id in seen_review_ids:
            raise ValueError(f"{record_id}: missing or duplicate review_id")
        seen_review_ids.add(review_id)
        if review.get("review_task") != "bass_character":
            raise ValueError(f"{record_id}: unsupported review_task")
        if review.get("license_decision") != "accepted":
            raise ValueError(f"{record_id}: licence must be explicitly accepted before gold import")
        label = review.get("gold_label")
        if label not in LABELS:
            raise ValueError(f"{record_id}: invalid gold_label {label!r}")
        reviewer = review.get("reviewer_id")
        reviewed_at = review.get("reviewed_at")
        if not isinstance(reviewer, str) or not reviewer.strip():
            raise ValueError(f"{record_id}: reviewer_id is required")
        if not isinstance(reviewed_at, str) or not reviewed_at.strip():
            raise ValueError(f"{record_id}: reviewed_at is required")
        confidence = review.get("confidence")
        if (isinstance(confidence, bool) or not isinstance(confidence, (int, float))
                or not math.isfinite(confidence) or not 0 < confidence <= 1):
            raise ValueError(f"{record_id}: confidence must be in (0, 1]")
        row = by_id[record_id]
        provenance = row["provenance"]
        license_name = provenance.get("license")
        if provenance.get("license_status") not in {"verified", "catalogue_verified"}:
            raise ValueError(f"{record_id}: track-level licence verification is missing")
        if provenance.get("license_url") != CANONICAL_LICENSE_URLS[license_name]:
            raise ValueError(f"{record_id}: licence URL does not match declared canonical licence")
        expected_attribution = license_name == "CC-BY-4.0"
        if (provenance.get("commercial_use") is not True
                or provenance.get("share_alike") is not False
                or provenance.get("attribution_required") is not expected_attribution):
            raise ValueError(f"{record_id}: licence terms do not match the approved licence policy")
        source_url = (provenance.get("license_source_url")
                      or provenance.get("source_page") or provenance.get("original_page"))
        if not isinstance(source_url, str) or not source_url.startswith("https://"):
            raise ValueError(f"{record_id}: HTTPS track-level licence/source evidence is incomplete")
        if review.get("license") != license_name:
            raise ValueError(f"{record_id}: review licence does not match corpus provenance")
        checks = {
            "track_id": provenance.get("track_id"),
            "artist": provenance.get("artist"),
            "title": provenance.get("title"),
            "license": provenance.get("license"),
            "split": row.get("split"),
        }
        for field, corpus_value in checks.items():
            if review.get(field) != corpus_value:
                raise ValueError(
                    f"{record_id}: review {field} mismatch "
                    f"({review.get(field)!r} != {corpus_value!r})"
                )
        existing_target = ((row.get("targets") or {}).get("bass_character") or {})
        if existing_target.get("tier") == "gold":
            raise ValueError(f"{record_id}: refusing to overwrite an existing gold label")
        rationale = review.get("rationale", "")
        row.setdefault("targets", {})["bass_character"] = {
            "label": label,
            "tier": "gold",
            "confidence": float(confidence),
            "source": "human_annotation",
            "evidence": [],
            "review_id": review_id,
            "reviewer_id": reviewer,
            "reviewed_at": reviewed_at,
            "rationale": rationale if isinstance(rationale, str) else "",
        }
        label_counts[label] += 1
        imported += 1

    if not reviews:
        raise ValueError("review file contains no completed reviews")
    if len(seen_records) != len(reviews):
        raise ValueError("review records are not unique")
    split_counts = Counter(row["split"] for row in merged)
    report = {
        "schema_version": 1,
        "records_written": len(merged),
        "reviews_imported": imported,
        "gold_counts_by_label": {k: label_counts[k] for k in sorted(LABELS)},
        "gold_counts_by_split": {
            split: sum(
                1 for row in merged
                if row["split"] == split
                and (row.get("targets", {}).get("bass_character") or {}).get("tier") == "gold"
            )
            for split in ("train", "validation", "test")
        },
        "split_counts": {k: split_counts[k] for k in ("train", "validation", "test")},
        "gold_indeterminate_preserved": label_counts["indeterminate"],
        "note": (
            "Human indeterminate labels are preserved as gold. The current "
            "bass trainer excludes indeterminate from classifier fitting and "
            "class-indexed metrics; they are not silently converted to a bass class."
        ),
        "silver_targets_not_promoted": True,
        "deployment": "not_deployable_experimental_corpus",
    }
    return merged, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--silver", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        merged, report = import_reviews(
            read_jsonl(args.base), read_jsonl(args.silver), read_jsonl(args.reviews)
        )
        write_jsonl(args.output, merged)
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                               encoding="utf-8")
        print(json.dumps(report, indent=2, sort_keys=True))
    except (OSError, ValueError, TypeError) as exc:
        raise SystemExit(f"ERROR: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

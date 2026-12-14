#!/usr/bin/env python3
"""Merge an existing gold-reviewed corpus with new silver rows safely.

Known FMA license ambiguity for Maarten Schellekens affects the entire artist
catalog in the current pilot: the spot audit found five CC-BY-NC mismatches
and two tracks whose individual license remains unverified. All of that
artist's rows are quarantined from training/evaluation until reconciled.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

ALLOWED_LICENSES = {"CC0-1.0", "CC-BY-4.0"}
QUARANTINED_ARTISTS = {"maarten schellekens"}
CONFIRMED_OR_UNVERIFIED_TRACK_IDS = {
    "246639", "246638", "249610", "249609", "248996", "249163", "246130",
}


def read_jsonl(path: Path) -> list[dict]:
    rows = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        row = json.loads(raw)
        if not isinstance(row, dict):
            raise ValueError(f"{path}:{line_no}: expected a JSON object")
        rows.append(row)
    return rows


def track_id(row: dict) -> str:
    provenance = row.get("provenance") or {}
    value = str(provenance.get("track_id") or row.get("track_group_id") or "")
    if not value and str(row.get("record_id", "")).startswith("fma:"):
        value = str(row["record_id"]).split(":", 1)[1]
    return value


def quarantine_reason(row: dict) -> str | None:
    identifier = track_id(row)
    artist = str((row.get("provenance") or {}).get("artist") or "").strip().casefold()
    if artist in QUARANTINED_ARTISTS:
        return "artist_license_reconciliation_pending"
    if identifier in CONFIRMED_OR_UNVERIFIED_TRACK_IDS:
        return "individual_license_mismatch_or_unverified"
    return None


def validate_row(row: dict, *, is_new: bool) -> None:
    record_id = row.get("record_id")
    if not isinstance(record_id, str) or not record_id:
        raise ValueError("record_id must be a non-empty string")
    provenance = row.get("provenance")
    if not isinstance(provenance, dict):
        raise ValueError(f"{record_id}: provenance is required")
    if provenance.get("license") not in ALLOWED_LICENSES:
        raise ValueError(f"{record_id}: unapproved license {provenance.get('license')!r}")
    group = row.get("split_group_id")
    split = row.get("split")
    if not isinstance(group, str) or not group:
        raise ValueError(f"{record_id}: split_group_id is required")
    if split not in {"train", "validation", "test"}:
        raise ValueError(f"{record_id}: invalid split")
    if is_new:
        target = (row.get("targets") or {}).get("bass_character")
        if isinstance(target, dict) and target.get("tier") != "silver":
            raise ValueError(f"{record_id}: newly acquired bass labels must remain silver")


def merge(base_path: Path, new_path: Path, output_path: Path,
          report_path: Path) -> dict:
    base_rows = read_jsonl(base_path)
    new_rows = read_jsonl(new_path)
    base_ids = [row.get("record_id") for row in base_rows]
    if len(set(base_ids)) != len(base_ids):
        raise ValueError("base corpus contains duplicate record IDs")

    quarantined = Counter()
    kept_base = []
    for row in base_rows:
        reason = quarantine_reason(row)
        if reason:
            quarantined[reason] += 1
            continue
        validate_row(row, is_new=False)
        kept_base.append(row)

    kept_new = []
    for row in new_rows:
        reason = quarantine_reason(row)
        if reason:
            quarantined[reason] += 1
            continue
        validate_row(row, is_new=True)
        kept_new.append(row)

    by_id = {row["record_id"]: row for row in kept_base}
    for row in kept_new:
        if row["record_id"] in by_id:
            raise ValueError(f"new corpus duplicates existing record {row['record_id']}")
        by_id[row["record_id"]] = row

    rows = list(by_id.values())
    group_splits = {}
    for row in rows:
        group = row["split_group_id"]
        prior = group_splits.setdefault(group, row["split"])
        if prior != row["split"]:
            raise ValueError(f"artist/split leakage for {group}: {prior} vs {row['split']}")

    gold = Counter()
    silver = Counter()
    for row in rows:
        target = (row.get("targets") or {}).get("bass_character")
        if isinstance(target, dict):
            key = target.get("label", "unknown")
            if target.get("tier") == "gold":
                gold[key] += 1
            elif target.get("tier") == "silver":
                silver[key] += 1
            else:
                raise ValueError(f"{row['record_id']}: invalid bass target tier")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        "".join(json.dumps(row, sort_keys=True, allow_nan=False) + "\n" for row in rows),
        encoding="utf-8",
    )
    report = {
        "base_rows_before_quarantine": len(base_rows),
        "base_rows_after_quarantine": len(kept_base),
        "new_rows_before_quarantine": len(new_rows),
        "new_rows_after_quarantine": len(kept_new),
        "combined_rows": len(rows),
        "quarantined_rows_by_reason": dict(sorted(quarantined.items())),
        "quarantined_artist_names": sorted(QUARANTINED_ARTISTS),
        "known_mismatch_or_unverified_track_ids": sorted(CONFIRMED_OR_UNVERIFIED_TRACK_IDS),
        "split_counts": dict(sorted(Counter(row["split"] for row in rows).items())),
        "gold_bass_counts": dict(sorted(gold.items())),
        "silver_bass_counts": dict(sorted(silver.items())),
        "all_training_licenses_allowlisted": True,
        "artist_split_leakage": False,
        "new_bass_labels_are_silver_only": True,
        "non_quarantined_gold_rows_preserved": True,
        "quarantined_annotations_remain_in_source_archive": True,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("new_silver", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(merge(args.base, args.new_silver, args.output, args.report),
                         indent=2, sort_keys=True))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

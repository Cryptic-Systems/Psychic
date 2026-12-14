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
import math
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


def apply_heuristic_silver(rows: list[dict], features_path: Path,
                           threshold: float = 0.75) -> int:
    checkpoint = json.loads(features_path.read_text(encoding="utf-8"))
    features = {
        str(item.get("track_id")): item
        for item in checkpoint.get("records", [])
        if item.get("track_id") is not None
    }
    allowed_labels = {
        "deep_sub_dominant", "upper_bass_dominant",
        "transient_weighted", "broad_or_balanced",
    }
    added = 0
    for row in rows:
        if row.get("split") != "train":
            continue
        targets = row.get("targets")
        if not isinstance(targets, dict):
            targets = {}
            row["targets"] = targets
        if isinstance(targets.get("bass_character"), dict):
            continue
        heuristic = (features.get(track_id(row)) or {}).get("heuristic") or {}
        label = heuristic.get("label")
        confidence = heuristic.get("confidence", 0.0)
        if label not in allowed_labels:
            continue
        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(confidence) or confidence < threshold or confidence > 1.0:
            continue
        targets["bass_character"] = {
            "label": label,
            "tier": "silver",
            "confidence": confidence,
            "source": "autonomous_dsp_heuristic",
            "evidence": ["native_heuristic_high_confidence"],
        }
        added += 1
    return added


def merge(base_path: Path, new_path: Path, output_path: Path,
          report_path: Path, features_path: Path | None = None,
          heuristic_threshold: float = 0.75) -> dict:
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

    heuristic_silver_added = 0
    if features_path is not None:
        heuristic_silver_added = apply_heuristic_silver(
            kept_base + kept_new, features_path, heuristic_threshold
        )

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
    silver_sources = Counter()
    for row in rows:
        target = (row.get("targets") or {}).get("bass_character")
        if isinstance(target, dict):
            key = target.get("label", "unknown")
            if target.get("tier") == "gold":
                gold[key] += 1
            elif target.get("tier") == "silver":
                silver[key] += 1
                silver_sources[str(target.get("source") or "unspecified")] += 1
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
        "silver_bass_sources": dict(sorted(silver_sources.items())),
        "heuristic_silver_labels_added": heuristic_silver_added,
        "heuristic_silver_confidence_threshold": heuristic_threshold,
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
    parser.add_argument("--features", type=Path)
    parser.add_argument("--heuristic-silver-threshold", type=float, default=0.75)
    args = parser.parse_args()
    try:
        if not 0 <= args.heuristic_silver_threshold <= 1:
            raise ValueError("--heuristic-silver-threshold must be in [0, 1]")
        print(json.dumps(merge(
            args.base, args.new_silver, args.output, args.report,
            args.features, args.heuristic_silver_threshold,
        ), indent=2, sort_keys=True))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

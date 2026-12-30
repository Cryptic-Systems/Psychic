#!/usr/bin/env python3
"""Append verified, unlabelled shared-audio features to the silver-first corpus.

The shared pool contributes only unlabelled examples to positive-unlabelled
semantic fitting. It never creates bass labels, gold labels, or evaluation
targets. The existing split assignments and provenance are preserved.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

FEATURE_COUNT = 19
ALLOWED_LICENSES = {"CC0-1.0", "CC-BY-4.0"}


def read_jsonl(path: Path) -> list[dict]:
    rows = []
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        row = json.loads(raw)
        if not isinstance(row, dict):
            raise ValueError(f"{path}:{number}: expected JSON object")
        rows.append(row)
    return rows


def validate_pool_row(row: dict, number: int) -> None:
    record_id = row.get("record_id")
    if not isinstance(record_id, str) or not record_id.strip():
        raise ValueError(f"shared row {number}: record_id is required")
    features = row.get("features")
    if (not isinstance(features, list) or len(features) != FEATURE_COUNT
            or any(isinstance(v, bool) or not isinstance(v, (int, float))
                   or not math.isfinite(v) or not 0 <= v <= 1 for v in features)):
        raise ValueError(f"{record_id}: expected {FEATURE_COUNT} normalized finite features")
    if row.get("split") not in {"train", "validation", "test"}:
        raise ValueError(f"{record_id}: invalid split")
    for field in ("track_group_id", "split_group_id"):
        if not isinstance(row.get(field), str) or not row[field].strip():
            raise ValueError(f"{record_id}: {field} is required")
    provenance = row.get("provenance")
    if not isinstance(provenance, dict):
        raise ValueError(f"{record_id}: provenance is required")
    if provenance.get("license") not in ALLOWED_LICENSES:
        raise ValueError(f"{record_id}: unapproved licence")
    for field in ("source", "attribution", "audio_sha256"):
        if not isinstance(provenance.get(field), str) or not provenance[field].strip():
            raise ValueError(f"{record_id}: provenance.{field} is required")
    if len(provenance["audio_sha256"]) != 64 or any(
        c not in "0123456789abcdefABCDEF" for c in provenance["audio_sha256"]
    ):
        raise ValueError(f"{record_id}: invalid audio SHA-256")
    targets = row.get("targets")
    if not isinstance(targets, dict) or targets.get("bass_character") is not None:
        raise ValueError(f"{record_id}: shared feature pool must remain bass-unlabelled")
    for task in ("genre", "mood", "instrumentation"):
        if targets.get(task) not in (None, {}):
            raise ValueError(f"{record_id}: shared feature pool cannot invent {task} metadata targets")


def integrate(base_path: Path, pool_path: Path, output_path: Path,
              report_path: Path) -> dict:
    base = read_jsonl(base_path)
    pool = read_jsonl(pool_path)
    record_ids = {str(row.get("record_id")) for row in base}
    track_ids = {str(row.get("track_group_id")) for row in base}
    split_groups = {str(row.get("split_group_id")): row.get("split") for row in base}
    accepted = []
    for number, row in enumerate(pool, 1):
        validate_pool_row(row, number)
        record_id = row["record_id"]
        track_id = row["track_group_id"]
        if record_id in record_ids:
            raise ValueError(f"shared pool duplicates corpus record_id {record_id}")
        if track_id in track_ids:
            raise ValueError(f"shared pool duplicates corpus track_group_id {track_id}")
        prior_split = split_groups.get(row["split_group_id"])
        if prior_split is not None and prior_split != row["split"]:
            raise ValueError(
                f"split leakage for {row['split_group_id']}: existing {prior_split}, shared {row['split']}"
            )
        record_ids.add(record_id)
        track_ids.add(track_id)
        split_groups[row["split_group_id"]] = row["split"]
        row["training_pool"] = "shared_audio_unlabelled"
        accepted.append(row)

    combined = base + accepted
    temporary = output_path.with_suffix(output_path.suffix + ".tmp")
    temporary.parent.mkdir(parents=True, exist_ok=True)
    temporary.write_text(
        "".join(json.dumps(row, sort_keys=True, allow_nan=False) + "\n" for row in combined),
        encoding="utf-8",
    )
    temporary.replace(output_path)
    report = {
        "base_records": len(base),
        "shared_pool_records": len(accepted),
        "combined_records": len(combined),
        "shared_records_by_split": dict(sorted(Counter(r["split"] for r in accepted).items())),
        "shared_records_by_license": dict(sorted(Counter(r["provenance"]["license"] for r in accepted).items())),
        "shared_records_with_native_heuristic": sum("heuristic" in r for r in accepted),
        "shared_bass_labels_created": 0,
        "shared_gold_labels_created": 0,
        "shared_records_used_for_bass_training": 0,
        "shared_records_available_to_semantic_pu_training": sum(r["split"] == "train" for r in accepted),
        "validation_test_shared_rows_remain_unlabelled": all(
            r["targets"].get("bass_character") is None
            and not any(r["targets"].get(task) for task in ("genre", "mood", "instrumentation"))
            for r in accepted if r["split"] in {"validation", "test"}
        ),
        "split_leakage": False,
        "license_allowlist_enforced": True,
        "native_heuristic_is_not_independent_evidence": True,
        "note": "Shared rows are unlabelled PU examples only; bass training and all evaluation require existing eligible targets.",
        "output_sha256": hashlib.sha256(output_path.read_bytes()).hexdigest(),
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("shared_pool", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(integrate(args.base, args.shared_pool, args.output, args.report),
                         indent=2, sort_keys=True))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

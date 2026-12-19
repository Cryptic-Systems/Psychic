#!/usr/bin/env python3
"""Bridge Uncommon Ear's verified feature batch into Psychic's silver corpus schema.

No labels are promoted to gold. Acquisition-time artist splits are preserved
verbatim so records cannot drift between train/validation/test during export.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

try:
    from metadata_weak_supervision import infer_bass, semantic_targets
except ModuleNotFoundError:
    from tools.model_training.metadata_weak_supervision import infer_bass, semantic_targets


def build(features_path: Path, metadata_path: Path, output_path: Path,
          report_path: Path) -> dict:
    feature_doc = json.loads(features_path.read_text(encoding="utf-8"))
    feature_rows = feature_doc.get("records", [])
    metadata_rows = {}
    for line_no, raw in enumerate(metadata_path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        row = json.loads(raw)
        track_id = str(row.get("track_id") or "")
        if not track_id or track_id in metadata_rows:
            raise ValueError(f"metadata line {line_no}: missing or duplicate track_id")
        metadata_rows[track_id] = row

    output, rejected = [], Counter()
    splits_by_artist = {}
    for item in feature_rows:
        track_id = str(item.get("track_id") or "")
        meta = metadata_rows.get(track_id)
        if not meta:
            rejected["missing_metadata"] += 1
            continue
        provenance = item.get("provenance") or {}
        if (provenance.get("license") != "CC0-1.0"
                or provenance.get("license_status") != "verified"
                or provenance.get("license_url") != "https://creativecommons.org/publicdomain/zero/1.0/"):
            rejected["license_not_individually_verified_cc0"] += 1
            continue
        values = item.get("features")
        if (not isinstance(values, list) or len(values) != 19
                or any(isinstance(x, bool) or not isinstance(x, (int, float))
                       or not math.isfinite(x) or not 0 <= x <= 1 for x in values)):
            rejected["invalid_feature_vector"] += 1
            continue
        split = item.get("split")
        if split not in {"train", "validation", "test"}:
            raise ValueError(f"{track_id}: acquisition split is missing or invalid")
        artist = str(item.get("artist") or meta.get("artist") or "").strip()
        if not artist:
            raise ValueError(f"{track_id}: creator identity missing")
        split_group = str(item.get("split_group_id") or "")
        if not split_group:
            split_group = "artist:" + hashlib.sha256(artist.casefold().encode()).hexdigest()[:20]
        prior = splits_by_artist.setdefault(artist.casefold(), split)
        if prior != split:
            raise ValueError(f"artist split leakage for {artist!r}")

        tags = meta.get("tags") if isinstance(meta.get("tags"), list) else []
        genres = meta.get("genre_tags") if isinstance(meta.get("genre_tags"), list) else []
        description = str(meta.get("description") or "")
        explicit_text = " ".join([description, *(str(x) for x in tags), *(str(x) for x in genres)])
        explicit_label, explicit_conf, evidence = infer_bass(explicit_text)
        heuristic = item.get("heuristic") or {}
        heuristic_label = heuristic.get("label")
        heuristic_conf = heuristic.get("confidence", 0.0)
        if explicit_label:
            bass = {"label": explicit_label, "tier": "silver",
                    "confidence": explicit_conf, "source": "explicit_metadata_rule",
                    "evidence": evidence}
        elif heuristic_label in {"deep_sub_dominant", "upper_bass_dominant",
                                  "transient_weighted", "broad_or_balanced"}:
            bass = {"label": heuristic_label, "tier": "silver",
                    "confidence": max(0.0, min(1.0, float(heuristic_conf))),
                    "source": "autonomous_dsp_heuristic", "evidence": []}
        else:
            bass = None

        semantics = semantic_targets([str(x) for x in tags],
                                     [str(x) for x in genres], description)
        row = {
            "record_id": track_id,
            "track_group_id": track_id,
            "split_group_id": split_group,
            "split": split,
            "feature_schema_version": 1,
            "features": values,
            "heuristic": heuristic,
            "targets": {"bass_character": bass, **semantics},
            "provenance": {
                "source": "Uncommon Ear",
                "track_id": track_id,
                "artist": artist,
                "title": str(item.get("title") or meta.get("title") or ""),
                "original_page": str(provenance.get("catalog_page") or ""),
                "preview_url": str(meta.get("preview_url") or ""),
                "source_page": str(provenance.get("source_page") or ""),
                "license": "CC0-1.0",
                "license_name": str(provenance.get("license_name") or "CC0 1.0 Universal"),
                "license_status": "verified",
                "license_url": provenance["license_url"],
                "commercial_use": True,
                "attribution_required": False,
                "share_alike": False,
                "license_source_url": str(provenance.get("source_page") or ""),
                "attribution": str(meta.get("attribution") or provenance.get("credit_line") or ""),
                "audio_sha256": item.get("audio_sha256"),
            },
        }
        output.append(row)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("".join(json.dumps(x, sort_keys=True, allow_nan=False) + "\n"
                                   for x in output), encoding="utf-8")
    counts = Counter()
    for row in output:
        target = row["targets"].get("bass_character")
        if target:
            counts[f'{target["tier"]}:{target["source"]}:{target["label"]}'] += 1
    report = {
        "schema_version": 1,
        "source": "Uncommon Ear",
        "records_written": len(output),
        "rejected": dict(sorted(rejected.items())),
        "bass_silver_counts": dict(sorted(counts.items())),
        "split_counts": {name: sum(x["split"] == name for x in output)
                         for name in ("train", "validation", "test")},
        "artist_split_leakage": False,
        "gold_labels_created": 0,
        "silver_is_not_ground_truth": True,
        "deployment": "not_deployable_experimental_corpus",
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = build(args.features, args.metadata, args.output, args.report)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

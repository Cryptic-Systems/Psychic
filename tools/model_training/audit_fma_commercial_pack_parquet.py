#!/usr/bin/env python3
"""Full metadata-only FMA audit using pinned Parquet shards and projection pushdown.

Only six metadata columns are selected. The audio column is never selected,
materialized, decoded, or written. Uses DuckDB httpfs so remote Parquet reads
can use HTTP range requests rather than downloading whole shard files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import duckdb

from audit_fma_commercial_pack import (
    DATASET, EXPECTED_ROWS, audit_rows,
)

REVISION = "4fad7a587e80adca671184bd017d1d6ae8ea9a1d"
COLUMNS = ("title", "url", "artist", "album_title", "license", "copyright")
SHARDS = 13
BASE = f"https://huggingface.co/datasets/{DATASET}/resolve/{REVISION}/data"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    con = duckdb.connect(":memory:")
    try:
        con.execute("INSTALL httpfs")
        con.execute("LOAD httpfs")
        con.execute("SET enable_progress_bar = false")
        items = []
        shard_reports = []
        row_offset = 0
        for shard_index in range(SHARDS):
            filename = f"train-{shard_index:05d}-of-{SHARDS:05d}.parquet"
            url = f"{BASE}/{filename}"
            # Selecting named columns is intentional projection pushdown.
            # Do not add audio here or use SELECT *.
            query = (
                "SELECT title, url, artist, album_title, license, copyright "
                "FROM read_parquet(?)"
            )
            cursor = con.execute(query, [url])
            shard_rows = 0
            while True:
                batch = cursor.fetchmany(256)
                if not batch:
                    break
                for values in batch:
                    row = dict(zip(COLUMNS, values))
                    items.append({"row_idx": row_offset + shard_rows, "row": row})
                    shard_rows += 1
            shard_reports.append({
                "file": filename,
                "rows": shard_rows,
                "columns_projected": list(COLUMNS),
                "audio_column_projected": False,
            })
            row_offset += shard_rows
            print(json.dumps({"shard": filename, "rows": shard_rows}), flush=True)

        if row_offset != EXPECTED_ROWS:
            raise ValueError(
                f"full manifest row count mismatch: expected {EXPECTED_ROWS}, got {row_offset}"
            )
        candidates, quarantine, counts = audit_rows(items, REVISION)
        args.output_dir.mkdir(parents=True, exist_ok=True)

        def write_jsonl(path: Path, values: list[dict]) -> None:
            path.write_text(
                "".join(json.dumps(x, sort_keys=True, ensure_ascii=False) + "\n" for x in values),
                encoding="utf-8",
            )

        eligible_path = args.output_dir / "eligible_candidates.jsonl"
        write_jsonl(eligible_path, candidates)
        write_jsonl(args.output_dir / "quarantine.jsonl", quarantine)
        report = {
            "schema_version": 2,
            "dataset": DATASET,
            "config": "default",
            "split": "train",
            "dataset_revision": REVISION,
            "expected_rows": EXPECTED_ROWS,
            "audited_rows": row_offset,
            "shards": shard_reports,
            "projected_columns": list(COLUMNS),
            "audio_column_projected": False,
            "transport": "DuckDB httpfs remote Parquet reader; HTTP range access expected",
            **counts,
            "dataset_level_license_used_for_audio_eligibility": False,
            "audio_downloaded": False,
            "bass_labels_created": 0,
            "weak_sources_created": 0,
            "license_policy": ["CC-BY-4.0", "CC0-1.0"],
            "copyright_policy": "Any non-empty copyright field is quarantined for manual reconciliation.",
            "source_audio_sample_rate_hz": 16000,
            "candidate_manifest_sha256": hashlib.sha256(eligible_path.read_bytes()).hexdigest(),
            "limitations": [
                "Metadata-only audit; audio was not selected, decoded, or written.",
                "A blank copyright field is a conservative filter, not a legal opinion.",
                "Artist grouping prevents same-artist split leakage but does not establish identity correctness.",
                "No candidate is promoted to a Bass label or training example by this audit.",
            ],
        }
        (args.output_dir / "audit_report.json").write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())

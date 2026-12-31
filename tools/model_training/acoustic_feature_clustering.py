#!/usr/bin/env python3
"""Discover reproducible acoustic feature groups without creating Bass labels.

The scaler and centroids are fitted on TRAIN rows only. Validation/test rows
are assigned to those frozen centroids and never influence the fit. Cluster IDs
are arbitrary diagnostics, not semantic classes, labels, or ground truth.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter
from pathlib import Path


def read_rows(path: Path) -> list[dict]:
    rows = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        row = json.loads(raw)
        if not isinstance(row, dict):
            raise ValueError(f"{path}:{line_no}: expected JSON object")
        rows.append(row)
    if not rows:
        raise ValueError("input corpus is empty")
    return rows


def squared_distance(a: list[float], b: list[float]) -> float:
    return sum((x - y) ** 2 for x, y in zip(a, b))


def fit_scaler(rows: list[dict], feature_count: int) -> tuple[list[float], list[float]]:
    columns = [[float(row["features"][i]) for row in rows] for i in range(feature_count)]
    means = [sum(col) / len(col) for col in columns]
    scales = []
    for col, mean in zip(columns, means):
        variance = sum((x - mean) ** 2 for x in col) / len(col)
        scales.append(math.sqrt(variance) or 1.0)
    return means, scales


def vector(row: dict, means: list[float], scales: list[float]) -> list[float]:
    return [(float(x) - mean) / scale
            for x, mean, scale in zip(row["features"], means, scales)]


def fit_kmeans(vectors: list[list[float]], row_ids: list[str],
               clusters: int, max_iterations: int) -> list[list[float]]:
    if clusters < 1 or clusters > len(vectors):
        raise ValueError("clusters must be between 1 and the number of training rows")
    # Deterministic farthest-first initialization, tie-broken by record ID.
    first = min(range(len(row_ids)), key=lambda i: row_ids[i])
    centers = [vectors[first][:]]
    while len(centers) < clusters:
        candidates = [
            (min(squared_distance(v, c) for c in centers), row_ids[i], i)
            for i, v in enumerate(vectors)
            if all(v != center for center in centers)
        ]
        if not candidates:
            raise ValueError("training data has fewer distinct feature vectors than clusters")
        _, _, chosen = max(candidates, key=lambda item: (item[0], item[1]))
        centers.append(vectors[chosen][:])

    for _ in range(max_iterations):
        assignments = [min(range(clusters),
                           key=lambda c: (squared_distance(v, centers[c]), c))
                       for v in vectors]
        updated = []
        for cluster_id in range(clusters):
            members = [v for v, a in zip(vectors, assignments) if a == cluster_id]
            if not members:
                # Keep an empty centre stable; report it rather than inventing members.
                updated.append(centers[cluster_id])
            else:
                updated.append([
                    sum(v[d] for v in members) / len(members)
                    for d in range(len(vectors[0]))
                ])
        if all(squared_distance(a, b) < 1e-18 for a, b in zip(centers, updated)):
            centers = updated
            break
        centers = updated
    return centers


def cluster_corpus(input_path: Path, output_path: Path, report_path: Path,
                   clusters: int = 4, max_iterations: int = 100) -> dict:
    rows = read_rows(input_path)
    ids = [row.get("record_id") for row in rows]
    if any(not isinstance(x, str) or not x for x in ids) or len(set(ids)) != len(ids):
        raise ValueError("record_id values must be non-empty and unique")
    schemas = {row.get("feature_schema_version", 1) for row in rows}
    if len(schemas) != 1 or next(iter(schemas)) not in (1, 2):
        raise ValueError("corpus must use one supported feature schema")
    schema = next(iter(schemas))
    feature_count = 19 if schema == 1 else 23
    for row in rows:
        if row.get("feature_schema_version", 1) != schema:
            raise ValueError("mixed feature schemas are not supported")
        features = row.get("features")
        if not isinstance(features, list) or len(features) != feature_count:
            raise ValueError(f"{row['record_id']}: expected {feature_count} features")
        if any(not isinstance(x, (int, float)) or not math.isfinite(x) for x in features):
            raise ValueError(f"{row['record_id']}: features must be finite numbers")
        if row.get("split") not in {"train", "validation", "test"}:
            raise ValueError(f"{row['record_id']}: invalid split")
        if not isinstance(row.get("split_group_id"), str) or not row["split_group_id"]:
            raise ValueError(f"{row['record_id']}: missing split_group_id")

    group_splits: dict[str, str] = {}
    for row in rows:
        group = row["split_group_id"]
        split = row["split"]
        if group in group_splits and group_splits[group] != split:
            raise ValueError(f"split-group leakage detected: {group}")
        group_splits[group] = split

    train = [row for row in rows if row["split"] == "train"]
    if len(train) < clusters:
        raise ValueError("not enough train rows to fit requested cluster count")
    means, scales = fit_scaler(train, feature_count)
    train_vectors = [vector(row, means, scales) for row in train]
    centers = fit_kmeans(train_vectors, [row["record_id"] for row in train],
                         clusters, max_iterations)

    output_rows = []
    split_counts = {s: Counter() for s in ("train", "validation", "test")}
    distances = []
    for row in rows:
        v = vector(row, means, scales)
        ranked = sorted((squared_distance(v, center), i)
                        for i, center in enumerate(centers))
        distance, cluster_id = ranked[0]
        output = dict(row)
        output["acoustic_cluster"] = {
            "id": cluster_id,
            "squared_distance_to_train_centroid": round(distance, 8),
            "fit_split": "train",
            "method": "standardized_euclidean_kmeans_v1",
        }
        # Explicitly preserve all label fields unchanged.
        output_rows.append(output)
        split_counts[row["split"]][str(cluster_id)] += 1
        if row["split"] == "train":
            distances.append(distance)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        "".join(json.dumps(row, sort_keys=True, allow_nan=False) + "\n"
                for row in output_rows), encoding="utf-8")
    report = {
        "method": "standardized_euclidean_kmeans_v1",
        "feature_schema_version": schema,
        "feature_count": feature_count,
        "clusters_requested": clusters,
        "train_rows_fit": len(train),
        "rows_assigned": len(rows),
        "scaler_fit_split": "train_only",
        "centroids_fit_split": "train_only",
        "validation_test_used_for_fit": False,
        "split_group_leakage": False,
        "cluster_counts_by_split": {
            split: dict(sorted(counts.items())) for split, counts in split_counts.items()
        },
        "train_mean_squared_distance": (
            round(sum(distances) / len(distances), 8) if distances else None
        ),
        "cluster_ids_are_semantic_labels": False,
        "bass_labels_created": 0,
        "weak_sources_created": 0,
        "existing_targets_preserved": True,
        "limitations": [
            "Clusters are arbitrary partitions of this feature representation, not Bass-character classes.",
            "K-means imposes spherical Euclidean clusters and may not match perceptual structure.",
            "No accuracy or semantic interpretation is claimed without independent evaluation."
        ],
        "input_sha256": hashlib.sha256(input_path.read_bytes()).hexdigest(),
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--clusters", type=int, default=4)
    parser.add_argument("--max-iterations", type=int, default=100)
    args = parser.parse_args()
    try:
        report = cluster_corpus(args.input, args.output, args.report,
                                args.clusters, args.max_iterations)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

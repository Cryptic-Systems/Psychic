#!/usr/bin/env python3
"""Train isolated confidence-weighted experimental heads from Psychic silver exports.

Bass-character optimization uses train-split gold and eligible gold-free weak
labels with confidence weights. Bass validation/test metrics use gold targets only.
Genre, mood, and instrumentation are independent one-vs-rest heads trained
from their own train-split metadata targets. Their metadata-derived targets
are never presented as audio-ground-truth evaluation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

FEATURE_COUNTS = {1: 19, 2: 23}
TASKS = ("genre", "mood", "instrumentation")
BASS_REQUIRED_LABELS = ("broad_or_balanced", "deep_sub_dominant",
                        "upper_bass_dominant", "transient_weighted")


def load_rows(path: Path) -> list[dict]:
    rows = []
    observed_versions = set()
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        try:
            row = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {line_no}: invalid JSON: {exc.msg}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"line {line_no}: expected object")
        schema_version = row.get("feature_schema_version", 1)
        if schema_version not in FEATURE_COUNTS:
            raise ValueError(f"line {line_no}: unsupported feature schema version")
        observed_versions.add(schema_version)
        feature_count = FEATURE_COUNTS[schema_version]
        features = row.get("features")
        if (not isinstance(features, list) or len(features) != feature_count
                or any(isinstance(x, bool) or not isinstance(x, (int, float))
                       or not math.isfinite(x) or not 0 <= x <= 1 for x in features)):
            raise ValueError(f"line {line_no}: expected {feature_count} finite normalized features")
        if row.get("split") not in {"train", "validation", "test"}:
            raise ValueError(f"line {line_no}: invalid split")
        if not isinstance(row.get("provenance"), dict):
            raise ValueError(f"line {line_no}: provenance is required")
        if row["provenance"].get("license") not in {"CC0-1.0", "CC-BY-4.0"}:
            raise ValueError(f"line {line_no}: unapproved training license")
        rows.append(row)
    if not rows:
        raise ValueError("dataset contains no records")
    if len(observed_versions) != 1:
        raise ValueError("dataset must use one feature schema version")
    groups = {}
    tracks = {}
    for row in rows:
        group = row.get("split_group_id") or row.get("track_group_id")
        track = row.get("track_group_id")
        if not isinstance(group, str) or not group or not isinstance(track, str) or not track:
            raise ValueError("track_group_id and split_group_id must be non-empty strings")
        for key, mapping in (("split group", groups), ("track", tracks)):
            identity = group if key == "split group" else track
            prior = mapping.setdefault(identity, row["split"])
            if prior != row["split"]:
                raise ValueError(f"{key} {identity!r} leaks across splits")
    return rows


def sigmoid(value: float) -> float:
    if value >= 0:
        z = math.exp(-min(value, 60.0))
        return 1.0 / (1.0 + z)
    z = math.exp(max(value, -60.0))
    return z / (1.0 + z)


def softmax(values: list[float]) -> list[float]:
    peak = max(values)
    exp = [math.exp(max(-60.0, x - peak)) for x in values]
    total = sum(exp)
    return [x / total for x in exp]


def fit_softmax(rows: list[dict], labels: list[str], epochs: int, lr: float,
                l2: float, silver_weight: float,
                heuristic_silver_weight: float = 0.15) -> tuple[list[list[float]], list[float], dict]:
    feature_count = len(rows[0]["features"])
    weights = [[0.0] * feature_count for _ in labels]
    biases = [0.0] * len(labels)
    index = {label: i for i, label in enumerate(labels)}
    counts = Counter()
    source_detail_counts = Counter()
    total_weight = 0.0

    def sample_factor(target: dict) -> float:
        if target["tier"] != "silver":
            return 1.0
        if target.get("source") == "autonomous_dsp_heuristic":
            return heuristic_silver_weight
        return silver_weight

    for row in rows:
        target = row["targets"]["bass_character"]
        counts[target["tier"] + ":" + target["label"]] += 1
        source_detail_counts[
            target["tier"] + ":" + str(target.get("source") or "unspecified")
            + ":" + target["label"]
        ] += 1
        total_weight += max(0.0, min(1.0, float(target["confidence"]))) * sample_factor(target)
    if total_weight <= 0:
        raise ValueError("bass training has no positive-confidence examples")
    for _ in range(epochs):
        grad = [[0.0] * feature_count for _ in labels]
        bias_grad = [0.0] * len(labels)
        for row in rows:
            target = row["targets"]["bass_character"]
            y = index[target["label"]]
            conf = max(0.0, min(1.0, float(target["confidence"])))
            sample_weight = conf * sample_factor(target)
            probs = softmax([biases[c] + sum(a*b for a,b in zip(row["features"], weights[c]))
                             for c in range(len(labels))])
            for c in range(len(labels)):
                error = (probs[c] - (1.0 if c == y else 0.0)) * sample_weight
                bias_grad[c] += error
                for j, x in enumerate(row["features"]):
                    grad[c][j] += error * x
        for c in range(len(labels)):
            biases[c] -= lr * bias_grad[c] / total_weight
            for j in range(feature_count):
                weights[c][j] -= lr * (grad[c][j] / total_weight + l2 * weights[c][j])
    return weights, biases, {
        "weighted_examples": total_weight,
        "source_counts": dict(sorted(counts.items())),
        "source_detail_counts": dict(sorted(source_detail_counts.items())),
    }


def fit_binary(rows: list[dict], task: str, label: str, epochs: int,
               lr: float, l2: float, unlabeled_negative_weight: float) -> dict:
    # Metadata omissions are not reliable negatives. Use a deliberately small
    # positive-unlabeled penalty and record it in the artifact.
    feature_count = len(rows[0]["features"])
    weights = [0.0] * feature_count
    bias = 0.0
    task_confidence = max(
        (max(0.0, min(1.0, float((r["targets"].get(task) or {}).get("confidence", 0))))
         for r in rows), default=0.0)
    sample_weights = []
    for row in rows:
        target = row["targets"].get(task) or {}
        positive = label in target.get("labels", [])
        confidence = max(0.0, min(1.0, float(target.get("confidence", 0))))
        sample_weights.append(confidence if positive else unlabeled_negative_weight * task_confidence)
    total_weight = max(sum(sample_weights), 1e-12)
    for _ in range(epochs):
        grad = [0.0] * feature_count
        bias_grad = 0.0
        for row, sample_weight in zip(rows, sample_weights):
            target = row["targets"].get(task) or {}
            y = 1.0 if label in target.get("labels", []) else 0.0
            if sample_weight == 0:
                continue
            p = sigmoid(bias + sum(a*b for a,b in zip(row["features"], weights)))
            error = (p-y) * sample_weight
            bias_grad += error
            for j, x in enumerate(row["features"]):
                grad[j] += error*x
        bias -= lr * bias_grad / total_weight
        for j in range(feature_count):
            weights[j] -= lr * (grad[j] / total_weight + l2 * weights[j])
    return {"weights": weights, "bias": bias}


def bass_gold_metrics(rows: list[dict], labels: list[str],
                      weights: list[list[float]], biases: list[float]) -> dict:
    eligible = [r for r in rows
                if (r.get("targets", {}).get("bass_character") or {}).get("tier") == "gold"]
    if not eligible:
        return {"available": False, "reason": "no gold labels in this split"}
    matrix = [[0 for _ in labels] for _ in labels]
    index = {label: i for i, label in enumerate(labels)}
    for row in eligible:
        target = row["targets"]["bass_character"]["label"]
        if target not in index:
            continue
        logits = [biases[c] + sum(a*b for a,b in zip(row["features"], weights[c]))
                  for c in range(len(labels))]
        pred = labels[max(range(len(logits)), key=logits.__getitem__)]
        matrix[index[target]][index[pred]] += 1
    total = sum(sum(x) for x in matrix)
    per_class = {}
    f1s = []
    for i, label in enumerate(labels):
        tp = matrix[i][i]
        fp = sum(matrix[j][i] for j in range(len(labels)) if j != i)
        fn = sum(matrix[i][j] for j in range(len(labels)) if j != i)
        precision = tp/(tp+fp) if tp+fp else 0.0
        recall = tp/(tp+fn) if tp+fn else 0.0
        f1 = 2*precision*recall/(precision+recall) if precision+recall else 0.0
        per_class[label] = {"support": sum(matrix[i]), "precision": precision,
                            "recall": recall, "f1": f1}
        f1s.append(f1)
    return {"available": True, "examples": total,
            "accuracy": sum(matrix[i][i] for i in range(len(labels)))/total if total else 0.0,
            "macro_f1": sum(f1s)/len(f1s) if f1s else 0.0,
            "per_class": per_class, "confusion_matrix": matrix,
            "confusion_matrix_labels": labels}


def train(path: Path, output: Path, min_bass_per_class: int = 5,
          min_semantic_positives: int = 5, epochs: int = 300,
          learning_rate: float = 0.1, l2: float = 0.001,
          silver_weight: float = 0.5,
          heuristic_silver_weight: float = 0.15,
          unlabeled_negative_weight: float = 0.05,
          min_silver_confidence: float = 0.50) -> dict:
    rows = load_rows(path)
    feature_schema_version = rows[0].get("feature_schema_version", 1)
    feature_count = FEATURE_COUNTS[feature_schema_version]
    train_rows = [r for r in rows if r["split"] == "train"]
    val_rows = [r for r in rows if r["split"] == "validation"]
    test_rows = [r for r in rows if r["split"] == "test"]
    # Gold is authoritative. Silver is admitted only from explicit, audited
    # weak-supervision sources: consensus posterior, the native DSP heuristic
    # (distillation at a deliberately low weight), or explicit metadata rules.
    # Arbitrary/unattributed silver targets remain excluded.
    bass_candidates = []
    weak_label_rows = 0
    weak_source_counts = Counter()
    for row in train_rows:
        target = row.get("targets", {}).get("bass_character")
        if isinstance(target, dict) and target.get("tier") == "gold":
            if target.get("label") in BASS_REQUIRED_LABELS:
                bass_candidates.append(row)
            continue
        weak = row.get("bass_weak_supervision") or {}
        if (weak.get("training_eligible") and weak.get("prediction") in BASS_REQUIRED_LABELS
                and isinstance(weak.get("max_probability"), (int, float))):
            pseudo = dict(row)
            pseudo["targets"] = dict(row.get("targets") or {})
            pseudo["targets"]["bass_character"] = {
                "label": weak["prediction"], "tier": "silver",
                "confidence": float(weak["max_probability"]),
                "source": "gold_free_weak_supervision",
            }
            bass_candidates.append(pseudo)
            weak_label_rows += 1
            weak_source_counts["gold_free_weak_supervision"] += 1
            continue
        # Existing heuristic silver is an allowed weak label, not independent
        # corroboration. Require exact agreement with the recorded native
        # heuristic output and its original confidence gate.
        if (isinstance(target, dict) and target.get("tier") == "silver"
                and target.get("source") == "autonomous_dsp_heuristic"
                and target.get("label") in BASS_REQUIRED_LABELS):
            heuristic = row.get("heuristic") or {}
            try:
                target_confidence = float(target.get("confidence", 0.0))
                heuristic_confidence = float(heuristic.get("confidence", 0.0))
            except (TypeError, ValueError):
                continue
            if (heuristic.get("label") != target["label"]
                    or not math.isfinite(target_confidence)
                    or not math.isfinite(heuristic_confidence)
                    or target_confidence < 0.75 or heuristic_confidence < 0.75):
                continue
            bass_candidates.append(row)
            weak_label_rows += 1
            weak_source_counts["autonomous_dsp_heuristic"] += 1
            continue
        # Explicit metadata weak labels are admitted at the ordinary silver
        # weight; they remain metadata-derived, not audio-ground-truth labels.
        if (isinstance(target, dict) and target.get("tier") == "silver"
                and target.get("source") == "explicit_metadata_rule"
                and target.get("label") in BASS_REQUIRED_LABELS):
            try:
                confidence = float(target.get("confidence", 0.0))
            except (TypeError, ValueError):
                continue
            if math.isfinite(confidence) and confidence >= min_silver_confidence:
                bass_candidates.append(row)
                weak_label_rows += 1
                weak_source_counts["explicit_metadata_rule"] += 1
    bass_train = [r for r in bass_candidates
                  if r["targets"]["bass_character"].get("tier") == "gold"
                  or float(r["targets"]["bass_character"].get("confidence", 0)) >= min_silver_confidence]
    excluded_low_confidence_silver = sum(
        r["targets"]["bass_character"].get("tier") == "silver" for r in bass_candidates
    ) - sum(r["targets"]["bass_character"].get("tier") == "silver" for r in bass_train)
    bass_counts = Counter(r["targets"]["bass_character"]["label"] for r in bass_train)
    gold_bass_counts = Counter(
        r["targets"]["bass_character"]["label"] for r in train_rows
        if isinstance(r.get("targets", {}).get("bass_character"), dict)
        and r["targets"]["bass_character"].get("tier") == "gold"
        and r["targets"]["bass_character"].get("label") in BASS_REQUIRED_LABELS
    )
    bass_labels = list(BASS_REQUIRED_LABELS)
    missing = {label: bass_counts.get(label, 0)
               for label in BASS_REQUIRED_LABELS
               if bass_counts.get(label, 0) < min_bass_per_class}
    bass_artifact = None
    bass_status = "blocked_insufficient_class_support"
    if not missing:
        w, b, fit_info = fit_softmax(bass_train, bass_labels, epochs,
                                     learning_rate, l2, silver_weight,
                                     heuristic_silver_weight)
        bass_artifact = {"labels": bass_labels, "weights": w, "biases": b,
                         "fit": fit_info,
                         "validation_gold_metrics": bass_gold_metrics(val_rows, bass_labels, w, b),
                         "test_gold_metrics": bass_gold_metrics(test_rows, bass_labels, w, b)}
        bass_status = "trained_experimental"

    semantic_artifacts = {}
    semantic_counts = {}
    for task in TASKS:
        task_rows = [r for r in train_rows
                     if isinstance(r.get("targets", {}).get(task), dict)]
        counts = Counter(label for r in task_rows
                         for label in (r["targets"][task].get("labels") or []))
        semantic_counts[task] = dict(sorted(counts.items()))
        heads = {}
        for label, count in sorted(counts.items()):
            if count < min_semantic_positives:
                continue
            heads[label] = fit_binary(task_rows, task, label, epochs,
                                      learning_rate, l2, unlabeled_negative_weight)
        semantic_artifacts[task] = {
            "status": "trained_experimental" if heads else "blocked_insufficient_positive_support",
            "heads": heads,
            "training_positive_counts": dict(sorted(counts.items())),
            "evaluation": "not_reported: semantic targets are metadata-derived silver labels; no human-reviewed semantic holdout is present",
        }
    artifact = {
        "artifact_schema_version": 1,
        "feature_schema_version": feature_schema_version,
        "feature_count": feature_count,
        "model_type": "confidence_weighted_experimental_multitask_logistic",
        "dataset_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "training_config": {"epochs": epochs, "learning_rate": learning_rate,
                            "l2": l2, "silver_weight": silver_weight,
                            "heuristic_silver_weight": heuristic_silver_weight,
                            "semantic_unlabeled_negative_weight": unlabeled_negative_weight,
                            "semantic_supervision": "positive_unlabeled_with_low_weight_unlabeled_penalty",
                            "min_bass_per_class": min_bass_per_class,
                            "min_silver_confidence": min_silver_confidence,
                            "min_semantic_positives": min_semantic_positives},
        "bass_character": {
            "status": bass_status,
            "training_examples_by_class": dict(sorted(bass_counts.items())),
            "gold_training_examples_by_class": dict(sorted(gold_bass_counts.items())),
            "required_classes": list(BASS_REQUIRED_LABELS),
            "minimum_training_examples_per_class": min_bass_per_class,
            "gold_free_weak_label_examples": weak_label_rows,
            "weak_label_examples_by_source": dict(sorted(weak_source_counts.items())),
            "silver_examples_excluded_below_confidence": excluded_low_confidence_silver,
            "silver_admission_policy": "allowlisted_sources_only; native DSP silver requires label agreement and >=0.75 source confidence; consensus labels require two-family agreement; metadata labels remain silver",
            "classes_below_minimum": dict(sorted(missing.items())),
            "artifact": bass_artifact,
            "evaluation_policy": "validation and test metrics use gold-tier rows only; silver rows are train-only",
            "training_policy": "classifier is emitted when every required bass class has sufficient train-split gold or eligible silver weak labels; validation/test remain gold-only; silver never becomes gold; artifact remains experimental and non-deployable",
        },
        "semantic_tasks": semantic_artifacts,
        "semantic_training_positive_counts": semantic_counts,
        "split_counts": {name: sum(r["split"] == name for r in rows)
                         for name in ("train", "validation", "test")},
        "deployment": "not_deployable_experimental_artifact",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(artifact, indent=2, sort_keys=True) + "\n",
                      encoding="utf-8")
    return artifact


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--min-bass-per-class", type=int, default=5)
    parser.add_argument("--min-semantic-positives", type=int, default=5)
    parser.add_argument("--epochs", type=int, default=300)
    parser.add_argument("--learning-rate", type=float, default=0.1)
    parser.add_argument("--l2", type=float, default=0.001)
    parser.add_argument("--silver-weight", type=float, default=0.5)
    parser.add_argument("--heuristic-silver-weight", type=float, default=0.15)
    parser.add_argument("--unlabeled-negative-weight", type=float, default=0.05)
    parser.add_argument("--min-silver-confidence", type=float, default=0.50)
    args = parser.parse_args()
    if args.min_bass_per_class < 1 or args.min_semantic_positives < 1:
        parser.error("minimum support values must be positive")
    if not 1 <= args.epochs <= 10000:
        parser.error("--epochs must be in [1, 10000]")
    if not math.isfinite(args.learning_rate) or not 0 < args.learning_rate <= 5:
        parser.error("--learning-rate must be finite and in (0, 5]")
    if not math.isfinite(args.l2) or not 0 <= args.l2 <= 1:
        parser.error("--l2 must be finite and in [0, 1]")
    if not math.isfinite(args.silver_weight) or not 0 <= args.silver_weight <= 1:
        parser.error("--silver-weight must be finite and in [0, 1]")
    if not math.isfinite(args.heuristic_silver_weight) or not 0 <= args.heuristic_silver_weight <= 1:
        parser.error("--heuristic-silver-weight must be finite and in [0, 1]")
    if not math.isfinite(args.unlabeled_negative_weight) or not 0 <= args.unlabeled_negative_weight <= 1:
        parser.error("--unlabeled-negative-weight must be finite and in [0, 1]")
    if not math.isfinite(args.min_silver_confidence) or not 0 <= args.min_silver_confidence <= 1:
        parser.error("--min-silver-confidence must be finite and in [0, 1]")
    try:
        result = train(args.dataset, args.output, args.min_bass_per_class,
                       args.min_semantic_positives, args.epochs,
                       args.learning_rate, args.l2, args.silver_weight,
                       args.heuristic_silver_weight, args.unlabeled_negative_weight,
                       args.min_silver_confidence)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({
        "output": str(args.output),
        "bass_status": result["bass_character"]["status"],
        "semantic_status": {k: v["status"] for k, v in result["semantic_tasks"].items()},
        "split_counts": result["split_counts"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Train and evaluate a deterministic softmax baseline for bass-character labels.

Training uses only the train split. Validation selects the epoch. The held-out
test split is evaluated once after selection. No third-party ML dependency.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

from tools.model_training.validate_dataset import BASS_CHARACTER_LABELS, validate

MODEL_SCHEMA_VERSION = 2
FEATURE_COUNTS = {1: 19, 2: 23}


def softmax(logits: list[float]) -> list[float]:
    peak = max(logits)
    exps = [math.exp(max(-60.0, value - peak)) for value in logits]
    total = sum(exps)
    return [value / total for value in exps]


def metrics(rows: list[dict], labels: list[str],
            weights: list[list[float]], biases: list[float]) -> dict:
    index = {label: i for i, label in enumerate(labels)}
    matrix = [[0 for _ in labels] for _ in labels]
    correct = 0
    for row in rows:
        actual = index[row["labels"]["bass_character"]]
        predicted, _ = predict(row["features"], weights, biases)
        matrix[actual][predicted] += 1
        correct += int(actual == predicted)
    per_class = {}
    f1_values = []
    for i, label in enumerate(labels):
        tp = matrix[i][i]
        fp = sum(matrix[r][i] for r in range(len(labels)) if r != i)
        fn = sum(matrix[i][c] for c in range(len(labels)) if c != i)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = (2.0 * precision * recall / (precision + recall)
              if precision + recall else 0.0)
        per_class[label] = {
            "support": sum(matrix[i]),
            "precision": precision,
            "recall": recall,
            "f1": f1,
        }
        f1_values.append(f1)
    recalls = [per_class[label]["recall"] for label in labels]
    return {
        "examples": len(rows),
        "accuracy": correct / len(rows) if rows else 0.0,
        "balanced_accuracy": sum(recalls) / len(recalls) if recalls else 0.0,
        "macro_f1": sum(f1_values) / len(f1_values) if f1_values else 0.0,
        "per_class": per_class,
        "confusion_matrix": matrix,
        "confusion_matrix_labels": labels,
    }



def logits_for(features, weights, biases):
    return [biases[c] + sum(x * w for x, w in zip(features, weights[c]))
            for c in range(len(weights))]


def predict(features, weights, biases, temperature=1.0):
    probabilities = softmax([v / temperature for v in logits_for(features, weights, biases)])
    best = max(range(len(probabilities)), key=probabilities.__getitem__)
    return best, probabilities


def fit_temperature(rows, labels, weights, biases):
    index = {label: i for i, label in enumerate(labels)}
    def nll(temp):
        total = 0.0
        for row in rows:
            _, probs = predict(row["features"], weights, biases, temp)
            total -= math.log(max(1e-12, probs[index[row["labels"]["bass_character"]]]))
        return total / len(rows)
    return min((0.5 + i * 0.05 for i in range(51)), key=lambda t: (nll(t), t))


def _prediction(row, labels, weights, biases, temperature):
    index, probs = predict(row["features"], weights, biases, temperature)
    return labels[index], probs[index]


def fit_confidence_policy(rows, labels, weights, biases, temperature,
                          target_precision=0.80):
    scores = sorted({_prediction(r, labels, weights, biases, temperature)[1] for r in rows})
    min_accepted = min(len(rows), max(3, math.ceil(0.20 * len(rows))))
    global_floor = 1.000001
    for floor in scores:
        chosen = [r for r in rows if _prediction(r, labels, weights, biases, temperature)[1] >= floor]
        if len(chosen) >= min_accepted:
            correct = sum(_prediction(r, labels, weights, biases, temperature)[0] ==
                          r["labels"]["bass_character"] for r in chosen)
            if correct / len(chosen) >= target_precision:
                global_floor = floor
                break
    per_class = {}
    min_support = max(3, min(10, math.ceil(0.10 * len(rows))))
    for label in labels:
        class_scores = sorted({_prediction(r, labels, weights, biases, temperature)[1]
                               for r in rows
                               if _prediction(r, labels, weights, biases, temperature)[0] == label})
        selected_floor = None
        for floor in class_scores:
            chosen = [r for r in rows
                      if _prediction(r, labels, weights, biases, temperature)[0] == label
                      and _prediction(r, labels, weights, biases, temperature)[1] >= floor]
            if len(chosen) >= min_support and sum(
                r["labels"]["bass_character"] == label for r in chosen
            ) / len(chosen) >= target_precision:
                selected_floor = floor
                break
        per_class[label] = max(global_floor, selected_floor) if selected_floor is not None else global_floor
    return {"global_minimum_probability": global_floor,
            "per_class_minimum_probability": per_class,
            "target_validation_precision": target_precision,
            "minimum_validation_accepted": min_accepted,
            "selection_split": "validation"}


def selective_metrics(rows, labels, weights, biases, temperature, policy):
    accepted = []
    by_class = {label: {"predicted": 0, "accepted": 0} for label in labels}
    for row in rows:
        pred, confidence = _prediction(row, labels, weights, biases, temperature)
        by_class[pred]["predicted"] += 1
        floor = policy["per_class_minimum_probability"].get(
            pred, policy["global_minimum_probability"])
        if confidence >= floor:
            accepted.append((row, pred))
            by_class[pred]["accepted"] += 1
    correct = sum(pred == row["labels"]["bass_character"] for row, pred in accepted)
    f1s = []
    for label in labels:
        tp = sum(pred == label and row["labels"]["bass_character"] == label for row, pred in accepted)
        fp = sum(pred == label and row["labels"]["bass_character"] != label for row, pred in accepted)
        fn = sum(pred != label and row["labels"]["bass_character"] == label for row, pred in accepted)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(2 * precision * recall / (precision + recall) if precision + recall else 0.0)
    return {"examples": len(rows), "accepted": len(accepted),
            "rejected": len(rows) - len(accepted),
            "coverage": len(accepted) / len(rows) if rows else 0.0,
            "selective_accuracy": correct / len(accepted) if accepted else 0.0,
            "selective_macro_f1": sum(f1s) / len(f1s) if f1s else 0.0,
            "per_predicted_class": by_class}


def heuristic_metrics(rows):
    labels = sorted(BASS_CHARACTER_LABELS)
    usable = [r for r in rows if isinstance(r.get("heuristic"), dict)
              and r["heuristic"].get("label") in BASS_CHARACTER_LABELS]
    if not usable:
        return {"available": False, "reason": "native heuristic labels absent"}
    matrix = [[0 for _ in labels] for _ in labels]
    for row in usable:
        matrix[labels.index(row["labels"]["bass_character"])][labels.index(row["heuristic"]["label"])] += 1
    f1s, recalls = [], []
    per_class = {}
    for i, label in enumerate(labels):
        tp = matrix[i][i]
        fp = sum(matrix[r][i] for r in range(len(labels)) if r != i)
        fn = sum(matrix[i][c] for c in range(len(labels)) if c != i)
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        f = 2*p*r/(p+r) if p+r else 0.0
        per_class[label] = {"precision": p, "recall": r, "f1": f, "support": sum(matrix[i])}
        f1s.append(f); recalls.append(r)
    return {"available": True, "examples": len(usable),
            "accuracy": sum(matrix[i][i] for i in range(len(labels))) / len(usable),
            "balanced_accuracy": sum(recalls) / len(recalls),
            "macro_f1": sum(f1s) / len(f1s), "per_class": per_class,
            "confusion_matrix": matrix, "confusion_matrix_labels": labels}


def train_epoch(rows: list[dict], labels: list[str], weights: list[list[float]],
                biases: list[float], learning_rate: float,
                l2: float, feature_count: int,
                class_weights: dict[str, float] | None = None) -> None:
    class_count = len(labels)
    gradients = [[0.0] * feature_count for _ in labels]
    bias_gradients = [0.0] * class_count
    index = {label: i for i, label in enumerate(labels)}
    total_sample_weight = 0.0
    for row in rows:
        x = row["features"]
        target = index[row["labels"]["bass_character"]]
        sample_weight = (class_weights or {}).get(row["labels"]["bass_character"], 1.0)
        total_sample_weight += sample_weight
        probabilities = softmax([
            biases[c] + sum(x[k] * weights[c][k] for k in range(feature_count))
            for c in range(class_count)
        ])
        for c in range(class_count):
            error = (probabilities[c] - (1.0 if c == target else 0.0)) * sample_weight
            bias_gradients[c] += error
            for k in range(feature_count):
                gradients[c][k] += error * x[k]
    scale = 1.0 / total_sample_weight
    for c in range(class_count):
        biases[c] -= learning_rate * bias_gradients[c] * scale
        for k in range(feature_count):
            gradient = gradients[c][k] * scale + l2 * weights[c][k]
            weights[c][k] -= learning_rate * gradient


def load_rows(path: Path) -> list[dict]:
    rows = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        if raw.strip() and not raw.lstrip().startswith("#"):
            rows.append(json.loads(raw))
    return rows


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def train(dataset: Path, output: Path, epochs: int = 500,
          learning_rate: float = 0.25, l2: float = 0.001,
          min_train_per_class: int = 5) -> dict:
    errors, _ = validate(dataset, require_all_splits=True)
    if errors:
        raise ValueError("dataset validation failed: " + "; ".join(errors))
    rows = load_rows(dataset)
    versions = {row.get("feature_schema_version") for row in rows}
    if len(versions) != 1 or next(iter(versions)) not in FEATURE_COUNTS:
        raise ValueError("baseline trainer requires one supported feature schema (v1 or v2)")
    feature_schema_version = next(iter(versions))
    feature_count = FEATURE_COUNTS[feature_schema_version]
    if any(not isinstance(row.get("features"), list) or
           len(row["features"]) != feature_count for row in rows):
        raise ValueError(f"schema-v{feature_schema_version} rows must contain {feature_count} features")
    train_rows = [r for r in rows if r["split"] == "train"]
    validation_rows = [r for r in rows if r["split"] == "validation"]
    test_rows = [r for r in rows if r["split"] == "test"]
    counts = Counter(r["labels"]["bass_character"] for r in train_rows)
    labels = sorted(counts)
    if len(labels) < 2:
        raise ValueError("at least two bass-character classes are required")
    unknown = (set(r["labels"]["bass_character"] for r in rows) - set(labels))
    if unknown:
        raise ValueError(f"evaluation contains classes absent from training: {sorted(unknown)}")
    low = {label: count for label, count in counts.items()
           if count < min_train_per_class}
    if low:
        raise ValueError(
            f"insufficient training examples per class (minimum "
            f"{min_train_per_class}): {low}"
        )
    for split_name, split_rows in (("validation", validation_rows), ("test", test_rows)):
        split_counts = Counter(r["labels"]["bass_character"] for r in split_rows)
        missing = [label for label in labels if split_counts[label] == 0]
        if missing:
            raise ValueError(f"{split_name} split missing classes: {missing}")

    # Inverse-frequency weighting gives each class equal aggregate influence.
    # The mean sample weight is normalized to one for stable learning-rate semantics.
    total_train = sum(counts.values())
    class_weights = {
        label: total_train / (len(labels) * counts[label]) for label in labels
    }
    weights = [[0.0] * feature_count for _ in labels]
    biases = [0.0] * len(labels)
    best_f1 = -1.0
    best_validation_balanced_accuracy = 0.0
    best_epoch = 0
    best_weights = [row[:] for row in weights]
    best_biases = biases[:]
    for epoch in range(1, epochs + 1):
        train_epoch(train_rows, labels, weights, biases, learning_rate, l2,
                    feature_count, class_weights)
        validation = metrics(validation_rows, labels, weights, biases)
        score = validation["macro_f1"]
        if score > best_f1:
            best_f1 = score
            best_validation_balanced_accuracy = validation["balanced_accuracy"]
            best_epoch = epoch
            best_weights = [row[:] for row in weights]
            best_biases = biases[:]

    # Calibration and confidence thresholds are fitted on validation only.
    temperature = fit_temperature(validation_rows, labels, best_weights, best_biases)
    confidence_policy = fit_confidence_policy(
        validation_rows, labels, best_weights, best_biases, temperature)
    validation_selective = selective_metrics(
        validation_rows, labels, best_weights, best_biases, temperature, confidence_policy)
    # The held-out test split is evaluation-only.
    test_metrics = metrics(test_rows, labels, best_weights, best_biases)
    test_selective = selective_metrics(
        test_rows, labels, best_weights, best_biases, temperature, confidence_policy)
    test_heuristic = heuristic_metrics(test_rows)
    artifact = {
        "model_schema_version": MODEL_SCHEMA_VERSION,
        "feature_schema_version": feature_schema_version,
        "feature_count": feature_count,
        "task": "bass_character",
        "labels": labels,
        "model_type": "multinomial_logistic_regression",
        "training": {
            "epochs_requested": epochs,
            "selected_epoch": best_epoch,
            "learning_rate": learning_rate,
            "l2": l2,
            "train_examples": len(train_rows),
            "class_counts": dict(sorted(counts.items())),
            "class_weights": dict(sorted(class_weights.items())),
            "imbalance_strategy": "inverse_frequency_normalized_per_example_weighting",
            "validation_examples": len(validation_rows),
            "test_examples": len(test_rows),
            "dataset_sha256": _sha256_file(dataset),
        },
        "weights": best_weights,
        "biases": best_biases,
        "validation_macro_f1_at_selected_epoch": best_f1,
        "validation_balanced_accuracy_at_selected_epoch": best_validation_balanced_accuracy,
        "held_out_test_metrics": test_metrics,
        "calibration": {
            "method": "validation_temperature_scaling_grid_search",
            "temperature": temperature,
            "selection_split": "validation",
        },
        "confidence_policy": confidence_policy,
        "validation_selective_metrics": validation_selective,
        "held_out_test_selective_metrics": test_selective,
        "held_out_test_heuristic_metrics": test_heuristic,
        "evaluation_note": "Calibration and abstention thresholds are fitted on validation only; test is evaluation-only.",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(artifact, indent=2, sort_keys=True) + "\n",
                      encoding="utf-8")
    return artifact


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=500)
    parser.add_argument("--learning-rate", type=float, default=0.25)
    parser.add_argument("--l2", type=float, default=0.001)
    parser.add_argument("--min-train-per-class", type=int, default=5)
    args = parser.parse_args()
    if args.epochs < 1 or args.epochs > 10000:
        parser.error("--epochs must be in [1, 10000]")
    if not math.isfinite(args.learning_rate) or not 0.0 < args.learning_rate <= 5.0:
        parser.error("--learning-rate must be finite and in (0, 5]")
    if not math.isfinite(args.l2) or not 0.0 <= args.l2 <= 1.0:
        parser.error("--l2 must be finite and in [0, 1]")
    if args.min_train_per_class < 1:
        parser.error("--min-train-per-class must be positive")
    try:
        artifact = train(args.dataset, args.output, args.epochs,
                         args.learning_rate, args.l2, args.min_train_per_class)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({
        "output": str(args.output),
        "selected_epoch": artifact["training"]["selected_epoch"],
        "validation_macro_f1": artifact["validation_macro_f1_at_selected_epoch"],
        "validation_balanced_accuracy": artifact["validation_balanced_accuracy_at_selected_epoch"],
        "held_out_test_metrics": artifact["held_out_test_metrics"],
        "held_out_test_selective_metrics": artifact["held_out_test_selective_metrics"],
        "held_out_test_heuristic_metrics": artifact["held_out_test_heuristic_metrics"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

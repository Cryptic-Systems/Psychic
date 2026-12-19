#!/usr/bin/env python3
"""Build a portable, auditable Psychic learning-progress bundle.

Input is JSONL observations. Each row has record_id, track_id, observed_at,
model_version, dataset_version, predictions, and optional gold_labels,
training, evaluation, and provenance fields. Predictions are always exported
as silver unless explicitly accompanied by a human_reviewed gold label.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        try:
            row = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {line_no}: invalid JSON: {exc.msg}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"line {line_no}: expected a JSON object")
        for key in ("record_id", "track_id", "observed_at", "model_version", "dataset_version"):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError(f"line {line_no}: {key} must be a non-empty string")
        predictions = row.get("predictions")
        if not isinstance(predictions, dict):
            raise ValueError(f"line {line_no}: predictions must be an object")
        for task, prediction in predictions.items():
            if not isinstance(task, str) or not isinstance(prediction, dict):
                raise ValueError(f"line {line_no}: each prediction must be a task object")
            label = prediction.get("label")
            confidence = prediction.get("confidence")
            if not isinstance(label, str) or not label.strip():
                raise ValueError(f"line {line_no}: prediction {task} needs a label")
            if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
                raise ValueError(f"line {line_no}: prediction {task} confidence must be in [0, 1]")
            prediction.setdefault("source", "autonomous_dsp")
            prediction["tier"] = "silver"
        evaluation = row.get("evaluation")
        if evaluation is not None and (
            not isinstance(evaluation, dict) or evaluation.get("gold_only") is not True
        ):
            raise ValueError(f"line {line_no}: evaluation must explicitly declare gold_only=true")
        gold = row.get("gold_labels", [])
        if not isinstance(gold, list):
            raise ValueError(f"line {line_no}: gold_labels must be a list")
        for label in gold:
            if not isinstance(label, dict) or not isinstance(label.get("task"), str) or not isinstance(label.get("label"), str):
                raise ValueError(f"line {line_no}: each gold label needs task and label")
            if label.get("human_reviewed") is not True:
                raise ValueError(f"line {line_no}: gold labels must be explicitly human_reviewed")
            if not isinstance(label.get("reviewer_id"), str) or not label["reviewer_id"].strip():
                raise ValueError(f"line {line_no}: gold labels need reviewer_id")
            label["tier"] = "gold"
        rows.append(row)
    if not rows:
        raise ValueError("input contains no observations")
    ids = [r["record_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("record_id values must be unique within an export")
    return rows


def prediction_index(rows: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
    result = {}
    for row in rows:
        for task, prediction in row["predictions"].items():
            result[(row["track_id"], task)] = {
                "label": prediction["label"],
                "confidence": prediction["confidence"],
                "model_version": row["model_version"],
            }
    return result


def build_bundle(rows: list[dict[str, Any]], source_bytes: bytes,
                 previous: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    versions = sorted({r["model_version"] for r in rows})
    dataset_versions = sorted({r["dataset_version"] for r in rows})
    silver_sources = Counter()
    silver_labels = Counter()
    gold_labels = Counter()
    changes = []
    current = prediction_index(rows)
    for row in rows:
        for task, prediction in row["predictions"].items():
            silver_sources[prediction.get("source", "autonomous_dsp")] += 1
            silver_labels[f"{task}:{prediction['label']}"] += 1
        for label in row.get("gold_labels", []):
            gold_labels[f"{label['task']}:{label['label']}"] += 1
    if previous:
        prior = prediction_index(previous)
        for key in sorted(set(prior) & set(current)):
            before, after = prior[key], current[key]
            label_changed = before["label"] != after["label"]
            confidence_changed = before["confidence"] != after["confidence"]
            if label_changed or confidence_changed:
                changes.append({
                    "track_id": key[0], "task": key[1],
                    "change_type": ("label_and_confidence_changed" if label_changed and confidence_changed
                                    else "label_changed" if label_changed else "confidence_changed"),
                    "previous_label": before["label"], "current_label": after["label"],
                    "previous_confidence": before["confidence"],
                    "current_confidence": after["confidence"],
                    "previous_model_version": before["model_version"],
                    "current_model_version": after["model_version"],
                })
    return {
        "schema_version": 1,
        "bundle_type": "psychic_learning_progress",
        "input_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "observation_count": len(rows),
        "model_versions": versions,
        "dataset_versions": dataset_versions,
        "label_counts": {
            "silver_by_source": dict(sorted(silver_sources.items())),
            "silver_by_task_and_label": dict(sorted(silver_labels.items())),
            "gold_by_task_and_label": dict(sorted(gold_labels.items())),
        },
        "training_runs": [r["training"] for r in rows if isinstance(r.get("training"), dict)],
        "evaluation_runs": [r["evaluation"] for r in rows if isinstance(r.get("evaluation"), dict)],
        "prediction_changes_vs_previous_export": changes,
        "observations": rows,
        "policy": {
            "autonomous_predictions_are_silver": True,
            "gold_requires_human_review_and_reviewer_id": True,
            "silver_is_not_evaluation_ground_truth": True,
            "metadata_silver_and_autonomous_dsp_silver_keep_distinct_sources": True,
        },
    }


def render_report(bundle: dict[str, Any]) -> str:
    counts = bundle["label_counts"]
    lines = [
        "# Psychic learning progress",
        "",
        f"- Observations: {bundle['observation_count']}",
        f"- Model versions: {', '.join(bundle['model_versions'])}",
        f"- Dataset versions: {', '.join(bundle['dataset_versions'])}",
        f"- Silver predictions by source: {json.dumps(counts['silver_by_source'], sort_keys=True)}",
        f"- Silver labels: {json.dumps(counts['silver_by_task_and_label'], sort_keys=True)}",
        f"- Gold labels: {json.dumps(counts['gold_by_task_and_label'], sort_keys=True)}",
        f"- Changed predictions vs previous export: {len(bundle['prediction_changes_vs_previous_export'])}",
        "",
        "## Evaluation and interpretation",
        "",
        "Only human-reviewed gold labels are eligible as evaluation ground truth. "
        "Silver predictions are learning candidates, not proof of model accuracy.",
        "Training and evaluation records are included verbatim when supplied by the runtime.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path, help="Psychic observation JSONL export")
    parser.add_argument("--output", type=Path, required=True, help="Output bundle JSON")
    parser.add_argument("--report", type=Path, help="Optional Markdown summary")
    parser.add_argument("--previous", type=Path, help="Previous observation JSONL export for prediction comparison")
    args = parser.parse_args()
    try:
        source_bytes = args.observations.read_bytes()
        rows = read_jsonl(args.observations)
        previous = read_jsonl(args.previous) if args.previous else None
        bundle = build_bundle(rows, source_bytes, previous)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(bundle, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(render_report(bundle), encoding="utf-8")
        print(json.dumps({
            "output": str(args.output),
            "observations": bundle["observation_count"],
            "silver_predictions": sum(bundle["label_counts"]["silver_by_source"].values()),
            "gold_labels": sum(bundle["label_counts"]["gold_by_task_and_label"].values()),
            "prediction_changes": len(bundle["prediction_changes_vs_previous_export"]),
        }, indent=2, sort_keys=True))
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

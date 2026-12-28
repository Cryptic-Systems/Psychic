#!/usr/bin/env python3
"""Build an auditable, gold-calibrated weak label model for bass character.

The model combines two evidence families:
  * one signal-measurement labeling function, which arbitrates between spectral
    shape and transient/dynamics rules rather than counting correlated rules twice;
  * explicit bass-character language already extracted from licensed metadata.

Source reliability is estimated from TRAIN-SPLIT HUMAN-GOLD rows only. Validation
and test gold labels are read only after predictions are produced, for evaluation.
The native heuristic is retained as a comparison baseline, not counted as an
independent vote because it consumes overlapping signal measurements.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

LABELS = (
    "deep_sub_dominant",
    "upper_bass_dominant",
    "transient_weighted",
    "broad_or_balanced",
)
FEATURE_COUNT = 19
FAMILIES = ("signal_measurements", "explicit_metadata")


def read_rows(path: Path) -> list[dict]:
    rows = []
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        try:
            row = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {line_no}: invalid JSON: {exc.msg}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"line {line_no}: expected object")
        features = row.get("features")
        if (not isinstance(features, list) or len(features) != FEATURE_COUNT
                or any(isinstance(x, bool) or not isinstance(x, (int, float))
                       or not math.isfinite(x) or not 0 <= x <= 1 for x in features)):
            raise ValueError(f"line {line_no}: expected {FEATURE_COUNT} finite normalized features")
        if row.get("split") not in {"train", "validation", "test"}:
            raise ValueError(f"line {line_no}: invalid split")
        provenance = row.get("provenance")
        if not isinstance(provenance, dict) or provenance.get("license") not in {"CC0-1.0", "CC-BY-4.0"}:
            raise ValueError(f"line {line_no}: approved license provenance required")
        rows.append(row)
    if not rows:
        raise ValueError("dataset contains no rows")
    seen = set()
    group_splits = {}
    track_splits = {}
    for row in rows:
        record_id = row.get("record_id")
        track_id = row.get("track_group_id")
        group_id = row.get("split_group_id") or track_id
        if not all(isinstance(x, str) and x for x in (record_id, track_id, group_id)):
            raise ValueError("record_id, track_group_id and split_group_id must be non-empty strings")
        if record_id in seen:
            raise ValueError(f"duplicate record_id: {record_id}")
        seen.add(record_id)
        for key, mapping, identity in (
            ("split group", group_splits, group_id), ("track", track_splits, track_id)
        ):
            prior = mapping.setdefault(identity, row["split"])
            if prior != row["split"]:
                raise ValueError(f"{key} {identity!r} leaks across splits")
    return rows


def _mean_db_from_normalized_bands(x: list[float], begin: int, end: int) -> float:
    """Reconstruct the DSP energy-domain mean from normalized band features."""
    energy = 0.0
    for index in range(begin, end):
        prominence_db = x[index] * 48.0 - 24.0
        energy += 10.0 ** (prominence_db / 10.0)
    return 10.0 * math.log10(max(1.0e-14, energy / (end - begin)))


def _signal_measurement_vote(x: list[float]) -> str | None:
    """Mirror BassCharacterIntelligence's evidence gates and precedence.

    The previous LF used an unrelated bass_prominence gate and arithmetic
    normalized-band deltas. The native classifier instead uses energy-domain
    band means, explicit deep/upper thresholds, then transient and broad rules.
    Keeping these rules aligned prevents a feature-schema mismatch from
    silently suppressing otherwise valid votes.
    """
    if x[18] < 0.70:
        return None

    deep = _mean_db_from_normalized_bands(x, 0, 2)
    upper = _mean_db_from_normalized_bands(x, 2, 4)
    broad = _mean_db_from_normalized_bands(x, 0, 8)
    separation = deep - upper
    crest_p90_db = x[11] * 36.0
    high_crest_ratio = x[12]

    if deep >= -10.0 and separation >= 4.0:
        return "deep_sub_dominant"
    if upper >= -10.0 and separation <= -3.5:
        return "upper_bass_dominant"
    if crest_p90_db >= 12.0 and high_crest_ratio >= 0.12:
        return "transient_weighted"
    if abs(separation) < 3.5 and broad >= -18.0:
        return "broad_or_balanced"
    return None


def _spectral_vote(x: list[float]) -> str | None:
    """Compatibility wrapper for tests and diagnostics."""
    return _signal_measurement_vote(x)


def _dynamics_vote(x: list[float]) -> str | None:
    """Compatibility wrapper for the unified native-aligned signal family."""
    return "transient_weighted" if (
        x[18] >= 0.70 and x[11] * 36.0 >= 12.0 and x[12] >= 0.12
    ) else None


def _metadata_vote(row: dict) -> str | None:
    evidence = ((row.get("weak_sources") or {}).get("bass_character_metadata") or {})
    if evidence.get("source") == "explicit_metadata_rule" and evidence.get("label") in LABELS:
        return evidence["label"]
    # Backward compatibility for exports created before weak_sources was added.
    target = ((row.get("targets") or {}).get("bass_character") or {})
    if (target.get("tier") == "silver"
            and target.get("source") == "explicit_metadata_rule"
            and target.get("label") in LABELS):
        return target["label"]
    return None


def labeling_functions(row: dict) -> dict[str, str | None]:
    # Prefer the native classifier's recorded output: it includes duration and
    # active-audio sufficiency gates that are not represented in the 19-vector.
    # "indeterminate" is an intentional abstention, not a reason to fall back.
    heuristic = row.get("heuristic")
    if isinstance(heuristic, dict) and "label" in heuristic:
        native_label = heuristic.get("label")
        signal_vote = native_label if native_label in LABELS else None
    else:
        signal_vote = _signal_measurement_vote(row["features"])
    return {
        "signal_measurements": signal_vote,
        "explicit_metadata": _metadata_vote(row),
    }


def _gold_label(row: dict) -> str | None:
    target = ((row.get("targets") or {}).get("bass_character") or {})
    if target.get("tier") == "gold" and target.get("label") in LABELS:
        return target["label"]
    return None


def audit_train_gold_coverage(rows: list[dict], min_coverage: int = 5) -> dict:
    """Count independent LF-family coverage on train human-gold rows only."""
    train_gold = [r for r in rows if r["split"] == "train" and _gold_label(r)]
    family_rows = {}
    family_class_votes = {}
    for family in FAMILIES:
        votes = [(_gold_label(row), labeling_functions(row)[family])
                 for row in train_gold]
        active = [(truth, vote) for truth, vote in votes if vote is not None]
        family_rows[family] = {
            "vote_rows": len(active),
            "coverage": len(active) / len(train_gold) if train_gold else 0.0,
            "enabled_at_current_threshold": len(active) >= min_coverage,
        }
        family_class_votes[family] = {
            label: sum(1 for truth, vote in active if truth == label)
            for label in LABELS
        }
    per_row = [set(family for family in FAMILIES
                   if labeling_functions(row)[family] is not None)
               for row in train_gold]
    overlap = {
        "both_families": sum(1 for active in per_row if len(active) == 2),
        "signal_only": sum(1 for active in per_row if active == {"signal_measurements"}),
        "metadata_only": sum(1 for active in per_row if active == {"explicit_metadata"}),
        "neither_family": sum(1 for active in per_row if not active),
    }
    return {
        "scope": "train_split_human_gold_only",
        "minimum_family_coverage": min_coverage,
        "train_gold_rows": len(train_gold),
        "train_gold_by_class": {
            label: sum(1 for row in train_gold if _gold_label(row) == label)
            for label in LABELS
        },
        "families": family_rows,
        "family_votes_by_gold_class": family_class_votes,
        "row_overlap": overlap,
        "sufficient_family_count": sum(
            1 for item in family_rows.values()
            if item["enabled_at_current_threshold"]
        ),
        "interpretation": (
            "Coverage is a diagnostic, not permission to treat silver labels as gold."
        ),
    }


def fit_source_models(rows: list[dict], min_coverage: int = 5) -> dict:
    train_gold = [r for r in rows if r["split"] == "train" and _gold_label(r)]
    if not train_gold:
        raise ValueError("at least one train-split determinate human-gold row is required")
    priors = Counter(_gold_label(r) for r in train_gold)
    prior_total = sum(priors.values()) + len(LABELS)
    class_prior = {label: (priors[label] + 1.0) / prior_total for label in LABELS}
    models = {}
    for family in FAMILIES:
        # Rows are counted once per family. Laplace smoothing prevents zero likelihoods.
        matrix = {truth: Counter() for truth in LABELS}
        coverage = 0
        for row in train_gold:
            vote = labeling_functions(row)[family]
            if vote is not None:
                matrix[_gold_label(row)][vote] += 1
                coverage += 1
        if coverage < min_coverage:
            models[family] = {"enabled": False, "coverage": coverage,
                              "reason": "insufficient_train_gold_coverage"}
            continue
        conditional = {}
        for truth in LABELS:
            total = sum(matrix[truth].values()) + len(LABELS)
            conditional[truth] = {
                vote: (matrix[truth][vote] + 1.0) / total for vote in LABELS
            }
        models[family] = {
            "enabled": True,
            "coverage": coverage,
            "confusion": {truth: dict(sorted(matrix[truth].items())) for truth in LABELS},
            "p_vote_given_truth": conditional,
        }
    if not any(model["enabled"] for model in models.values()):
        raise ValueError("no labeling-function family has sufficient train-gold coverage")
    return {
        "class_prior": class_prior,
        "source_models": models,
        "calibration_split": "train_gold_only",
        "min_source_coverage": min_coverage,
    }


def posterior_for(row: dict, fitted: dict) -> dict:
    votes = labeling_functions(row)
    log_scores = {}
    for truth in LABELS:
        score = math.log(fitted["class_prior"][truth])
        for family, vote in votes.items():
            model = fitted["source_models"][family]
            if model["enabled"] and vote is not None:
                score += math.log(model["p_vote_given_truth"][truth][vote])
        log_scores[truth] = score
    peak = max(log_scores.values())
    exps = {label: math.exp(score - peak) for label, score in log_scores.items()}
    total = sum(exps.values())
    probabilities = {label: exps[label] / total for label in LABELS}
    best = max(LABELS, key=lambda label: probabilities[label])
    return {
        "probabilities": probabilities,
        "prediction": best if probabilities[best] >= 0.55 else None,
        "max_probability": probabilities[best],
        "abstained": probabilities[best] < 0.55,
        "votes": votes,
    }


def _metrics(rows: list[dict], predictions: dict[str, dict]) -> dict:
    support = Counter()
    correct = Counter()
    predicted = Counter()
    confusion = {truth: Counter() for truth in LABELS}
    brier_total = 0.0
    top1_correct = 0
    for row in rows:
        truth = _gold_label(row)
        if not truth:
            continue
        result = predictions[row["record_id"]]
        probabilities = result["probabilities"]
        top1 = max(LABELS, key=lambda label: probabilities[label])
        top1_correct += int(top1 == truth)
        brier_total += sum(
            (probabilities[label] - (1.0 if label == truth else 0.0)) ** 2
            for label in LABELS
        )
        pred = result["prediction"]
        support[truth] += 1
        if pred:
            predicted[pred] += 1
            confusion[truth][pred] += 1
            if pred == truth:
                correct[truth] += 1
    total = sum(support.values())
    accepted = sum(predicted.values())
    per_class = {}
    f1_values = []
    for label in LABELS:
        tp = correct[label]
        precision = tp / predicted[label] if predicted[label] else 0.0
        recall = tp / support[label] if support[label] else 0.0
        f1 = (2 * precision * recall / (precision + recall)
              if precision + recall else 0.0)
        if support[label]:
            f1_values.append(f1)
        per_class[label] = {
            "support": support[label],
            "accepted_predictions": predicted[label],
            "correct": tp,
            "precision": precision if predicted[label] else None,
            "recall": recall if support[label] else None,
            "f1": f1 if support[label] else None,
        }
    return {
        "gold_rows": total,
        "accepted_predictions": accepted,
        "coverage": accepted / total if total else None,
        "selective_accuracy": sum(correct.values()) / accepted if accepted else None,
        "top1_accuracy_before_abstention": top1_correct / total if total else None,
        "macro_f1_on_accepted_predictions": sum(f1_values) / len(f1_values) if f1_values else None,
        "multiclass_brier_score": brier_total / total if total else None,
        "per_class": per_class,
        "confusion_matrix": {k: dict(v) for k, v in confusion.items()},
    }


def build(input_path: Path, output_path: Path, report_path: Path,
          min_source_coverage: int = 5) -> dict:
    rows = read_rows(input_path)
    fitted = fit_source_models(rows, min_source_coverage)
    predictions = {row["record_id"]: posterior_for(row, fitted) for row in rows}
    output_rows = []
    for row in rows:
        item = dict(row)
        item["bass_weak_supervision"] = {
            **predictions[row["record_id"]],
            "label_model_version": "bass-label-model-v0.1",
            "source_families": list(FAMILIES),
            "gold_used_for_calibration": row["split"] == "train" and _gold_label(row) is not None,
            "training_eligible": (
                row["split"] == "train" and _gold_label(row) is None
                and not predictions[row["record_id"]]["abstained"]
            ),
        }
        output_rows.append(item)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("".join(json.dumps(x, sort_keys=True, allow_nan=False) + "\n"
                                   for x in output_rows), encoding="utf-8")
    split_metrics = {}
    for split in ("validation", "test"):
        subset = [r for r in rows if r["split"] == split and _gold_label(r)]
        split_metrics[split] = _metrics(subset, predictions)
    report = {
        "schema_version": 1,
        "label_model_version": "bass-label-model-v0.1",
        "input_sha256": hashlib.sha256(input_path.read_bytes()).hexdigest(),
        "records": len(rows),
        "split_counts": dict(sorted(Counter(r["split"] for r in rows).items())),
        "train_gold_counts": dict(sorted(Counter(_gold_label(r) for r in rows
                                                 if r["split"] == "train" and _gold_label(r)).items())),
        "source_models": fitted,
        "evaluation": split_metrics,
        "native_heuristic_is_baseline_only": True,
        "silver_never_promoted_to_gold": True,
        "validation_test_gold_used_for_fitting": False,
        "deployment": "research_only_not_deployable",
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--min-source-coverage", type=int, default=5)
    parser.add_argument("--audit-only", action="store_true",
                        help="report train-gold labeling-family coverage without fitting")
    args = parser.parse_args()
    if args.min_source_coverage < 1:
        parser.error("--min-source-coverage must be positive")
    if args.audit_only:
        rows = read_rows(args.dataset)
        report = audit_train_gold_coverage(rows, args.min_source_coverage)
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                               encoding="utf-8")
    else:
        report = build(args.dataset, args.output, args.report, args.min_source_coverage)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

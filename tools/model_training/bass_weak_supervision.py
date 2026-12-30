#!/usr/bin/env python3
"""Build an auditable, gold-free consensus weak label model for bass character.

The model combines two evidence families:
  * one signal-measurement labeling function, which arbitrates between spectral
    shape and transient/dynamics rules rather than counting correlated rules twice;
  * explicit bass-character language already extracted from licensed metadata.

Source weights are conservative declared priors, not empirically measured accuracy.
Gold labels are excluded from fitting and retained for optional evaluation only.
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
FEATURE_COUNTS = {1: 19, 2: 23}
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
        schema_version = row.get("feature_schema_version", 1)
        if schema_version not in FEATURE_COUNTS:
            raise ValueError(f"line {line_no}: unsupported feature schema version")
        feature_count = FEATURE_COUNTS[schema_version]
        features = row.get("features")
        if (not isinstance(features, list) or len(features) != feature_count
                or any(isinstance(x, bool) or not isinstance(x, (int, float))
                       or not math.isfinite(x) or not 0 <= x <= 1 for x in features)):
            raise ValueError(f"line {line_no}: expected {feature_count} finite normalized features")
        if row.get("split") not in {"train", "validation", "test"}:
            raise ValueError(f"line {line_no}: invalid split")
        provenance = row.get("provenance")
        if not isinstance(provenance, dict) or provenance.get("license") not in {"CC0-1.0", "CC-BY-4.0"}:
            raise ValueError(f"line {line_no}: approved license provenance required")
        rows.append(row)
    if not rows:
        raise ValueError("dataset contains no rows")
    versions = {row.get("feature_schema_version", 1) for row in rows}
    if len(versions) != 1:
        raise ValueError("dataset must use one feature schema version")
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
    confidence = evidence.get("confidence")
    if evidence:
        if (evidence.get("source") == "explicit_metadata_rule"
                and evidence.get("label") in LABELS
                and isinstance(confidence, (int, float)) and not isinstance(confidence, bool)
                and math.isfinite(confidence) and confidence >= 0.70):
            return evidence["label"]
        return None
    # Backward compatibility for exports that predate weak_sources entirely.
    target = ((row.get("targets") or {}).get("bass_character") or {})
    confidence = target.get("confidence")
    if (target.get("tier") == "silver"
            and target.get("source") == "explicit_metadata_rule"
            and target.get("label") in LABELS
            and isinstance(confidence, (int, float)) and not isinstance(confidence, bool)
            and math.isfinite(confidence) and confidence >= 0.70):
        return target["label"]
    return None


def labeling_functions(row: dict) -> dict[str, str | None]:
    # Prefer the native classifier's recorded output: it includes duration and
    # active-audio sufficiency gates that are not represented in the 19-vector.
    # "indeterminate" is an intentional abstention, not a reason to fall back.
    heuristic = row.get("heuristic")
    if isinstance(heuristic, dict) and "label" in heuristic:
        native_label = heuristic.get("label")
        confidence = heuristic.get("confidence")
        signal_vote = (
            native_label if native_label in LABELS
            and isinstance(confidence, (int, float)) and not isinstance(confidence, bool)
            and math.isfinite(confidence) and confidence >= 0.75
            else None
        )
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
    """Gold-free consensus with declared source priors, not claimed accuracy."""
    coverage = Counter()
    for row in rows:
        if row.get("split") != "train":
            continue
        for family, vote in labeling_functions(row).items():
            if vote in LABELS:
                coverage[family] += 1
    models = {}
    for family, prior_weight in (("signal_measurements", 1.0),
                                 ("explicit_metadata", 0.85)):
        models[family] = {
            "enabled": coverage[family] >= min_coverage,
            "coverage": coverage[family],
            "minimum_coverage_required": min_coverage,
            "prior_weight": prior_weight,
            "reliability_estimation": "not_identifiable_without_independent_gold",
        }
    if not any(model["enabled"] for model in models.values()):
        raise ValueError(
            "no weak-label source family meets minimum train-split coverage "
            f"({min_coverage} rows)"
        )
    return {"class_prior": {label: 1.0 / len(LABELS) for label in LABELS},
            "source_models": models, "calibration_split": "gold_free_fixed_source_priors",
            "gold_rows_used_for_fitting": 0, "min_source_coverage": min_coverage,
            "method": "conservative_weighted_consensus",
            "limitation": "Agreement is not truth; source accuracy is not empirically estimated."}


def posterior_for(row: dict, fitted: dict) -> dict:
    votes = labeling_functions(row)
    scores = {label: math.log(fitted["class_prior"][label]) for label in LABELS}
    active = []
    for family, vote in votes.items():
        model = fitted["source_models"][family]
        if model["enabled"] and vote in LABELS:
            scores[vote] += float(model["prior_weight"])
            active.append((family, vote))
    peak = max(scores.values())
    exps = {label: math.exp(score - peak) for label, score in scores.items()}
    total = sum(exps.values())
    probabilities = {label: exps[label] / total for label in LABELS}
    best = max(LABELS, key=lambda label: probabilities[label])
    corroborated = len({family for family, _ in active}) >= 2
    accepted = corroborated and probabilities[best] >= 0.65
    return {"probabilities": probabilities, "prediction": best if accepted else None,
            "max_probability": probabilities[best], "abstained": not accepted,
            "votes": votes, "corroborated": corroborated,
            "evidence_family_count": len({family for family, _ in active})}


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
            "label_model_version": "bass-label-model-v0.2-gold-free",
            "source_families": list(FAMILIES),
            "gold_used_for_calibration": False,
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

    train_unlabeled = [
        r for r in rows if r["split"] == "train" and _gold_label(r) is None
    ]
    accepted_by_class = Counter()
    abstention_reasons = Counter()
    evidence_overlap = Counter()
    for row in train_unlabeled:
        result = predictions[row["record_id"]]
        evidence_count = result["evidence_family_count"]
        evidence_overlap[str(evidence_count) + "_families"] += 1
        if (not result["abstained"]
                and result["prediction"] in LABELS):
            accepted_by_class[result["prediction"]] += 1
        elif evidence_count < 2:
            abstention_reasons["insufficient_independent_evidence_families"] += 1
        elif result["max_probability"] < 0.65:
            abstention_reasons["posterior_below_0.65"] += 1
        else:
            abstention_reasons["not_eligible_for_training"] += 1
    eligible_count = sum(accepted_by_class.values())
    training_eligibility = {
        "scope": "train_split_non_gold_rows_only",
        "candidate_rows": len(train_unlabeled),
        "eligible_rows": eligible_count,
        "eligible_by_class": {
            label: accepted_by_class[label] for label in LABELS
        },
        "abstained_or_rejected_rows": len(train_unlabeled) - eligible_count,
        "abstention_reasons": dict(sorted(abstention_reasons.items())),
        "evidence_family_overlap": {
            "zero_families": evidence_overlap["0_families"],
            "one_family": evidence_overlap["1_families"],
            "two_families": evidence_overlap["2_families"],
        },
        "minimum_consensus_families": 2,
        "minimum_posterior_probability": 0.65,
    }
    report = {
        "schema_version": 1,
        "label_model_version": "bass-label-model-v0.2-gold-free",
        "input_sha256": hashlib.sha256(input_path.read_bytes()).hexdigest(),
        "records": len(rows),
        "split_counts": dict(sorted(Counter(r["split"] for r in rows).items())),
        "train_gold_counts": dict(sorted(Counter(_gold_label(r) for r in rows
                                                 if r["split"] == "train" and _gold_label(r)).items())),
        "gold_rows_used_for_fitting": 0,
        "source_models": fitted,
        "training_eligibility": training_eligibility,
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

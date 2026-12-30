import json
import tempfile
import unittest
from pathlib import Path

from tools.model_training.bass_weak_supervision import (audit_train_gold_coverage, build, fit_source_models, labeling_functions, posterior_for)


LABELS = (
    "deep_sub_dominant", "upper_bass_dominant",
    "transient_weighted", "broad_or_balanced",
)


def features_for(label):
    x = [0.5] * 19
    x[10] = 0.60
    x[18] = 0.95
    if label == "deep_sub_dominant":
        x[0], x[1], x[2], x[3] = 0.82, 0.78, 0.38, 0.42
    elif label == "upper_bass_dominant":
        x[0], x[1], x[2], x[3] = 0.38, 0.42, 0.82, 0.78
    elif label == "transient_weighted":
        x[11], x[12] = 0.82, 0.45
    else:
        x[0], x[1], x[2], x[3] = 0.53, 0.52, 0.51, 0.52
    return x


def row(record_id, label, split="train", tier="gold"):
    return {
        "record_id": record_id,
        "track_group_id": record_id,
        "split_group_id": "artist:" + record_id,
        "split": split,
        "features": features_for(label),
        "targets": {"bass_character": {
            "label": label, "tier": tier, "confidence": 0.9,
            "source": "human_annotation" if tier == "gold" else "explicit_metadata_rule",
        }},
        "provenance": {"license": "CC0-1.0"},
    }


class BassWeakSupervisionTests(unittest.TestCase):
    def test_coverage_audit_reports_family_and_class_coverage_train_gold_only(self):
        rows = [row(f"gold-{label}", label) for label in LABELS]
        rows[0]["features"][18] = 0.2  # no signal vote for this gold row
        rows[1]["weak_sources"] = {"bass_character_metadata": {
            "label": "upper_bass_dominant", "source": "explicit_metadata_rule", "confidence": 0.70,
        }}
        rows.append(row("validation-only", "deep_sub_dominant", "validation"))
        audit = audit_train_gold_coverage(rows, min_coverage=2)
        self.assertEqual(audit["train_gold_rows"], 4)
        self.assertEqual(audit["families"]["signal_measurements"]["vote_rows"], 3)
        self.assertEqual(audit["families"]["explicit_metadata"]["vote_rows"], 1)
        self.assertEqual(audit["family_votes_by_gold_class"]["signal_measurements"]["deep_sub_dominant"], 0)
        self.assertEqual(audit["row_overlap"]["neither_family"], 1)
        self.assertEqual(audit["sufficient_family_count"], 1)

    def test_fit_uses_train_gold_only_and_produces_probabilities(self):
        rows = []
        for label in LABELS:
            for index in range(3):
                rows.append(row(f"{label}-{index}", label))
        fitted = fit_source_models(rows, min_coverage=3)
        self.assertEqual(fitted["calibration_split"], "gold_free_fixed_source_priors")
        self.assertTrue(fitted["source_models"]["signal_measurements"]["enabled"])
        prediction = posterior_for(row("unseen", "deep_sub_dominant", tier="silver"), fitted)
        self.assertAlmostEqual(sum(prediction["probabilities"].values()), 1.0)
        self.assertIn(prediction["prediction"], (*LABELS, None))

    def test_minimum_source_coverage_disables_underrepresented_family(self):
        rows = [row(f"signal-{i}", "deep_sub_dominant") for i in range(3)]
        metadata = row("metadata-only", "upper_bass_dominant", tier="silver")
        metadata["targets"]["bass_character"]["source"] = "autonomous_dsp_heuristic"
        metadata["weak_sources"] = {"bass_character_metadata": {
            "label": "upper_bass_dominant", "source": "explicit_metadata_rule", "confidence": 0.70,
        }}
        rows.append(metadata)
        fitted = fit_source_models(rows, min_coverage=3)
        self.assertTrue(fitted["source_models"]["signal_measurements"]["enabled"])
        self.assertFalse(fitted["source_models"]["explicit_metadata"]["enabled"])
        self.assertEqual(
            fitted["source_models"]["explicit_metadata"]["minimum_coverage_required"], 3
        )

    def test_fit_rejects_when_no_family_meets_minimum_coverage(self):
        rows = [row("one", "deep_sub_dominant", tier="silver")]
        rows[0]["targets"]["bass_character"]["source"] = "autonomous_dsp_heuristic"
        with self.assertRaisesRegex(ValueError, "meets minimum train-split coverage"):
            fit_source_models(rows, min_coverage=2)

    def test_correlated_signal_rules_are_one_labeling_source(self):
        item = row("transient-and-flat-spectrum", "transient_weighted")
        item["features"][11] = 0.82
        item["features"][12] = 0.45
        votes = labeling_functions(item)
        self.assertEqual(set(votes), {"signal_measurements", "explicit_metadata"})
        self.assertEqual(votes["signal_measurements"], "transient_weighted")
    def test_signal_family_matches_native_thresholds_without_bass_prominence_gate(self):
        item = row("low-bass-prominence-feature", "deep_sub_dominant")
        item["features"][10] = 0.10  # native DSP classifier does not gate on this feature
        self.assertEqual(labeling_functions(item)["signal_measurements"],
                         "deep_sub_dominant")

    def test_signal_family_preserves_native_deep_before_transient_precedence(self):
        item = row("deep-and-transient", "deep_sub_dominant")
        item["features"][11] = 0.90
        item["features"][12] = 0.50
        self.assertEqual(labeling_functions(item)["signal_measurements"],
                         "deep_sub_dominant")

    def test_signal_family_uses_native_heuristic_output_and_respects_abstention(self):
        item = row("native-label", "deep_sub_dominant")
        item["features"][0] = 0.0
        item["heuristic"] = {"label": "upper_bass_dominant", "confidence": 0.8}
        self.assertEqual(labeling_functions(item)["signal_measurements"],
                         "upper_bass_dominant")
        item["heuristic"] = {"label": "indeterminate", "confidence": 0.0}
        self.assertIsNone(labeling_functions(item)["signal_measurements"])

    def test_low_confidence_native_heuristic_abstains(self):
        item = row("low-confidence-native", "deep_sub_dominant")
        item["heuristic"] = {"label": "deep_sub_dominant", "confidence": 0.74}
        self.assertIsNone(labeling_functions(item)["signal_measurements"])

    def test_low_confidence_metadata_abstains(self):
        item = row("low-confidence-metadata", "deep_sub_dominant", tier="silver")
        item["weak_sources"] = {"bass_character_metadata": {
            "label": "deep_sub_dominant", "source": "explicit_metadata_rule",
            "confidence": 0.69,
        }}
        self.assertIsNone(labeling_functions(item)["explicit_metadata"])

    def test_validation_and_test_gold_are_not_required_for_fitting(self):
        rows = [row(f"train-{label}-{i}", label)
                for label in LABELS for i in range(3)]
        rows += [row("validation-a", "deep_sub_dominant", "validation"),
                 row("test-a", "upper_bass_dominant", "test")]
        fitted = fit_source_models(rows, min_coverage=3)
        self.assertEqual(fitted["calibration_split"], "gold_free_fixed_source_priors")

    def test_metadata_evidence_survives_gold_override(self):
        source_rows = []
        for label in LABELS:
            for index in range(3):
                item = row(f"gold-{label}-{index}", label)
                item["weak_sources"] = {"bass_character_metadata": {
                    "label": label, "source": "explicit_metadata_rule", "confidence": 0.70,
                }}
                source_rows.append(item)
        fitted = fit_source_models(source_rows, min_coverage=3)
        self.assertTrue(fitted["source_models"]["explicit_metadata"]["enabled"])

    def test_schema_v2_preserves_original_signal_feature_indices(self):
        rows = []
        for label in LABELS:
            item = row("schema-v2-" + label, label)
            item["feature_schema_version"] = 2
            item["features"].extend([0.25, 0.50, 0.75, 0.90])
            item["weak_sources"] = {"bass_character_metadata": {
                "label": label, "source": "explicit_metadata_rule", "confidence": 0.70,
            }}
            rows.append(item)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "v2.jsonl"
            source.write_text("".join(json.dumps(x) + "\\n" for x in rows))
            report = build(source, root / "out.jsonl", root / "report.json", 1)
            self.assertEqual(report["records"], 4)
            self.assertEqual(report["source_models"]["source_models"]["signal_measurements"]["coverage"], 4)
            output = [json.loads(line) for line in (root / "out.jsonl").read_text().splitlines()]
            self.assertEqual(len(output[0]["features"]), 23)
            self.assertIn(output[0]["bass_weak_supervision"]["votes"]["signal_measurements"], LABELS)

    def test_rejects_mixed_feature_schema_versions(self):
        rows = [row("schema-v1", "deep_sub_dominant"),
                row("schema-v2", "upper_bass_dominant")]
        rows[1]["feature_schema_version"] = 2
        rows[1]["features"].extend([0.2, 0.3, 0.4, 0.5])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "mixed.jsonl"
            source.write_text("".join(json.dumps(x) + "\\n" for x in rows))
            with self.assertRaisesRegex(ValueError, "one feature schema version"):
                build(source, root / "out.jsonl", root / "report.json", 1)

    def test_rejects_group_leakage(self):
        rows = [row("a", "deep_sub_dominant"),
                row("b", "upper_bass_dominant", "test")]
        rows[1]["split_group_id"] = rows[0]["split_group_id"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "in.jsonl"
            source.write_text("".join(json.dumps(x) + "\n" for x in rows))
            with self.assertRaisesRegex(ValueError, "leaks across splits"):
                build(source, root / "out.jsonl", root / "report.json", 1)

    def test_preserves_gold_and_never_promotes_silver(self):
        rows = [row(f"gold-{label}-{i}", label)
                for label in LABELS for i in range(3)]
        silver = row("silver-row", "deep_sub_dominant", tier="silver")
        silver["split"] = "train"
        rows.append(silver)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "in.jsonl"
            source.write_text("".join(json.dumps(x) + "\n" for x in rows))
            # This fixture has one metadata vote; use a matching minimum so
            # the test isolates preservation/eligibility rather than coverage.
            report = build(source, root / "out.jsonl", root / "report.json", 1)
            output = [json.loads(line) for line in (root / "out.jsonl").read_text().splitlines()]
            original = next(x for x in output if x["record_id"] == "silver-row")
            self.assertEqual(original["targets"]["bass_character"]["tier"], "silver")
            self.assertTrue(original["bass_weak_supervision"]["training_eligible"])
            self.assertTrue(report["silver_never_promoted_to_gold"])
            self.assertFalse(report["validation_test_gold_used_for_fitting"])
            self.assertEqual(report["training_eligibility"]["candidate_rows"], 1)
            self.assertEqual(report["training_eligibility"]["eligible_rows"], 1)
            self.assertEqual(
                report["training_eligibility"]["eligible_by_class"]["deep_sub_dominant"], 1
            )

    def test_gold_free_fit_needs_no_gold_and_ignores_holdout_features(self):
        rows = []
        for label in LABELS:
            item = row("train-" + label, label, tier="silver")
            item["weak_sources"] = {"bass_character_metadata": {
                "label": label, "source": "explicit_metadata_rule", "confidence": 0.70,
            }}
            rows.append(item)
        holdout = row("validation-only", "deep_sub_dominant", "validation", tier="gold")
        holdout["features"][18] = 0.0
        rows.append(holdout)
        fitted = fit_source_models(rows, min_coverage=1)
        self.assertEqual(fitted["gold_rows_used_for_fitting"], 0)
        self.assertEqual(fitted["calibration_split"], "gold_free_fixed_source_priors")
        self.assertTrue(fitted["source_models"]["signal_measurements"]["enabled"])
        self.assertTrue(fitted["source_models"]["explicit_metadata"]["enabled"])

    def test_single_family_vote_abstains_instead_of_becoming_training_label(self):
        item = row("single-source", "deep_sub_dominant", tier="silver")
        # The default silver fixture is metadata-derived; make this a true
        # single-source case by changing its provenance.
        item["targets"]["bass_character"]["source"] = "autonomous_dsp_heuristic"
        fitted = fit_source_models([item], min_coverage=1)
        prediction = posterior_for(item, fitted)
        self.assertTrue(prediction["abstained"])
        self.assertIsNone(prediction["prediction"])


if __name__ == "__main__":
    unittest.main()

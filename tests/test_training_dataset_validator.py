import json
import tempfile
import unittest
from pathlib import Path

from tools.model_training.validate_dataset import validate


def record(record_id, group, split, label="deep_sub_dominant"):
    return {
        "record_id": record_id,
        "track_group_id": group,
        "split": split,
        "feature_schema_version": 1,
        "features": [0.25] * 19,
        "labels": {"bass_character": label},
        "provenance": {
            "source": "licensed-test-fixture",
            "license": "CC0-1.0",
            "attribution": "synthetic unit-test record",
            "labeler": "test",
            "label_confidence": 1.0,
        },
    }


class DatasetValidatorTests(unittest.TestCase):
    def validate_rows(self, rows, require_all_splits=False):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dataset.jsonl"
            path.write_text(
                "\n".join(json.dumps(row) for row in rows) + "\n",
                encoding="utf-8",
            )
            return validate(path, require_all_splits)

    def test_valid_dataset_and_summary(self):
        rows = [
            record("r1", "track-a", "train"),
            record("r2", "track-b", "validation", "transient_weighted"),
            record("r3", "track-c", "test", "broad_or_balanced"),
        ]
        errors, summary = self.validate_rows(rows, require_all_splits=True)
        self.assertEqual(errors, [])
        self.assertEqual(summary["records"], 3)
        self.assertEqual(summary["track_groups"], 3)
        self.assertEqual(summary["labels_by_split"]["train"], {"deep_sub_dominant": 1})
        self.assertEqual(summary["class_balance"]["present_classes"], 3)
        self.assertEqual(summary["source_diversity"]["unique_sources"], 1)
        self.assertEqual(summary["source_diversity"]["records_by_source"], {"licensed-test-fixture": 3})
        self.assertEqual(summary["class_balance"]["missing_classes"], [
            "indeterminate", "upper_bass_dominant",
        ])

    def test_class_balance_reports_skew_and_split_coverage(self):
        rows = [
            record("r1", "track-a", "train", "deep_sub_dominant"),
            record("r2", "track-b", "train", "deep_sub_dominant"),
            record("r3", "track-c", "test", "transient_weighted"),
        ]
        errors, summary = self.validate_rows(rows)
        self.assertEqual(errors, [])
        self.assertEqual(summary["class_balance"]["largest_to_smallest_ratio"], 2.0)
        self.assertEqual(summary["labels_by_split"]["test"], {"transient_weighted": 1})

    def test_annotation_confidence_summary_is_reported(self):
        first = record("r1", "track-a", "train")
        second = record("r2", "track-b", "test")
        second["provenance"]["label_confidence"] = 0.60
        errors, summary = self.validate_rows([first, second])
        self.assertEqual(errors, [])
        self.assertEqual(summary["annotation_quality"]["confidence_records"], 2)
        self.assertAlmostEqual(summary["annotation_quality"]["mean_label_confidence"], 0.80)
        self.assertEqual(summary["annotation_quality"]["below_0_75_count"], 1)
        self.assertAlmostEqual(summary["annotation_quality"]["below_0_75_fraction"], 0.5)

    def test_rejects_exact_duplicate_audio_digest(self):
        first = record("r1", "track-a", "train")
        second = record("r2", "track-b", "test")
        digest = "a" * 64
        first["provenance"]["audio_sha256"] = digest
        second["provenance"]["audio_sha256"] = digest.upper()
        errors, summary = self.validate_rows([first, second])
        self.assertTrue(any("duplicate audio_sha256" in error for error in errors))
        self.assertEqual(summary["exact_audio_duplicates"]["duplicate_digest_records"], 1)

    def test_track_group_cannot_cross_splits(self):
        errors, _ = self.validate_rows([
            record("r1", "same-track", "train"),
            record("r2", "same-track", "test"),
        ])
        self.assertTrue(any("leaks across" in error for error in errors))

    def test_split_group_prevents_artist_or_album_leakage(self):
        first = record("r1", "track-a", "train")
        second = record("r2", "track-b", "test")
        first["split_group_id"] = "same-artist-album"
        second["split_group_id"] = "same-artist-album"
        errors, _ = self.validate_rows([first, second])
        self.assertTrue(any("split group" in error and "leaks across" in error for error in errors))

    def test_track_cannot_be_split_even_if_split_group_ids_differ(self):
        first = record("r1", "same-track", "train")
        second = record("r2", "same-track", "test")
        first["split_group_id"] = "group-a"
        second["split_group_id"] = "group-b"
        errors, _ = self.validate_rows([first, second])
        self.assertTrue(any("track" in error and "leaks across" in error for error in errors))

    def test_rejects_unapproved_training_license(self):
        row = record("r1", "track-a", "train")
        row["provenance"]["license"] = "CC-BY-NC-4.0"
        errors, _ = self.validate_rows([row])
        self.assertTrue(any("not approved for training" in error for error in errors))

    def test_rejects_wrong_feature_schema_and_nonfinite_values(self):
        wrong_schema = record("r1", "track-a", "train")
        wrong_schema["feature_schema_version"] = 3
        errors, _ = self.validate_rows([wrong_schema])
        self.assertTrue(any("feature_schema_version" in error for error in errors))

        nonfinite = record("r2", "track-b", "train")
        nonfinite["features"][4] = float("nan")
        errors, _ = self.validate_rows([nonfinite])
        self.assertTrue(any("finite" in error for error in errors))

    def test_accepts_schema_v2_and_reports_23_features(self):
        row = record("v2", "track-v2", "train")
        row["feature_schema_version"] = 2
        row["features"] = [0.5] * 23
        errors, summary = self.validate_rows([row])
        self.assertEqual(errors, [])
        self.assertEqual(summary["feature_schema_version"], 2)
        self.assertEqual(summary["feature_count"], 23)

    def test_rejects_mixed_feature_schema_versions(self):
        first = record("v1", "track-v1", "train")
        second = record("v2", "track-v2", "test")
        second["feature_schema_version"] = 2
        second["features"] = [0.5] * 23
        errors, _ = self.validate_rows([first, second])
        self.assertTrue(any("mixes feature schema versions" in error for error in errors))

    def test_rejects_missing_provenance_and_unknown_label(self):
        row = record("r1", "track-a", "train", "made_up_label")
        del row["provenance"]["license"]
        errors, _ = self.validate_rows([row])
        self.assertTrue(any("bass_character" in error for error in errors))
        self.assertTrue(any("provenance.license" in error for error in errors))

    def test_malformed_container_types_report_errors_not_exceptions(self):
        row = record("r1", "track-a", "train")
        row["split"] = []
        row["labels"]["bass_character"] = {"unexpected": "object"}
        errors, _ = self.validate_rows([row])
        self.assertTrue(any("split must be" in error for error in errors))
        self.assertTrue(any("bass_character" in error for error in errors))

    def test_rejects_duplicate_record_id(self):
        errors, _ = self.validate_rows([
            record("duplicate", "track-a", "train"),
            record("duplicate", "track-b", "test"),
        ])
        self.assertTrue(any("duplicate record_id" in error for error in errors))


    def test_validates_optional_native_heuristic_metadata(self):
        valid = record("r1", "track-a", "train")
        valid["heuristic"] = {"label": "deep_sub_dominant", "confidence": 0.82}
        errors, _ = self.validate_rows([valid])
        self.assertEqual(errors, [])
        invalid = record("r2", "track-b", "test")
        invalid["heuristic"] = {"label": "not-a-class", "confidence": 1.5}
        errors, _ = self.validate_rows([invalid])
        self.assertTrue(any("heuristic.label" in error for error in errors))
        self.assertTrue(any("heuristic.confidence" in error for error in errors))

if __name__ == "__main__":
    unittest.main()

import json
import tempfile
import unittest
from pathlib import Path

from .human_dataset_contract import validate_dataset, validate_record


def record(record_id="r1", recording="rec-a", split_group="group-a", split="train"):
    return {
        "schema_version": 1,
        "specialist_id": "spatial_production",
        "record_id": record_id,
        "recording_group_id": recording,
        "split_group_id": split_group,
        "split": split,
        "taxonomy_version": "spatial-v0.1",
        "feature_schema_version": "spatial-features-v0.1",
        "label_origin": "human_gold",
        "excerpt": {"start_seconds": 1.0, "end_seconds": 8.0},
        "provenance": {
            "source_reference": "contributor-source-1",
            "rights_evidence_reference": "permission-record-1",
            "rights_reviewer_id": "rights-reviewer-1",
            "rights_reviewed_at": "2026-12-21T09:00:00+03:00",
            "rights_review_status": "verified",
            "permitted_uses": ["model_training", "derived_feature_storage"],
            "consent_status": "not_required",
            "attribution": "Attribution not required under written permission.",
            "recording_sha256": "a" * 64,
        },
        "features": {
            "extractor": "spatial-dsp",
            "extractor_version": "0.1.0",
            "values": {"mid_side_ratio": 0.25, "interchannel_correlation": 0.8},
        },
        "judgements": {
            "width": {"status": "labelled", "value": "moderate", "confidence": 0.9, "evidence_note": "Stable but clearly separated stereo image."},
            "depth": {"status": "not_observable", "value": None, "confidence": 0.2, "evidence_note": "No reliable depth cue."},
            "placement": {"status": "labelled", "value": "left", "confidence": 0.8, "evidence_note": "Dominant source remains left of centre."},
            "movement": {"status": "not_observable", "value": None, "confidence": 0.1, "evidence_note": "Insufficient evidence."},
            "ambience": {"status": "labelled", "value": "prominent", "confidence": 0.75, "evidence_note": "Audible diffuse reverberant field."},
            "source_separation": {"status": "not_observable", "value": None, "confidence": 0.1, "evidence_note": "No reliable source separation judgement."},
        },
        "review": {
            "reviewer_id": "reviewer-1",
            "reviewed_at": "2026-12-21T09:15:00+03:00",
            "protocol_version": "spatial-review-v0.1",
        },
    }


class SpatialHumanDatasetContractTests(unittest.TestCase):
    def validate_rows(self, rows, require_all_splits=False):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "records.jsonl"
            path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
            return validate_dataset(path, require_all_splits)

    def test_accepts_rights_verified_human_gold_with_dimension_abstentions(self):
        errors = validate_record(record())
        self.assertEqual(errors, [])

    def test_requires_all_six_independent_dimensions(self):
        row = record()
        del row["judgements"]["depth"]
        errors = validate_record(row)
        self.assertTrue(any("exactly" in error for error in errors))

    def test_not_observable_must_not_carry_a_guessed_label(self):
        row = record()
        row["judgements"]["depth"]["value"] = "far"
        errors = validate_record(row)
        self.assertTrue(any("must be null when not_observable" in error for error in errors))

    def test_rejects_unverified_rights_and_missing_training_permission(self):
        row = record()
        row["provenance"]["rights_review_status"] = "pending"
        row["provenance"]["permitted_uses"] = ["derived_feature_storage"]
        errors = validate_record(row)
        self.assertTrue(any("must be verified" in error for error in errors))
        self.assertTrue(any("model_training" in error for error in errors))

    def test_rejects_unverified_required_consent(self):
        row = record()
        row["provenance"]["consent_status"] = "pending"
        errors = validate_record(row)
        self.assertTrue(any("consent_status" in error for error in errors))

    def test_rejects_raw_audio_fields(self):
        row = record()
        row["audio_path"] = "/private/recording.wav"
        errors = validate_record(row)
        self.assertTrue(any("raw audio" in error for error in errors))

    def test_rejects_nonfinite_features_and_invalid_confidence(self):
        row = record()
        row["features"]["values"]["mid_side_ratio"] = float("nan")
        row["judgements"]["width"]["confidence"] = 1.2
        errors = validate_record(row)
        self.assertTrue(any("feature value" in error for error in errors))
        self.assertTrue(any("confidence" in error for error in errors))

    def test_dataset_rejects_recording_and_group_split_leakage(self):
        first = record("r1", "same-recording", "same-group", "train")
        second = record("r2", "same-recording", "same-group", "test")
        errors, _ = self.validate_rows([first, second])
        self.assertTrue(any("recording group leaks" in error for error in errors))
        self.assertTrue(any("split group leaks" in error for error in errors))

    def test_dataset_rejects_duplicate_recording_digest(self):
        first = record("r1", "rec-a", "group-a", "train")
        second = record("r2", "rec-b", "group-b", "test")
        errors, _ = self.validate_rows([first, second])
        self.assertTrue(any("duplicate recording_sha256" in error for error in errors))

    def test_malformed_container_types_report_errors_not_exceptions(self):
        row = record()
        row["split"] = []
        row["label_origin"] = {}
        row["provenance"]["consent_status"] = []
        errors = validate_record(row)
        self.assertTrue(any("split must be" in error for error in errors))
        self.assertTrue(any("label_origin" in error for error in errors))
        self.assertTrue(any("consent_status" in error for error in errors))
        errors, _ = self.validate_rows([row])
        self.assertTrue(errors)

    def test_reports_dimension_coverage_and_origins(self):
        first = record()
        second = record("r2", "rec-b", "group-b", "validation")
        second["label_origin"] = "silver"
        second["provenance"]["recording_sha256"] = "b" * 64
        errors, summary = self.validate_rows([first, second])
        self.assertEqual(errors, [])
        self.assertEqual(summary["records"], 2)
        self.assertEqual(summary["label_origins"], {"human_gold": 1, "silver": 1})
        self.assertEqual(summary["dimension_coverage"]["depth"]["not_observable"], 2)


if __name__ == "__main__":
    unittest.main()
